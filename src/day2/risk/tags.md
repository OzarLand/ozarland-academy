---
title: What a tag touches
description: "The hosts and the containers that each kolla-ansible @release@ tag can restart, and what users notice when it does."
tags: [tags, limit, restart, impact]
quiz:
  - q: "Does a tag choose the hosts of the run?"
    options: ["Yes, the controllers", "No: it chooses the services. The hosts are chosen by <code>--limit</code>", "Yes, the computes"]
    answer: 1
    explain: "<code>-t neutron</code> acts on all the hosts that run a Neutron container, computes included."
    see: "how-to-read-this-page"
---

# What a tag touches

## How to read this page

`-t` chooses the services, `--limit` chooses the hosts. A tag used alone acts on **all the hosts of the service**.
"Restarts" means "restarts if something changed".

## OpenStack services

| Tag | Hosts | Containers | What users notice during a restart |
|---|---|---|---|
| `keystone` | Controllers | `@keystone@`, `keystone_fernet`, `keystone_ssh` | Nobody can log in, all the APIs refuse requests |
| `glance` | Controllers | `glance_api` | Images not available, uploads in progress fail |
| `cinder` | Controllers<!-- if: ..2025.2 -->, storage hosts<!-- end --> | `cinder_api`, `cinder_scheduler`, `cinder_volume`, `cinder_backup` | No volume operation. Attached volumes continue, except with LVM and iSCSI on this host |
| `placement` | Controllers | `placement_api` | No new instance |
| `nova-api` | Controllers | `nova_api`, `nova_scheduler`<!-- if: 2025.1+ -->, `nova_metadata`<!-- end --> | No new request on instances |
| `nova-cell` | Controllers, **all computes** | `nova_conductor`, consoles, `nova_compute`, `nova_libvirt`, `nova_ssh` | No operation on instances. Running instances continue |
| `nova` | Both | Both | Both |
| `neutron` | Controllers, network nodes, **all computes** | Server and agents | No new port. The restart of the L3 agent can cut routers |
| `heat`, `horizon`, `barbican` | Controllers | Their own | The service only |
| `octavia` | Controllers | `octavia_api`, `octavia_worker`, `octavia_housekeeping`, `octavia_health_manager` | No change on load balancers. Existing ones continue |

## Infrastructure

| Tag | Hosts | What users notice during a restart |
|---|---|---|
| `haproxy` | Hosts of the VIP | All the connections to the APIs are cut for a short time |
| `mariadb` | Controllers | Short errors, one node after the other |
| `rabbitmq` | Controllers | Operations in progress can fail, agents look down for a time |
| `memcached` | Controllers | Users log in again |
| `openvswitch` | Network nodes, **all computes** | **The network of the instances is cut on the host** |
| `ovn` | Controllers, network nodes, **all computes** | Network changes wait. Existing traffic should continue |
<!-- if: ussuri -->
| `chrony` | All hosts | Nothing. Also handles `fluentd`, `cron`, `kolla_toolbox` |
<!-- else -->
| `@common_tags@` | All hosts | Nothing |
<!-- end -->

## Three traps

<!-- if: ..2024.2 -->
- **HAProxy follows the service tags.** `-t glance` can restart HAProxy when the file of Glance changed. Add
  `--skip-tags haproxy` when you do not change an entry point.
<!-- else -->
- **HAProxy does not follow the service tags.** `-t glance` writes its HAProxy file, but only `-t haproxy` applies it.
<!-- end -->
<!-- if: ussuri -->
- **`-t common` does nothing** in this release. See [Logs, cron and toolbox](../operations/apply-common-changes.md).
<!-- elif: 2025.2+ -->
- **`-t common` forgets `fluentd` and `cron`.** See [Logs, cron and toolbox](../operations/apply-common-changes.md).
<!-- else -->
- **A service tag does not touch the logs.** After you enable a service, also run `-t common`.
<!-- end -->
- **A tag that does not exist is not an error.** The run ends quickly and does nothing. Check the spelling when a run is
  too short.

## See the tags

```bash
ansible-playbook -i multinode --list-tags <venv>/share/kolla-ansible/ansible/site.yml
```
