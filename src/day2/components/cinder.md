---
title: Cinder
description: "Operate Cinder with Kolla-Ansible @release@: containers, storage backends, impact of a restart, volumes that stay blocked."
tags: [cinder, volumes, lvm, ceph, iscsi]
---

# Cinder

Cinder manages the volumes. When it stops, attached volumes continue to work: the instance talks to the storage without
Cinder. The exception is LVM, described below.

| | |
|---|---|
| Tag | `cinder` (and `iscsi` for the iSCSI programs) |
| Overrides | `/etc/kolla/config/cinder.conf`, `/etc/kolla/config/cinder/cinder-volume.conf`. For Ceph, `cinder/ceph.conf` and the keyrings |
| Logs | `/var/log/kolla/cinder/` |

| Container | Host | Role |
|---|---|---|
| `cinder_api`, `cinder_scheduler` | Controllers | Requests, choice of the backend |
<!-- if: ..2025.2 -->
| `cinder_volume`, `cinder_backup` | Storage hosts | Work with the storage |
<!-- else -->
| `cinder_volume`, `cinder_backup` | Controllers, or storage hosts with LVM | Work with the storage |
<!-- end -->
| `iscsid` | Computes | Connects iSCSI volumes |
| `tgtd` | Storage hosts, with LVM | **Serves the LVM volumes to the computes** |

## The backends

| Backend | To know |
|---|---|
| LVM (`enable_cinder_backend_lvm`) | For labs. The volumes are on **one** host: if it stops, they are cut. The volume group `cinder-volumes` must exist before the deployment |
| Ceph (`cinder_backend_ceph`) | For production. `cinder_volume` can run on several hosts |
| NFS, iSCSI arrays… | Their options go in `cinder/cinder-volume.conf` and in `enabled_backends` |

> [!WARNING]
> With LVM, the restart of `tgtd` or of the storage host cuts the disks of the instances. Do not treat `-t iscsi` as a
> small change.

<!-- if: 2024.2+ -->
With several `cinder_volume` hosts, `prechecks` asks for `cinder_cluster_name`. Setting it on an existing cloud changes the
name of the service that owns the volumes: read the documentation of Cinder on active/active first.
<!-- end -->

## Check

```bash
openstack volume service list                 # all up
openstack volume create --size 1 test && openstack volume show test -c status    # available
openstack server add volume <server> test     # in-use
```

## A volume stays blocked

`creating`, `attaching`, `detaching`, `deleting` for several minutes:

1. `openstack volume service list`: is `cinder-volume` up? If not, look at `docker logs cinder_volume` and at the
   storage.
2. `cinder-volume.log`: search the ID of the volume.
3. Is the volume really attached? `openstack volume attachment list --volume-id <volume>` and, on the compute,
   `docker exec nova_libvirt virsh domblklist <instance>`.

> [!CAUTION]
> `openstack volume set --state available <volume>` changes only the database. On a volume that is still attached, it
> allows a second attachment, which destroys the data. Check on the compute first.

## A dead host of cinder_volume

The volumes belong to the name `host@backend`. If the host is lost, nobody manages its volumes any more, even with Ceph.
See `openstack volume list --all-projects --long` and the column of the host in `openstack volume show`. With Ceph, you
can give them to another host:

```bash
docker exec cinder_api cinder-manage volume update_host \
  --currenthost <old host>@<backend>#<pool> --newhost <new host>@<backend>#<pool>
```
