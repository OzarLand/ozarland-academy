---
title: "Part 3: the storage path"
description: "Episodes 12 to 14: compare what Nova, Cinder, the host and the guest say about one disk, then look under the platform, at Ceph."
tags: [cinder, ceph, diagnostics]
---

# Part 3: the storage path

A disk has four witnesses: Nova, Cinder, the host and the guest. Three episodes read them all before anybody edits a state, then look under the platform, at the Ceph cluster.

| Episode | Command | You start from |
|---|---|---|
| [12 · Four opinions about one disk](12-openstack-volume-show.md) | `openstack volume show` | Volume `in-use` but invisible, or stuck |
| [13 · The device the databases talk about](13-os-brick-block-devices.md) | `virsh domblklist, multipath, rbd status` | Frozen I/O, disk errors in the guest |
| [14 · When the problem is not in OpenStack](14-ceph-status.md) | `ceph -s and ceph health detail` | VMs frozen in waves |

Read them in order the first time: each one starts where the previous one stopped. During an incident, open the one of the command in front of you.

> [!IMPORTANT]
> The commands were checked against the documentation and the source code of each project. OzarLand has not run these
> episodes on a lab. Options and output fields change with the release: check them on yours.
