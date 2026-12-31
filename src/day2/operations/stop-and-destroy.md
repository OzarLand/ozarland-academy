---
title: Stop and destroy
description: "Stop the containers of a host for a maintenance, start them again, and know what kolla-ansible stop and destroy really remove."
tags: [stop, destroy, maintenance, limit]
impact: [critical]
---

# Stop and destroy

## Stop one host for a maintenance

**A compute:** move the instances first (see [Add a compute node](add-a-compute-node.md#remove-a-compute)), then:

```bash
openstack compute service set --disable --disable-reason "maintenance" compute01 nova-compute
kolla-ansible stop -i multinode --yes-i-really-really-mean-it --limit compute01
```

<!-- if: yoga+ -->
If instances are still running, do not stop `nova_libvirt` and Open vSwitch. Either move the instances, or keep these
containers.
<!-- else -->
If instances are still running, do not stop `nova_libvirt` and Open vSwitch: move the instances first.
<!-- end -->

**A controller:** one at a time, and only when the two others are healthy. A simple reboot is often enough: the
containers start with the host.

> [!CAUTION]
> Without `--limit`, `stop` stops the **whole cloud**. After a stop of all the database nodes, MariaDB does not start
> again by itself: you need [`@recovery@`](database-operations.md#recover-a-cluster-that-is-completely-down).

You can also stop one service only: `-t heat`.

## Start again

```bash
kolla-ansible deploy-containers -i multinode --limit compute01
openstack compute service set --enable compute01 nova-compute
```

Check the services of the host before you enable it.

## Stop the whole cloud

For a power cut of the room:

1. Stop the instances, or warn their owners.
2. Stop the computes, then the network nodes.
3. Stop the controllers **one after the other**, and note the last one: its database is the most recent.
4. To start again, begin with that controller, then the others, then use the MariaDB recovery if the cluster does not
   come back. Network nodes and computes come last.

## Destroy

```bash
kolla-ansible destroy -i multinode --yes-i-really-really-mean-it --limit <old host>
```

`destroy` removes from the hosts:

- all the Kolla containers;
- **all their volumes: databases, Glance images stored in files, messages**;
- most of `/etc/kolla`<!-- if: 2025.1+ -->, including an inventory kept in a sub-directory<!-- end -->;
- with `--include-images`, the images too.

> [!CAUTION]
> There is no way back. Without `--limit`, it covers **all the hosts of the inventory**, the deploy host included. Keep
> the inventory and `/etc/kolla` in Git, outside these machines. On a production cloud, use it only on a host that has
> left the inventory of the others.

It refuses to work on a host where instances are running.
