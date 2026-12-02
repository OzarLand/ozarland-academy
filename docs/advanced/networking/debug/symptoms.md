---
title: "Symptom index"
description: "Common network symptoms on OVS and OVN clouds, with the layer to read first and the page that holds the commands."
tags: [debugging, symptoms, ovs, ovn, networking]
level: master
impact: [read-only]
remember:
  - "Each symptom points to one layer to read first, not to a fix."
  - "With OVN, a DHCP failure on an instance with a custom security group is often the security group itself."
  - "Large packets lost while pings pass: think MTU and encapsulation first."
---

# Symptom index

Start from what you see, read the layer named here first, then follow the [method](method.md) from that layer. The
entries name the most likely layer; they do not replace the walk down the layers.

> [!NOTE]
> **Key answers**
>
> - Look up the symptom below; each entry gives the first check and the page with the commands.
> - None of these entries changes anything. A fix is a change through the API or a planned operation.

## The instance gets no DHCP address

- **ML2/OVS:** is the DHCP agent alive and does its `qdhcp-` namespace hold the network's port? Then the port's VLAN tag
  on `br-int` ([Debug Open vSwitch](debug-ovs.md#1-is-the-port-plugged-where-i-think)).
- **ML2/OVN:** DHCP is answered by flows. Check the `Port_Binding` has a chassis ([Debug OVN](debug-ovn.md#find-the-objects-of-a-neutron-resource)),
  then the security group: with OVN, DHCP must be allowed explicitly when the instance uses a custom group without
  broad egress (`neutron/doc/source/ovn/gaps.rst:11-18`) [CODE]. Trace it with `ml2ovn-trace` on UDP 67.

## The instance cannot reach the metadata service

- **ML2/OVN:** the OVN metadata agent on the instance's host must have an `ovnmeta-<network id>` namespace
  ([What replaces the agents](../ovn/ml2-ovn.md#what-replaces-the-agents)). On the operators, check the
  `ovn_metadata_agent` container of the data plane node, and its reconnection after a reboot
  ([Debug on OKD](debug-on-okd.md#a-compute-lost-the-southbound-database)).
- **ML2/OVS:** the metadata agent and the router or DHCP namespace that proxies `169.254.169.254`.

## A floating IP does not answer from outside

- **ML2/OVN:** which chassis holds the router's `cr-lrp` port? Is it a gateway chassis with `ovn-bridge-mappings` to the
  external network? Then `ovn-nbctl lr-nat-list` ([Gateways and chassis](debug-ovn.md#gateways-and-chassis)). With
  distributed floating IPs (default on the operators), look at the compute of the instance instead.
- **ML2/OVS:** the `qrouter-` namespace on the network node, its `qg-` interface and NAT rules.

## Large packets are lost, small ones pass

SSH connects but hangs, `ping` works but `curl` stalls: a classic MTU problem. Geneve needs a `max_header_size` of at
least 38 (`neutron/neutron/conf/plugins/ml2/drivers/driver_type.py:46-55`) [CODE] and Neutron's troubleshooting guide
notes the larger Geneve header amplifies the issue (`neutron/doc/source/admin/ovn/troubleshooting.rst:39-45`) [CODE].
Compare the network's `mtu` in Neutron with the instance's interface and the physical MTU of the tunnel network, then
test with `ping -M do -s <size>` ([Capturing packets](debug-ovs.md#capturing-packets)).

## Instances on two computes cannot talk; on the same compute they can

The tunnel between the two hosts. Check the tunnel ports in `ovs-vsctl show`, each chassis's encap IP in
`ovn-sbctl show`, and that UDP 6081 (Geneve) or 4789 (VXLAN) passes between the tunnel addresses
([Debug Open vSwitch](debug-ovs.md#capturing-packets)). On OKD, make sure you are on the OpenStack tenant network, not
OVN-Kubernetes' Geneve on the machine network ([Two OVNs](../kubernetes/ovn-in-openstack-operators.md#two-ovns-on-one-cluster)).

## A compute shows as down, or twice, in `openstack network agent list`

With ML2/OVN the list reflects the `Chassis` rows of the Southbound database. A chassis that was not stopped cleanly
leaves its row behind (`neutron/doc/source/admin/ovn/troubleshooting.rst:49-57`) [CODE]. Compare `ovn-sbctl show` with
the hosts that should exist. Removing a stale chassis is a write: plan it.

## Nothing new works anywhere; existing traffic flows

New ports stay `DOWN`, new routers do nothing, but running instances keep talking. The flows already on the chassis are
intact; the central path is not. Read `nb_cfg`, `sb_cfg`, `hv_cfg`, then the RAFT status of both databases
([Is the change applied?](debug-ovn.md#is-the-change-applied), [Are the databases healthy?](debug-ovn.md#are-the-databases-healthy)).

## Something reappears or disappears after a few minutes

An object changed by hand in the Northbound database is put back, or removed, by Neutron's periodic consistency check
every 300 s ([Keeping Neutron and OVN consistent](../ovn/ml2-ovn.md#keeping-neutron-and-ovn-consistent)). On OKD,
`ovnkube-controller` does the same for OVN-Kubernetes.

## Pods misbehave on one OKD node only

That node's own OVN: its `ovnkube-node` pod, its containers and their logs
([OVN-Kubernetes](debug-on-okd.md#ovn-kubernetes)). In interconnect mode a node's databases hold only its own zone.

## See also

- [A method for debugging OVS and OVN](method.md).
- The symptom indexes of the [Kolla-Ansible Academy 2026.1](../../../day2/2026.1/troubleshooting/) and of the
  [OKD lab](../../../okd/troubleshooting/).
