---
title: "Learning journey"
description: "The order to read the advanced topics, from virtualization and live migration to Open vSwitch and OVN, with the time each step takes and shorter paths."
tags: [learning, reading-path, virtualization, live-migration, ovs, ovn]
level: discover
---

# Learning journey

The section is written to be read in order: each step uses the words of the one before. The times are reading times for
an operator who knows Neutron from the API; they are estimates, not measurements.

> [!NOTE]
> **Key answers**
>
> - **Seven steps, about six hours**, starting with virtualization ([Steps](#steps)).
> - **Short of time:** the comparison alone, or the debugging alone ([Shorter paths](#shorter-paths)).

## Steps

### 1. Compute virtualization (about 30 minutes)

1. [Compute virtualization: KVM, QEMU, libvirt and nova-compute](../virtualization/compute/layers.md): the four layers.
2. [From a server create to a running guest](../virtualization/compute/boot-an-instance.md): the layers in motion.

### 2. Network virtualization (about 40 minutes)

1. [Network virtualization on Linux](../virtualization/network/linux-building-blocks.md): tap, veth, bridge, namespaces,
   overlays.
2. [From the instance NIC to Open vSwitch](../virtualization/network/from-tap-to-ovs.md): Neutron, os-vif and libvirt.

### 3. Live migration (about 60 minutes)

1. [What moves during a live migration](../live-migration/what-moves.md): memory, disks, ports, and dirty pages.
2. [Memory algorithms](../live-migration/memory-algorithms.md): pre-copy, auto-converge, post-copy, multifd.
3. [Storage and transport](../live-migration/storage-and-transport.md): block migration, tunnels and TLS.
4. [Choose the algorithm for the context](../live-migration/choosing.md).
5. [Configure live migration with Kolla-Ansible](../live-migration/configure-with-kolla.md): options and watching.

### 4. Open vSwitch (about 45 minutes)

1. [How Open vSwitch works](../networking/ovs/architecture.md): the daemons, the datapath, the flow cache.
2. [Open vSwitch in ML2/OVS](../networking/ovs/ovs-in-neutron.md): what Kolla-Ansible's default back end builds.

### 5. OVN and how it differs (about 75 minutes)

1. [How OVN works](../networking/ovn/architecture.md): databases, northd, ovn-controller, logical flows, Geneve.
2. [Neutron with ML2/OVN](../networking/ovn/ml2-ovn.md): from Neutron objects to OVN objects.
3. [OVS and OVN compared](../networking/ovn/ovs-vs-ovn.md): the two back ends side by side.

### 6. OVN in OKD and in the operators (about 60 minutes)

1. [OVN-Kubernetes in OKD](../networking/kubernetes/ovn-kubernetes-in-okd.md): one OVN per node.
2. [OVN in the OpenStack operators](../networking/kubernetes/ovn-in-openstack-operators.md): ML2/OVN only, and two
   OVNs on one cluster.

### 7. Debugging (about 60 minutes)

1. [A method for debugging OVS and OVN](../networking/debug/method.md).
2. [Debug Open vSwitch](../networking/debug/debug-ovs.md).
3. [Debug OVN](../networking/debug/debug-ovn.md).
4. [Debug on OKD and the operators](../networking/debug/debug-on-okd.md).
5. [Symptom index](../networking/debug/symptoms.md): keep it open during an incident.

## Shorter paths

- **"What is an instance on the host?"** The two virtualization steps alone.
- **"Should we use OVN?"** [OVS and OVN compared](../networking/ovn/ovs-vs-ovn.md), then
  [Neutron with ML2/OVN](../networking/ovn/ml2-ovn.md#known-gaps-compared-with-ml2ovs) for the gaps.
- **"Which live migration settings for these hosts?"** [Choose the algorithm](../live-migration/choosing.md), then
  [Configure with Kolla-Ansible](../live-migration/configure-with-kolla.md).
- **"The network is broken now."** [Symptom index](../networking/debug/symptoms.md), then the
  [method](../networking/debug/method.md) from the layer it names.
