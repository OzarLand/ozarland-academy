---
title: "Configure live migration with Kolla-Ansible"
description: "Every Nova live migration option and its default, where Kolla-Ansible 22.2.0 puts it, what Kolla sets, example profiles, and how to watch a migration."
tags: [live-migration, kolla-ansible, nova, configuration, libvirt]
level: master
impact: [read-only]
remember:
  - "Kolla-Ansible sets only the connection: <code>connection_uri</code>, <code>live_migration_inbound_addr</code> and, with <code>libvirt_tls</code>, <code>live_migration_scheme</code>. Every algorithm option keeps Nova's default."
  - "Put the options in <code>/etc/kolla/config/nova/nova-compute.conf</code>, or in <code>/etc/kolla/config/nova/&lt;host&gt;/nova-compute.conf</code> for one host."
  - "The options are read on the source host when nova-compute starts: apply them with a reconfigure when no migration is running."
  - "Watch a migration with <code>openstack server migration show</code>; in the nova-compute log, look for downtime increases and the post-copy switch."
quiz:
  - q: "Which file makes post-copy permitted on compute01 only, with Kolla-Ansible?"
    options: ["<code>/etc/kolla/globals.yml</code>", "<code>/etc/kolla/config/nova/compute01/nova-compute.conf</code>", "<code>/etc/kolla/config/nova/nova-libvirt.conf</code>"]
    answer: 1
    explain: "Kolla merges <code>nova/&lt;inventory_hostname&gt;/&lt;service&gt;.conf</code> last into that host's nova.conf; there is no globals.yml variable for the algorithm options."
    see: "per-host-settings"
---

# Configure live migration with Kolla-Ansible

This page turns the choices of the [previous page](choosing.md) into configuration for Kolla-Ansible `22.2.0` and Nova
`33.0.2`, and lists what to look at while a migration runs. Applying the change is a Nova reconfigure, described in the
Kolla-Ansible operator guide ([Reconfigure Nova, 2026.1](../../day2/2026.1/operations/reconfigure-nova/)).

> [!NOTE]
> **Key answers**
>
> - **What Kolla sets:** the connection only ([What Kolla-Ansible already sets](#what-kolla-ansible-already-sets)).
> - **All the options** in one table ([The options](#the-options)).
> - **Where they go:** override files, globally or per host ([Where the options go](#where-the-options-go)).
> - **Watching:** API, `virsh`, log lines ([Watch a migration](#watch-a-migration)).

## What Kolla-Ansible already sets

The `[libvirt]` section that Kolla renders for nova-compute holds, for live migration, only the connection:

| Setting | Without `libvirt_tls` (default) | With `libvirt_tls: true` |
|---|---|---|
| `connection_uri` | `qemu+tcp://<migration_interface address>/system` | `qemu+tls://<migration_hostname>/system` |
| `live_migration_scheme` | not set: `tcp` | `tls` |
| `live_migration_inbound_addr` | the `migration_interface` address | `migration_hostname`, the node name by default |

`globals.yml` drives these through `migration_interface` (default `api_interface`), `libvirt_tls` and
`migration_hostname`. No Kolla variable sets an algorithm option:
pre-copy, auto-converge, post-copy, timeouts, downtime, parallel connections and native TLS keep Nova's defaults unless
you override them.

## The options

All in `[libvirt]` unless noted; defaults are those of Nova `33.0.2`.

| Option | Default | What it changes | Explained in |
|---|---|---|---|
| `live_migration_permit_post_copy` | `false` | Allows the switch to post-copy on force-complete or timeout | [Post-copy](memory-algorithms.md#post-copy-and-why-novas-is-hybrid) |
| `live_migration_permit_auto_converge` | `false` | Throttles the guest when the copy is slow; ignored if post-copy is permitted | [Auto-converge](memory-algorithms.md#auto-converge-slow-the-guest-down) |
| `live_migration_timeout_action` | `abort` | What the completion timeout does: `abort` or `force_complete`; mutable | [The timeout](memory-algorithms.md#the-timeout-and-its-action) |
| `live_migration_completion_timeout` | `800` | Seconds per GiB of RAM (plus local disks) before the timeout action; `0` disables it; mutable | [The timeout](memory-algorithms.md#the-timeout-and-its-action) |
| `live_migration_downtime` | `500` | Largest allowed pause, in ms (minimum 100) | [Downtime steps](memory-algorithms.md#downtime-steps-nova-raises-the-allowed-pause) |
| `live_migration_downtime_steps` | `10` | Number of steps to reach it (minimum 3) | same |
| `live_migration_downtime_delay` | `75` | Seconds per GiB between two steps (minimum 3) | same |
| `live_migration_parallel_connections` | `1` | Above 1: multifd streams, up to a core each; with post-copy, needs QEMU 10.1 | [Multifd](memory-algorithms.md#multifd-parallel-connections) |
| `live_migration_bandwidth` | `0` | Cap in MiB/s; 0 leaves it to the hypervisor | [Two connections](storage-and-transport.md#two-connections) |
| `live_migration_with_native_tls` | `false` | QEMU encrypts memory, device state and disks; needs the QEMU PKI | [Native TLS](storage-and-transport.md#native-tls-the-replacement) |
| `live_migration_tunnelled` | `false` | Deprecated tunnel through libvirtd; exclusive with native TLS | [Tunnelled](storage-and-transport.md#tunnelled-deprecated) |
| `[DEFAULT] max_concurrent_live_migrations` | `1` | Outgoing migrations at once from this host | [Maintenance campaign](choosing.md#during-a-maintenance-campaign) |
| `[compute] live_migration_wait_for_vif_plug` | `true` | Source waits for Neutron's `network-vif-plugged` from the destination before the transfer | [From the instance NIC to OVS](../virtualization/network/from-tap-to-ovs.md) |

Two combinations are refused at nova-compute start: `live_migration_tunnelled` with
`live_migration_with_native_tls`, and `live_migration_parallel_connections`
above 1 with post-copy on QEMU older than 10.1.0. The QEMU version in the
Kolla 2026.1 images was not checked ([Sources and versions](../reference/sources-and-versions.md#limits)).

## Where the options go

Kolla merges, for each Nova service, in this order, the later winning
(`node_custom_config` is `/etc/kolla/config`):

1. Kolla's own template.
2. `/etc/kolla/config/global.conf`.
3. `/etc/kolla/config/nova.conf`: every Nova service.
4. `/etc/kolla/config/nova/nova-compute.conf`: nova-compute on every compute host.
5. `/etc/kolla/config/nova/<host>/nova.conf`.
6. `/etc/kolla/config/nova/<host>/nova-compute.conf`: nova-compute on that host only.

The options are read by nova-compute, so file 4 is the place for a cloud-wide setting.

### Per-host settings

Because the algorithm belongs to the source host ([The choice is per host](choosing.md#the-choice-is-per-host)), file 6
is how a group of hosts gets its own profile. Two examples, for the scenarios of the previous page:

```ini
# /etc/kolla/config/nova/<host>/nova-compute.conf
# Hosts for busy guests on a reliable migration network.
[libvirt]
live_migration_permit_post_copy = true
live_migration_timeout_action = force_complete
```

```ini
# /etc/kolla/config/nova/<host>/nova-compute.conf
# Hosts for guests that tolerate being slowed, on links that can fail.
[libvirt]
live_migration_permit_auto_converge = true
```

Neither was run for this module. Keep the same settings on hosts that migrate to each other, so that a migration
behaves the same both ways. Remember that the algorithm is chosen by the source host, not the destination.

### Applying them

- A change of `nova.conf` for nova-compute is applied with a Nova reconfigure that reaches the compute hosts; which
  containers restart is described in [Reconfigure Nova, 2026.1](../../day2/2026.1/operations/reconfigure-nova/).
- Nova builds the migration flags when nova-compute starts: a
  changed algorithm option counts only after the restart.
- What happens to a migration in progress when nova-compute restarts on its source was not checked. Apply when no
  migration is running on the hosts concerned.

## Watch a migration

| Question | Command | What to read |
|---|---|---|
| Which migrations does the server have? | `openstack server migration list --server <server>` | Status, source, destination |
| How far is it? | `openstack server migration show <server> <migration id>` | `memory_total`, `memory_processed`, `memory_remaining`, `disk_*`; saved every 5 s |
| Has it switched to post-copy? | same | Status `running (post-copy)` |
| What does libvirt see? | Kolla: `docker exec nova_libvirt virsh domjobinfo <domain>` on the source | Data processed and remaining, dirty rate, expected downtime (libvirt's output, background) |
| What did Nova decide? | nova-compute log on the source, in the `kolla_logs` volume | The lines below |

Log lines of the libvirt driver:

| Line | Meaning |
|---|---|
| `Migration running for <n> secs, memory <p>% remaining` | Progress, at INFO every 30 s |
| `Increasing downtime to <ms> ms after <s> sec elapsed time` | A downtime step was reached |
| `Live migration not completed after <s> sec` | The completion timeout fired |
| `Switching to post-copy migration mode` | The guest now runs on the destination |
| `Migration operation has completed` / `has aborted` / `was cancelled` | The end |

A remaining percentage that goes down, then up again and again, is a migration that does not converge.

Two commands act on a running migration and are changes, not reads: `openstack server migration force complete <server>
<migration id>` (API 2.22) switches to post-copy or pauses the guest, and `openstack server migration abort <server>
<migration id>` (API 2.24) stops it and leaves the instance on the source. `virsh` commands that change the
migration (`migrate-setmaxdowntime`, `migrate-postcopy`, `domjobabort`) act behind Nova's back: use the API.

## Related

- [Choose the algorithm for the context](choosing.md).
- [Memory algorithms](memory-algorithms.md).
- [Nova, Kolla-Ansible 2026.1](../../day2/2026.1/components/nova/).

<details markdown>
<summary><b>Sources</b></summary>

Files and lines read for each section. The trees and their versions are in [Sources and versions](../reference/sources-and-versions.md).

- **What Kolla-Ansible already sets:** `kolla-ansible/ansible/roles/nova-cell/templates/nova.conf.d/libvirt.conf.j2:1-9`, `kolla-ansible/ansible/group_vars/all/nova.yml:40-42`, `kolla-ansible/ansible/roles/nova-cell/defaults/main.yml:617-627`
- **The options:** `nova/nova/conf/libvirt.py:415-447`, `nova/nova/conf/libvirt.py:448-461`, `nova/nova/conf/libvirt.py:398-414`, `nova/nova/conf/libvirt.py:356-373`, `nova/nova/conf/libvirt.py:321-337`, `nova/nova/conf/libvirt.py:338-345`, `nova/nova/conf/libvirt.py:346-355`, `nova/nova/conf/libvirt.py:374-397`, `nova/nova/conf/libvirt.py:312-320`, `nova/nova/conf/libvirt.py:475-505`, `nova/nova/conf/libvirt.py:287-311`, `nova/nova/conf/compute.py:704-723`, `nova/nova/conf/compute.py:917-961`, `nova/nova/virt/libvirt/driver.py:870-878`, `nova/nova/virt/libvirt/driver.py:830-839`
- **Where the options go:** `kolla-ansible/ansible/roles/nova-cell/tasks/config.yml:131-139`, `kolla-ansible/ansible/group_vars/all/common.yml:160-163`, `nova/nova/virt/libvirt/driver.py:1393-1419`
- **Watch a migration:** `nova/nova/virt/libvirt/migration.py:692-715`, `nova/nova/virt/libvirt/driver.py:11610-11625`, `nova/nova/virt/libvirt/migration.py:718-731`, `nova/nova/virt/libvirt/driver.py:11643`, `nova/nova/virt/libvirt/migration.py:678`, `nova/nova/virt/libvirt/migration.py:630`, `nova/nova/virt/libvirt/migration.py:728`, `nova/nova/virt/libvirt/driver.py:11664-11678`, `nova/nova/api/openstack/compute/rest_api_version_history.rst:193-218`

</details>
