---
title: "Debug OVN"
description: "Read-only commands to inspect OVN on Kolla-Ansible 2026.1: database contents, propagation counters, RAFT status, traces and the Neutron check."
tags: [debugging, ovn, neutron, kolla-ansible, raft, networking]
level: master
impact: [read-only]
remember:
  - "On Kolla-Ansible, run <code>ovn-nbctl</code> and <code>ovn-sbctl</code> from the <code>ovn_northd</code> container, as Kolla's documentation advises."
  - "<code>nb_cfg</code>, <code>sb_cfg</code> and <code>hv_cfg</code> say whether a change reached northd and every chassis."
  - "A port is wired when its <code>Port_Binding</code> has a <code>chassis</code>: no chassis, no traffic."
  - "<code>ml2ovn-trace</code> traces between Neutron objects; <code>ovn-detrace</code> maps OpenFlow back to logical flows."
  - "Run <code>neutron-ovn-db-sync-util</code> in <code>log</code> mode only; <code>repair</code> writes."
---

# Debug OVN

These commands cover layers 2 to 5 of the [method](method.md) on a Kolla-Ansible 2026.1 cloud with
`neutron_plugin_agent: "ovn"`.

> [!NOTE]
> **Key answers**
>
> - **Where:** `ovn_northd` for the databases, `ovn_nb_db` and `ovn_sb_db` for RAFT, `ovn_controller` on each chassis
>   ([Where the tools are](#where-the-tools-are)).
> - **Find the objects of a Neutron resource** by its UUID ([Find the objects](#find-the-objects-of-a-neutron-resource)).
> - **Propagation:** `nb_cfg`, `sb_cfg`, `hv_cfg` ([Is the change applied?](#is-the-change-applied)).
> - **Database health:** `cluster/status` ([Are the databases healthy?](#are-the-databases-healthy)).
> - **Simulate:** `ml2ovn-trace`, `ovn-trace`, `ovn-detrace` ([Trace a packet](#trace-a-packet)).

## Where the tools are

| What | Kolla-Ansible 2026.1 |
|---|---|
| `ovn-nbctl`, `ovn-sbctl`, `ovn-trace` | `docker exec ovn_northd ...`, on a `control` host |
| RAFT status | `docker exec ovn_nb_db ovs-appctl -t /var/run/ovn/ovnnb_db.ctl cluster/status OVN_Northbound` (and `ovn_sb_db`, `ovnsb_db.ctl`, `OVN_Southbound`) |
| `ovn-controller` | `docker exec ovn_controller ...` on a compute or network host; log `/var/log/kolla/openvswitch/ovn-controller.log` |
| Neutron tools | `docker exec neutron_server ...` (not checked: whether the tools are in that image) |

## Find the objects of a Neutron resource

```bash
ovn-nbctl show                                         # switches, routers, ports, with Neutron names as "aka"
ovn-nbctl list Logical_Switch_Port <neutron port id>   # addresses, port_security, up, external_ids
ovn-nbctl acl-list pg_<security group id with _ instead of ->
ovn-nbctl lr-nat-list neutron-<router id>              # SNAT, floating IPs
ovn-nbctl lr-route-list neutron-<router id>
ovn-sbctl find Port_Binding logical_port=<neutron port id>
```

The names follow [the mapping of ML2/OVN](../ovn/ml2-ovn.md#from-neutron-objects-to-ovn-objects). What to check:

- `up : true` on the logical switch port. `ovn-northd` sets it when the `Port_Binding` has a chassis;
- the `chassis` column of the `Port_Binding`: empty means no `ovn-controller` claimed the port. Check that the tap's
  `external_ids:iface-id` equals the port ID on the host ([Debug Open vSwitch](debug-ovs.md#1-is-the-port-plugged-where-i-think));
- `port_security` matches the addresses Neutron knows: a mismatch drops the instance's traffic before any ACL.

### Gateways and chassis

```bash
ovn-sbctl show                                          # chassis, their encap type and IP, the ports they hold
ovn-sbctl find Port_Binding type=chassisredirect        # the cr-lrp ports: which chassis does SNAT for each router
ovn-nbctl lrp-get-gateway-chassis lrp-<router gateway port id>
ovn-sbctl list Chassis | grep -E 'hostname|other_config'   # enable-chassis-as-gw on gateway nodes
```

A router whose `cr-lrp` port has no chassis has no north-south path. Kolla marks gateway candidates with
`ovn-cms-options=enable-chassis-as-gw` on the `network` hosts.

## Is the change applied?

```bash
ovn-nbctl get NB_Global . nb_cfg sb_cfg hv_cfg
ovn-sbctl --columns=chassis,nb_cfg list Chassis_Private
```

- `sb_cfg` lower than `nb_cfg`: `ovn-northd` has not compiled the last change. Check that one `ovn-northd` is active
  and read its log.
- `hv_cfg` lower than `sb_cfg`: at least one chassis has not applied it. The `Chassis_Private` row with the lowest
  `nb_cfg` names it.

These counters move only when the CMS increments `nb_cfg`: equal values
mean "nothing pending that was tracked", not "everything is right".

## Are the databases healthy?

```bash
docker exec ovn_nb_db ovs-appctl -t /var/run/ovn/ovnnb_db.ctl cluster/status OVN_Northbound
docker exec ovn_sb_db ovs-appctl -t /var/run/ovn/ovnsb_db.ctl cluster/status OVN_Southbound
```

Read `Role` (one `leader`, the others `follower`), `Status: cluster member`, the `Servers` list (every member present)
and `Election timer`. Repeated elections in the logs or a member that keeps catching up point at load or at a network
between the controllers. Kolla pauses after restarting these containers to let a leader be elected
(`ovn_leader_election_pause: 5`): restarting
them one after the other without waiting is how a cluster loses its leader.

## On the chassis

```bash
docker exec ovn_controller ovn-appctl -t ovn-controller connection-status   # connected / not connected
ovs-vsctl get Open_vSwitch . external_ids                                    # in openvswitch_vswitchd
```

`external_ids` must hold `ovn-remote`, `ovn-encap-type=geneve`, `ovn-encap-ip` (this host's tunnel address) and, on
gateway hosts, `ovn-bridge-mappings`. A
wrong `ovn-encap-ip` gives a chassis that registers but whose tunnels never come up. Not checked: whether the control
socket name `ovn-controller` resolves inside Kolla's container. If it does not, pass the `.ctl` file under `/run/ovn/`.

## Trace a packet

```bash
# from Neutron objects (needs a clouds.yaml): instance to instance, SSH
ml2ovn-trace --net net1 --from server=vm1 --to server=vm2 -m "tcp.dst==22"
# raw ovn-trace on a logical switch
ovn-trace neutron-<network id> 'inport=="<port id>" && eth.src==<mac> && ip4.src==<ip> && eth.dst==<mac> && ip4.dst==<ip> && ip.ttl==64 && tcp.dst==22'
```

`ml2ovn-trace` fills in the datapath, ports and addresses from OpenStack objects, and `--via router=...` traces through a
router to a floating IP. The output lists every logical
table; a drop names the ACL or rule that caused it. To map an OpenFlow trace taken on a chassis back to these logical
flows, pipe it through `ovn-detrace`.

## Check Neutron against OVN

```bash
neutron-ovn-db-sync-util --config-file /etc/neutron/neutron.conf \
  --config-file /etc/neutron/plugins/ml2/ml2_conf.ini --ovn-neutron_sync_mode log
```

- The option is `neutron_sync_mode` of the `[ovn]` group, registered on the command line.
  Neutron's own page writes `--ovn-sync_mode`;
  neither spelling was run here, and the one that matches the code is the one above.
- `log` only reports. `repair` writes the Northbound database, and Neutron's page asks to stop `neutron-server` while it
  runs: that is a planned change, not a
  diagnosis.
- The periodic maintenance already repairs most drifts every 300 s
  ([Keeping Neutron and OVN consistent](../ovn/ml2-ovn.md#keeping-neutron-and-ovn-consistent)): check its log before
  reaching for the tool.

## See also

- [How OVN works](../ovn/architecture.md) and [Neutron with ML2/OVN](../ovn/ml2-ovn.md).
- [OVN in Kolla-Ansible 2026.1](../../../day2/2026.1/components/ovn/).
- [Symptom index](symptoms.md).

<details markdown>
<summary><b>Sources</b></summary>

Files and lines read for each section. The trees and their versions are in [Sources and versions](../../reference/sources-and-versions.md).

- **Where the tools are:** `kolla-ansible/doc/source/reference/networking/neutron.rst:282-287`, `kolla-ansible/ansible/roles/ovn-db/tasks/bootstrap-db.yml:12-17`, `kolla-ansible/ansible/roles/ovn-controller/templates/ovn-controller.json.j2:2`
- **Find the objects of a Neutron resource:** `ovn/ovn-architecture.7.xml:239-246`, `kolla-ansible/ansible/roles/ovn-controller/tasks/setup-ovs.yml:25-34`
- **Is the change applied?:** `ovn/ovn-architecture.7.xml:284-301`, `ovn/ovn-architecture.7.xml:258-262`
- **Are the databases healthy?:** `kolla-ansible/ansible/roles/ovn-db/defaults/main.yml:141-142`
- **On the chassis:** `kolla-ansible/ansible/roles/ovn-controller/tasks/setup-ovs.yml:47-60`
- **Trace a packet:** `neutron/doc/source/ovn/ml2ovn_trace.rst:6-8`, `neutron/doc/source/ovn/ml2ovn_trace.rst:54-72`
- **Check Neutron against OVN:** `neutron/neutron/cmd/ovn/neutron_ovn_db_sync_util.py:104`, `neutron/neutron/conf/plugins/ml2/drivers/ovn/ovn_conf.py:100`, `neutron/doc/source/contributor/internals/ovn/db_sync_util.rst:39-63`, `neutron/doc/source/contributor/internals/ovn/db_sync_util.rst:65-69`

</details>
