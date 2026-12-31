---
title: Add, remove or replace a controller
description: "What restarts when the list of controllers changes with kolla-ansible 2024.1, and the order to follow for Galera and RabbitMQ."
tags: [controller, rabbitmq, mariadb, memcached, inventory]
impact: [restarts-on-drift, maintenance-window, critical]
quiz:
  - q: "How many controllers can you lose out of three without stopping the database?"
    options: ["None", "One", "Two"]
    answer: 1
    explain: "Galera and RabbitMQ need more than half of their nodes. Never remove a second one before the first is replaced."
    see: "the-rule-of-the-majority"
---
<!-- Written by tools/site/day2_render.py: change src/day2/operations/change-control-plane-membership.md, not this file. -->

# Add, remove or replace a controller

This is a change on the **whole cloud**, computes included. Plan a maintenance window.

## Why everything restarts

Each service keeps the list of all the RabbitMQ and memcached hosts in its configuration. When the list of controllers
changes, these files change everywhere:

| Where | What restarts |
|---|---|
| Controllers | Almost all the OpenStack services, MariaDB and RabbitMQ node by node |
| Network nodes | The Neutron agents, HAProxy |
| **Every compute** | `nova_compute` and the Neutron agent, with `nova_libvirt` and `nova_ssh` |

## The rule of the majority

Galera and RabbitMQ work only with more than half of their nodes. With three controllers you can lose one. Check that
the two others are healthy before you touch anything, and take **one controller at a time**.

## Replace a dead controller

The simplest way is to build a machine with the **same name and the same addresses**: the lists do not change, and
almost nothing restarts elsewhere.

```bash
kolla-ansible bootstrap-servers -i multinode --limit control03
kolla-ansible pull              -i multinode --limit control03
kolla-ansible deploy            -i multinode --limit control
```

The limit is the group `control`, not only the new host: the cluster steps need the healthy nodes too.

> [!WARNING]
> If the dead controller is the **first** of the inventory, stop and think: the first host has special tasks (first
> database node, Keystone keys, migrations). Check on another controller that the data is there before you deploy.

## Add a controller

1. Add the host at the **end** of the group `control`.
2. Write `/etc/hosts` everywhere on the controllers: RabbitMQ needs the names. `bootstrap-servers --limit control` does
   it, but can restart Docker on these hosts: run it on one controller at a time.
3. `kolla-ansible pull -i multinode --limit <new host>`
4. `kolla-ansible deploy -i multinode --limit control`
5. Write the new lists on the network nodes and the computes, then [apply them in batches](controlled-batches.md):

   ```bash
   kolla-ansible genconfig         -i multinode -t nova,neutron
   kolla-ansible deploy-containers -i multinode -t nova,neutron --limit 'compute[0:9]'
   ```

6. `kolla-ansible reconfigure -i multinode -t haproxy`, so that the entry points know the new host.

## Remove a controller

1. Move its routers and DHCP networks, if it also carries Neutron agents.
2. Stop its containers: `kolla-ansible stop -i multinode --yes-i-really-really-mean-it --limit control03`.
3. Remove it from the inventory.
4. Run the steps 4 to 6 above: the remaining nodes and the computes forget it.
5. Clean what stays by hand. Kolla-Ansible does not remove a node from the clusters:

   ```bash
   docker exec rabbitmq rabbitmqctl forget_cluster_node rabbit@control03
   openstack compute service list --host control03      # then: compute service delete <id>
   openstack network agent list --host control03        # then: network agent delete <id>
   ```

## Check

```bash
docker exec rabbitmq rabbitmqctl cluster_status
docker exec mariadb mysql -u root -p -e "SHOW STATUS LIKE 'wsrep_cluster_size'"
openstack compute service list
openstack network agent list
```

The number of nodes must be the expected one, and all the services up. Only then go on to the next controller.

A new RabbitMQ node receives no copy of the existing quorum queues by itself. Look at them, and add it:

```bash
docker exec rabbitmq rabbitmq-queues grow rabbit@control04 all
```
