---
title: "Command quick lookup"
description: "I want to see X: read-only live migration, OVS and OVN commands for Kolla-Ansible, with the page that explains each."
tags: [commands, debugging, live-migration, ovs, ovn]
level: practise
impact: [read-only]
---

# Command quick lookup

Read-only commands, by question. Prefixes: **Kolla** `docker exec <container>` on the host named.
Explanations are on the linked pages.

> [!NOTE]
> **Key answers**
>
> - Find your question in the first column, the command with Kolla-Ansible in the second.

## Live migration

| I want to see | Command | Explained in |
|---|---|---|
| The migrations of a server | `openstack server migration list --server <server>` | [Configure with Kolla-Ansible](../live-migration/configure-with-kolla.md#watch-a-migration) |
| Progress of a running migration | `openstack server migration show <server> <migration id>` | same |
| What libvirt sees | `nova_libvirt` on the source: `virsh domjobinfo <domain>` | same |
| Downtime steps, timeout, post-copy switch | nova-compute log on the source | same |

`force complete` and `abort` change a running migration and are not in this table.

## Open vSwitch

| I want to see | Kolla-Ansible | Explained in |
|---|---|---|
| Bridges and ports | `openvswitch_vswitchd`: `ovs-vsctl show` | [Debug OVS](../networking/debug/debug-ovs.md#1-is-the-port-plugged-where-i-think) |
| OVN settings of the host | `ovs-vsctl get Open_vSwitch . external_ids` | [Debug OVN](../networking/debug/debug-ovn.md#on-the-chassis) |
| OpenFlow rules | `ovs-ofctl dump-flows br-int` | [Debug OVS](../networking/debug/debug-ovs.md#2-is-the-bridge-programmed) |
| What a packet would do | `ovs-appctl ofproto/trace br-int <flow>` | [Debug OVS](../networking/debug/debug-ovs.md#3-what-would-happen-to-this-packet) |
| What recent packets did | `ovs-appctl dpctl/dump-flows` | [Debug OVS](../networking/debug/debug-ovs.md#4-what-did-recent-packets-do) |

## OVN

| I want to see | Kolla-Ansible | Explained in |
|---|---|---|
| Logical topology | `ovn_northd`: `ovn-nbctl show` | [Debug OVN](../networking/debug/debug-ovn.md#find-the-objects-of-a-neutron-resource) |
| Chassis and bindings | `ovn_northd`: `ovn-sbctl show` | [Debug OVN](../networking/debug/debug-ovn.md#gateways-and-chassis) |
| Is the change applied | `ovn-nbctl get NB_Global . nb_cfg sb_cfg hv_cfg` | [Debug OVN](../networking/debug/debug-ovn.md#is-the-change-applied) |
| RAFT status | `ovn_nb_db`: `ovs-appctl -t /var/run/ovn/ovnnb_db.ctl cluster/status OVN_Northbound` | [Debug OVN](../networking/debug/debug-ovn.md#are-the-databases-healthy) |
| `ovn-controller` connected | `ovn_controller`: `ovn-appctl -t ovn-controller connection-status` | [Debug OVN](../networking/debug/debug-ovn.md#on-the-chassis) |
| Trace between two endpoints | `ml2ovn-trace --from server=vm1 --to server=vm2` | [Debug OVN](../networking/debug/debug-ovn.md#trace-a-packet) |
| Neutron and OVN agree | `neutron-ovn-db-sync-util ... --ovn-neutron_sync_mode log` | [Debug OVN](../networking/debug/debug-ovn.md#check-neutron-against-ovn) |
