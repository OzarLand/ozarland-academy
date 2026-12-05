---
title: "Command quick lookup"
description: "I want to see X: read-only live migration, OVS and OVN commands for Kolla-Ansible, the OpenStack operators and OKD, with the page that explains each."
tags: [commands, debugging, live-migration, ovs, ovn]
level: practise
impact: [read-only]
---

# Command quick lookup

Read-only commands, by question. Prefixes: **Kolla** `docker exec <container>` on the host named; **Operators**
`oc -n openstack exec <pod> -c <container> --`; **OKD** `oc -n openshift-ovn-kubernetes exec <ovnkube-node pod> -c <container> --`.
Explanations are on the linked pages.

> [!NOTE]
> **Key answers**
>
> - Find your question in the first column, your platform in the next three.
> - On OKD, the OVN-Kubernetes column reads pod networking; the Operators column reads OpenStack's OVN.

## Live migration

Kolla-Ansible only: the operators are not covered for this topic.

| I want to see | Command | Explained in |
|---|---|---|
| The migrations of a server | `openstack server migration list --server <server>` | [Configure with Kolla-Ansible](../live-migration/configure-with-kolla.md#watch-a-migration) |
| Progress of a running migration | `openstack server migration show <server> <migration id>` | same |
| What libvirt sees | `nova_libvirt` on the source: `virsh domjobinfo <domain>` | same |
| Downtime steps, timeout, post-copy switch | nova-compute log on the source | same |

`force complete` and `abort` change a running migration and are not in this table.

## Open vSwitch

| I want to see | Kolla-Ansible | Operators (data plane node) | OKD node | Explained in |
|---|---|---|---|---|
| Bridges and ports | `openvswitch_vswitchd`: `ovs-vsctl show` | `sudo ovs-vsctl show` | `oc debug node/<n> -- chroot /host ovs-vsctl show` | [Debug OVS](../networking/debug/debug-ovs.md#1-is-the-port-plugged-where-i-think) |
| OVN settings of the host | `ovs-vsctl get Open_vSwitch . external_ids` | same, with `sudo` | same, in `chroot /host` | [Debug OVN](../networking/debug/debug-ovn.md#on-the-chassis) |
| OpenFlow rules | `ovs-ofctl dump-flows br-int` | same | same | [Debug OVS](../networking/debug/debug-ovs.md#2-is-the-bridge-programmed) |
| What a packet would do | `ovs-appctl ofproto/trace br-int <flow>` | same | same | [Debug OVS](../networking/debug/debug-ovs.md#3-what-would-happen-to-this-packet) |
| What recent packets did | `ovs-appctl dpctl/dump-flows` | same | same | [Debug OVS](../networking/debug/debug-ovs.md#4-what-did-recent-packets-do) |

## OVN

| I want to see | Kolla-Ansible | Operators | OVN-Kubernetes (OKD) | Explained in |
|---|---|---|---|---|
| Logical topology | `ovn_northd`: `ovn-nbctl show` | `ovsdbserver-nb-0` / `ovsdbserver-nb`: `ovn-nbctl show` | `nbdb`: `ovn-nbctl --no-leader-only show` | [Debug OVN](../networking/debug/debug-ovn.md#find-the-objects-of-a-neutron-resource) |
| Chassis and bindings | `ovn_northd`: `ovn-sbctl show` | `ovsdbserver-sb-0` / `ovsdbserver-sb`: `ovn-sbctl show` | `sbdb`: `ovn-sbctl --no-leader-only show` | [Debug OVN](../networking/debug/debug-ovn.md#gateways-and-chassis) |
| Is the change applied | `ovn-nbctl get NB_Global . nb_cfg sb_cfg hv_cfg` | same, in `ovsdbserver-nb` | not used the same way | [Debug OVN](../networking/debug/debug-ovn.md#is-the-change-applied) |
| RAFT status | `ovn_nb_db`: `ovs-appctl -t /var/run/ovn/ovnnb_db.ctl cluster/status OVN_Northbound` | `ovsdbserver-nb`: `ovs-appctl -t /etc/ovn/ovnnb_db.ctl cluster/status OVN_Northbound` | one member per node: not a cluster | [Debug OVN](../networking/debug/debug-ovn.md#are-the-databases-healthy) |
| `ovn-controller` connected | `ovn_controller`: `ovn-appctl -t ovn-controller connection-status` | `sudo podman logs ovn_controller` on the node | `ovn-controller`: `ovn-appctl -t ovn-controller connection-status` | [Debug on OKD](../networking/debug/debug-on-okd.md) |
| Trace between two endpoints | `ml2ovn-trace --from server=vm1 --to server=vm2` | `ovn-trace` in `ovsdbserver-sb` [NOT AVAILABLE: not recorded] | `ovnkube-trace -src <pod> -dst <pod>` | [Debug OVN](../networking/debug/debug-ovn.md#trace-a-packet) |
| Neutron and OVN agree | `neutron-ovn-db-sync-util ... --ovn-neutron_sync_mode log` | [NOT AVAILABLE: not recorded] | not applicable | [Debug OVN](../networking/debug/debug-ovn.md#check-neutron-against-ovn) |
