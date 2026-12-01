---
title: Components
description: One page per component of the 2026.1 study, with its role, tags, containers and node types, plus the pages on component dependencies and on Nova in depth.
tags: [keystone, glance, placement, nova, neutron, cinder, horizon, heat, barbican, octavia, swift, manila, mariadb, rabbitmq, memcached, haproxy, keepalived, loadbalancer, proxysql, letsencrypt, valkey, logs, fluentd, cron, kolla-toolbox, openvswitch, ovn, chrony, iscsi, inventory, tags]
---

# Components

The entry point by component: twelve OpenStack services and nine infrastructure components, each with a page that says
where the study covers it and that ends with its service card. Swift, removed in 2025.1, keeps a page that says what
the removal leaves behind, without a card. Two more pages cut across the components: [Component
dependencies](dependencies.md) and [Nova deep dive](nova-deep-dive.md).

<img src="../assets/images/S3-components.webp" width="1536" height="1024" loading="lazy" alt="LUMO, Ilyan and Noor, in a wheelchair and holding a brass inventory frame, look at two workbenches set with distinct models and brass instruments.">

One row per service card. The columns "Role and tag", "Containers" and "Runs on" restate the card; "Runs on" is the
card row "Node types running its containers", read with the 2026.1 example `multinode` inventory ([How to read a
service card](#how-to-read-a-service-card)). Three cards leave a row empty, and their rows below are read from the code
instead [CODE]:

- the MariaDB and RabbitMQ cards leave "Node types running its containers" empty: their containers are placed on a
  group named by a variable (`mariadb_shard_group`, `group_vars/all/mariadb.yml:40`; `role_rabbitmq_groups`, set to
  `rabbitmq` at `rabbitmq.yml:22`). Their plays are in `mariadb.yml` and `rabbitmq.yml`, imported at `site.yml:144-145`
  and `site.yml:521-522`, and the `mariadb` and `rabbitmq` groups are children of `control` (`inventory/multinode:77-81`).
- **New in 2026.1:** the `logs` card has no container at all: the role only creates the `kolla_logs` volume and the
  `/var/log/kolla` link (`roles/logs/tasks/main.yml:2-17`), on the hosts of the `kolla_logs` group.

Chrony has no card: still no `chrony` role in 2026.1 (no `roles/chrony` directory, no chrony play in `site.yml`).

## OpenStack services

| Component | Role and tag | Containers | Runs on |
|---|---|---|---|
| [Keystone](keystone.md) | role `keystone`, tag `keystone` | `keystone`, `keystone_fernet`, `keystone_httpd` (new in 2026.1), `keystone_ssh` | control |
| [Glance](glance.md) | role `glance`, tag `glance` | `glance_api` (**changed in 2026.1:** `glance_tls_proxy` is gone) | control |
| [Placement](placement.md) | role `placement`, tag `placement` | `placement_api` | control |
| [Nova](nova.md), API level | role `nova`, tags `nova`, `nova-api(-*)` | `nova_api`, `nova_metadata`, `nova_scheduler`, `nova_super_conductor` | control |
| [Nova](nova.md), cell level | role `nova-cell`, tags `nova`, `nova-cell(-*)` | `nova_libvirt`, `nova_ssh`, `nova_novncproxy`, `nova_spicehtml5proxy`, `nova_serialproxy`, `nova_conductor`, `nova_compute`, `nova_compute_ironic` | compute, control |
| [Neutron](neutron.md) | role `neutron`, tag `neutron` | `neutron_server`, `neutron_rpc_server`, `neutron_periodic_worker` and `neutron_ovn_maintenance_worker` (the three new in 2026.1), `neutron_openvswitch_agent`, `neutron_dhcp_agent`, `neutron_l3_agent`, `neutron_sriov_agent`, `neutron_mlnx_agent`, `neutron_eswitchd`, `neutron_metadata_agent`, `neutron_ovn_metadata_agent`, `neutron_bgp_dragent`, `neutron_infoblox_ipam_agent`, `neutron_metering_agent`, `ironic_neutron_agent`, `neutron_ovn_agent`, `neutron_ovn_vpn_agent` (`neutron_tls_proxy` is gone) | compute, control, network |
| [Cinder](cinder.md) | role `cinder`, tag `cinder` | `cinder_api`, `cinder_scheduler`, `cinder_volume`, `cinder_backup` | control (**changed in 2026.1:** `cinder-volume` and `cinder-backup` are children of the `cinder` group, `inventory/multinode:280-295`, no longer of `storage`) |
| [Horizon](horizon.md) | role `horizon`, tag `horizon` | `horizon` | control |
| [Heat](heat.md) | role `heat`, tag `heat` | `heat_api`, `heat_api_cfn`, `heat_engine` | control |
| [Barbican](barbican.md) | role `barbican`, tag `barbican` | `barbican_api`, `barbican_keystone_listener`, `barbican_worker` | control |
| [Octavia](octavia.md) | role `octavia`, tag `octavia` | `octavia_api`, `octavia_driver_agent`, `octavia_health_manager`, `octavia_housekeeping`, `octavia_worker` | control |
| [Swift](swift.md) | removed in 2025.1: no `swift` role, play or image; the `swift` tag selects nothing | – (no card) | – |
| [Manila](manila.md) | role `manila`, tag `manila` | `manila_api`, `manila_scheduler`, `manila_share`, `manila_data` | control, network |

## Infrastructure and dependencies

| Component | Role and tag | Containers | Runs on |
|---|---|---|---|
| [MariaDB/Galera](mariadb.md) | role `mariadb`, tag `mariadb` (`mariadb.yml:3-17`, five plays) | `mariadb` (**changed in 2026.1:** `mariadb_clustercheck` is gone) | control |
| [RabbitMQ](rabbitmq.md) | role `rabbitmq`, tag `rabbitmq` (`rabbitmq.yml:3-72`, three plays) | `rabbitmq` | control |
| [Memcached](memcached.md) | role `memcached`, tags `memcache`, `memcached` | `memcached` | control |
| [HAProxy + Keepalived](haproxy-keepalived.md) | role `loadbalancer`, tags `haproxy`, `keepalived`, `loadbalancer`; each of the 35 per-service `include_role … tasks_from: loadbalancer` tasks in this play (38 in 2025.1) also carries its service tag; since 2025.1, only the play's final check restarts HAProxy | `haproxy`, `proxysql`, `keepalived`, `haproxy_ssh` (only with `enable_letsencrypt`) | network |
| [Common: logs, kolla_toolbox, cron, fluentd](common.md) | **changed in 2026.1:** four roles with a play each (`site.yml:84-140`): `logs` and `kolla_toolbox` (tag `common` plus their own name), `cron` (tag `cron`), `fluentd` (tag `fluentd`) | `kolla_toolbox`, `cron`, `fluentd` (`logs` has none) | compute, control, monitoring, network, storage |
| [Open vSwitch](openvswitch.md) | role `openvswitch`, tag `openvswitch` | `openvswitch_db`, `openvswitch_vswitchd` | compute, network |
| [OVN](ovn.md) | roles `ovn-controller` (tags `ovn`, `ovn-controller`) and `ovn-db` (tags `ovn`, `ovn-db`) | `ovn_controller`, `ovn_northd`, `ovn_nb_db`, `ovn_sb_db`, `ovn_sb_db_relay` (since 2025.1) | compute, control, network |
| [Chrony](chrony.md) | none in 2026.1: no `roles/chrony`, no chrony play in `site.yml` | – | – |
| [iscsid / tgtd](iscsi.md) | role `iscsi`, tag `iscsi` | `iscsid`, `tgtd` | compute, control, storage |

## Across components

- [Component dependencies](dependencies.md) — what depends on what, in four kinds of dependency: installation,
  configuration, runtime and operational
- [Nova deep dive](nova-deep-dive.md) — Nova in depth: its two roles and ten plays, its dependencies, what restarts
  what, and the `nova_libvirt` restart

## Roles without a component page

Other roles: the roles that place containers on compute hosts (ceilometer, multipathd, collectd, prometheus exporters,
which since 2026.1 include the `prometheus-node-exporters` role, masakari, cyborg; telegraf, zun and kuryr are removed in
2026.1, and skydive, nova-hyperv and monasca have no role at all) are in
[fact sheet D §5](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#50-summary-table-compute-side);
the `letsencrypt` role (its own play, on the `letsencrypt` group, a child of `loadbalancer`: `site.yml:406-417`,
`inventory/multinode:172-173`) is in [fact sheet A](../reference/factsheets/a-infra-lb-ovn.md) and on the [HAProxy +
Keepalived](haproxy-keepalived.md) page; `bootstrap-servers` (the ansible-collection-kolla roles `baremetal`, `docker`
or `podman`, chosen from `kolla_container_engine`, `etc_hosts`, …: ansible-collection-kolla
`roles/baremetal/defaults/main.yml:19`, `roles/baremetal/tasks/install.yml:34-36`) and the operational playbooks are in
[fact sheet E](../reference/factsheets/e-host-bootstrap-ops-playbooks.md); every play, container, role and handler is
listed in [Generated inventory](../reference/generated-inventory.md). Since 2025.1, the `valkey` role has its own play and tag
(`site.yml:432-443`, on the `valkey` group, a child of `control`), and the `container-engine-migration` role backs
`kolla-ansible migrate-container-engine` ([R31](../risk/risk-register.md#r31)). **Changed in 2026.1:** the
`influxdb`, `kuryr`, `redis`, `telegraf`, `venus` and `zun` roles are removed, like `swift` in 2025.1 and the roles
removed in 2024.1 (freezer, kafka, monasca, murano, sahara, senlin, solum, storm, vitrage, zookeeper): no directory
under `ansible/roles/` and no play. The `common` role keeps a directory with one template only
(`roles/common/templates/kolla-toolbox.json.j2`) and no tasks: nothing runs it.

## How to read a component page

Most component pages first say what changed in 2026.1 for the component. Every component page then has the same two
main parts: "Where to look", then the service card.

"Where to look" lists the sections of the study that cover the component, under these sub-headings when the study has
something to list:

- **Operate** — the scenario and the command lines;
- **Impact and risk** — what the tag executes, and the risks;
- **Dependencies** — the rows of [Component dependencies](dependencies.md);
- **Evidence** — the fact sheet, the image side, and "Also";
- **Before and after a run** — the checks, prerequisites and precautions the study gives;
- **Known limits and open points** — known bugs, open questions, findings, and what the sources do not establish.

"Fact sheet" is the per-role evidence; "–" means no fact sheet covers the role, and the "Also" bullet says where it is
traced instead.

## How to read a service card

For each core service: Kolla role, play in `site.yml`, tags, task flow for `deploy`/`reconfigure`, templates, handlers,
key variables, and the node types its play touches with the 2026.1 example `multinode` inventory. "Play hosts" = every
host matched by the play's host patterns (before `enable_*` filtering). "Container hosts" = hosts where at least one
container of the role is placed (group-based placement; `host_in_groups` expressions are summarised by their groups).

In the cards, "Play hosts" is the row "Node types in play (example inventory)" and "Container hosts" is the row "Node
types running its containers". There are 24 cards on 19 of the 21 component pages: the [Nova](nova.md) page has one for
the role `nova` and one for the role `nova-cell`, the [OVN](ovn.md) page one for `ovn-controller` and one for `ovn-db`,
the [Common](common.md) page one for each of `logs`, `kolla_toolbox`, `cron` and `fluentd`, and the [Chrony](chrony.md)
and [Swift](swift.md) pages have none. The cards are generated from the 2026.1 tree by
[tools/service_cards.py](https://github.com/OzarLand/ozarland-academy/blob/main/tools/service_cards.py); a row
the tool cannot resolve shows "–" (see the introduction for the cards concerned).

## Related

- [Tag index](../risk/tag-index.md) — from a tag to its component page
- [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table) — what each tag executes, on which hosts
- [Per-role fact sheets](../reference/factsheets/index.md) — the per-role evidence behind the component pages
- [Generated inventory](../reference/generated-inventory.md) — every play, container, role and handler
- [Kolla images §5](../concepts/kolla-images.md#5-per-image-start-behaviour) — what each image does on every start
- [Risk register](../risk/risk-register.md) — the 33 risks that the "Risks" bullets point to
- [Components (2025.1)](../../2025.1/components/) — the same pages for the previous study
