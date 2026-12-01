---
title: Command quick lookup by tag
description: "In 2026.2, one row per command and tag, with the hosts touched, the containers that can restart, the one-shot containers and what scales the work."
tags: [tags, reconfigure, deploy-containers, genconfig, pull, one-shot, keystone, glance, placement, nova, neutron, openvswitch, haproxy, letsencrypt, chrony, common, cron, fluentd, mariadb, rabbitmq, etcd]
impact: [restarts-on-drift, writes-config, pulls-images]
---

# Command quick lookup by tag

One row per command: the hosts it touches with the 2026.1 `multinode` example inventory, the containers that can
restart, the one-shot containers it runs and what scales its work. Fifteen rows are `-t <tag> reconfigure` (the
`-t chrony` row is kept to record that the tag still selects nothing in 2026.2); the last four are `reconfigure` without
a tag, `deploy-containers`, `genconfig` and `pull`. Each row is checked against the 22.2.0 code;
[Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table) gives the full detail.

**Since 2025.1, for every row** [CODE]:
- A restart now needs the container itself to have drifted: the shared `service-check-containers` step notifies only
  the containers it found changed, and loop-notify is gone ([Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code)).
- A service tag no longer restarts `haproxy`: the loadbalancer play's final `check-containers` step
  (`site.yml:385-391`) carries only the `haproxy`, `keepalived` and `loadbalancer` tags, so `-t <svc>` rewrites the
  service's frontend file and leaves HAProxy on the old configuration until a run with `-t haproxy` or no tag
  ([Tags §2.2](../risk/tags.md#22-handlers-ignore-tags-code)).
- `reconfigure` always runs with `kolla_serial=0`, whatever `-e kolla_serial` says (`kolla_ansible/cli/commands.py:20-22,
  :136`; [F19](../reference/findings.md#f19)): every row below applies to all its hosts at once. To batch, use `deploy`
  with `-e kolla_serial=N`, which runs the same tasks
  ([Write config first, apply in controlled batches](controlled-batches.md)).

**Since 2026.1:** the `common` role is gone. Four plays replace it, `logs` and `kolla_toolbox` (both also tagged
`common`), `cron` and `fluentd` (`site.yml:84-140`; [F2](../reference/findings.md#f2)). No service row brings their
containers along, and no role declares a dependency (there is no `roles/*/meta` directory in 2026.2). "haproxy" below is the `loadbalancer` group (the `network` hosts in `multinode`,
`inventory/multinode:74-75`), reached through the per-service `include_role … tasks_from: loadbalancer` of the
loadbalancer play, which runs only with `enable_haproxy` and for `deploy`, `reconfigure`, `upgrade` and `config`
(`site.yml:147-391`, condition at `:159-168`). Every play carries `max_fail_percentage`, default 100, which does not
change what a row touches ([Write config first, apply in controlled batches
§1.3](controlled-batches.md#13-stop-a-rolling-run-on-failures-max_fail_percentage)).

No row exists for the services removed in 2026.1 (zun, kuryr, telegraf, influxdb, venus, redis), in 2025.1 (swift) or
earlier (freezer, monasca, murano, sahara, senlin, solum, vitrage, kafka, storm, zookeeper, outward RabbitMQ): their roles are gone from `ansible/roles/` and no play selects them, so their tags
run only the `always` plays ([Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table)) [CODE].

The table follows the [conventions of the command sections](index.md#conventions-used-by-the-command-sections), which
also say what the examples assume: "Can restart" is the **Restarts** convention, containers that can restart, only if
[drift](index.md#drift) is detected. "Typical duration driver" names what the amount of work grows with, read from the
hosts and tasks a run covers; no run was timed, so durations themselves are [NOT AVAILABLE].

| Command | Hosts touched (default inventory) | Can restart | One-shot containers | Typical duration driver |
|---|---|---|---|---|
| `-t keystone reconfigure` | haproxy, control (`keystone` group, `inventory/multinode:83-84`; play `site.yml:536-547`) | keystone, keystone_ssh, keystone_fernet, and **since 2026.1** keystone_httpd with federation, each only if it drifted (`roles/keystone/handlers/main.yml:29-84`); not haproxy | `bootstrap_keystone` (db sync, kolla `kolla/docker/keystone/keystone-api/extend_start.sh:43-46`), `run_once` (`roles/keystone/tasks/bootstrap_service.yml:34-52`); `bootstrap_keystone_fernet` only when no `keystone_fernet` container is running (`:53-76`) | small |
| `-t glance reconfigure` | haproxy, `glance-api` (control, `inventory/multinode:203-204`; play `site.yml:564-575`) | glance-api (`roles/glance/handlers/main.yml:2-16`; **removed in 2026.1:** the glance-tls-proxy container, [Glance](../components/glance.md)); not haproxy | `bootstrap_glance` (db sync + metadefs load, kolla `kolla/docker/glance/glance-api/extend_start.sh:5-9`), between two `kolla_toolbox` calls that set and reset the MariaDB global `log_bin_trust_function_creators`, unless `use_preconfigured_databases` (`roles/glance/tasks/bootstrap_service.yml:2-56`) | small |
| `-t placement reconfigure` | haproxy, control (`inventory/multinode:157-158`; play `site.yml:613-624`) | placement-api; not haproxy | db sync + online data migrations in one `bootstrap_placement` container (`roles/placement/tasks/bootstrap_service.yml:2-20`; kolla `kolla/docker/placement/placement-api/extend_start.sh:5-9`) | small |
| `-t nova reconfigure` | haproxy, control, **all computes** | the nova containers that drifted, `nova_libvirt` included; not haproxy | 6 runs (those of `nova-api` and `nova-cell` below) when cell0 and the cell are unchanged | number of computes |
| `-t nova-api reconfigure` | haproxy, control (`nova.yml:29-65,103-122,152-173`) | nova-api, scheduler (super-conductor only with `enable_cells`); not haproxy | 3: API DB sync (`roles/nova/tasks/bootstrap.yml:58-59`, `bootstrap_service.yml:2-21`), `map_cell0` and a `list_cells` for cell0 (`map_cell0.yml:16-42`; `roles/nova-cell/tasks/get_cell_settings.yml:2-21`); `update_cell` for cell0 and a second API DB sync only on change (`map_cell0.yml:3-85`) | small |
| `-t nova-cell reconfigure` | haproxy (console-proxy frontends, `site.yml:326-333`), control (conductor, consoles), **all computes** (`nova.yml:125-147`) | conductor, consoles, compute, libvirt, ssh, each only if it drifted; not haproxy | 3: cell DB sync (`roles/nova-cell/tasks/bootstrap_service.yml:2-21`), `list_cells` ×2: cell lookup (`create_cells.yml:2-5`) and discovery (`discover_computes.yml:9-11`, once per batch that holds computes, `wait_discover_computes.yml:95-98`); `create_cell`/`update_cell` only when the cell is missing or its URLs changed (`create_cells.yml:7-63`); `discover_hosts` itself is an `exec` into `nova_conductor` (`discover_computes.yml:20-24`) | number of computes |
| `-t neutron reconfigure` | haproxy, control, network, **all computes** (play hosts include `compute` and `manila-share`, `site.yml:685-705`) | server and the agents that drifted; not haproxy | `bootstrap_neutron` (`neutron-db-manage upgrade head` for neutron and each enabled subproject). Still holds in 2026.2: it runs on every deploy **and reconfigure**, whatever `neutron_enable_rolling_upgrade` (`roles/neutron/tasks/reconfigure.yml:2-3`, `deploy.yml:27-28`, `bootstrap.yml:40-41`, `bootstrap_service.yml:2-21`, no `when`) | number of computes |
| `-t openvswitch reconfigure` | network, **all computes** (`openvswitch` group, `inventory/multinode:95-98`; play `site.yml:626-637`, only while `enable_ovs_dpdk` is off) | openvswitch_db/vswitchd (`roles/openvswitch/handlers/main.yml:2-41`); a changed `system-id`, `hostname` or `hw-offload` restarts vswitchd (`roles/openvswitch/tasks/post-config.yml:22-23`) | – | number of computes |
| `-t haproxy reconfigure` | haproxy (`site.yml:147-162`); also applies the frontend files that earlier `-t <svc>` runs wrote (`site.yml:385-391`) | haproxy, keepalived, proxysql when enabled (backup hosts before the master, `roles/loadbalancer/handlers/main.yml:36-320`); haproxy_ssh with `enable_letsencrypt` (`roles/loadbalancer/defaults/main.yml:29-36`, `handlers/main.yml:318-332`) | – | small |
| `-t letsencrypt reconfigure` | only with `enable_letsencrypt` (default `false`, [F29](../reference/findings.md#f29), `group_vars/all/letsencrypt.yml:2`): haproxy (letsencrypt include, `site.yml:265-270`) and the `letsencrypt` group, a child of `loadbalancer` (`inventory/multinode:172-173`; play `site.yml:406-417`) | letsencrypt_webserver, letsencrypt_lego (`roles/letsencrypt/handlers/main.yml`), not haproxy, and not haproxy_ssh, which belongs to the loadbalancer play | – (`roles/letsencrypt/tasks/deploy.yml:2-9`) | small |
| `-t chrony reconfigure` | none: still no `chrony` role or play in 2026.2 (only the `always`-tagged plays run) | – | – | – |
| `-t common reconfigure` | **since 2026.1:** **all hosts** of the `kolla_logs` and `kolla_toolbox` groups, the `logs` and `kolla_toolbox` plays only (`site.yml:84-111`; `inventory/multinode:49-54, :193-197`); `cron` and `fluentd` need `-t cron,fluentd` (`site.yml:113-140`) | kolla_toolbox, only if it drifted (the `logs` role has no container); not fluentd or cron ([F2](../reference/findings.md#f2)) | – | number of hosts |
| `-t mariadb reconfigure` | haproxy, mariadb | mariadb (restart play with `serial: "33%"`: one host per batch with 3 nodes, `mariadb.yml:19-36`; ansible-core 2.21.7 `lib/ansible/utils/helpers.py:30`), **removed in 2026.1:** the clustercheck container, which `upgrade` stops and removes (`roles/mariadb/tasks/upgrade.yml:28-37`; the default `mariadb_loadbalancer` is `proxysql`, `group_vars/all/mariadb.yml:41`, with `enable_proxysql` following `enable_mariadb`, `group_vars/all/proxysql.yml:2`); not haproxy | – | Galera sync |
| `-t rabbitmq reconfigure` | haproxy, rabbitmq (no outward RabbitMQ any more: `rabbitmq.yml:3-72` has three plays) | rabbitmq one by one (`serial: "33%"`, each node put in maintenance mode first when the cluster has more than one node: `rabbitmq.yml:31-51`, `roles/rabbitmq/tasks/restart_services.yml:10-28`); not haproxy | `rabbitmq_version_check` on the first RabbitMQ host when the container exists (`roles/rabbitmq/tasks/deploy.yml:2-3`, `version-check.yml:2-20`, `:28-47`); `rabbitmq_bootstrap` only for a new volume (`bootstrap.yml:10-26`) | broker start |
| `-t etcd reconfigure` | only with `enable_etcd` (default `false`, `group_vars/all/etcd.yml:2`): haproxy (etcd include, `site.yml:217-222`), `etcd` hosts (control, `inventory/multinode:62-63`; play `site.yml:524-534`, no `serial`) | etcd: non-leaders in `% 4` waves, then the leader (`roles/etcd/handlers/main.yml:38-62`); not batched by `kolla_serial`; not haproxy | –; a new cluster or a member without a volume is bootstrapped by starting the `etcd` container itself (`roles/etcd/tasks/bootstrap.yml:10-44`, `bootstrap_cluster.yml:2-15`) | cluster size |
| `reconfigure` (no tag) | all, all at once (`kolla_serial=0`) | everything that drifted, haproxy included | db sync of every enabled service, neutron included (see the neutron row), the 6 nova runs, `rabbitmq_version_check` | number of hosts × tasks |
| `deploy-containers -t X` | X's hosts, no haproxy include (`site.yml:164-173`); `-e kolla_serial=N` is honoured (`kolla_ansible/cli/commands.py:264-275`) | X (drifted only): the role runs only its container check (e.g. `roles/keystone/tasks/deploy-containers.yml:1-3`) | none | small per host |
| `genconfig -t X` | X's hosts (+haproxy) (`kolla_ansible/cli/commands.py:128-140`, `kolla_action=config`) | none, apart from three narrow cases: the config tasks no longer notify handlers, except those that can restart `cinder_volume` (with Huawei XML files), `neutron_ovn_vpn_agent` and, **since 2026.1**, `prometheus_node_exporter` with `prometheus_cadvisor` ([F24](../reference/findings.md#f24); [Execution flow §4](../concepts/deployment-execution-flow.md#4-action-matrix-what-each-kolla_action-does)); the loadbalancer `check-containers` step is skipped (`site.yml:385-391`) | none (since 2025.1, no fluentd image pull) | templating |
| `pull -t X` | X's hosts (`kolla_ansible/cli/commands.py:188-199`) | none | none | image size × hosts |

## Related

- [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table) — the master table: what each tag executes and
  on which hosts
- [Tags §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites) — per-tag
  answers: files, VMs, APIs, networking and storage, safety, prerequisites
- [Tag index](../risk/tag-index.md) — each tag with its component page
- [Operations catalogue](index.md#operations-catalogue) — the operation pages, with their full command lines
- [Predict and inspect a run](predict-a-run.md) — how to see what will restart before running one of these commands
- [Kolla images §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run) — what each
  one-shot container runs
- [Compute scaling §2](../concepts/compute-scaling-and-performance.md#2-work-per-compute-host-read-from-the-task-files)
  — the work per compute host, read from the task files
- [2025.1 command quick lookup](../../2025.1/operations/command-quick-lookup/) — the same table for 2025.1
