---
title: "Common: fluentd, cron, kolla_toolbox"
description: "Where the 2025.2 study covers common, cron and fluentd (kolla_toolbox, the log volume, logrotate, log shipping): three plays and three tags, how changes reach hosts, risks."
tags: [fluentd, cron, kolla-toolbox, tags, kolla-set-configs, risk, dependencies, bugs, unknowns]
---

# Common: fluentd, cron, kolla_toolbox

This page is the starting point for the containers `fluentd`, `kolla_toolbox` and `cron`, on the compute, control,
monitoring, network and storage nodes of the example inventory. **Changed in 2025.2** [CODE]: the 2025.1 `common` role
is split in three. `common` keeps `kolla_toolbox` and the `kolla_logs` volume, in the play "Apply role common" on the
`kolla-logs` and `kolla-toolbox` groups, tag `common` (`site.yml:87-100`); `cron` and `fluentd` are roles of their own,
with plays tagged `cron` and `fluentd` (`:102-114`, `:116-129`). None of the three is a meta dependency of another role
(no `roles/*/meta` directory), so a service tag such as `-t nova` runs none of them, and **`-t common` no longer
reaches fluentd or cron** ([R25](../risk/risk-register.md#r25), [F2](../reference/findings.md#f2)). `kolla.target` is
no longer written by `common`: `bootstrap-servers` writes it (ansible-collection-kolla
`roles/baremetal/tasks/post-install.yml:44-49`). The lists below say where the study covers how to operate them, their
impact, their dependencies and the evidence, what to check around a run and what stays open; the service cards follow
them.

## Where to look

### Operate

- **Scenario:** [Apply `common` changes (fluentd, cron, kolla_toolbox)](../operations/apply-common-changes.md)
- **Command:** [Apply `common` changes (fluentd, cron, kolla_toolbox)
  §1.1](../operations/apply-common-changes.md#11-apply-common-changes-fluentd-cron-kolla_toolbox):
  `kolla-ansible deploy -i multinode -t common,cron,fluentd`, optionally with `--limit` or `-e kolla_serial=N`
  (2025.1 form: `-t common` alone)

### Impact and risk

- **What the tags execute (`common`, `cron`, `fluentd`):** [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table)
  and [Tags §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), rows
  `common` and `cron`, `fluentd`; why a play tag reaches the included tasks: [Tags
  §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code)
- **Risks:** [R2](../risk/risk-register.md#r2); [R25](../risk/risk-register.md#r25), which applies again in 2025.2

### Dependencies

- **Dependencies:** [Component dependencies
  §1](dependencies.md#1-the-shared-substrate-what-every-openstack-service-uses), [Component dependencies
  §2](dependencies.md#2-infrastructure-components) (row "Fluentd"), [Component dependencies
  §5](dependencies.md#5-compute-node-dependency-summary)
- **Image registry:** as since 2025.1, no config step touches an image, so `genconfig` and these tags need no registry
  access; the images are pulled by `pull`, or by the container creation of `deploy` [CODE].
- **CA certificates:** with `kolla_copy_ca_into_containers`, the `config.json` of all three containers copies
  `/etc/kolla/<container>/ca-certificates` into `/var/lib/kolla/share/ca-certificates`
  (`roles/cron/templates/cron.json.j2:10-16`, `roles/fluentd/templates/fluentd.json.j2:9-15`,
  `roles/common/templates/kolla-toolbox.json.j2:21-27`), which the container's start script installs ([Kolla images
  §2.4](../concepts/kolla-images.md#24-kolla_copy_cacerts-and-kolla_httpd_setup)) [CODE].
- **OpenSearch, changed in 2025.2:** the OpenSearch output lists the `api` addresses of the hosts of the `opensearch`
  group, no longer `opensearch_address` (`roles/fluentd/templates/conf/output/03-opensearch.conf.j2:5-6`), while the
  output is still enabled when `opensearch_address` differs from `kolla_internal_fqdn`
  (`roles/fluentd/tasks/config.yml:71-73`). With an external OpenSearch and no `opensearch` group members, the output
  has no host [CODE] ([Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md)); what fluentd
  then does is [NOT AVAILABLE]. Not fixed on `stable/2025.2`.

### Evidence

- **Fact sheet:** – (see [Repository architecture
  §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard))
- **Image side:** [Kolla images §5](../concepts/kolla-images.md#5-per-image-start-behaviour) (rows `fluentd`, `cron`,
  `kolla-toolbox`)
- **Also:** [Apply `common` changes (fluentd, cron, kolla_toolbox)](../operations/apply-common-changes.md); handlers:
  [Tags §5](../risk/tags.md#5-role--handler-map-core-services)

### What changed in 2025.2

Read in the 21.3.0 sources and compared with 2025.1 [CODE]:

| Item | 2025.2 | Evidence |
|---|---|---|
| Roles and plays | `common` (kolla_toolbox, `kolla_logs` volume), `cron` and `fluentd`, three plays with their own tags and hosts | `site.yml:87-129`; `roles/common/defaults/main.yml:2-14`, `roles/cron/defaults/main.yml:2-11`, `roles/fluentd/defaults/main.yml:2-11` |
| Restart decision | Unchanged since 2025.1: each role's `check-containers.yml` imports `service-check-containers`, which notifies only the changed containers; one handler per container | `roles/common/handlers/main.yml:2-22`, `roles/cron/handlers/main.yml:2-14`, `roles/fluentd/handlers/main.yml:2-14` |
| `kolla.target` | Written by `bootstrap-servers`, no longer by `common` | ansible-collection-kolla `roles/baremetal/tasks/post-install.yml:44-49` |
| `/var/log/journal` | Created on every CentOS or Rocky host (2025.1: EL10 only), by the fluentd role | `roles/fluentd/tasks/config.yml:19-27` |
| OpenSearch output | Lists the `opensearch` group hosts instead of `opensearch_address` (see [Dependencies](#dependencies)) | `roles/fluentd/templates/conf/output/03-opensearch.conf.j2:5-6` |
| fluentd inputs and logrotate | Same inputs as 2025.1 (`13-uwsgi` always, `14-valkey` with `enable_valkey`); logrotate list without `redis` and `venus` | `roles/fluentd/tasks/config.yml:69-132`; `roles/cron/tasks/config.yml:27-91` |
| Image names | Built from `docker_image_url`, which carries `docker_image_name_prefix` | `roles/common/defaults/main.yml:23`; `group_vars/all/common.yml:30-31` |

The 2025.1 changes still hold: no fluentd `ensure_image`, the fixed `fluentd` command and user, `fluentd.conf`
instead of `td-agent.conf`, read positions under `/var/run/fluentd/` (`roles/fluentd/templates/fluentd.json.j2:2-6`,
`roles/fluentd/templates/conf/input/00-global.conf.j2:13`).

### Before and after a run

- [Pre-execution checklist](../operations/pre-execution-checklist.md), step 7 (scope): `-t common`, `-t cron` and
  `-t fluentd` each run one role in its own play; service tags run none of them (`site.yml:87-129`).
- [R2](../risk/risk-register.md#r2), precautions: treat `enable_*` changes as fleet-wide changes for the `fluentd` and
  `cron` plays; roll out with `--limit` batches or `deploy -e kolla_serial=N` (the plays have `serial: kolla_serial`,
  `site.yml:92`, `:106`, `:121`; `reconfigure` forces `kolla_serial=0`, [F19](../reference/findings.md#f19)).
- [Apply `common` changes §4](../operations/apply-common-changes.md#4-sequence-risks-and-verification), verification:
  before, `genconfig -t common,cron,fluentd`, then `kolla_set_configs --check` in each of `fluentd`, `cron` and
  `kolla_toolbox`; a 1 in one of them restarts that container only. After, `docker ps` shows fresh start times,
  `docker logs fluentd` has no parse errors and logs still reach the configured output.
- **First 2025.2 run after the upgrade** [CODE]: the three containers get 2025.2 images; [NOT AVAILABLE] which of their
  definitions differ otherwise (to be confirmed by the community). On a 2025.1 cloud with an external OpenSearch, check
  the rendered `fluentd.conf` output before the run (see [Dependencies](#dependencies)).

### Known limits and open points

- [F2](../reference/findings.md#f2), "`-t common` is a no-op": holds again in part in 2025.2. `-t common` runs the
  `common` play (`site.yml:97-98`), whose dynamic include inherits the play tag (ansible-core 2.19.15
  `lib/ansible/playbook/block.py:293-364`; `tags` is an extending field, `lib/ansible/playbook/taggable.py:42`), but
  not the `cron` and `fluentd` plays (`:111-112`, `:126-127`) [CODE] ([Apply `common` changes
  §2](../operations/apply-common-changes.md#2-the-tag-does-nothing)). A tagged service run applies none of these
  changes.
- [F1](../reference/findings.md#f1), "Loop-notify amplification": no longer holds since 2025.1 (one handler per
  container, `roles/service-check-containers/tasks/main.yml:34-41`) [CODE].
- [F6](../reference/findings.md#f6), "Global inputs are rendered into per-host files": the `enable_*` flags of the
  OpenStack services (`fluentd_input_openstack_services`, `roles/fluentd/defaults/main.yml:84-136`) and the logrotate
  services list (`roles/cron/tasks/config.yml:34-80`) end up in `fluentd.conf` and `logrotate.conf` on every host of
  the `fluentd` and `cron` groups [CODE]. Flags worth knowing in 2025.2:
  - `enable_valkey` (default `no`, `group_vars/all/valkey.yml:2`) adds the valkey input to `fluentd.conf` and the
    valkey entry to `logrotate.conf` (`roles/fluentd/tasks/config.yml:101-102`, `roles/cron/tasks/config.yml:75`). The
    Octavia jobboard (on by default with Octavia and the amphora driver, `group_vars/all/octavia.yml:4`) now needs
    Valkey, Redis being gone (`roles/octavia/tasks/precheck.yml:68-74`), so enabling Octavia changes these files on
    every host;
  - `enable_letsencrypt` (default `no`, `group_vars/all/letsencrypt.yml:2`) adds the `11-letsencrypt.conf.j2` input
    (`roles/fluentd/tasks/config.yml:95-96`); `letsencrypt` is still not in the logrotate list;
  - `enable_ovn` (`group_vars/all/ovn.yml:2`) adds OVN log inputs, only on the hosts of the OVN groups
    (`roles/fluentd/templates/conf/input/10-openvswitch.conf.j2:31-84`).
- [What is not known](../troubleshooting/what-is-not-known.md#running-vms-and-compute-hosts): whether restarts that
  touch none of the containers the study traces to running VMs affect running VMs, APIs or traffic another way.
- [What is not known](../troubleshooting/what-is-not-known.md#signals-the-container-runtime-and-image-start-behaviour),
  row "fluentd": whether the tail read positions (in `/var/run/fluentd/`, on no volume,
  `roles/fluentd/defaults/main.yml:56-62`) survive a config-only restart, and whether they are lost on a recreate.
- Journal input: with `enable_fluentd_systemd`, `config.json` asks `kolla_set_configs` to chown `/var/log/journal`
  recursively to `fluentd` (`roles/fluentd/templates/fluentd.json.j2:30-36`), while the volume is mounted read-only
  (`roles/fluentd/defaults/main.yml:62`). A failed chown is logged and does not stop the start (kolla
  `docker/base/set_configs.py:365-369`) [CODE]; whether fluentd can then read the journal is [NOT AVAILABLE].
- [Kolla images §6](../concepts/kolla-images.md#6-day-2-consequences), item 9: a changed `rabbitmq_cluster_cookie`
  recreates the brokers but their cookie file keeps the old value, while `kolla_toolbox` gets the new one
  [CODE; consequences NOT AVAILABLE].

## Service card

The rows of the card are explained in [How to read a service card](index.md#how-to-read-a-service-card).

<!-- BEGIN GENERATED: tools/service_cards.py common cron fluentd -->

### Log volume and kolla-toolbox — role `common`

| Item | Value |
|---|---|
| Play | site.yml:87 |
| Tags | common |
| Play host patterns | kolla-logs, kolla-toolbox |
| Node types in play (example inventory) | compute, control, monitoring, network, storage |
| Node types running its containers | compute, control, monitoring, network, storage |
| Containers | `kolla_toolbox` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | config → check-containers → bootstrap → flush handlers |
| Task files | bootstrap.yml, check-containers.yml, check.yml, config.yml, config_validate.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, main.yml, precheck.yml, pull.yml, reconfigure.yml, stop.yml, upgrade.yml |
| Templates | `admin-openrc-system.sh.j2`, `admin-openrc.sh.j2`, `clouds.yaml.j2`, `erl_inetrc.j2`, `kolla-toolbox.json.j2`, `public-openrc-system.sh.j2`, `public-openrc.sh.j2`, `rabbitmq-env.conf.j2`, `rabbitmq-erlang.cookie.j2` |
| Handlers (definition order) | Restart kolla-toolbox container; Initializing toolbox container using normal user |
| Key variables | `kolla_toolbox_image_full`, `kolla_toolbox_extra_volumes` |
| Role dependencies | none |

### Cron and logrotate — role `cron`

| Item | Value |
|---|---|
| Play | site.yml:102 |
| Tags | cron |
| Play host patterns | cron |
| Node types in play (example inventory) | compute, control, monitoring, network, storage |
| Node types running its containers | compute, control, monitoring, network, storage |
| Containers | `cron` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | config → check-containers → bootstrap → flush handlers |
| Task files | bootstrap.yml, check-containers.yml, check.yml, config.yml, config_validate.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, main.yml, precheck.yml, pull.yml, reconfigure.yml, stop.yml, upgrade.yml |
| Templates | `cron-logrotate-ansible.conf.j2`, `cron-logrotate-aodh.conf.j2`, `cron-logrotate-barbican.conf.j2`, `cron-logrotate-blazar.conf.j2`, `cron-logrotate-ceilometer.conf.j2`, `cron-logrotate-cinder.conf.j2`, `cron-logrotate-cloudkitty.conf.j2`, `cron-logrotate-collectd.conf.j2`, `cron-logrotate-cyborg.conf.j2`, `cron-logrotate-designate.conf.j2`, `cron-logrotate-etcd.conf.j2`, `cron-logrotate-fluentd.conf.j2`, `cron-logrotate-glance-tls-proxy.conf.j2`, `cron-logrotate-glance.conf.j2`, `cron-logrotate-global.conf.j2`, `cron-logrotate-gnocchi.conf.j2`, `cron-logrotate-grafana.conf.j2`, `cron-logrotate-hacluster.conf.j2`, `cron-logrotate-haproxy.conf.j2`, `cron-logrotate-heat.conf.j2`, `cron-logrotate-horizon.conf.j2`, `cron-logrotate-influxdb.conf.j2`, `cron-logrotate-ironic.conf.j2`, `cron-logrotate-keystone.conf.j2`, `cron-logrotate-kuryr.conf.j2` … (+25) |
| Handlers (definition order) | Restart cron container |
| Key variables | `cron_logrotate_*`, `enable_* (all, via logrotate)` |
| Role dependencies | none |

### Fluentd — role `fluentd`

| Item | Value |
|---|---|
| Play | site.yml:116 |
| Tags | fluentd |
| Play host patterns | fluentd |
| Node types in play (example inventory) | compute, control, monitoring, network, storage |
| Node types running its containers | compute, control, monitoring, network, storage |
| Containers | `fluentd` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | config → check-containers → bootstrap → flush handlers |
| Task files | bootstrap.yml, check-containers.yml, check.yml, config.yml, config_validate.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, main.yml, precheck.yml, pull.yml, reconfigure.yml, stop.yml, upgrade.yml |
| Templates | `conf/filter/00-record_transformer.conf.j2`, `conf/filter/01-rewrite.conf.j2`, `conf/filter/02-parser.conf.j2`, `conf/format/apache_access.conf.j2`, `conf/format/wsgi_access.conf.j2`, `conf/input/00-global.conf.j2`, `conf/input/01-syslog.conf.j2`, `conf/input/02-mariadb.conf.j2`, `conf/input/03-rabbitmq.conf.j2`, `conf/input/04-openstack-wsgi.conf.j2`, `conf/input/05-libvirt.conf.j2`, `conf/input/08-prometheus.conf.j2`, `conf/input/10-openvswitch.conf.j2`, `conf/input/11-letsencrypt.conf.j2`, `conf/input/12-systemd.conf.j2`, `conf/input/13-uwsgi.conf.j2`, `conf/input/14-valkey.conf.j2`, `conf/output/00-local.conf.j2`, `conf/output/01-es.conf.j2`, `conf/output/03-opensearch.conf.j2`, `fluentd.conf.j2`, `fluentd.json.j2` |
| Handlers (definition order) | Restart fluentd container |
| Key variables | `enable_fluentd`, `fluentd_*`, `enable_opensearch`, `enable_* (all, via inputs)` |
| Role dependencies | none |

<!-- END GENERATED -->

## Related

- [Apply `common` changes (fluentd, cron, kolla_toolbox)](../operations/apply-common-changes.md) — the commands that
  push `common` changes, what restarts and how to verify
- [Chrony](chrony.md) — `-t chrony`, the Ussuri way to push `common` changes; no chrony role or play in 2025.2
- [Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code) — the tag semantics behind `-t common`,
  `-t cron` and `-t fluentd`
- [Repository architecture §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard) —
  the `common_run` guard (gone since 2023.1), the 2025.2 split and the global `fluentd` and `cron` configs
- [Findings F16](../reference/findings.md#f16) — the first 2025.1 check of a container whose unit 2024.1 wrote
- [Why a small change creates a large workload](../risk/small-change-large-workload.md) — `enable_<new service>: yes`
  changes fluentd/logrotate on every host
- [Components](index.md) — the other component pages
