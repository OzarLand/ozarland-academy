---
title: RabbitMQ
description: "Operate RabbitMQ with Kolla-Ansible 2023.1: health of the cluster, restarts, queues, versions, and how to repair it."
tags: [rabbitmq, queues, messaging, upgrade]
---
<!-- Written by tools/site/day2_render.py: change src/day2/components/rabbitmq.md, not this file. -->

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

By default the queues live on one node. `om_enable_rabbitmq_quorum_queues: true` copies them on several nodes: it is the
way to go, because it becomes the default in 2023.2. The change needs a stop of the services and an empty RabbitMQ: follow
the [procedure](https://docs.openstack.org/kolla-ansible/2023.1/reference/message-queues/rabbitmq.html).

## Restarts and versions

A change of configuration restarts the nodes one after the other.
An upgrade also goes node by node.

RabbitMQ does not jump over a version. If the run refuses the version, do the intermediate step:
`kolla-ansible rabbitmq-upgrade <version> -i multinode`. The
[documentation](https://docs.openstack.org/kolla-ansible/2023.1/reference/message-queues/rabbitmq.html#slurp) gives the
versions.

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

## When nothing helps

The messages have no lasting value: the services create the queues again. As a last step, empty RabbitMQ:

```bash
kolla-ansible rabbitmq-reset-state -i multinode
```

> [!CAUTION]
> All the operations in progress are lost, and all the services are disturbed. Stop the OpenStack services first if you
> can, and restart them afterwards.
