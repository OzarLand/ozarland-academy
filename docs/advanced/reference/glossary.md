---
title: Glossary
description: The virtualization, live migration, Open vSwitch, OVN, Neutron and OVN-Kubernetes terms used by the advanced topics, with the page where each is explained.
tags: [glossary, virtualization, live-migration, ovs, ovn, ovn-kubernetes]
level: discover
---

# Glossary

The terms of the advanced topics, from virtualization and live migration to OVN. Each meaning holds for the versions of
[Sources and versions](sources-and-versions.md).

| Term | Meaning | Defined in |
|---|---|---|
| KVM | The Linux kernel module that runs guest code on the physical CPU with hardware virtualization, exposed as `/dev/kvm`. | [Compute virtualization](../virtualization/compute/layers.md#the-four-layers) |
| QEMU | The userspace program that emulates a guest's machine: one process per instance. | [Compute virtualization](../virtualization/compute/layers.md#the-four-layers) |
| libvirt | The management daemon and API that turns a domain XML into a QEMU process. Nova talks only to it. | [Compute virtualization](../virtualization/compute/layers.md#the-four-layers) |
| domain | Libvirt's name for a guest; Nova's are named `instance-<hex id>`. | [Compute virtualization](../virtualization/compute/layers.md#what-an-instance-is-on-the-host) |
| `virt_type` | Nova's choice of hypervisor for the libvirt driver: `kvm` by default, `qemu` for pure emulation. | [Compute virtualization](../virtualization/compute/layers.md#the-four-layers) |
| `network-vif-plugged` | The event Neutron sends Nova when a port is wired; Nova resumes the paused guest on it. | [From a server create to a running guest](../virtualization/compute/boot-an-instance.md#4-start-paused-wait-for-neutron-resume) |
| live migration | Moving a running instance to another compute host while the guest keeps running. | [What moves during a live migration](../live-migration/what-moves.md) |
| dirty page | A page of guest memory written since it was last copied; it must be sent again. | [What moves during a live migration](../live-migration/what-moves.md#why-a-migration-may-never-end) |
| downtime | The pause at the end of a live migration, while the last pages and the device state move. Nova raises the allowed value in steps up to `live_migration_downtime`. | [Memory algorithms](../live-migration/memory-algorithms.md#downtime-steps-nova-raises-the-allowed-pause) |
| pre-copy | The default algorithm: copy memory while the guest runs, recopy what changed, pause for the rest. | [Memory algorithms](../live-migration/memory-algorithms.md#pre-copy-the-default) |
| auto-converge | QEMU throttles the guest's vCPUs until the copy catches up. `live_migration_permit_auto_converge`. | [Memory algorithms](../live-migration/memory-algorithms.md#auto-converge-slow-the-guest-down) |
| post-copy | The guest runs on the destination before its memory has arrived; missing pages are fetched on access. With Nova, always after a pre-copy phase. | [Memory algorithms](../live-migration/memory-algorithms.md#post-copy-and-why-novas-is-hybrid) |
| force-complete | The API action (2.22) that ends a running live migration: switch to post-copy if permitted, pause the guest otherwise. | [Memory algorithms](../live-migration/memory-algorithms.md#post-copy-and-why-novas-is-hybrid) |
| multifd | QEMU's migration over several parallel connections. `live_migration_parallel_connections`. | [Memory algorithms](../live-migration/memory-algorithms.md#multifd-parallel-connections) |
| XBZRLE | QEMU's delta compression of rewritten pages. Nova 33.0.2 does not use it. | [Memory algorithms](../live-migration/memory-algorithms.md#what-nova-does-not-use) |
| block migration | A live migration that also copies the instance's local disks, when they are not on shared storage. | [Storage and transport](../live-migration/storage-and-transport.md#what-a-block-migration-does) |
| native TLS | QEMU's own TLS for every migration stream. `live_migration_with_native_tls`. | [Storage and transport](../live-migration/storage-and-transport.md#native-tls-the-replacement) |
| tunnelled migration | The deprecated mode that carries the migration stream inside the libvirt connection. | [Storage and transport](../live-migration/storage-and-transport.md#tunnelled-deprecated) |
| tap | The host end of a guest's network card, held by QEMU, named `tap<port id>`. | [Network virtualization on Linux](../virtualization/network/linux-building-blocks.md#the-tap-the-guests-cable-end) |
| veth pair | Two virtual interfaces joined like a cable. | [Network virtualization on Linux](../virtualization/network/linux-building-blocks.md#veth-pairs-and-internal-ports) |
| network namespace | A separate network stack; Neutron puts routers (`qrouter-`), DHCP (`qdhcp-`) and OVN metadata (`ovnmeta-`) in them. | [Network virtualization on Linux](../virtualization/network/linux-building-blocks.md#network-namespaces) |
| VIF | Virtual interface: a Neutron port as seen by Nova, with the type and details Neutron chose when binding it. | [From the instance NIC to Open vSwitch](../virtualization/network/from-tap-to-ovs.md#1-neutron-chooses-the-wiring) |
| os-vif | The library Nova uses to build the host side of a VIF: bridges, veth pairs, OVS ports. | [From the instance NIC to Open vSwitch](../virtualization/network/from-tap-to-ovs.md#3-os-vif-plugs-libvirt-creates-the-tap) |
| hybrid plug | The ML2/OVS wiring with a per-port Linux bridge `qbr` and a `qvb`/`qvo` veth pair, for iptables security groups. | [From the instance NIC to Open vSwitch](../virtualization/network/from-tap-to-ovs.md#two-shapes-on-the-host) |
| `iface-id` | The `external_ids` key of an OVS interface that holds the Neutron port ID. | [From the instance NIC to Open vSwitch](../virtualization/network/from-tap-to-ovs.md#4-the-port-on-br-int) |
| `ovsdb-server` | The database server of Open vSwitch. It holds bridges, ports, interfaces and the `external_ids` that OVN reads. OVN's own databases are also served by `ovsdb-server`. | [How Open vSwitch works](../networking/ovs/architecture.md#the-three-parts) |
| `ovs-vswitchd` | The Open vSwitch daemon that holds the OpenFlow tables, answers controllers and handles the packets the datapath cannot. | [How Open vSwitch works](../networking/ovs/architecture.md#the-three-parts) |
| datapath | The fast path of Open vSwitch: the kernel module by default, or `netdev` with DPDK. It forwards packets from a cache of flows. | [How Open vSwitch works](../networking/ovs/architecture.md#the-path-of-a-packet) |
| upcall | A packet the datapath has no flow for, sent to `ovs-vswitchd` to be decided. | [How Open vSwitch works](../networking/ovs/architecture.md#the-path-of-a-packet) |
| megaflow | A wildcarded datapath flow that covers many connections at once. | [How Open vSwitch works](../networking/ovs/architecture.md#the-path-of-a-packet) |
| fail mode | What a bridge does when its controller is away: `standalone` falls back to MAC learning, `secure` sets up no new flows. | [How Open vSwitch works](../networking/ovs/architecture.md#bridges-ports-and-controllers) |
| `br-int` | The integration bridge, where every instance port plugs, in ML2/OVS and in OVN. | [Open vSwitch in ML2/OVS](../networking/ovs/ovs-in-neutron.md#bridges-on-a-host) |
| `br-tun` | The tunnel bridge of ML2/OVS. OVN has none. | [Open vSwitch in ML2/OVS](../networking/ovs/ovs-in-neutron.md#bridges-on-a-host) |
| local VLAN | The tag an ML2/OVS agent gives a network inside `br-int` on its own host. | [Open vSwitch in ML2/OVS](../networking/ovs/ovs-in-neutron.md#local-vlans-and-tunnels) |
| ML2/OVS | Neutron's back end where Neutron's agents program Open vSwitch. The default of Kolla-Ansible. | [OVS and OVN compared](../networking/ovn/ovs-vs-ovn.md) |
| ML2/OVN | Neutron's back end where OVN programs Open vSwitch. In the Neutron tree since Ussuri. | [Neutron with ML2/OVN](../networking/ovn/ml2-ovn.md) |
| Northbound database | OVN's database of intent: logical switches, routers, ACLs, written by the CMS. | [How OVN works](../networking/ovn/architecture.md#the-components) |
| `ovn-northd` | The OVN daemon that compiles the Northbound database into logical flows in the Southbound database. | [How OVN works](../networking/ovn/architecture.md#the-components) |
| Southbound database | OVN's central database: logical flows, chassis, port bindings. Every chassis connects to it. | [How OVN works](../networking/ovn/architecture.md#the-components) |
| `ovn-controller` | The OVN agent on each chassis. It turns the Southbound database into OpenFlow on the local Open vSwitch. | [How OVN works](../networking/ovn/architecture.md#the-components) |
| chassis | A hypervisor or gateway that runs `ovn-controller`. | [How OVN works](../networking/ovn/architecture.md#the-components) |
| logical flow | A rule of OVN's logical pipeline, in the Southbound database, before it becomes OpenFlow. | [How OVN works](../networking/ovn/architecture.md#logical-networks) |
| port binding | The Southbound row that says on which chassis a logical port is. | [Debug OVN](../networking/debug/debug-ovn.md#find-the-objects-of-a-neutron-resource) |
| gateway chassis | A chassis allowed to host router gateway ports: SNAT and centralised floating IPs. | [Neutron with ML2/OVN](../networking/ovn/ml2-ovn.md#what-replaces-the-agents) |
| `cr-lrp` | The chassis-redirect port of a router gateway: the chassis that holds it does the centralised work for that router. | [Neutron with ML2/OVN](../networking/ovn/ml2-ovn.md#from-neutron-objects-to-ovn-objects) |
| Geneve | The tunnel protocol of OVN, UDP 6081, with room for OVN's metadata. | [How OVN works](../networking/ovn/architecture.md#tunnels-geneve-and-vxlan-mode) |
| `nb_cfg` | The counter that shows how far a change has travelled, with `sb_cfg` and `hv_cfg`. | [How OVN works](../networking/ovn/architecture.md#how-a-change-travels) |
| RAFT | The consensus protocol of clustered OVSDB databases: one leader, followers. | [How OVN works](../networking/ovn/architecture.md#the-databases-are-clustered-ovsdb) |
| OVN-Kubernetes | The network plugin of OKD: OVN with Kubernetes as the CMS. | [OVN-Kubernetes in OKD](../networking/kubernetes/ovn-kubernetes-in-okd.md) |
| interconnect | OVN-Kubernetes' architecture where each node runs its own OVN zone, joined by a transit switch. | [OVN-Kubernetes in OKD](../networking/kubernetes/ovn-kubernetes-in-okd.md#one-ovn-per-node) |
| `ovnkube-controller` | The CMS of OVN-Kubernetes on each node: it writes the node's OVN from Kubernetes objects. | [OVN-Kubernetes in OKD](../networking/kubernetes/ovn-kubernetes-in-okd.md#one-ovn-per-node) |
| `ovn-operator` | The OpenStack operator that runs OVN for Neutron: `OVNDBCluster`, `OVNNorthd`, `OVNController`. | [OVN in the OpenStack operators](../networking/kubernetes/ovn-in-openstack-operators.md#where-each-piece-runs) |
| `nicMappings` | The field of the operators' `OVNController` that places `ovn-controller` on OKD nodes; without it, none runs there. | [OVN in the OpenStack operators](../networking/kubernetes/ovn-in-openstack-operators.md#where-each-piece-runs) |
| `ovn-trace` | OVN's simulator: runs a packet through the logical pipeline, changes nothing. | [Debug OVN](../networking/debug/debug-ovn.md#trace-a-packet) |
| `ofproto/trace` | Open vSwitch's simulator: runs a packet through one bridge's OpenFlow tables. | [Debug Open vSwitch](../networking/debug/debug-ovs.md#3-what-would-happen-to-this-packet) |
