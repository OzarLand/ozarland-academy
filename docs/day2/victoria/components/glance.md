---
title: Glance
description: "Operate Glance with Kolla-Ansible victoria: where the images are stored, impact of a restart, change of backend, checks and faults."
tags: [glance, images, ceph]
---
<!-- Written by tools/site/day2_render.py: change src/day2/components/glance.md, not this file. -->

# Glance

Glance keeps the images. When it stops, no new instance starts from an image that is not already on the compute.

| | |
|---|---|
| Tag | `glance` |
| Hosts | Controllers |
| Containers | `glance_api`, `glance_tls_proxy` with internal TLS |
| Overrides | `/etc/kolla/config/glance/glance-api.conf`. For Ceph, `/etc/kolla/config/glance/ceph.conf` and the keyring |
| Logs | `/var/log/kolla/glance/` |

## Where are the images?

| Storage | What to know |
|---|---|
| Files, the default | `glance_api` runs on **the first controller only**, and the images are in the Docker volume `glance` of this host. If this host is lost, the images are lost: save them |
| Files on a shared directory | Set `glance_file_datadir_volume` to a directory mounted on all the controllers: `glance_api` then runs on all of them |
| Ceph | `glance_api` runs on all the controllers. Best choice in production |

> [!WARNING]
> Turning on Ceph on a cloud that uses files does **not** move the images: the old ones no longer open. Copy them before
> (`openstack image save`, then `create` again), and test with one.

## Change it

An upload in progress is cut by the restart. Check first:

```bash
openstack image list --status saving
kolla-ansible reconfigure -i multinode -t glance
```

## Check

```bash
openstack image list
openstack image save cirros --file /tmp/cirros.img && ls -lh /tmp/cirros.img
```

## Usual faults

| What you see | Look at |
|---|---|
| Image stays in `queued` or `saving` | The upload was cut. Delete it and start again |
| `HTTP 413` or a cut on a large image | The limits and the timeouts of HAProxy |
| `HTTP 500` at the upload | Free space, or the rights on Ceph: `docker exec glance_api rbd -p images --id glance ls` |
| `No space left on device` | `df -h /var/lib/docker` on the first controller |
