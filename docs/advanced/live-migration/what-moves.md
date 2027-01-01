---
title: "What moves during a live migration"
description: "The four things a live migration moves (memory, device state, disks, network ports), the steps Nova and libvirt run, and why dirty pages decide whether it ends."
tags: [live-migration, nova, libvirt, qemu, compute]
level: practise
remember:
  - "A live migration moves memory, device state, local disks when there are any, and the network ports; only memory and disks are large."
  - "Nova checks both hosts, prepares the destination, then hands the transfer to libvirt with one <code>migrateToURI3</code> call and watches it every 500 ms."
  - "The guest keeps writing while its memory is copied: every page it writes again must be sent again. A migration ends only if the copy outruns the writes, or if something forces the end."
  - "The pause at the end, the downtime, is the price of the last pages; Nova raises the allowed pause step by step."
quiz:
  - q: "Why can a live migration of a busy database never finish?"
    options: ["The disk is too large", "The guest writes memory pages faster than the network sends them, so the dirty set never shrinks", "libvirt limits a migration to ten minutes"]
    answer: 1
    explain: "Pre-copy resends every page written since the last pass. If the write rate is above the transfer rate, the remaining memory does not shrink and the final pause is never short enough."
    see: "why-a-migration-may-never-end"
  - q: "Which component does the memory transfer itself?"
    options: ["nova-conductor", "nova-compute, in Python", "QEMU, driven by libvirt"]
    answer: 2
    explain: "nova-compute calls libvirt's <code>migrateToURI3</code> and monitors the job; libvirt drives the two QEMU processes, which move the data."
    see: "the-steps-in-nova"
---

# What moves during a live migration

A live migration moves a running instance from one compute host to another while the guest keeps running. This page
says what has to move, who moves it, and why some migrations never end. The [next page](memory-algorithms.md) compares
the algorithms that deal with that last problem. It reads Nova `33.0.2` (2026.1).

> [!NOTE]
> **Key answers**
>
> - **Four things move:** memory, device state, local disks, network ports ([What has to move](#what-has-to-move)).
> - **Nova orchestrates, QEMU copies:** checks, preparation, one libvirt call, a monitor loop
>   ([The steps in Nova](#the-steps-in-nova)).
> - **Dirty pages decide the end** ([Why a migration may never end](#why-a-migration-may-never-end)).

## What has to move

| What | Size | How it moves | Explained in |
|---|---|---|---|
| **Guest memory** | The flavor's RAM: gigabytes | QEMU sends pages over the migration connection, with the algorithm of [the next page](memory-algorithms.md) | [Memory algorithms](memory-algorithms.md) |
| **Device state** | Small: CPU registers, virtio queues, timers | QEMU sends it once, during the final pause | This page |
| **Local disks** | The instance's root and ephemeral disks, when they are not on shared storage | Block migration, alongside memory | [Storage and transport](storage-and-transport.md) |
| **Network ports** | Nothing to copy | Neutron binds the ports on the destination; Nova plugs them there before the switch | This page |

The table is background, the same for any QEMU guest ([Conventions](../start/conventions.md#background)), except the
last column of the last row, which is what Nova does (next section).

Memory is the hard part: disks are large but the guest writes them more slowly, and with shared storage they do not
move at all.

## The steps in Nova

```mermaid
sequenceDiagram
  participant API as nova-api
  participant CO as nova-conductor
  participant D as nova-compute (destination)
  participant S as nova-compute (source)
  participant L as libvirt + QEMU
  API->>CO: live-migrate (host or scheduler, block_migration)
  CO->>D: check_can_live_migrate_destination
  D->>S: check_can_live_migrate_source
  CO->>S: live_migration
  S->>D: pre_live_migration (disks, ports, volumes)
  S->>L: migrateToURI3(flags, params)
  loop every 500 ms
    S->>L: job info, downtime, timeout, force-complete
  end
  L-->>S: job completed
  S->>D: post_live_migration_at_destination
```

1. **Pick and check the destination.** The conductor refuses an inactive instance, asks the scheduler for a host
   unless one is forced, and calls the checks on both hosts.
   The source decides whether the disks are shared, and whether the migration is a block migration.
2. **Prepare the destination.** `pre_live_migration` on the destination connects volumes, creates the instance
   directory and plugs the network ports.
3. **Start the transfer.** The source's libvirt driver builds the destination domain XML (new port and volume
   details) and calls `migrateToURI3` once, with the flags of [the memory algorithms](memory-algorithms.md) and of
   [the transport](storage-and-transport.md). From here libvirt drives the two QEMU processes.
4. **Watch it.** In a second thread, nova-compute reads the libvirt job every 500 ms, raises the allowed downtime,
   applies the timeout action, runs a pending force-complete, and saves progress to the migration record.
5. **Finish or roll back.** When the job completes, Nova cleans the source and finishes on the destination; when it
   fails or is cancelled, it rolls back and the instance stays on the source.

Every flag is fixed when nova-compute starts, from `nova.conf`: two sets, one for live migration on shared storage and
one for block migration. Changing an option means
restarting nova-compute; only `live_migration_completion_timeout` and `live_migration_timeout_action` are marked
mutable.

## Why a migration may never end

The following is background: how QEMU copies memory, described in the
[QEMU migration documentation](https://www.qemu.org/docs/master/devel/migration/main.html) and in the paper that
introduced the method, [Clark et al., *Live Migration of Virtual Machines*, NSDI 2005](https://www.usenix.org/legacy/events/nsdi05/tech/full_papers/clark/clark.pdf).

- The guest runs during the copy. QEMU tracks which pages it writes: the **dirty pages**.
- After the first full pass, QEMU sends again the pages written since, then those written during that pass, and so
  on.
- When what remains can be sent within the allowed pause, the **maximum downtime**, QEMU pauses the guest, sends the
  rest and the device state, and the guest resumes on the destination.

If the guest writes faster than the network sends, the remaining set never gets small enough. The migration then runs
until a timeout or an operator stops it. Three ways out exist, and they are the subject of the next page: allow a longer
pause, slow the guest down, or switch the guest to the destination before its memory has arrived.

| Factor | Effect on convergence |
|---|---|
| Write rate of the guest (databases, caches, JVM garbage collection) | The main obstacle |
| Bandwidth of the migration network | The other side of the race |
| Size of RAM | Length of the first pass, and Nova's timeouts scale with it |
| Allowed downtime | A larger pause lets a larger remainder go in one step |

For the last factor, Nova starts with a short allowed downtime and raises it in steps, see
[Downtime steps](memory-algorithms.md#downtime-steps-nova-raises-the-allowed-pause).

## Related

- [Memory algorithms: pre-copy, auto-converge, post-copy](memory-algorithms.md).
- [Compute virtualization: the layers](../virtualization/compute/layers.md): who libvirt and QEMU are.
- [From the instance NIC to Open vSwitch](../virtualization/network/from-tap-to-ovs.md): what plugging a port means.

<details markdown>
<summary><b>Sources</b></summary>

Files and lines read for each section. The trees and their versions are in [Sources and versions](../reference/sources-and-versions.md).

- **The steps in Nova:** `nova/nova/conductor/tasks/live_migrate.py:81-140`, `nova/nova/virt/libvirt/driver.py:10843-10900`, `nova/nova/compute/manager.py:9471`, `nova/nova/virt/libvirt/driver.py:11982`, `nova/nova/virt/libvirt/driver.py:12009-12011`, `nova/nova/virt/libvirt/driver.py:11382-11391`, `nova/nova/virt/libvirt/guest.py:600-663`, `nova/nova/virt/libvirt/driver.py:11525-11690`, `nova/nova/virt/libvirt/driver.py:11662-11685`, `nova/nova/virt/libvirt/driver.py:1326-1347`, `nova/nova/virt/libvirt/driver.py:1393-1419`, `nova/nova/conf/libvirt.py:356-373`, `nova/nova/conf/libvirt.py:398-414`

</details>
