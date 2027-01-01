---
title: "Choose the live migration algorithm for the context"
description: "A decision path and scenarios to pick pre-copy, auto-converge, post-copy, block migration and TLS for a workload, a network and a storage."
tags: [live-migration, decision, post-copy, auto-converge, maintenance, nova]
level: master
remember:
  - "Nova's choice is per compute host, not per instance: the flags come from the source's nova.conf when nova-compute starts. Group hosts by the workloads they carry."
  - "Storage first: Ceph or volumes avoid moving disks. Then the network: a dedicated, fast migration network helps every algorithm."
  - "Post-copy fits busy guests on a reliable network; auto-converge fits guests that tolerate being slowed; plain pre-copy with abort fits guests that must never be lost or slowed."
  - "Encrypt with native TLS when the network between computes is not trusted; not with the tunnelled mode."
  - "During a maintenance campaign, a migration that does not converge is a decision to take per instance: force-complete, abort, or move it cold in a window."
quiz:
  - q: "A cloud wants post-copy for its database hosts only. How?"
    options: ["A flavor extra spec", "Set <code>live_migration_permit_post_copy</code> in the nova.conf of those compute hosts only", "An image property"]
    answer: 1
    explain: "Nova builds the migration flags from the source host's configuration when nova-compute starts; there is no per-instance switch. With Kolla, a per-host override file does it."
    see: "the-choice-is-per-host"
  - q: "The link between two compute rooms drops a few times a month. Should post-copy be permitted?"
    options: ["Yes, it is the fastest", "No: a drop after the switch loses the guest", "Only with native TLS"]
    answer: 1
    explain: "After the switch, the guest's memory is split between the hosts; Nova has no post-copy recovery and the instance has to be rebooted."
    see: "scenarios"
---

# Choose the live migration algorithm for the context

The previous pages described the mechanisms. This one turns them into choices. The facts behind each choice are on the page
that explains them; the advice here is reasoning from those facts, and none of it was measured: this module has no
speeds, durations or guest impact to offer.

> [!NOTE]
> **Key answers**
>
> - **Choose per group of hosts** ([The choice is per host](#the-choice-is-per-host)).
> - **Four questions, in order:** storage, network, trust, workload ([Decision path](#decision-path)).
> - **Ready-made answers** for common workloads ([Scenarios](#scenarios)).

## The choice is per host

Nova reads the migration options from `nova.conf` of the **source** compute host when nova-compute starts, and builds
one set of flags for every migration from that host. No flavor
extra spec or image property changes them: an instance gets the algorithm of the host it leaves.

Three things can still be decided for one migration:

- **Block or not:** `block_migration` in the request, `auto` by default since API 2.25
  ([Storage and transport](storage-and-transport.md#shared-storage-or-block-migration)).
- **Force-complete:** an operator's call on a running migration (API 2.22), which switches to post-copy or pauses
  ([Memory algorithms](memory-algorithms.md#post-copy-and-why-novas-is-hybrid)).
- **Abort:** `openstack server migration abort` (API 2.24).

So the design work is to group compute hosts by the workloads they carry, with host aggregates for example, and give each
group its options. With Kolla-Ansible, a per-host `nova.conf` does it ([Configure with Kolla-Ansible](configure-with-kolla.md#per-host-settings)).

## Decision path

```mermaid
flowchart TB
  S{Disks on Ceph or<br/>volumes only?} -->|yes| N
  S -->|no| B[Block migration:<br/>plan for the disk copy] --> N
  N{Network between<br/>computes trusted?} -->|no| T[Native TLS<br/>not tunnelled] --> W
  N -->|yes| W
  W{Does the guest write<br/>memory fast?} -->|no| P[Pre-copy, defaults]
  W -->|yes| L{Can the link or a host fail<br/>during the migration?}
  L -->|"yes, or guest must never be lost"| A{Can the guest<br/>be slowed?}
  L -->|no, reliable| PC[Post-copy permitted,<br/>timeout action force_complete]
  A -->|yes| AC[Auto-converge]
  A -->|no| AB[Pre-copy, abort on timeout,<br/>move it in a window]
```

1. **Storage.** Shared storage (Ceph RBD, NFS instances directory, volume-backed instances) moves only memory. Without
   it, every migration copies the local disks, and the timeouts scale with their size
   ([What a block migration does](storage-and-transport.md#what-a-block-migration-does)).
2. **Network.** Give migrations their own `migration_interface` on the fastest network you have; with Kolla it is the
   internal API network by default ([Two connections](storage-and-transport.md#two-connections)). On very fast links
   where one QEMU thread cannot fill the pipe, `live_migration_parallel_connections` adds streams, at one CPU core each
   ([Multifd](memory-algorithms.md#multifd-parallel-connections)).
3. **Trust.** Guest memory holds keys, passwords and data. If the path between compute hosts is not trusted, enable
   native TLS; Kolla's `libvirt_tls` alone does not encrypt it ([What is encrypted](storage-and-transport.md#what-is-encrypted)).
4. **Workload.** The memory write rate and what the guest tolerates decide the algorithm (table below).

## Scenarios

| Context | Recommended | Why | What to watch |
|---|---|---|---|
| Web servers, idle or light guests | Defaults: pre-copy, `abort` | They converge at the first downtime steps | Nothing special |
| Busy databases, caches, JVMs with large heaps, on a reliable network | `live_migration_permit_post_copy = true`, `live_migration_timeout_action = force_complete`, possibly a shorter `live_migration_completion_timeout` | Pre-copy may never converge; post-copy ends in bounded time and does not throttle | Slow memory access just after the switch; a link or host failure then loses the guest |
| Same workloads, but links or hosts not reliable | `live_migration_permit_auto_converge = true`, post-copy not permitted | The source keeps a complete copy until the end | The guest is slowed, more and more, until the end; it may still not converge |
| Batch, CI runners, render farms | Auto-converge | Being slowed is acceptable, losing the guest is not | Longer jobs during the migration |
| Latency-critical guests (trading, real-time, voice) | Defaults, `abort`; migrate when the load is low, or move them in a maintenance window | Neither throttling nor post-copy faults are acceptable | Migrations that never end: watch and abort |
| Very large RAM (hundreds of GiB) | Post-copy if the network is reliable; parallel connections on fast links | The first pass alone is long; Nova's timeouts scale with RAM, so a stuck migration holds the host for hours | Host CPU for the extra streams |
| No shared storage | `block_migration=auto`; same memory choice as above | Disks move alongside memory | Traffic and time for the disks; the guest keeps writing to them |
| Untrusted network between computes | `live_migration_with_native_tls = true`, not `live_migration_tunnelled` | Tunnelled is deprecated and slow | The PKI for QEMU, which Kolla does not set up |
| Paused instances, vPMEM | Whatever the host has; post-copy is skipped | Nova does not use post-copy for them | They behave as pre-copy |
| SR-IOV `direct` ports | Any | Nova detaches direct passthrough ports before the migration and the destination plugs new ones | A network interruption on those ports, whatever the algorithm |

## During a maintenance campaign

A campaign drains hosts one after the other, and a single migration that does not end can stall it.

- **Concurrency.** `max_concurrent_live_migrations` limits outgoing migrations per host: 1 by default, and the help
  advises against raising it unless you know it is safe. Several at once
  share the same network.
- **A migration that does not converge.** Look at its progress ([Watch a migration](configure-with-kolla.md#watch-a-migration)).
  Then decide for that instance: force-complete (post-copy if permitted, a pause otherwise), abort and retry when it
  is quieter, or stop and start it on another host in a window.
- **Timeout action as policy.** `force_complete` makes the campaign finish on time at the guest's expense; `abort` keeps
  the guest safe at the campaign's expense. The option is marked mutable, so a configuration reload picks it up.

The [Operator skills](../../skills/) cover planning such a campaign end to end.

## Related

- [Memory algorithms](memory-algorithms.md).
- [Storage and transport](storage-and-transport.md).
- [Configure with Kolla-Ansible](configure-with-kolla.md).

<details markdown>
<summary><b>Sources</b></summary>

Files and lines read for each section. The trees and their versions are in [Sources and versions](../reference/sources-and-versions.md).

- **The choice is per host:** `nova/nova/virt/libvirt/driver.py:1393-1419`, `nova/nova/api/openstack/compute/rest_api_version_history.rst:213-218`
- **Scenarios:** `nova/nova/virt/libvirt/driver.py:11242-11260`
- **During a maintenance campaign:** `nova/nova/conf/compute.py:704-723`, `nova/nova/conf/libvirt.py:398-414`

</details>
