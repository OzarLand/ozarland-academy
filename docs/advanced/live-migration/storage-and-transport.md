---
title: "Storage and transport: shared disks, block migration, tunnels and TLS"
description: "When Nova copies the disks (block migration), which network the copy uses, and what is encrypted with Kolla's defaults, libvirt TLS and QEMU-native TLS."
tags: [live-migration, block-migration, tls, ceph, nova, kolla-ansible, libvirt]
level: master
remember:
  - "Shared storage means: Ceph RBD image backend on both hosts, a shared instances directory, or a volume-backed instance with no local disk. Otherwise the disks move with a block migration."
  - "<code>block_migration=auto</code> (API 2.25 and later) lets the source decide; asking for a block migration on shared storage is refused."
  - "Block migration copies every local writable disk while the guest writes to it: longer, heavier, and Nova's timeouts grow with the disk size."
  - "The memory stream goes from QEMU to QEMU over plain <code>tcp://</code> unless <code>live_migration_with_native_tls</code> is on, even when Kolla's <code>libvirt_tls</code> is."
  - "Tunnelled migration is deprecated: slow, and not usable for a block migration with attached volumes. Native TLS replaces it."
quiz:
  - q: "Kolla-Ansible runs with <code>libvirt_tls: true</code>. Is the guest memory encrypted on the wire during a live migration?"
    options: ["Yes, libvirt TLS covers everything", "No: libvirt's control connection is TLS, but QEMU's stream uses tcp:// unless native TLS is enabled in Nova", "Only for block migrations"]
    answer: 1
    explain: "Kolla's <code>libvirt_tls</code> sets the <code>qemu+tls</code> URI for libvirt. The data stream URI Nova builds is <code>tcp://</code>, and only <code>VIR_MIGRATE_TLS</code>, from <code>live_migration_with_native_tls</code>, encrypts it."
    see: "what-is-encrypted"
---

# Storage and transport: shared disks, block migration, tunnels and TLS

The [memory algorithms](memory-algorithms.md) decide how memory moves. Two other choices shape a live migration: whether
disks must move too, and which path and protection the streams take. This page reads Nova `33.0.2` and Kolla-Ansible
`22.2.0`.

> [!NOTE]
> **Key answers**
>
> - **Shared or block:** decided by the image backend and the instance's disks
>   ([Shared storage or block migration](#shared-storage-or-block-migration)).
> - **The path:** libvirt's control connection and QEMU's data stream, both on `migration_interface` with Kolla
>   ([Two connections](#two-connections)).
> - **Encryption:** none by default; `libvirt_tls` protects the control connection only; native TLS protects all
>   ([What is encrypted](#what-is-encrypted)).

## Shared storage or block migration

The source host decides, during the checks:

| The instance's disks are... | Result |
|---|---|
| On Ceph RBD, with the same `images_type` on both hosts | Shared: only memory moves |
| Files in an instances directory both hosts see (NFS) | Shared |
| Cinder volumes only (boot from volume, no local disk) | Shared: volumes are reattached, not copied |
| Local files on each host | Block migration: the disks are copied |

- Since API microversion 2.25, `block_migration` accepts `auto`, and the source picks block migration when the storage
  is not shared.
- Asking for a block migration on shared storage fails, and so does a non-block migration without shared storage.
- With Kolla-Ansible, `nova_backend: rbd` sets `images_type = rbd`:
  instances on Ceph migrate without moving disks.

### What a block migration does

A block migration adds `VIR_MIGRATE_NON_SHARED_INC`. Libvirt
then mirrors the selected disks to the destination over NBD while the guest runs, and keeps the mirror in sync until the
switch ([libvirt migration](https://libvirt.org/migration.html); background).

What Nova selects:

- Local `file` and `block` disks that are neither read-only nor shareable, and not Cinder volumes.
- If that list is empty, Nova removes the flag, because an empty list would make libvirt copy every writable disk,
  attached volumes included.
- The disks count in `data_gb`, so the downtime steps and the completion timeout stretch with them
  ([Downtime steps](memory-algorithms.md#downtime-steps-nova-raises-the-allowed-pause)).

A block migration moves tens or hundreds of gigabytes where a shared-storage one moves the RAM alone. It works for any
algorithm of the previous page, and the post-copy warning applies to its memory part.

## Two connections

A Nova live migration uses two connections between the hosts:

1. **libvirt to libvirt.** Nova uses peer-to-peer migration (`VIR_MIGRATE_PEER2PEER`): the source libvirtd connects to
   the destination's at `qemu+<scheme>://<destination>/system`, `tcp` unless `live_migration_scheme` says otherwise.
2. **QEMU to QEMU.** The data stream: memory, device state and disks. When the destination has a
   `live_migration_inbound_addr`, Nova passes `migrate_uri = tcp://<that address>`.

With Kolla-Ansible:

- `live_migration_inbound_addr` is the address of `migration_interface` on the destination, or its hostname with
  `libvirt_tls`.
- `migration_interface` defaults to `api_interface`: migrations
  share the internal API network unless you give them their own.
- libvirtd listens on that same address.

A dedicated `migration_interface`, on a fast network, is the first lever for convergence: the copy's speed is half of
the race of [the first page](what-moves.md#why-a-migration-may-never-end). `live_migration_bandwidth`, in MiB/s, caps it;
0, the default, leaves the choice to the hypervisor.

## What is encrypted

| Setting | libvirt connection | QEMU stream (memory, device state, NBD disks) |
|---|---|---|
| Kolla-Ansible default | TCP, SASL authentication (`DIGEST-MD5`), not encrypted | Plain `tcp://` |
| `libvirt_tls: true` | TLS, mutual certificates, SASL `SCRAM-SHA-256` | Still plain `tcp://` |
| `live_migration_with_native_tls = true` | As configured | TLS inside QEMU |
| `live_migration_tunnelled = true` (deprecated) | As configured | Carried inside the libvirt connection |

Reading the rows together: on a Kolla-Ansible cloud, guest memory crosses `migration_interface` in
clear text unless native TLS is enabled in Nova, whatever `libvirt_tls` says.

### Tunnelled: deprecated

Tunnelling sends the QEMU stream through the libvirt connection, so it gets libvirt's encryption:

- Deprecated since Nova 23.0.0, for "a huge performance cost" and because it cannot carry the disks of a block
  migration.
- A tunnelled block migration of an instance with attached volumes is refused.
- It cannot be combined with native TLS: nova-compute refuses to start.

### Native TLS: the replacement

`live_migration_with_native_tls = true` adds `VIR_MIGRATE_TLS`: QEMU encrypts every stream, disks included. Its prerequisites, from the Nova documentation: a CA with server and client
certificates on every compute, in `/etc/pki/qemu`, and `default_tls_x509_cert_dir` and `default_tls_x509_verify` in
`qemu.conf`.

Kolla-Ansible `22.2.0` does not prepare them:

- `libvirt_tls` copies its certificates to `/etc/pki/libvirt` and `/etc/pki/CA` only.
- Its `qemu.conf` template sets no TLS option (`kolla-ansible/ansible/roles/nova-cell/templates/qemu.conf.j2`).
- A custom `qemu.conf.j2` can replace the template.
  Not known: how to get the QEMU certificates into the `nova_libvirt` container with Kolla. No Kolla mechanism was
  found, and no run was made.

Native TLS costs CPU: the help of `live_migration_parallel_connections` notes it when it says one connection can use a
core. The amount was not measured.

## Related

- [Memory algorithms](memory-algorithms.md).
- [Choose the algorithm for the context](choosing.md).
- [Configure with Kolla-Ansible](configure-with-kolla.md).
- [Nova, Kolla-Ansible 2026.1](../../day2/2026.1/components/nova/).

<details markdown>
<summary><b>Sources</b></summary>

Files and lines read for each section. The trees and their versions are in [Sources and versions](../reference/sources-and-versions.md).

- **Shared storage or block migration:** `nova/nova/virt/libvirt/driver.py:11014-11018`, `nova/nova/virt/libvirt/driver.py:11020-11024`, `nova/nova/virt/libvirt/driver.py:11157`, `nova/nova/virt/libvirt/driver.py:11026-11029`, `nova/nova/virt/libvirt/driver.py:10868-10871`, `nova/nova/api/openstack/compute/rest_api_version_history.rst:220-224`, `nova/nova/virt/libvirt/driver.py:10876-10879`, `nova/nova/virt/libvirt/driver.py:10898-10902`, `kolla-ansible/ansible/roles/nova-cell/templates/nova.conf.d/libvirt.conf.j2:10-13`, `nova/nova/virt/libvirt/driver.py:1343-1345`, `nova/nova/virt/libvirt/driver.py:11442-11481`, `nova/nova/virt/libvirt/guest.py:650-660`
- **Two connections:** `nova/nova/virt/libvirt/driver.py:1330-1331`, `nova/nova/virt/libvirt/driver.py:1448-1470`, `nova/nova/virt/libvirt/driver.py:11306-11315`, `nova/nova/virt/libvirt/driver.py:1473-1490`, `kolla-ansible/ansible/roles/nova-cell/templates/nova.conf.d/libvirt.conf.j2:1-9`, `kolla-ansible/ansible/group_vars/all/nova.yml:40-41`, `kolla-ansible/ansible/roles/nova-cell/templates/libvirtd.conf.j2:23`, `nova/nova/conf/libvirt.py:312-320`
- **What is encrypted:** `kolla-ansible/ansible/roles/nova-cell/defaults/main.yml:618`, `kolla-ansible/ansible/roles/nova-cell/defaults/main.yml:635-640`, `kolla-ansible/doc/source/reference/compute/libvirt-guide.rst:24-32`, `kolla-ansible/ansible/roles/nova-cell/templates/nova.conf.d/libvirt.conf.j2:2-5`, `nova/nova/virt/libvirt/driver.py:1473-1490`, `nova/nova/virt/libvirt/driver.py:1368-1371`, `nova/nova/conf/libvirt.py:475-505`, `nova/nova/conf/libvirt.py:287-311`, `nova/nova/virt/libvirt/driver.py:10886-10898`, `nova/nova/virt/libvirt/driver.py:870-878`, `nova/doc/source/admin/secure-live-migration-with-qemu-native-tls.rst:28-62`, `kolla-ansible/ansible/roles/nova-cell/tasks/config-libvirt-tls.yml:2-26`, `kolla-ansible/ansible/roles/nova-cell/templates/nova-libvirt.json.j2:18-42`, `kolla-ansible/ansible/roles/nova-cell/tasks/config.yml:170-181`, `nova/nova/conf/libvirt.py:374-397`

</details>
