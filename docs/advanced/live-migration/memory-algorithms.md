---
title: "Memory algorithms: pre-copy, auto-converge, post-copy and the rest"
description: "How each live migration algorithm moves memory, what it costs the guest, how it can fail, and which Nova option turns it on, read in Nova 33.0.2."
tags: [live-migration, pre-copy, post-copy, auto-converge, multifd, nova, libvirt, qemu]
level: master
remember:
  - "Pre-copy is the default and is always the first phase: copy, recopy what was written, pause, send the rest."
  - "Nova raises the allowed pause in steps up to <code>live_migration_downtime</code> (500 ms), then applies <code>live_migration_timeout_action</code> after <code>live_migration_completion_timeout</code> × GiB."
  - "Auto-converge slows the guest's vCPUs until the copy wins; Nova uses it only when post-copy is not permitted."
  - "With Nova, post-copy is always hybrid: it starts in pre-copy and switches only on force-complete or on the timeout with <code>force_complete</code>; after the switch, a network failure loses the guest."
  - "Multifd is <code>live_migration_parallel_connections</code> &gt; 1; XBZRLE and multifd compression exist in QEMU but Nova 33.0.2 never turns them on."
quiz:
  - q: "Both <code>live_migration_permit_post_copy</code> and <code>live_migration_permit_auto_converge</code> are true. What happens to a migration that does not converge?"
    options: ["Auto-converge throttles the guest, then post-copy takes over", "Auto-converge is not used; the migration stays in pre-copy until force-complete or the timeout action", "Nova refuses to start"]
    answer: 1
    explain: "Nova adds the auto-converge flag only when the post-copy flag is not set, and switches to post-copy only on force-complete or on the timeout with <code>force_complete</code>."
    see: "auto-converge-slow-the-guest-down"
  - q: "<code>live_migration_timeout_action = force_complete</code>, post-copy not permitted. What does the timeout do?"
    options: ["It aborts the migration", "It pauses the guest until the rest of the memory is sent", "It switches to post-copy anyway"]
    answer: 1
    explain: "Force-complete without post-copy pauses the guest; the migration then ends like a cold one, with a downtime as long as the remaining copy."
    see: "force-complete-without-post-copy-pause"
---

# Memory algorithms: pre-copy, auto-converge, post-copy and the rest

The [previous page](what-moves.md) ended on the problem: a guest that writes memory faster than the network sends it.
This page takes each answer in turn: what it does, what it costs, how it fails, and the Nova option behind it. The
mechanisms themselves are QEMU's and are background, with links; what Nova `33.0.2` does with them is read in its code.

> [!NOTE]
> **Key answers**
>
> - **Five mechanisms:** pre-copy, auto-converge, post-copy, the hybrid of the two copies, multifd
>   ([Comparison](#comparison)).
> - **Nova's post-copy is always hybrid** ([Post-copy, and why Nova's is hybrid](#post-copy-and-why-novas-is-hybrid)).
> - **Not reachable through Nova:** XBZRLE, multifd compression, dirty-limit ([What Nova does not use](#what-nova-does-not-use)).

## Comparison

| Mechanism | How the migration ends | Cost for the guest | Failure mode | Nova option |
|---|---|---|---|---|
| **Pre-copy** | When the remainder fits in the allowed pause | One pause at the end, up to the allowed downtime | Never converges: timeout, then abort or force-complete | None: always on |
| **Pre-copy + downtime steps** | Same, with a pause that grows over time | A longer final pause, at most `live_migration_downtime` | Same | `live_migration_downtime`, `_steps`, `_delay` |
| **Auto-converge** | Throttled guest writes less, the copy wins | vCPUs throttled, more and more, until the end | Guest too slow for its users; may still not converge | `live_migration_permit_auto_converge` |
| **Post-copy (hybrid)** | Pre-copy first; after the switch, ends in bounded time | Page faults after the switch: slow memory access until pages arrive | Network or host failure after the switch: the guest is lost | `live_migration_permit_post_copy` + force-complete or `live_migration_timeout_action = force_complete` |
| **Force-complete without post-copy** | The guest is paused until the copy finishes | A pause as long as the remaining copy | A long outage instead of a failure | `live_migration_timeout_action = force_complete` |
| **Multifd** | Same as the algorithm it carries | CPU on the hosts: up to one core per connection | Needs QEMU 10.1 with post-copy | `live_migration_parallel_connections` |

All options are in the `[libvirt]` section of `nova.conf` on the compute hosts, and all default to the plain pre-copy
behaviour.

## Pre-copy: the default

Pre-copy copies memory while the guest runs, then recopies what changed, round after round, and pauses the guest for
the last remainder ([QEMU migration](https://www.qemu.org/docs/master/devel/migration/main.html);
[Clark et al., 2005](https://www.usenix.org/legacy/events/nsdi05/tech/full_papers/clark/clark.pdf)). It is safe: until
the final pause the source holds the only complete copy, so any failure leaves the guest running where it was. Its
weakness is the write rate of [the previous page](what-moves.md#why-a-migration-may-never-end).

Nova always requests it: every migration carries `VIR_MIGRATE_LIVE`, plus `PEER2PEER`, `UNDEFINE_SOURCE` and
`PERSIST_DEST`. Every other mechanism on this page is added on
top of it.

### Downtime steps: Nova raises the allowed pause

Nova does not give QEMU its full pause budget at once:

- It computes the size of the migration, `data_gb`: the flavor's RAM in GiB, plus the local disks for a block
  migration, each counted as at least 2 GiB.
- It builds `live_migration_downtime_steps + 1` steps, from `downtime / steps` up to `live_migration_downtime`, one every
  `live_migration_downtime_delay × data_gb` seconds.
- The monitor loop sets the step reached with `migrateSetMaxDowntime`.

With the defaults, 500 ms, 10 steps and 75 s, an 8 GiB instance on
shared storage starts at 50 ms and reaches 500 ms after 10 × 600 s = 6,000 s. A guest that cannot converge at 50 ms
can wait a long time for a pause it would accept. Raising `live_migration_downtime` lets more migrations end, at the
price of a longer freeze; shortening `live_migration_downtime_delay` reaches it sooner.

### The timeout and its action

After `live_migration_completion_timeout × data_gb` seconds, 800 × 8 = 6,400 s for the same instance, the monitor
applies `live_migration_timeout_action`:

- `abort`, the default: the job is cancelled and the instance stays on the source.
- `force_complete`: the same path as the force-complete API, below.
- A timeout of `0` disables both.

## Auto-converge: slow the guest down

QEMU throttles the guest's vCPUs when the copy makes too little progress, and throttles them harder each time it still
does not: by default 20 % at first, then 10 points more each time
([QEMU `migration.json`, `cpu-throttle-initial` and `cpu-throttle-increment`](https://gitlab.com/qemu-project/qemu/-/blob/v10.1.0/qapi/migration.json)).
A slower guest writes fewer pages, so the copy catches up. The guest's users see it as a slow server for the end of the
migration. The Nova documentation adds that it "does not guarantee live migration success".

In Nova:

- `live_migration_permit_auto_converge = true` adds `VIR_MIGRATE_AUTO_CONVERGE`.
- Only if the post-copy flag is not set: with both options true, Nova logs that auto-converge will not be in use.
- Nova sets no throttle parameter: QEMU's defaults apply.

## Post-copy, and why Nova's is hybrid

Post-copy starts the guest on the destination before its memory has arrived. When the guest touches a missing page, the
destination's kernel traps the access (userfaultfd) and QEMU fetches the page from the source; meanwhile the source keeps
pushing the rest. The total traffic is bounded, so the migration ends in bounded time. The cost: "during the postcopy
phase, a failure of *either* side causes the guest to be lost"
([QEMU post-copy](https://www.qemu.org/docs/master/devel/migration/postcopy.html);
[Hines, Deshpande and Gopalan, *Post-copy live migration of virtual machines*, 2009](https://doi.org/10.1145/1618525.1618528)).

QEMU can start in pre-copy and switch to post-copy later. That is the hybrid mode, and the only one Nova uses:

1. `live_migration_permit_post_copy = true` adds `VIR_MIGRATE_POSTCOPY`, which allows the switch but starts the
   migration in pre-copy.
2. The switch happens on one of two events only:
   - the force-complete API, `openstack server migration force complete` (API microversion 2.22);
   - the completion timeout, when `live_migration_timeout_action = force_complete`.
3. Both queue a `force-complete` task; the monitor then calls `migrateStartPostCopy` and marks the migration
   `running (post-copy)`.

So permitting post-copy changes nothing for a migration that converges by itself. It only changes how a stuck one ends.
With `live_migration_timeout_action = abort` and nobody calling force-complete, post-copy is never used.

Cases where Nova does not use post-copy even when permitted:

- **Paused instance:** the flag is removed, because such a migration fails with it.
- **Instance with virtual persistent memory (vPMEM):** no switch.

> [!WARNING]
> After the switch, the guest runs on the destination with part of its memory still on the source. If the network
> between them fails, or either host fails, the guest cannot continue: the Nova documentation says the instance is
> rebooted. QEMU has a post-copy recovery procedure
> ([QEMU post-copy](https://www.qemu.org/docs/master/devel/migration/postcopy.html)); Nova `33.0.2` has no call to it.
> The libvirt driver only calls `migrateStartPostCopy`.

The Nova documentation also notes that newer kernels may need `vm.unprivileged_userfaultfd = 1` for post-copy. Not checked: whether the Kolla images or hosts need it.
Kolla-Ansible 22.2.0 does not set it.

### Force-complete without post-copy: pause

When post-copy is not permitted, force-complete (from the API or from the timeout) pauses the guest. The copy then has
no more dirty pages to chase and ends; if the migration fails, Nova resumes the guest on the source. The outage lasts as long as the remaining copy: seconds or
minutes, not milliseconds. It is a cold migration with extra steps, and it is what `force_complete` means on a cloud
that has not permitted post-copy.

## Multifd: parallel connections

Multifd splits the memory stream over several connections, each with its own thread, so the copy can use more than one
CPU core and more of a fast network ([QEMU `migration.json`, `multifd`](https://gitlab.com/qemu-project/qemu/-/blob/v10.1.0/qapi/migration.json)).
It is not a different algorithm: pre-copy, auto-converge or post-copy still decide how the migration ends.

In Nova:

- `live_migration_parallel_connections` above 1 adds `VIR_MIGRATE_PARALLEL` and passes the number of connections to
  libvirt.
- Each connection can use up to one CPU core, more with native TLS; the help asks to reserve host CPUs for it.
- With post-copy permitted too, nova-compute refuses to start unless QEMU is 10.1.0 or later.

## What Nova does not use

QEMU and libvirt offer more than Nova asks for. Nova `33.0.2` builds its flags from the options above only, so these are not reachable through Nova:

| Mechanism | What it does (background) | Status with Nova 33.0.2 |
|---|---|---|
| **XBZRLE** | Sends the XOR difference of a page with its previous version, for pages rewritten a little at a time | No `VIR_MIGRATE_COMPRESSED` flag: not used |
| **Multifd compression** (zlib, zstd, hardware) | Compresses each multifd channel | No compression parameter passed: not used |
| **Dirty-limit** | Limits the dirty rate of each vCPU, an alternative to auto-converge | Not requested |
| **Post-copy recovery** | Resumes a post-copy migration after a network failure | Not called |

The descriptions are QEMU's ([QEMU `migration.json`](https://gitlab.com/qemu-project/qemu/-/blob/v10.1.0/qapi/migration.json),
`xbzrle`, `multifd-compression`, `dirty-limit` capabilities; [QEMU post-copy](https://www.qemu.org/docs/master/devel/migration/postcopy.html)).
Enabling them behind Nova's back, through `virsh` on a running migration, is outside what Nova tracks and is not
covered here.

## Related

- [What moves during a live migration](what-moves.md).
- [Storage and transport](storage-and-transport.md): disks, tunnels and TLS.
- [Choose the algorithm for the context](choosing.md).

<details markdown>
<summary><b>Sources</b></summary>

Files and lines read for each section. The trees and their versions are in [Sources and versions](../reference/sources-and-versions.md).

- **Comparison:** `nova/nova/conf/libvirt.py:312-461`
- **Pre-copy: the default:** `nova/nova/virt/libvirt/driver.py:1326-1347`, `nova/nova/virt/libvirt/driver.py:11483-11518`, `nova/nova/virt/libvirt/migration.py:813-849`, `nova/nova/virt/libvirt/migration.py:637-689`, `nova/nova/virt/libvirt/guest.py:669-674`, `nova/nova/conf/libvirt.py:321-355`, `nova/nova/virt/libvirt/driver.py:11578-11601`, `nova/nova/conf/libvirt.py:356-414`, `nova/nova/virt/libvirt/migration.py:605-634`
- **Auto-converge: slow the guest down:** `nova/doc/source/admin/configuring-migrations.rst:275-290`, `nova/nova/conf/libvirt.py:448-461`, `nova/nova/virt/libvirt/driver.py:1378-1386`
- **Post-copy, and why Nova's is hybrid:** `nova/nova/virt/libvirt/driver.py:1373-1376`, `nova/nova/conf/libvirt.py:415-447`, `nova/nova/api/openstack/compute/rest_api_version_history.rst:193-202`, `nova/nova/virt/libvirt/driver.py:11578-11591`, `nova/nova/virt/libvirt/migration.py:718-771`, `nova/nova/virt/libvirt/guest.py:676-678`, `nova/nova/virt/libvirt/driver.py:11286-11296`, `nova/nova/virt/libvirt/driver.py:11542-11544`, `nova/doc/source/admin/configuring-migrations.rst:307-313`, `nova/doc/source/admin/configuring-migrations.rst:315-322`, `nova/nova/virt/libvirt/migration.py:734-810`
- **Multifd: parallel connections:** `nova/nova/virt/libvirt/driver.py:1388-1391`, `nova/nova/virt/libvirt/guest.py:646-648`, `nova/nova/conf/libvirt.py:374-397`, `nova/nova/virt/libvirt/driver.py:252-253`, `nova/nova/virt/libvirt/driver.py:830-839`
- **What Nova does not use:** `nova/nova/virt/libvirt/driver.py:1326-1419`

</details>
