---
title: Who depends on whom
description: "How a fault spreads in a Kolla-Ansible @release@ cloud: what every service shares, what each one needs, and in which order to repair."
tags: [dependencies, mariadb, rabbitmq, vip]
quiz:
  - q: "After a power cut everything is down. What do you repair first?"
    options: ["Horizon, to see the state", "The network and the VIP, then MariaDB and RabbitMQ", "The computes"]
    answer: 1
    explain: "All the other services need them. Starting with a service that cannot reach its database wastes time."
    see: "in-which-order-to-repair"
---

# Who depends on whom

```mermaid
flowchart TB
  U["Users"] --> V["VIP: keepalived and HAProxy"]
  V --> A["APIs: Keystone, Nova, Neutron, Glance, Cinder"]
  A --> D["MariaDB"]
  A --> R["RabbitMQ"]
  R --> C["Computes and agents"]
```

## What is shared by everyone

| Component | Who uses it | If it stops |
|---|---|---|
| Internal VIP | All the services, to reach the APIs and the database | Everything stops, except the instances |
| MariaDB | All the services of the controllers | The APIs answer `500` |
| RabbitMQ | Nova, Neutron, Cinder, Heat, Octavia… and **every compute** | Requests are accepted but nothing is done. Computes and agents look down |
| Keystone | All the APIs | Nobody can use the cloud |
| Memcached | All the APIs, for the tokens | Slower, users log in again |

Two addresses to know:

- **MariaDB is reached through the VIP.** A change of the database nodes does not touch the services.
- **RabbitMQ and memcached are written host by host** in each service. A change of their hosts touches all the services,
  computes included. This is why [a change of controller](../operations/change-control-plane-membership.md) is so heavy.

## What each service needs

| Service | Needs, in addition |
|---|---|
| Glance | Its storage: files, Ceph, S3<!-- if: ..2024.2 -->, Swift<!-- end --> |
| Placement | Nothing more |
| Nova | Placement, Neutron, Glance, and Cinder for volumes |
| Neutron | Nova, to tell when a port is ready, and Open vSwitch or OVN |
| Cinder | Its storage, Nova for attachments |
| Heat | All the services it drives |
| Octavia | Nova, Neutron, Glance<!-- if: 2023.2..2025.1 -->, Redis for its jobboard<!-- elif: 2025.2+ -->, Valkey for its jobboard<!-- end --> |
| Horizon | Keystone, memcached |

## What continues when the controllers are down

Running instances keep running. Their network continues too: the rules are already in Open vSwitch. What is lost: any
creation, any change, the renewal of some addresses, and everything that goes through a router placed on a host that is
down.

This is a good reason to stay calm: **repairing slowly costs less than a bad command**.

## In which order to repair

1. Network, DNS, time and disks of the hosts.
2. keepalived and HAProxy: does the VIP answer?
3. MariaDB, then RabbitMQ, then memcached.
4. Keystone: `openstack token issue`.
5. Glance, Placement, Cinder.
6. Neutron server and agents, Open vSwitch or OVN.
7. Nova on the controllers, then on the computes.
8. The other services.
