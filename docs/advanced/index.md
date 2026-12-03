---
template: home.html
title: "Advanced topics"
description: "Deep dives into the mechanisms under OpenStack, read in the source code: virtualization, then Open vSwitch and OVN in Kolla, OKD and the operators."
tags: [virtualization, kvm, libvirt, ovs, ovn, ovn-kubernetes, operators, debugging, networking]
---

# Advanced topics

The other stops of the academy show how to deploy and operate OpenStack. This one goes under the surface: one mechanism
at a time, from the source code, for operators who already run a cloud and want to understand what they run. Every page
names the version it reads and labels each statement with its evidence.

## Start here: virtualization

An instance is a virtual machine before it is a network port. Two chapters open the section: how Nova, libvirt, QEMU
and KVM turn a request into a guest, and how Linux and Open vSwitch give that guest a virtual network.

<div class="grid cards" markdown>

- **[Compute virtualization](virtualization/compute/layers.md)**

    ---

    KVM, QEMU, libvirt and nova-compute: one job per layer, where each runs with Kolla and the operators, then
    [what happens on the host when an instance boots](virtualization/compute/boot-an-instance.md).

- **[Network virtualization](virtualization/network/linux-building-blocks.md)**

    ---

    Tap, veth, Linux bridge, namespaces, VLAN and overlays, then
    [how the guest's card reaches Open vSwitch](virtualization/network/from-tap-to-ovs.md) through Neutron, os-vif and
    libvirt.

</div>

## Then: Open vSwitch and OVN

Every packet of an OpenStack instance crosses Open vSwitch. Whether Neutron programs it through its own agents (ML2/OVS,
the default of Kolla-Ansible) or through OVN (ML2/OVN, the only choice of the OpenStack operators), and whether OKD
networks its pods with OVN too, the same few mechanisms decide where a packet goes. The topic follows four steps:

<div class="grid cards" markdown>

- **[1. Open vSwitch](networking/ovs/architecture.md)**

    ---

    The switch itself: `ovsdb-server`, `ovs-vswitchd`, the kernel datapath and its cache, then
    [what ML2/OVS builds with it](networking/ovs/ovs-in-neutron.md).

- **[2. OVN, and how it differs](networking/ovn/architecture.md)**

    ---

    The databases, `ovn-northd`, `ovn-controller` and logical flows; [Neutron with ML2/OVN](networking/ovn/ml2-ovn.md);
    and [OVS and OVN compared](networking/ovn/ovs-vs-ovn.md).

- **[3. OVN in OKD and in the operators](networking/kubernetes/ovn-kubernetes-in-okd.md)**

    ---

    OVN-Kubernetes, the network of OKD, then [OVN in the OpenStack operators](networking/kubernetes/ovn-in-openstack-operators.md),
    and the two OVNs that share one cluster.

- **[4. Debugging](networking/debug/method.md)**

    ---

    A layer-by-layer method, the commands for [Open vSwitch](networking/debug/debug-ovs.md), [OVN](networking/debug/debug-ovn.md)
    and [OKD with the operators](networking/debug/debug-on-okd.md), and a [symptom index](networking/debug/symptoms.md).

</div>

## Before you start

- **What you should know:** how Neutron networks, routers and security groups behave from the API, and the basics of
  one deployment: the [Kolla-Ansible Academy](../day2/2026.1/) or the [OKD lab](../okd/).
- **How to read:** [Learning journey](start/learning-journey.md) for the order and the time, [Conventions](start/conventions.md)
  for the evidence labels.
- **What was read:** Kolla-Ansible `22.2.0`, Nova `33.0.2`, os-vif `4.3.1`, Neutron `28.0.2`, Open vSwitch `v3.5.4`, OVN `v26.03.3`, the OpenStack
  operators at the `18-stable` commits of the OKD lab, and the `release-4.22` branches of OKD's network operator
  ([Sources and versions](reference/sources-and-versions.md)).
- **What was not done:** no new lab run. Observations come from the runs already recorded by the OKD lab, with their date.

## Reference

- [Glossary](reference/glossary.md): the virtualization, OVS, OVN and OVN-Kubernetes terms.
- [Command quick lookup](reference/command-quick-lookup.md): "I want to see X" for Kolla, OKD and the operators.
- [Sources and versions](reference/sources-and-versions.md): what was read, at which commit, and the limits.
