---
title: RabbitMQ
description: "Operate RabbitMQ with Kolla-Ansible @release@: health of the cluster, restarts, queues, versions, and how to repair it."
tags: [rabbitmq, queues, messaging, upgrade]
---

# RabbitMQ

The services talk to each other through RabbitMQ. When it stops, the APIs still accept requests but nothing is done, and
all the computes and agents look down. Running instances continue.

| | |
|---|---|
| Tag | `rabbitmq` |
| Hosts | Controllers |
| Container | `rabbitmq` |
| Overrides | `/etc/kolla/config/rabbitmq/rabbitmq.conf` |
| Logs | `/var/log/kolla/rabbitmq/` |

Each service has the list of the nodes and chooses one by itself, without the VIP.

## Is it healthy?

```bash
docker exec rabbitmq rabbitmqctl cluster_status        # all the nodes, no partition, no alarm
docker exec rabbitmq rabbitmqctl list_queues -p / name messages consumers | sort -k2 -n | tail
```

A queue that grows, or that has no consumer, means that a service no longer reads its messages.

## Queues

<!-- if: ..zed -->
In this release the queues live on one node. When this node stops, its queues disappear and the services create them
again.
<!-- if: yoga+ -->
`om_enable_rabbitmq_high_availability` copies them on several nodes. Changing it on a cloud in service needs a stop of the
services and an empty RabbitMQ.
<!-- end -->
<!-- elif: 2023.1 -->
By default the queues live on one node. `om_enable_rabbitmq_quorum_queues: true` copies them on several nodes: it is the
way to go, because it becomes the default in 2023.2. The change needs a stop of the services and an empty RabbitMQ: follow
the [procedure](https://docs.openstack.org/kolla-ansible/2023.1/reference/message-queues/rabbitmq.html).
<!-- elif: 2023.2..2024.2 -->
The queues are **quorum queues** by default: they are copied on several nodes and survive the loss of one. If your cloud
still has the old kind, migrate before 2025.1, which refuses them. Follow the
[procedure](https://docs.openstack.org/kolla-ansible/@release@/reference/message-queues/rabbitmq.html): it needs a stop of
the services.
<!-- else -->
All the queues are **quorum queues**: they are copied on several nodes and survive the loss of one. `prechecks` refuses
the old kind.
<!-- end -->

## Restarts and versions

A change of configuration restarts the nodes one after the other.
<!-- if: ..zed -->
An **upgrade stops all the nodes together**, then starts them again: plan the cut.
<!-- else -->
An upgrade also goes node by node.
<!-- end -->
<!-- if: 2023.1..2024.1 -->

RabbitMQ does not jump over a version. If the run refuses the version, do the intermediate step:
`kolla-ansible rabbitmq-upgrade <version> -i multinode`. The
[documentation](https://docs.openstack.org/kolla-ansible/@release@/reference/message-queues/rabbitmq.html#slurp) gives the
versions.
<!-- elif: 2024.2..2025.1 -->

RabbitMQ does not jump over a version: the run refuses it. Do the intermediate step with the **previous** release of
Kolla-Ansible, before you change it: see the
[documentation](https://docs.openstack.org/kolla-ansible/@release@/reference/message-queues/rabbitmq.html#slurp).
<!-- elif: 2026.1+ -->

RabbitMQ does not jump over just any version: the run stops with `Invalid upgrade path detected!` and gives the allowed
ones.
<!-- end -->

After a restart, some services do not connect again. Check, and restart them if needed:

```bash
openstack compute service list
openstack network agent list
```

## Faults

| What you see | What to do |
|---|---|
| A node is missing in `cluster_status` | `docker logs rabbitmq` on this node. Then the names: each node must know the others in `/etc/hosts` |
| `partitions` is not empty | The nodes were separated. Repair the network, then restart the smaller side: `docker restart rabbitmq` |
| An alarm of memory or disk | RabbitMQ blocks the senders. Free the disk, find the queue that grows |
| Computes down although RabbitMQ is healthy | Restart `nova_compute` on **one** compute. If it comes back, do the others in batches |
| `MessagingTimeout` in the logs | A service does not answer: its queue has no consumer |

<!-- if: yoga+ -->
## When nothing helps

The messages have no lasting value: the services create the queues again. As a last step, empty RabbitMQ:

```bash
kolla-ansible rabbitmq-reset-state -i multinode
```

> [!CAUTION]
> All the operations in progress are lost, and all the services are disturbed. Stop the OpenStack services first if you
> can, and restart them afterwards.
<!-- else -->
## When nothing helps

The messages have no lasting value: the services create the queues again. As a last step, with the OpenStack services
stopped, empty each node:

```bash
docker exec rabbitmq rabbitmqctl stop_app
docker exec rabbitmq rabbitmqctl force_reset
docker exec rabbitmq rabbitmqctl start_app
```

Users and rights are then missing: run `kolla-ansible deploy -i multinode` to create them again.
<!-- end -->
