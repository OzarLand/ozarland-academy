---
title: OVN
description: "Operate OVN with Kolla-Ansible @release@: databases, ovn_controller, impact of the restarts, health of the cluster, faults."
tags: [ovn, ovn-controller, network, raft]
---

# OVN

OVN replaces the Open vSwitch, L3 and DHCP agents of Neutron. It is used when `neutron_plugin_agent: ovn`.

| | |
|---|---|
<!-- if: ..xena -->
| Tag | `ovn` |
<!-- else -->
| Tags | `ovn` (all), `ovn-controller` (network nodes and computes), `ovn-db` (controllers) |
<!-- end -->
| Logs | `/var/log/kolla/openvswitch/` and `docker logs` |

| Container | Host | Role |
|---|---|---|
| `ovn_nb_db` | Controllers | What Neutron asks for |
| `ovn_northd` | Controllers | Translates it into rules |
| `ovn_sb_db` | Controllers | The rules for the hosts |
<!-- if: 2025.1+ -->
| `ovn_sb_db_relay_1`… | Controllers | Relays between the hosts and `ovn_sb_db` |
<!-- end -->
| `ovn_controller` | Network nodes, computes | Writes the rules in Open vSwitch |

## What a restart cuts

- `ovn_controller`: the rules stay in Open vSwitch. Changes on this host wait, and so do DHCP answers.
- `ovn_nb_db`, `ovn_sb_db`: changes wait. The traffic continues.
- `ovn_controller` on the active gateway: the floating IPs can move to another host.

The two databases are clusters: they need more than half of their nodes. A run restarts all of them together: take one
controller at a time.

```bash
<!-- if: ..xena -->
kolla-ansible deploy -i multinode -t ovn --limit control01
<!-- else -->
kolla-ansible deploy -i multinode -t ovn-db --limit control01
<!-- end -->
# check the cluster (below), then the next one
kolla-ansible deploy -i multinode -t <!-- if: ..xena -->ovn<!-- else -->ovn-controller<!-- end --> --limit 'compute[0:9]'
```

## Is the cluster healthy?

```bash
docker exec ovn_nb_db ovs-appctl -t /var/run/ovn/ovnnb_db.ctl cluster/status OVN_Northbound
docker exec ovn_sb_db ovs-appctl -t /var/run/ovn/ovnsb_db.ctl cluster/status OVN_Southbound
openstack network agent list           # one "OVN Controller agent" per host, alive
```

In the answer, look at `Role` (one leader), `Servers` (all the controllers) and the last contact of each one.

## Look at the network

On a controller where the database is the leader:

```bash
docker exec ovn_nb_db ovn-nbctl show       # networks, routers and ports, as Neutron asked
docker exec ovn_sb_db ovn-sbctl show       # hosts, and the ports they carry
```

If an instance has no network: is its port in `ovn-nbctl show`? Is it tied to the right host in `ovn-sbctl show`? If yes for
both, look at `ovn_controller` on this host.

## Faults

| What you see | Look at |
|---|---|
| A host is missing in `ovn-sbctl show` | `docker logs ovn_controller` on this host, and its access to port <!-- if: 2025.1+ -->16641 (relay) or <!-- end -->6642 |
| Neutron is right but nothing changes on the hosts | `ovn_northd`, then the leader of `ovn_sb_db` |
| Neutron and OVN do not agree | `docker exec neutron_server neutron-ovn-db-sync-util --config-file /etc/neutron/neutron.conf --config-file /etc/neutron/plugins/ml2/ml2_conf.ini --ovn-neutron_sync_mode log` only reports the differences |
| Large packets are lost | The MTU: Geneve takes 58 bytes |

<!-- if: 2025.1+ -->
The relays reduce the load on the database when there are many computes. To do without them, set
`enable_ovn_sb_db_relay: "no"`: all the `ovn_controller` then change their address, so work in batches.
<!-- end -->
