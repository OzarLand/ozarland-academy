---
title: "6. Choosing a host"
description: "How Placement and the Nova scheduler work together to choose the compute host of a new instance."
remember:
- "Placement tracks resource providers, their inventories, traits and allocations; it counts, it does not choose alone."
- "The Nova scheduler asks Placement for candidates, then applies filters and weighers to choose a host, and claims the resources."
- "When no host passes, the build fails with <code>No valid host was found</code>."
quiz:
- q: "Which component chooses the host of a new instance?"
  options:
  - "Placement, by itself"
  - "The Nova scheduler, using candidates from Placement and its filters and weighers"
  - "Keystone"
  answer: 1
  explain: "Placement returns allocation candidates; the scheduler filters, weighs, chooses and claims."
  see: "what-it-is-in-openstack"
- q: "A build fails with <code>No valid host was found</code>. What does it mean?"
  options:
  - "No host passed the resource checks and filters for this request"
  - "Keystone rejected the token"
  - "The image is missing in Glance"
  answer: 0
  explain: "It is the scheduler's answer when no candidate host fits the request."
  see: "what-it-is-in-openstack"
---

# 6. Choosing a host

A team asks for a new virtual machine. The cloud has dozens of compute hosts. Which one should run it?

The answer needs two things. The first is an accurate count of what each host has, what is already used, and what is
special about it: a fast disk, a particular processor. The second is a decision that respects rules: this machine must not
share a host with that one, this one needs the fast disk, this one must stay in a given zone. In OpenStack, one service
counts and another one chooses.

> [!IMPORTANT]
> **Keep in mind.** It is not "find the emptiest host". Constraints, policies and capacity all count, and the
> operators can change how hosts are filtered and weighed. Placement records what exists and what is used; it does not
> decide alone.

## What it is in OpenStack

- **Placement** is a service that tracks **resource providers** (for example each compute host), their
  **inventories** (vCPU, memory, disk…), their **traits** (capabilities such as a CPU feature or an SSD) and the
  **allocations** that consume them.
- The **Nova scheduler** handles each request to create or move an instance. It asks Placement for **allocation
  candidates** that have enough of each resource, then applies **filters** (availability zone, affinity rules,
  aggregates…) and **weighers** to pick a host. The resources are then **claimed** in Placement.
- If no host passes, the instance fails with the well-known `No valid host was found`.

## The diagram

```mermaid
sequenceDiagram
    participant API as Nova API
    participant CO as Nova conductor
    participant SCH as Nova scheduler
    participant PL as Placement
    participant C as Chosen compute host
    API->>CO: build this instance (flavor, image, hints)
    CO->>SCH: select a host
    SCH->>PL: allocation candidates for these resources?
    PL-->>SCH: hosts with enough capacity
    Note over SCH: filters and weighers
    SCH->>PL: claim the resources on the chosen host
    SCH-->>CO: host chosen
    CO->>C: build the instance there
```

## See it for real

Operator rights and the `osc-placement` plugin of the client are needed:

```bash
openstack resource provider list
openstack resource provider inventory list <PROVIDER_UUID>
```

**On a real host.** The inventory is not always the hardware. For each resource, Placement offers
`(total - reserved) * allocation_ratio`. `reserved` keeps some for the host itself: `reserved_host_memory_mb` is
512 MB by default. `allocation_ratio` is the overcommit factor set by the operator in Nova's configuration
(`cpu_allocation_ratio`, `ram_allocation_ratio`, `disk_allocation_ratio`): `ram_allocation_ratio` starts at 1.0, so
memory is not overcommitted unless somebody raises it, and a ratio above 1.0 lets the instances together be promised
more than the host has. This is also why quotas (page 4) can add up to more than the hosts can run. To read the real
numbers of one host, use `openstack resource provider list --name <compute>` and then
`openstack resource provider inventory list <PROVIDER_UUID>` (columns `total`, `reserved`, `allocation_ratio`).
With Kolla-Ansible's defaults, a libvirt compute keeps Nova's own: when the host is first registered, its CPU ratio
is 4.0 and its RAM and disk ratios are 1.0 (Nova 2026.1, `initial_cpu_allocation_ratio` and the like; Kolla-Ansible
22.2.0 sets the RAM ratio and the reserved memory only for Ironic). Nova counts the host's logical CPUs: 16 logical
CPUs give 64 vCPUs, and a 16-core host with hyperthreading on, as most servers ship, shows 32 and so offers 128.
`cpu_shared_set` and `cpu_dedicated_set` change that count. This is read from the code, not measured on the lab,
and an operator may have changed the ratios: read them on your hosts. To go further: [No valid host with free capacity](../runbooks/scheduling/no-valid-host-with-free-capacity/) and
[Instance shut off by the host OOM killer](../runbooks/lifecycle/instance-shut-off-by-host-oom-killer/), section "Why
the host runs out of memory".

**Next:** [7. An image and a flavor →](07-an-image-and-a-flavor.md)
