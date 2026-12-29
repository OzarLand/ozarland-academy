---
title: "14. Behind the APIs"
description: "The message queue and the databases of the control plane: what they carry, what they keep, and why operators watch them first."
remember:
- "RabbitMQ carries messages between the parts of the services (RPC and notifications), not the traffic of the VMs."
- "Each service keeps its state in its own SQL database, usually MariaDB with Galera in production."
- "When the message queue or the databases are in trouble, the whole control plane is."
quiz:
- q: "Which component carries the messages from the Nova conductor to <code>nova-compute</code>?"
  options:
  - "RabbitMQ"
  - "MariaDB"
  - "Neutron"
  answer: 0
  explain: "RPC messages between service components go through the message queue."
  see: "what-it-is-in-openstack"
- q: "Do the disks of the virtual machines live in the MariaDB databases?"
  options:
  - "Yes"
  - "No, the databases hold the state of the services"
  answer: 1
  explain: "The databases describe instances, networks, volumes…; the disks live on the hosts or on the storage back end."
  see: "what-it-is-in-openstack"
---

# 14. Behind the APIs

The users of the cloud never see two of its most important parts.

The programs of a service often run on different servers, and they have to talk to each other: build this machine, that
machine is ready, this host is still alive. A message queue carries these messages. The services also have to remember what
exists: which machines, on which networks, in which projects. Databases keep this state. If it were lost, the machines
would still run, but the cloud would no longer know about them. This is why operators look at these two first.

> [!IMPORTANT]
> **Keep in mind.** These components do not hold the disks of the virtual machines or their traffic. They hold the
> state and the internal messages of the control plane. Their exact role, and how they are made highly available,
> depend on the architecture that was deployed.

## What it is in OpenStack

- A **message queue**, usually **RabbitMQ**, carries remote procedure calls and notifications between the parts of a
  service, for example from the Nova conductor to `nova-compute`, or from the Neutron server to its agents.
- A **SQL database**, usually **MariaDB** with **Galera** clustering in production, stores the state of each service:
  instances, networks, ports, volumes, projects, and so on. Each service has its own database.
- **Memcached** often caches tokens and other short-lived data.

When RabbitMQ or the database is in trouble, the whole control plane is in trouble. Several of the
[VM runbooks](../runbooks/) start there.

## The diagram

```mermaid
flowchart LR
    NAPI["Nova API"] -->|"writes / reads"| DB[("MariaDB / Galera<br/>service state")]
    NAPI -->|"RPC message"| MQ{{"RabbitMQ"}}
    MQ -->|"RPC message"| COND["Nova conductor"]
    COND -->|"writes / reads"| DB
    COND -->|"RPC message"| MQ
    MQ -->|"RPC message"| NC["nova-compute"]
    VM["VM traffic and disks"] -.-|"never through here"| MQ
```

## See it for real

These are operator views, on the controllers of a Kolla-Ansible deployment:

```bash
docker ps --filter name=rabbitmq --filter name=mariadb
docker exec rabbitmq rabbitmqctl cluster_status
docker exec -it mariadb mariadb -u root -p -e "SHOW STATUS LIKE 'wsrep_cluster_size';"
```

Use `podman` instead of `docker` if your deployment runs Podman. The last command asks for the database root password
of the deployment. On a Kolla-Ansible deployment it is `database_password` in `/etc/kolla/passwords.yml`; type it at
the prompt (`-it` lets `-p` ask for it) rather than after `-p`, so that it stays out of your shell history. In a
healthy three-controller cluster, `wsrep_cluster_size` is `3`.

The client is `mariadb`: the Academy [lab](../lab/exercises/10-lose-one-controller/) and
[runbooks](../runbooks/recovery/galera-cluster-lost-quorum-database-unavailable/) were written on 2026.1, whose MariaDB
image has no `mysql` command. The Academy does not say whether the images of older releases still have one.

**Next:** [15. Four more services →](15-the-specialised-workshops.md)
