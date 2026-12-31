---
title: Nova
description: "Operate Nova and Placement with Kolla-Ansible @release@: containers, impact of restarts, computes that are down, instances that do not start."
tags: [nova, placement, nova-compute, nova-libvirt, cells]
---

# Nova

Nova creates and drives the instances. Placement counts the room left on each compute.

| | |
|---|---|
| Tags | `nova-api` (controllers), `nova-cell` (conductors and computes), `nova` (all), `placement` |
| Overrides | See [Reconfigure Nova](../operations/reconfigure-nova.md#choose-the-smallest-file) |
| Logs | `/var/log/kolla/nova/`, `/var/log/kolla/placement/`, `/var/log/kolla/libvirt/` |

| Container | Host | Role |
|---|---|---|
| `nova_api`<!-- if: 2025.1+ -->, `nova_metadata`<!-- end --> | Controllers | Receives the requests |
| `nova_scheduler` | Controllers | Chooses the compute, with `placement_api` |
| `nova_conductor` | Controllers | Writes in the database for the computes |
| `nova_novncproxy` | Controllers | The console in the browser |
| `nova_compute` | Computes | Creates and stops the instances of its host |
| `nova_libvirt` | Computes | Drives QEMU and KVM |
| `nova_ssh` | Computes | Copies disks for cold migrations and resizes |

<!-- if: yoga+ -->
libvirt can also run on the host itself, without a container: `enable_nova_libvirt_container: "no"`. Choose it before
the first deployment.
<!-- end -->

## What a restart cuts

Running instances continue. During the restart of `nova_compute`, nothing can be created, stopped or moved on this
host. `nova_libvirt` asks for more care: see
[what a restart means for the instances](../operations/reconfigure-nova.md#what-a-restart-means-for-the-instances).

## Check

```bash
openstack compute service list                       # all up
openstack hypervisor list
docker exec nova_conductor nova-manage cell_v2 list_cells     # cell0 and one other
docker exec nova_api nova-status upgrade check
```

## A compute is down

1. Is the host there? `ping`, SSH. If not, repair the machine first.
2. On the host: `docker ps -a --filter name=nova` and `docker logs --tail 50 nova_compute`.
3. In `nova-compute.log`:

   | Message | Cause |
   |---|---|
   | `AMQP server ... is unreachable` | [RabbitMQ](rabbitmq.md), or the network to the controllers |
   | `Connection to libvirt failed` | `nova_libvirt` is stopped: `docker logs nova_libvirt` |
   | An error on Placement or Keystone | The internal VIP |

4. Everything looks right but it is still down: compare the time of the host with a controller.

> [!CAUTION]
> Do not run `openstack server evacuate` before you are **sure** that the host is off. If its instances still run, the
> same disk is opened twice and its data is destroyed.

## An instance does not start

```bash
openstack server show <server> -c status -c fault
openstack server event list <server>
```

| Message | Look at |
|---|---|
| `No valid host was found` | `nova-scheduler.log`: which filter refused? Then the room: `openstack resource provider usage show <id>` |
| The instance stays in `BUILD` | RabbitMQ, then the log of the chosen compute |
| `Failed to allocate the network` | The network agent of the compute: [Neutron](neutron.md) |
| `Block Device Mapping is Invalid` | [Cinder](cinder.md) |

## The computes that Nova does not know

A new compute is `up` but never chosen:

```bash
docker exec nova_conductor nova-manage cell_v2 discover_hosts --verbose
```

<!-- if: 2025.1+ -->
## The identity of a compute

Each compute keeps an identity file, `compute_id`. If you reinstall a compute **with the same name**, remove its old
service from Nova only when it has no instance left. If `nova_compute` refuses to start because of the identity, do not
delete anything: compare `/etc/kolla/nova-compute/compute_id` with the ID of `openstack hypervisor list` first.
<!-- end -->
