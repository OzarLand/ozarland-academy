---
title: Glossary
description: "The words of Kolla-Ansible that an operator meets in the documentation and in the output of a run, in one sentence each."
tags: [glossary, genconfig, serial, kolla-set-configs]
---
<!-- Written by tools/site/day2_render.py: change src/day2/reference/glossary.md, not this file. -->

# Glossary

| Term | Meaning | Read more |
|---|---|---|
| drift | A difference between a running container and what Kolla-Ansible expects: another image, another option, another configuration file. Drift is what triggers a restart. | [How a restart is decided](../concepts/deployment-execution-flow.md#how-a-restart-is-decided) |
| `genconfig` | Command that writes the configuration files and applies nothing. | [Apply in batches](../operations/controlled-batches.md) |
| `deploy-containers` | Command that applies the files already written: it compares the containers and restarts those with drift. | [Apply in batches](../operations/controlled-batches.md) |
| `reconfigure` | Command that writes the configuration and restarts what changed. Same tasks as `deploy`. | [What each command does](../concepts/deployment-execution-flow.md#what-each-command-does) |
| `upgrade` | Command that moves the services to the images and the database schema of a new release, in the right order. | [Upgrade](../operations/upgrade.md) |
| `kolla_set_configs` | Small program that runs at each start of a container and copies the files of `/etc/kolla/<container>/` to their place inside it. | [What happens at the start of a container](../concepts/deployment-execution-flow.md#what-happens-at-the-start-of-a-container) |
| `config.json` | File of each container that lists the files to copy and the command to start. | [What happens at the start of a container](../concepts/deployment-execution-flow.md#what-happens-at-the-start-of-a-container) |
| `kolla_toolbox` | Container with Ansible and the OpenStack clients inside. Kolla-Ansible uses it to talk to MariaDB, RabbitMQ and Keystone. | [Logs, cron and toolbox](../operations/apply-common-changes.md) |
| one-shot container | A container that starts, does one job, such as a database migration, and disappears. | [What one service does](../concepts/deployment-execution-flow.md#what-one-service-does) |
| `kolla_serial` | Number of hosts handled at the same time. `0` means all of them. | [Apply in batches](../operations/controlled-batches.md) |
| `run_once` | Marks a task that runs on one host only, usually the first of the group. With batches it runs once per batch. | [Apply in batches](../operations/controlled-batches.md) |
| `delegate_to` | Marks a task that runs on another host than the one being configured, even outside `--limit`. | [Add a compute node](../operations/add-a-compute-node.md) |
| `globals.yml` | File `/etc/kolla/globals.yml`: the choices of your cloud (network, services, tags of the images). | [Configuration files](../concepts/configuration-files.md) |
| override | A partial file in `/etc/kolla/config/` that Kolla-Ansible merges over its own configuration. | [Configuration files](../concepts/configuration-files.md) |
| Internal VIP | Address shared by the HAProxy hosts. Services reach the APIs and the database through it. | [HAProxy and keepalived](../components/haproxy-keepalived.md) |
| Galera | The replication of MariaDB between the controllers. It needs more than half of the nodes to work. | [MariaDB](../components/mariadb.md) |
| quorum queue | RabbitMQ queue copied on several nodes. It survives the loss of one node out of three. | [RabbitMQ](../components/rabbitmq.md) |
| cell | Group of computes with its own database and message queue. A standard cloud has `cell0` and one other cell. | [Nova](../components/nova.md) |
| Fernet key | Key that signs the Keystone tokens. It is changed regularly and copied to all the Keystone hosts. | [Keystone](../components/keystone.md) |
| loop-notify | Behaviour that restarts all the containers of a service on a host when only one of them changed. | [How a restart is decided](../concepts/deployment-execution-flow.md#how-a-restart-is-decided) |
| ProxySQL | Program between the services and MariaDB. It sends the requests to one healthy node. | [HAProxy and keepalived](../components/haproxy-keepalived.md) |
