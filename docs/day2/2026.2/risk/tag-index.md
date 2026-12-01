---
title: Tag index
description: From each Kolla-Ansible 2026.2 tag to its component page, with the full row kept for the tags that have no component page.
tags: [tags, risk, bootstrap-servers, letsencrypt, etcd, valkey]
---

# Tag index

One row per tag. A tag that has a component page points to the "Where to look" section of that page, which says where
[Tags](tags.md) says what the tag executes and names the [Operations](../operations/index.md) scenario and command that
cover it and its [Risk register](risk-register.md) risks; the last column links to its service card. The rows without
a component page (*(no tag)*, `letsencrypt`, `etcd`, `valkey`, `prometheus`, the tags of the removed services,
`service-rabbitmq` and `baremetal`) are kept in full. The [Tags](tags.md) tables have one row per tag; the row to read is named after the link.
Risk numbers link to the risk's own section of the [Risk register](risk-register.md).

**Since 2026.1:** the `common` role is split into four roles with a play each (`site.yml:84-140`). `common` is
now a play tag of the `logs` and `kolla_toolbox` plays only; `cron` and `fluentd` are new tags of their own plays and
`-t common` no longer reaches them, so they have rows of their own. `prometheus-node-exporters` is a new role and play
whose role carries the tags `prometheus` and `prometheus-node-exporters` (`site.yml:480-492`), so `-t prometheus` reaches
the node exporters and cAdvisor through it. The roles `influxdb`, `kuryr`, `redis`, `telegraf`, `venus` and `zun` are
gone, so their tags join the removed services. **Since 2025.1:** `valkey` has its own play (`site.yml:432-443`) and
`swift` selects nothing. The other rows are as in 2025.1, with their 2026.1 lines.

| Tag | What it executes ([Tags](tags.md)) | Scenario ([Operations](../operations/index.md)) | Command ([Operations](../operations/index.md)) | Risks ([Risk register](risk-register.md)) | Service card |
|---|---|---|---|---|---|
| *(no tag)* | [Tags §3](tags.md#3-what-a-tag-really-executes-master-table), row *(no tag)* | [Apply `common` changes (fluentd, cron, kolla_toolbox) §3](../operations/apply-common-changes.md#3-how-common-actually-reaches-hosts) (`common` on all hosts), [Update container images §2](../operations/update-container-images.md#2-how-image-pulling-and-recreation-work-code) (new `openstack_tag` and `deploy`) | [Command quick lookup by tag](../operations/command-quick-lookup.md), row `reconfigure` (no tag) | [R2](risk-register.md#r2), [R12](risk-register.md#r12) | – |
| `common` (play tag of the `logs` and `kolla_toolbox` plays, `site.yml:84-111`; also `logs`, `kolla_toolbox`) | → [Common: logs, kolla_toolbox, cron, fluentd](../components/common.md#where-to-look) | | | | [Log volume](../components/common.md#log-volume--role-logs), [kolla-toolbox](../components/common.md#kolla-toolbox--role-kolla_toolbox) |
| `cron` (since 2026.1: its own play, `site.yml:113-125`; not reached by `-t common`) | → [Common: logs, kolla_toolbox, cron, fluentd](../components/common.md#where-to-look) | | | | [Cron and logrotate](../components/common.md#cron-and-logrotate--role-cron) |
| `fluentd` (since 2026.1: its own play, `site.yml:127-140`, only with `enable_fluentd`; not reached by `-t common`) | → [Common: logs, kolla_toolbox, cron, fluentd](../components/common.md#where-to-look) | | | | [Fluentd](../components/common.md#fluentd--role-fluentd) |
| `nova` | → [Nova](../components/nova.md#where-to-look) | | | | [Nova (API level)](../components/nova.md#nova-api-level--role-nova), [Nova (cell level)](../components/nova.md#nova-cell-level--role-nova-cell) |
| `nova-api` | → [Nova](../components/nova.md#where-to-look) | | | | [Nova (API level)](../components/nova.md#nova-api-level--role-nova) |
| `nova-cell` | → [Nova](../components/nova.md#where-to-look) | | | | [Nova (cell level)](../components/nova.md#nova-cell-level--role-nova-cell) |
| `nova-bootstrap`, `nova-reload`, `nova-online-data-migrations` (with their `-api-`/`-cell-` variants) and `nova-refresh-scheduler-cell-cache` | → [Nova](../components/nova.md#where-to-look) | | | | [Nova (API level)](../components/nova.md#nova-api-level--role-nova), [Nova (cell level)](../components/nova.md#nova-cell-level--role-nova-cell) |
| `neutron` | → [Neutron](../components/neutron.md#where-to-look) | | | | [Neutron](../components/neutron.md#service-card) |
| `openvswitch` | → [Open vSwitch](../components/openvswitch.md#where-to-look) | | | | [Open vSwitch](../components/openvswitch.md#service-card) |
| `ovn` (also `ovn-controller`, `ovn-db`) | → [OVN](../components/ovn.md#where-to-look) | | | | [OVN](../components/ovn.md#service-card) |
| `haproxy` (also `keepalived`, `loadbalancer`: the same loadbalancer play, `site.yml:147-162`) | → [HAProxy + Keepalived](../components/haproxy-keepalived.md#where-to-look) | | | | [HAProxy + Keepalived](../components/haproxy-keepalived.md#service-card) |
| `letsencrypt` (only with `enable_letsencrypt`, default `false`, `group_vars/all/letsencrypt.yml:2`; its play is `site.yml:406-417`) | [Tags §3](tags.md#3-what-a-tag-really-executes-master-table) and [Tags §3.1](tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), rows `letsencrypt` | – | [Command quick lookup by tag](../operations/command-quick-lookup.md), row `-t letsencrypt reconfigure` | – | – |
| `keystone` | → [Keystone](../components/keystone.md#where-to-look) | | | | [Keystone](../components/keystone.md#service-card) |
| `glance` | → [Glance](../components/glance.md#where-to-look) | | | | [Glance](../components/glance.md#service-card) |
| `cinder` | → [Cinder](../components/cinder.md#where-to-look) | | | | [Cinder](../components/cinder.md#service-card) |
| `heat` | → [Heat](../components/heat.md#where-to-look) | | | | [Heat](../components/heat.md#service-card) |
| `placement` | → [Placement](../components/placement.md#where-to-look) | | | | [Placement](../components/placement.md#service-card) |
| `horizon` | → [Horizon](../components/horizon.md#where-to-look) | | | | [Horizon](../components/horizon.md#service-card) |
| `barbican` | → [Barbican](../components/barbican.md#where-to-look) | | | | [Barbican](../components/barbican.md#service-card) |
| `octavia` | → [Octavia](../components/octavia.md#where-to-look) | | | | [Octavia](../components/octavia.md#service-card) |
| `manila` | → [Manila](../components/manila.md#where-to-look) | | | | [Manila](../components/manila.md#service-card) |
| `mariadb` | → [MariaDB/Galera](../components/mariadb.md#where-to-look) | | | | [MariaDB/Galera](../components/mariadb.md#service-card) |
| `rabbitmq` | → [RabbitMQ](../components/rabbitmq.md#where-to-look) | | | | [RabbitMQ](../components/rabbitmq.md#service-card) |
| `etcd` (only with `enable_etcd`, default `false`, `group_vars/all/etcd.yml:2`; its play has no `serial`, `site.yml:524-534`) | [Tags §3](tags.md#3-what-a-tag-really-executes-master-table) and [Tags §3.1](tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), rows `etcd` | [Change control-plane membership §2](../operations/change-control-plane-membership.md#2-change-control-plane-membership-add-or-remove-a-controller) (under `-t etcd`) | [Command quick lookup by tag](../operations/command-quick-lookup.md), row `-t etcd reconfigure` | – | – |
| `valkey` (since 2025.1; only with `enable_valkey`, default `false`, `group_vars/all/valkey.yml:2`; its play is `site.yml:432-443`) | [Tags §3](tags.md#3-what-a-tag-really-executes-master-table), row `valkey`: the play applies the `valkey` role (`valkey_server` and `valkey_sentinel` containers, [Generated inventory §2](../reference/generated-inventory.md#2-containers-defined-by-each-role-role_services-in-defaultsmainyml)). **Since 2026.1:** the `kolla-ansible migrate-valkey` command and the `redis` role are gone. **Since 2026.2** the Redis-to-Valkey migration of the `upgrade` action is gone too: `upgrade` reconfigures Valkey on its default ports and checks it (`roles/valkey/tasks/upgrade.yml:2-11`), so a `redis` container still running is no longer migrated | – | – | – | – |
| `prometheus` (new role in 2026.2: `prometheus-node-exporters`) | [Tags §3](tags.md#3-what-a-tag-really-executes-master-table), row `prometheus`: the `prometheus` play (`site.yml:458-478`) and the new `prometheus-node-exporters` play (`site.yml:480-492`, containers `prometheus_node_exporter` and `prometheus_cadvisor` on every host of their groups) both carry the tag; `-t prometheus-node-exporters` selects only the second | – | – | – | – |
| `memcached` / `memcache` | → [Memcached](../components/memcached.md#where-to-look) | | | | [Memcached](../components/memcached.md#service-card) |
| `chrony` (still no play in 2026.2 `site.yml` and no role: selects nothing) | → [Chrony](../components/chrony.md#where-to-look) | | | | [Chrony](../components/chrony.md#service-card) |
| `iscsi` | → [iscsid / tgtd](../components/iscsi.md#where-to-look) | | | | [iscsid / tgtd](../components/iscsi.md#service-card) |
| removed: `influxdb`, `kuryr`, `redis`, `telegraf`, `venus`, `zun` (in 2026.1), `swift` (in 2025.1), and the services removed in 2024.1: `freezer`, `monasca`, `murano`, `sahara`, `senlin`, `solum`, `vitrage`, `kafka`, `storm`, `zookeeper`, `outward-rabbitmq` (no role, no play: select nothing) | [Tags §3](tags.md#3-what-a-tag-really-executes-master-table), row "removed services" | – | – (no row: [Command quick lookup by tag](../operations/command-quick-lookup.md)) | – | – |
| `service-rabbitmq` | [Tags §3](tags.md#3-what-a-tag-really-executes-master-table), row `service-rabbitmq` (not usable as a selector: the tag sits on a block of the `service-rabbitmq` role, `roles/service-rabbitmq/tasks/main.yml:2-9`, which `roles/nova-cell/tasks/rabbitmq.yml:3-31` imports; that file is imported by `roles/nova-cell/tasks/bootstrap.yml:39-40`, reached only through the dynamic `include_role` of `nova.yml:85-91`, which carries the nova tags, not this one) | – | – | – | – |
| `baremetal` (`bootstrap-servers`) | [Tags §3](tags.md#3-what-a-tag-really-executes-master-table) and [Tags §3.1](tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), rows `baremetal` (`kolla-host.yml:5-15`) | [Add a compute node §2](../operations/add-a-compute-node.md#2-add-a-compute-node) | [Add a compute node §1.1](../operations/add-a-compute-node.md#11-add-a-compute-node) | [R14](risk-register.md#r14) | – |

Which tags reach the compute hosts is the "Target hosts" column of [Tags
§3](tags.md#3-what-a-tag-really-executes-master-table). Handlers are never filtered by tags ([Tags
§2.2](tags.md#22-handlers-ignore-tags-code)), and a tag never restricts which hosts a play targets ([Tags
§4](tags.md#4-practical-consequences)).

## Related

- [What a tag really executes](tags.md) — the master table and the per-tag answers
- [Components](../components/index.md) — the component pages that the rows point to
- [Command quick lookup by tag](../operations/command-quick-lookup.md) — per tag: hosts touched, containers that can
  restart and one-shot containers
- [Risk register](risk-register.md) — the risks, from [R1](risk-register.md#r1)
- [Glossary](../reference/glossary.md) — the terms the study uses
