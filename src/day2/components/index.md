---
title: Components
description: "One page per component of a Kolla-Ansible @release@ cloud: its containers and files, what its restart cuts, how to check it and repair it."
tags: [containers, services, logs]
---

# Components

Each page answers the same questions: what runs, where the files are, what a restart cuts, how to check, and what to do
when it breaks.

## OpenStack services

| Page | In one sentence |
|---|---|
| [Keystone](keystone.md) | Users and tokens. Without it, no API accepts a request |
| [Glance](glance.md) | The images |
| [Nova](nova.md) | The instances, with Placement, which counts the free room |
| [Neutron](neutron.md) | The networks, the routers, the addresses |
| [Cinder](cinder.md) | The volumes |
| [Octavia](octavia.md) | The load balancers |
| [Other services](other-services.md) | Horizon, Heat, Barbican, Manila<!-- if: ..2024.2 -->, Swift<!-- end --> |

## Infrastructure

| Page | In one sentence |
|---|---|
| [MariaDB](mariadb.md) | The databases of all the services |
| [RabbitMQ](rabbitmq.md) | The messages between the services |
| [Memcached](memcached.md) | The cache of the tokens |
| [HAProxy and keepalived](haproxy-keepalived.md) | The entry point: one address for all the APIs |
| [Open vSwitch](openvswitch.md) | The virtual switch of each host |
| [OVN](ovn.md) | The other way to make the networks, if you chose it |

[Who depends on whom](dependencies.md) shows how a fault spreads.

`fluentd`, `cron` and `kolla_toolbox`, present on every host, are described in
[Logs, cron and toolbox](../operations/apply-common-changes.md).

## Where everything runs

With the example inventory:

| Host | Containers |
|---|---|
| Controllers | APIs and schedulers, Keystone, MariaDB, RabbitMQ, memcached, Horizon<!-- if: 2026.1+ -->, `cinder_volume`<!-- end --> |
| Network nodes | HAProxy, keepalived, Open vSwitch, the L3, DHCP and metadata agents |
| Computes | `nova_compute`, `nova_libvirt`, `nova_ssh`, Open vSwitch, the network agent |
| Storage | <!-- if: ..2025.2 -->`cinder_volume`, `cinder_backup`<!-- else -->`cinder_volume` and `cinder_backup` with LVM<!-- end --> |
| All | `fluentd`, `cron`, `kolla_toolbox` |
