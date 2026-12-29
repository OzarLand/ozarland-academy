---
title: "5. The servers that run the machines"
description: "Compute hosts run a hypervisor that shares their processors and memory between many virtual machines."
remember:
- "A compute host is a physical server whose hypervisor (usually KVM through libvirt) runs virtual machines."
- "<code>nova-compute</code> on each host receives instructions from the control plane and drives the hypervisor."
- "Hosts are shared: instances of many projects can run on the same host, and a project does not own a host."
quiz:
- q: "What runs on a compute host to drive the hypervisor for OpenStack?"
  options:
  - "<code>nova-compute</code>"
  - "Keystone"
  - "Horizon"
  answer: 0
  explain: "<code>nova-compute</code> receives instructions from the control plane and creates, stops and deletes VMs through the hypervisor."
  see: "what-it-is-in-openstack"
- q: "Do the instances of one project always land on the same host?"
  options:
  - "Yes, each project has its own host"
  - "No, the scheduler places each instance where it fits"
  answer: 1
  explain: "Hosts are shared between projects; each request is scheduled on a host that fits."
  see: "what-it-is-in-openstack"
---

# 5. The servers that run the machines

The virtual machines have to run somewhere. They run on physical servers, the compute hosts, which bring the processors,
the memory and often a local disk.

One server can run many virtual machines at the same time, and they often belong to different teams. A program on the
server, the hypervisor, keeps them apart, so that what happens in one does not spill into its neighbour. When a server
is full, the next machine goes to another one.

> [!IMPORTANT]
> **Keep in mind.** A project does not own a host. Its instances land wherever the scheduler finds a fit, and they
> share each host with other projects' instances. Free capacity and usage change all the time across the cloud.

## What it is in OpenStack

- A **compute host** (or compute node) is a physical server that runs virtual machines for the cloud.
- On it, a **hypervisor** (in most OpenStack clouds KVM, driven through libvirt and QEMU) runs each **instance** as an
  isolated virtual machine with its own virtual CPUs, memory and disks.
- The **nova-compute** service on each host receives instructions from the control plane and drives the hypervisor.
- The capacity of a host is shared: several instances, from any project, can run on it at once.

## The diagram

```mermaid
flowchart TB
    subgraph H1["Compute host 1"]
        NC1["nova-compute"] --> HV1["Hypervisor (KVM/libvirt)"]
        HV1 --> V1["VM (project A)"]
        HV1 --> V2["VM (project B)"]
    end
    subgraph H2["Compute host 2"]
        NC2["nova-compute"] --> HV2["Hypervisor (KVM/libvirt)"]
        HV2 --> V3["VM (project A)"]
    end
```

## See it for real

Operator rights are needed:

```bash
openstack hypervisor list
openstack compute service list --service nova-compute
```

The first lists the hypervisors the cloud knows; the second shows whether `nova-compute` is up and enabled on each
host.

**Next:** [6. Choosing a host →](06-the-resource-register.md)
