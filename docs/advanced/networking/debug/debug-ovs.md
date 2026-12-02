---
title: "Debug Open vSwitch"
description: "Read-only commands to inspect Open vSwitch on a Kolla host, an OKD node or a data plane node: configuration, OpenFlow rules, traces, datapath cache."
tags: [debugging, ovs, openflow, kolla-ansible, networking]
level: master
impact: [read-only]
remember:
  - "On Kolla-Ansible the OVS tools run inside <code>openvswitch_vswitchd</code>; on OKD nodes and data plane nodes they run on the host."
  - "<code>ovs-vsctl show</code> answers \"is it plugged\"; <code>ofproto/trace</code> answers \"what would happen\"; <code>dpctl/dump-flows</code> answers \"what happened\"."
  - "<code>ovs-tcpdump</code> adds a mirror port: it is a change, not a read."
---

# Debug Open vSwitch

These commands answer layers 6 and 7 of the [method](method.md): the bridge configuration, the OpenFlow rules, and what
the datapath does with real packets. They work the same for ML2/OVS, ML2/OVN and OVN-Kubernetes; only the bridges and
table numbers differ.

> [!NOTE]
> **Key answers**
>
> - **Where to run them** depends on the platform ([Where the tools are](#where-the-tools-are)).
> - **Four questions, four commands:** plugged, programmed, decided, cached ([The four questions](#the-four-questions)).
> - **Captures:** `tcpdump` on a host interface reads; `ovs-tcpdump` changes the bridge ([Capturing packets](#capturing-packets)).

## Where the tools are

| Platform | Prefix | Logs |
|---|---|---|
| Kolla-Ansible 2026.1 | `docker exec openvswitch_vswitchd` (or `podman exec`) | `/var/log/kolla/openvswitch/ovs-vswitchd.log` and `ovsdb-server.log`, inside the Kolla log volume (`kolla-ansible/ansible/roles/openvswitch/templates/openvswitch-vswitchd.json.j2:2`, `kolla-ansible/ansible/roles/openvswitch/templates/openvswitch-db-server.json.j2:2`) [CODE] |
| Data plane node of the operators | none: `sudo ovs-vsctl ...` on the host (OVS is a host service, `edpm-ansible/roles/edpm_ovs/tasks/install.yml:25-35`) [CODE] | `journalctl -u openvswitch` and `/var/log/openvswitch/` on the host [NOT AVAILABLE: path not read] |
| OKD node | `oc debug node/<node> -- chroot /host` then `ovs-vsctl ...` | `journalctl -u ovs-vswitchd` on the node [NOT AVAILABLE: unit not read] |

The examples below omit the prefix.

## The four questions

### 1. Is the port plugged where I think?

```bash
ovs-vsctl show                                   # bridges, ports, interface types, tunnel options
ovs-vsctl list-ports br-int
ovs-vsctl --columns=name,ofport,external_ids list Interface tap<first 11 chars of port id>
```

What to look for:

- the instance's `tap` interface on `br-int`, with `external_ids:iface-id` equal to the Neutron port ID: that is how
  `ovn-controller` (and the OVS agent) know which logical port it is (`ovn/ovn-architecture.7.xml:325-338`) [CODE];
- `ofport` not equal to `-1` (an `ofport` of `-1` means the interface could not be added);
- with ML2/OVS, a `tag` on the port: a missing tag or the agent's dead VLAN means the agent did not wire it
  ([Local VLANs](../ovs/ovs-in-neutron.md#local-vlans-and-tunnels));
- tunnel ports (`type: geneve` or `vxlan`) with the right `remote_ip` for each peer host.

### 2. Is the bridge programmed?

```bash
ovs-ofctl dump-flows br-int | wc -l
ovs-ofctl dump-flows br-int table=0
ovs-ofctl dump-ports-desc br-int
```

A bridge with almost no flows while ports are present means its controller (`ovn-controller` or the OVS agent) is not
programming it. `br-int` is in `secure` fail mode on Kolla's OVN hosts: without its controller it forwards nothing new
([Bridges, ports and controllers](../ovs/architecture.md#bridges-ports-and-controllers)).

### 3. What would happen to this packet?

```bash
# in_port is the ofport of the source interface (question 1)
ovs-appctl ofproto/trace br-int \
  in_port=<ofport>,tcp,dl_src=<src mac>,dl_dst=<dst mac>,nw_src=<src ip>,nw_dst=<dst ip>,tp_dst=22
```

The trace prints each table, each matched rule and the final datapath actions
(`ovs/Documentation/topics/tracing.rst:28-34`) [CODE]. Read the last lines: `output:<port>` or a tunnel `set(tunnel(...))`
means forwarded; `drop` means a rule decided so, and the lines above say which table. For OVN, `ovn-detrace` turns the
OpenFlow cookies of that output back into logical flows ([Debug OVN](debug-ovn.md)).

When the pipeline goes through conntrack, the trace assumes a new tracked connection by default and `--ct-next` sets
another state, for example `--ct-next 'trk,est'` for a reply (`ovs/ofproto/ofproto-dpif-trace.c:281`, `:683`) [CODE].

### 4. What did recent packets do?

```bash
ovs-appctl dpctl/dump-flows | grep <ip or mac>
ovs-appctl dpctl/show                 # datapath ports, hit and missed counters
ovs-appctl upcall/show                # flow count against the limit, per handler
```

The datapath shows only the cached flows of recent traffic: no entry means no packet recently, not a missing rule. A
`missed` counter that grows fast, or a flow count near the limit (200 000 by default, `ovs/vswitchd/vswitch.xml:165-175`)
[CODE], points at a flow-setup storm rather than at a wrong rule. `upcall/show` is registered by `ovs-vswitchd`
(`ovs/ofproto/ofproto-dpif-upcall.c:460`) [CODE].

## Capturing packets

- `tcpdump -nei <tap>` on the host, or `tcpdump -nei <nic> udp port 6081` (Geneve) or `udp port 4789` (VXLAN) on the
  tunnel interface, reads only.
- `ovs-tcpdump -i <port>` "creates switch mirror ports in the `ovs-vswitchd` daemon" and removes them when it exits
  (`ovs/Documentation/ref/ovs-tcpdump.8.rst:13-16`) [CODE]. It is a change to a production bridge, small but real: plan it
  as one. If it is killed instead of stopped, the mirror stays.
- Compare sizes on both sides of a tunnel: a large packet that leaves and never arrives is an MTU problem
  ([Symptom index](symptoms.md#large-packets-are-lost-small-ones-pass)).

## See also

- [How Open vSwitch works](../ovs/architecture.md).
- [Debug OVN](debug-ovn.md): the layers above.
- [Open vSwitch in Kolla-Ansible 2026.1](../../../day2/2026.1/components/openvswitch/).
