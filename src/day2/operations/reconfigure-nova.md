---
title: Reconfigure Nova
description: "Change nova.conf with kolla-ansible @release@: for the controllers, for all computes or for one compute, and what each choice restarts."
tags: [nova, nova-compute, nova-libvirt, reconfigure, override]
impact: [writes-config, restarts-on-drift]
quiz:
  - q: "You change an option of the scheduler. Which command avoids the computes?"
    options: ["<code>reconfigure -t nova</code>", "<code>reconfigure -t nova-api</code>", "<code>reconfigure -t nova-cell</code>"]
    answer: 1
    explain: "<code>nova-api</code> covers the API and the scheduler, on the controllers only."
    see: "choose-the-smallest-tag"
  - q: "Which restart asks for the most care on a compute?"
    options: ["<code>nova_ssh</code>", "<code>nova_libvirt</code>", "<code>cron</code>"]
    answer: 1
    explain: "libvirt manages the running instances. Try it on one compute before the others."
    see: "what-a-restart-means-for-the-instances"
---

# Reconfigure Nova

**Practise in a lab.** [Change one setting of Nova](https://labs.ozarland.com/labs/kolla-setting/),
[Who restarts?](https://labs.ozarland.com/labs/kolla-restarts/),
[Try on one server first](https://labs.ozarland.com/labs/kolla-first-step/): the same change on a simulated cloud, in
your browser.

## Choose the smallest tag

| Tag | Hosts | Containers |
|---|---|---|
| `nova-api` | Controllers | `nova_api`, `nova_scheduler`, `nova_super_conductor` when cells are used<!-- if: 2025.1+ -->, `nova_metadata`<!-- end --> |
| `nova-cell` | Controllers and **all computes** | `nova_conductor`, the consoles, `nova_compute`, `nova_libvirt`, `nova_ssh` |
| `nova` | Both | All of them |

## Choose the smallest file

On the deploy host, in `/etc/kolla/config/`:

| File | Reaches |
|---|---|
| `nova.conf` | All the Nova containers, on all hosts |
| `nova/nova-scheduler.conf` | The scheduler only |
| `nova/nova-compute.conf` | `nova_compute`, on all computes |
<!-- if: 2023.2+ -->
| `nova/compute01/nova-compute.conf` | `nova_compute` of `compute01` only |
<!-- end -->
| `nova/compute01/nova.conf` | The Nova containers of `compute01` only |

An option written in `nova.conf` restarts Nova on every compute, even if only the scheduler reads it.

## Change the controllers only

```bash
kolla-ansible reconfigure -i multinode -t nova-api
```

The Nova API is cut for a short time on all controllers. The instances and the computes are not touched.

## Change the computes

```bash
# 1. Write
kolla-ansible genconfig -i multinode -t nova-cell
# 2. One compute
kolla-ansible deploy-containers -i multinode -t nova-cell --limit compute01
# 3. Check it (below), then the others by groups
kolla-ansible deploy-containers -i multinode -t nova-cell --limit 'compute[1:10]'
```

> [!WARNING]
> `kolla-ansible reconfigure -i multinode -t nova` does the same on **all computes at once**. While `nova_compute`
> restarts everywhere, no instance can be created, moved or deleted.

<!-- if: 2025.1+ -->
The Nova API must work during `genconfig` and `reconfigure`: Kolla-Ansible asks it for the list of the computes. If the
API is down, repair it first.
<!-- end -->

## What a restart means for the instances

| Container | During its restart |
|---|---|
| `nova_api`, `nova_scheduler` | No new request on this host. Nothing for running instances |
| `nova_conductor` | Operations in progress may fail. Nothing for running instances |
| `nova_compute` | The compute accepts no operation. Instances keep running |
| `nova_libvirt` | The host cannot start, stop or migrate instances. The QEMU processes run beside the container and are meant to survive |
| `nova_ssh` | Cold migrations and resizes to or from this host fail |

> [!IMPORTANT]
> This guide did not test the restart of `nova_libvirt` on a lab. Do the first one on a compute without instances, or
> with an instance made for the test, and watch it with `docker exec nova_libvirt virsh list`.

<!-- if: ..2024.2 -->
On a host, one changed container restarts the others of the same role: a change of `nova_compute` alone also restarts
`nova_libvirt` and `nova_ssh`.
<!-- end -->

## Check afterwards

```bash
openstack compute service list                                   # all up
docker ps --filter name=nova                                     # on the host: Up, healthy
docker exec nova_libvirt virsh list                              # same instances as before
tail -50 /var/log/kolla/nova/nova-compute.log
openstack server create --image cirros --flavor m1.tiny --network demo-net \
  --availability-zone nova:compute01 test-compute01              # as administrator
```

## Frequent mistakes

- **Editing `/etc/kolla/nova-compute/nova.conf` on the compute.** The next run writes it again.
- **Changing the CPU model or the CPU mode on some computes only.** Live migration can then fail between the two groups.
- **Changing a RabbitMQ or database address and running `-t nova-api` only.** The computes and the conductors keep the
  old one.
<!-- if: 2025.2+ -->
- **Changing the RabbitMQ or database address and trusting the run.** In this release the cell keeps the old address.
  See [known bugs](../troubleshooting/known-bugs-and-limitations.md#nova-keeps-an-old-rabbitmq-or-database-address).
<!-- end -->
