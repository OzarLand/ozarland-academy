---
title: "A method for debugging OVS and OVN"
description: "Debug an OpenStack or OKD network problem layer by layer, from the API down to the datapath: what to read at each layer and what proves the layer healthy."
tags: [debugging, ovs, ovn, method, networking]
level: master
impact: [read-only]
remember:
  - "Name the back end and the OVN first: ML2/OVS or ML2/OVN, OpenStack's OVN or OKD's."
  - "Go from the top down: API, Northbound, northd, Southbound, ovn-controller, OpenFlow, datapath. Stop at the first layer that disagrees with the one above."
  - "Simulate before you capture: <code>ovn-trace</code> and <code>ofproto/trace</code> change nothing and show the decision."
  - "Every command of this method reads. A repair goes through the API or a planned change, not through <code>ovn-nbctl</code>."
---

# A method for debugging OVS and OVN

Network problems in OVN clouds feel opaque because the decision is made far from where the packet is lost. The method is
to walk the chain of components in the order the configuration travels, and to stop at the first layer whose state
disagrees with the layer above it. Every command on this page and the next three only reads.

> [!NOTE]
> **Key answers**
>
> - **Step 0, know where you are:** which back end, which OVN, which host ([Step 0](#step-0-identify-the-back-end-and-the-ovn)).
> - **Seven layers, top-down** ([The layers](#the-layers)).
> - **Simulate first:** traces explain a drop without touching traffic ([Simulate before you capture](#simulate-before-you-capture)).
> - **Stop conditions:** when to stop reading and escalate ([Stop conditions](#stop-conditions)).

## Step 0: identify the back end and the OVN

| Question | How to answer it |
|---|---|
| ML2/OVS or ML2/OVN? | `openstack network agent list`: `Open vSwitch agent` and `L3 agent` rows mean ML2/OVS; `OVN Controller agent` rows mean ML2/OVN. On Kolla, `neutron_plugin_agent` in `globals.yml`. |
| On OKD, which OVN? | Object names: `neutron-<uuid>` is OpenStack's OVN; `ovn_cluster_router`, `GR_<node>`, `transit_switch` are OVN-Kubernetes ([Two OVNs on one cluster](../kubernetes/ovn-in-openstack-operators.md#two-ovns-on-one-cluster)). |
| Which hosts are involved? | `openstack port show <port> -c binding:host_id` for an instance; `oc get pod -o wide` for a pod. |
| Is the problem one instance, one network, one host or everything? | It points to a port, a logical switch, a chassis or a central database. |

## The layers

```mermaid
flowchart TB
  L1["1. API<br/>port, network, router, SG"] --> L2["2. Northbound DB<br/>LSP, LRP, ACL, NAT"]
  L2 --> L3["3. ovn-northd<br/>nb_cfg = sb_cfg ?"]
  L3 --> L4["4. Southbound DB<br/>logical flows, Port_Binding, Chassis"]
  L4 --> L5["5. ovn-controller<br/>connected, port claimed, hv_cfg"]
  L5 --> L6["6. OpenFlow on br-int<br/>ofproto/trace"]
  L6 --> L7["7. Datapath and wire<br/>dpctl flows, tunnel, MTU"]
```

| Layer | Healthy when | First command | Page |
|---|---|---|---|
| 1. API | The port is `ACTIVE`, bound to the expected host, with the expected security groups | `openstack port show` | — |
| 2. Northbound | The logical switch port exists, `up` is `true`, addresses and port security match the API | `ovn-nbctl show`, `ovn-nbctl list Logical_Switch_Port <port uuid>` | [Debug OVN](debug-ovn.md) |
| 3. northd | `sb_cfg` equals `nb_cfg` | `ovn-nbctl get NB_Global . nb_cfg sb_cfg hv_cfg` | [Debug OVN](debug-ovn.md#is-the-change-applied) |
| 4. Southbound | The `Port_Binding` has a `chassis`, the chassis exists with the right encap IP | `ovn-sbctl show`, `ovn-sbctl find Port_Binding logical_port=<port uuid>` | [Debug OVN](debug-ovn.md) |
| 5. ovn-controller | Connected to the Southbound database; `hv_cfg` caught up | `ovn-appctl -t ovn-controller connection-status` | [Debug OVN](debug-ovn.md#on-the-chassis) |
| 6. OpenFlow | The trace of the packet ends in an output, not a drop | `ovs-appctl ofproto/trace br-int <flow>` | [Debug Open vSwitch](debug-ovs.md) |
| 7. Datapath and wire | The tunnel port exists, packets leave on the right interface, the MTU fits | `ovs-appctl dpctl/dump-flows`, `tcpdump -i <if> udp port 6081` | [Debug Open vSwitch](debug-ovs.md) |

The order follows OVN's own information flow, north to south for configuration
(`ovn/ovn-architecture.7.xml:231-235`) [CODE]. For ML2/OVS, skip layers 2 to 5 and read the agent's state and logs
instead: the agent programs layer 6 directly.

## Simulate before you capture

Two tools answer "what would happen to this packet" without sending it:

- **`ovn-trace`** runs a packet through the logical pipeline of the Southbound database and prints each logical table,
  ACL and NAT it hits. On OpenStack, `ml2ovn-trace` fills in the addresses from Neutron objects
  (`neutron/pyproject.toml:331`, `neutron/doc/source/ovn/ml2ovn_trace.rst:6-8`) [CODE]. On OKD, `ovnkube-trace` runs
  `ovn-trace`, `ofproto/trace` and `ovn-detrace` for two pods in both directions
  (`ovn-kubernetes/docs/troubleshooting/ovnkube-trace.md:8`) [CODE].
- **`ovs-appctl ofproto/trace`** runs a packet through the OpenFlow tables of one bridge on one host
  (`ovs/Documentation/topics/tracing.rst:28-34`) [CODE].

If the logical trace allows the packet and the OpenFlow trace drops it, the chassis is not programmed as the Southbound
database says: look at `ovn-controller`. If the logical trace drops it, the configuration says so: look at the ACLs,
the port security or the routes, in the API.

## Stop conditions

Stop reading and escalate, or plan a change, when:

- a Northbound or Southbound database has no leader, or `cluster/status` shows members that disagree;
- `hv_cfg` stays behind `nb_cfg` for minutes on many chassis;
- the fix would be a write into OVN by hand (`ovn-nbctl lsp-del`, `ovn-sbctl chassis-del`): Neutron or `ovnkube-controller`
  owns those rows, and a hand-made change is reverted or creates a new inconsistency
  ([Keeping Neutron and OVN consistent](../ovn/ml2-ovn.md#keeping-neutron-and-ovn-consistent));
- the next step would restart `openvswitch_vswitchd`, `ovn_controller` or a database on production: that is a change
  with an impact on traffic, to be planned as one.

## See also

- [Debug Open vSwitch](debug-ovs.md), [Debug OVN](debug-ovn.md), [Debug on OKD and the operators](debug-on-okd.md).
- [Symptom index](symptoms.md).
