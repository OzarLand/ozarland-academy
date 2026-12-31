---
title: Octavia
description: "Operate Octavia with Kolla-Ansible 2025.1: containers, certificates, amphora image, load balancers in error, checks."
tags: [octavia, amphora, load-balancer, certificates]
---
<!-- Written by tools/site/day2_render.py: change src/day2/components/octavia.md, not this file. -->

# Octavia

Octavia creates load balancers. With the default provider, each one is a small instance called an **amphora**. When the
containers of Octavia stop, the existing load balancers continue.

| | |
|---|---|
| Tag | `octavia` |
| Hosts | Controllers |
| Containers | `octavia_api`, `octavia_worker` (creates), `octavia_health_manager` (watches), `octavia_housekeeping` (cleans), `octavia_driver_agent` with OVN |
| Overrides | `/etc/kolla/config/octavia.conf` |
| Logs | `/var/log/kolla/octavia/` |

## What you must provide

- **The amphora image**, uploaded to Glance with the tag `amphora`, in the project of Octavia. Renew it: old amphorae
  keep old security faults.
- **The certificates** used between Octavia and the amphorae, in `/etc/kolla/config/octavia/`.
  `kolla-ansible octavia-certificates` creates them.
- **The management network**, which links the controllers and the amphorae.
  Kolla-Ansible creates it in Neutron (`octavia_auto_configure`), but the controllers must be able
  to reach it.
- **Redis** for the `jobboard`, on by default: `enable_redis: "yes"` (or Valkey), or
  `enable_octavia_jobboard: "no"`.

> [!WARNING]
> Watch the end date of the certificates. When they expire, Octavia can no longer talk to any amphora.
> `kolla-ansible octavia-certificates --check-expiry 60` tells if they end in less than 60 days.

## Check

```bash
openstack loadbalancer list
openstack loadbalancer amphora list           # ALLOCATED, no ERROR
openstack loadbalancer create --name test --vip-subnet-id <subnet> --wait
```

## Usual faults

| What you see | Look at |
|---|---|
| `PENDING_CREATE`, then `ERROR` | `octavia-worker.log`. Often: no image with the tag, no room for the amphora, or no answer on port 9443 |
| `No route to host` or a timeout towards the amphora | The management network on the controllers: does the interface `o-hm0` or its equivalent have an address? |
| Amphorae replaced again and again | `octavia_health_manager` does not receive their messages: port UDP 5555 to the controllers |
| Stays in `PENDING_UPDATE` | A worker was stopped in the middle. When the workers run again: `openstack loadbalancer failover <id>` once the state allows it |

Do not restart `octavia_worker` while a load balancer is in `PENDING_…`: it can stay blocked in this state.
