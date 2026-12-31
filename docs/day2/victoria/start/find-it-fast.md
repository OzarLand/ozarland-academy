---
title: Find it fast
description: "Short answers to the usual questions of a Kolla-Ansible victoria operator, each with the page that says more."
tags: [tags, limit, serial, genconfig, images, troubleshooting]
---
<!-- Written by tools/site/day2_render.py: change src/day2/start/find-it-fast.md, not this file. -->

# Find it fast

## I want to…

| I want to… | Command or page |
|---|---|
| Change one option of one service | [Reconfigure a service](../operations/reconfigure-a-service.md) |
| See what will change before I apply it | `kolla-ansible genconfig`, then [Predict a run](../operations/predict-a-run.md) |
| Apply a change host by host | [Apply in batches](../operations/controlled-batches.md) |
| Change Nova without touching the computes | `kolla-ansible reconfigure -i multinode -t nova-api` |
| Change an option on one compute only | A file in `/etc/kolla/config/nova/<host>/`, see [Reconfigure Nova](../operations/reconfigure-nova.md) |
| Take a new build of the images | [Update the images](../operations/update-container-images.md) |
| Move to the next OpenStack release | [Upgrade](../operations/upgrade.md) |
| Add a compute | [Add a compute node](../operations/add-a-compute-node.md) |
| Replace a controller | [Add, remove or replace a controller](../operations/change-control-plane-membership.md) |
| Back up the database | [Database operations](../operations/database-operations.md) |
| Stop a host for maintenance | [Stop and destroy](../operations/stop-and-destroy.md) |
| Know what a tag touches | [What a tag touches](../risk/tags.md) |
| Find where to write an override | [Configuration files](../concepts/configuration-files.md) |

## Start from a situation

| Situation | Look first |
|---|---|
| All API calls fail | The VIP and HAProxy: [HAProxy and keepalived](../components/haproxy-keepalived.md) |
| Every service says it cannot reach the database | [MariaDB](../components/mariadb.md) |
| All computes or agents are down at the same time | [RabbitMQ](../components/rabbitmq.md) |
| `401` everywhere, or only sometimes | [Keystone](../components/keystone.md) and [Memcached](../components/memcached.md) |
| One compute is down | [Nova](../components/nova.md) |
| Instances have no network on one host | [Neutron](../components/neutron.md), then [Open vSwitch](../components/openvswitch.md) |
| Containers restarted and nobody asked for it | [Troubleshooting](../troubleshooting/index.md#something-restarted-that-should-not) |
| My change is not applied | [Troubleshooting](../troubleshooting/index.md#my-change-is-not-applied) |
| A run stopped in the middle | [Troubleshooting](../troubleshooting/index.md#the-run-failed) |

## Quick answers

**Does `reconfigure -t nova` stop the instances?**
It does not stop them: the QEMU processes do not belong to the `nova_compute` container. The precaution is the restart
of `nova_libvirt`: try it on one compute first.

**Is `-t nova` enough after a change of `/etc/kolla/globals.yml`?**
Only if the option concerns Nova alone. A global option is written in the files of many services: run `genconfig`
without a tag and look at what changed.

**Can I run the same command twice?**
Yes. On a cloud where nothing changed, containers should not restart. The database and Keystone steps run again, which
is normal.

**Where are the logs?**
In `/var/log/kolla/<service>/` on each host, and `docker logs <container>` for a container that does not start.

**Where are the files the containers use?**
In `/etc/kolla/<container>/` on each host. Never edit them by hand: the next run writes them again.
