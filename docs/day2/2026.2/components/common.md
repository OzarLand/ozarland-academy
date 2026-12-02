---
title: "Common: logs, kolla_toolbox, cron, fluentd"
description: "Where the 2026.2 study covers logs, kolla_toolbox, cron and fluentd, which replace the common role: their plays and tags, how changes reach hosts, risks."
tags: [fluentd, cron, kolla-toolbox, logs, tags, kolla-set-configs, risk, dependencies, bugs, unknowns]
---

# Common: logs, kolla_toolbox, cron, fluentd

This page is the starting point for the containers that every node of the example inventory runs besides its
services: `fluentd`, `kolla_toolbox` and `cron`, and the `kolla_logs` volume. **Since 2026.1:** the `common` role
is gone. Four roles replace it, each with its own play in `site.yml` [CODE]:

| Play | Hosts | Tags | Lines |
|---|---|---|---|
| `logs` | `kolla_logs` | `common`, `logs` | `site.yml:84-96` |
| `kolla_toolbox` | `kolla_toolbox` | `common`, `kolla_toolbox` | `site.yml:98-111` |
| `cron` | `cron` | `cron` | `site.yml:113-125` |
| `fluentd` | `fluentd` and `&enable_fluentd_True` | `fluentd` | `site.yml:127-140` |

`-t common` therefore reaches the log volume and `kolla_toolbox`, **not** `cron` and `fluentd`; a service tag such as
`-t nova` reaches none of them ([F2](../reference/findings.md#f2)). The four groups are children of `common` in the
shipped inventories, and two were renamed: `kolla-logs` and `kolla-toolbox` became `kolla_logs` and `kolla_toolbox`
(`inventory/multinode:183-193`). No role has a `meta/` directory, so nothing else pulls these roles in. The
`kolla.target` unit, written by the `common` role in 2025.1, is now written by `kolla-ansible bootstrap-servers`
(collection `roles/baremetal/tasks/post-install.yml:47-52`). The lists below say where the study covers how to operate
them, their impact, their dependencies and the evidence, what to check around a run and what stays open; the service
cards follow them.

## Where to look

### Operate

- **Scenario:** [Apply `common` changes (fluentd, cron, kolla_toolbox)](../operations/apply-common-changes.md)
- **Command:** [Apply `common` changes (fluentd, cron, kolla_toolbox)
  §1.1](../operations/apply-common-changes.md#11-apply-common-changes-fluentd-cron-kolla_toolbox):
  **since 2026.1**, `kolla-ansible reconfigure -i multinode -t common,cron,fluentd` to reach all four plays,
  optionally with `--limit`; `-t common` alone no longer updates fluentd or cron

### Impact and risk

- **What the tags execute (`common`, `cron`, `fluentd`):** [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table)
  and [Tags §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), rows
  `common`, `cron` and `fluentd`; why a play tag reaches the included tasks: [Tags
  §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code)
- **Risks:** [R2](../risk/risk-register.md#r2); [R25](../risk/risk-register.md#r25) applies again in 2026.2, for cron
  and fluentd

### Dependencies

- **Dependencies:** [Component dependencies
  §1](dependencies.md#1-the-shared-substrate-what-every-openstack-service-uses), [Component dependencies
  §2](dependencies.md#2-infrastructure-components) (row "Fluentd"), [Component dependencies
  §5](dependencies.md#5-compute-node-dependency-summary)
- **Image registry:** since 2025.1 the config step no longer touches the image, so `genconfig` and the config tasks
  need no registry access; the image is pulled by `pull`, or by the container creation of `deploy` [CODE].
- **`kolla_toolbox` and every other role, since 2026.1:** the `kolla_toolbox` module runs `ansible-runner` inside this
  container and fails when the running container has none; only the 2026.1 image has it (kolla
  `kolla/docker/kolla-toolbox/Dockerfile.j2:87-88`, `library/kolla_toolbox.py:385-392`). Keystone registration, the OVS
  post-config items and the Nova hypervisor list depend on it ([F23](../reference/findings.md#f23)). The toolbox also
  gets a `clouds.yaml` with the clouds `kolla-admin-internal` and `kolla-admin-system-internal`
  (`roles/kolla_toolbox/tasks/config.yml:76-83`, `roles/kolla_toolbox/templates/clouds.yaml.j2:1-57`).
- **CA certificates, since 2025.1:** with `kolla_copy_ca_into_containers`, the `config.json` of all three containers
  copies `/etc/kolla/<container>/ca-certificates` into `/var/lib/kolla/share/ca-certificates`
  (`roles/cron/templates/cron.json.j2:10-16`, `roles/fluentd/templates/fluentd.json.j2:9-15`,
  `roles/kolla_toolbox/templates/kolla-toolbox.json.j2:33-39`), which the container's start script installs ([Kolla
  images §2.4](../concepts/kolla-images.md#24-kolla_copy_cacerts-and-kolla_httpd_setup)) [CODE].

### Evidence

- **Fact sheet:** – (see [Repository architecture
  §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard), which describes the split)
- **Image side:** [Kolla images §5](../concepts/kolla-images.md#5-per-image-start-behaviour) (rows `fluentd`, `cron`,
  `kolla-toolbox`)
- **Also:** [Apply `common` changes (fluentd, cron, kolla_toolbox)](../operations/apply-common-changes.md); handlers:
  [Tags §5](../risk/tags.md#5-role--handler-map-core-services)

### What since 2026.1

Read in the 22.2.0 sources for the 2026.1 study and compared with 2025.1 [CODE]; the 2026.2 changes are in the section above:

| Item | 2026.1 | Evidence |
|---|---|---|
| Roles and plays | `common` split into `logs`, `kolla_toolbox`, `cron` and `fluentd`, one play each; `cron` and `fluentd` are not tagged `common` | `site.yml:84-140` |
| Inventory groups | `kolla-logs` and `kolla-toolbox` renamed `kolla_logs` and `kolla_toolbox`; no precheck looks for them, so a 2025.1 inventory leaves the two plays without hosts ([Q24](../troubleshooting/open-questions.md#q24)) | `inventory/multinode:183-193` |
| `logs` role | Creates the `kolla_logs` volume and the `/var/log/kolla` link, for `deploy` and `reconfigure` only | `roles/logs/tasks/main.yml:2-17` |
| `kolla_toolbox` image and module | The image ships `ansible-core==2.21.*` and `ansible-runner` (2025.1: 2.18, no runner; 2026.1: 2.20); the module runs `ansible-runner` ([F23](../reference/findings.md#f23)) | kolla `kolla/docker/kolla-toolbox/Dockerfile.j2:87-88`; `library/kolla_toolbox.py:371-435` |
| `clouds.yaml` | New file in the toolbox, used by the `openstack.cloud` modules instead of `openstack_auth` | `roles/kolla_toolbox/tasks/config.yml:76-83` |
| fluentd to OpenSearch | The output lists every host of the `opensearch` group, not the internal VIP; in 22.2.0 this ignores `opensearch_address`, so logs meant for an external cluster go to the `opensearch` group; fixed after the tag (commit `9a49b33`) | `roles/fluentd/templates/conf/output/03-opensearch.conf.j2:1-6` ([Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md)) |
| `/var/log/journal` | Created (`root:systemd-journal`, `2755`) on every Rocky host by the fluentd role (2026.1: CentOS or Rocky; 2025.1: EL10 only, in `common`) | `roles/fluentd/tasks/config.yml:20-27` |
| `kolla.target` | No longer written by these roles: `bootstrap-servers` writes it | collection `roles/baremetal/tasks/post-install.yml:47-52` |
| Octavia jobboard | Needs Valkey (`enable_valkey`), which adds the valkey input and logrotate entry everywhere; Redis is gone | `roles/octavia/tasks/precheck.yml:69-75`; `roles/fluentd/tasks/config.yml:102-103`; `roles/cron/tasks/config.yml:73` |

**Since 2025.1, still true:** the config tasks notify no handler and `service-check-containers` restarts only the
containers that `compare_container` reports changed (`roles/cron/tasks/check-containers.yml:2-4`,
`roles/service-check-containers/tasks/main.yml:4-42`); the fluentd command, file names and user are fixed to `fluentd`
(`roles/fluentd/templates/fluentd.json.j2:2-8`); `logrotate.conf` can be overridden per host or globally
(`roles/cron/tasks/config.yml:28-88`).

### Before and after a run

- [Pre-execution checklist](../operations/pre-execution-checklist.md), step 7 (scope): `-t common` runs the `logs` and
  `kolla_toolbox` plays; `-t cron` and `-t fluentd` run the other two; service tags run none of them (`site.yml:84-140`,
  `roles/cron/tasks/main.yml:2-3`).
- [R2](../risk/risk-register.md#r2), precautions: treat `enable_*` changes as fleet-wide changes for the `cron` and
  `fluentd` plays; roll out with `--limit` batches or `deploy -e kolla_serial=N` (each of the four plays has
  `serial: kolla_serial`, `site.yml:87`, `:102`, `:117`, `:132`; `reconfigure` forces `kolla_serial=0`,
  [F19](../reference/findings.md#f19)).
- [Apply `common` changes (fluentd, cron, kolla_toolbox)
  §4](../operations/apply-common-changes.md#4-sequence-risks-and-verification), verification: before, `genconfig`, then
  `kolla_set_configs --check` in each of `fluentd`, `cron` and `kolla_toolbox`; a 1 in one of them restarts that
  container only ([F1](../reference/findings.md#f1)). **Since 2026.1:** with `-v`, the check task shows why under
  `comparison_failures`. After, `docker ps` shows fresh start times, `docker logs fluentd` has no parse errors and logs
  still reach the configured output.
- [Tags §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), rows `common`,
  `cron`, `fluentd`: config files that can change: `config.json`, `fluentd.conf`, the cron `logrotate.conf` and the
  kolla_toolbox files (`roles/kolla_toolbox/tasks/config.yml:20-83`) [CODE].
- **First 2026.1 run after the upgrade** [CODE]: rename the two inventory groups first. The toolbox must run the 2026.1
  image before any other role uses the module ([F23](../reference/findings.md#f23)); a run without tags does it in
  its second play. `fluentd.conf` changes when OpenSearch is enabled (direct node list), so `fluentd` restarts on every
  host of its play at once unless batched.

### Known limits and open points

- [F2](../reference/findings.md#f2), "`-t common` is a no-op": **holds again in part in 2026.2**. `-t common` runs the
  `logs` and `kolla_toolbox` plays and leaves `cron` and `fluentd` unchanged, with a successful run
  ([Apply `common` changes §2](../operations/apply-common-changes.md#2-the-tag-does-nothing)). A tagged service run
  still does not apply pending changes of these plays.
- [F1](../reference/findings.md#f1), "Loop-notify amplification": still no longer holds for these roles. A change for
  one container restarts that container only (`roles/service-check-containers/tasks/main.yml:34-42`) [CODE].
- [F16](../reference/findings.md#f16): no new unit text in 2026.1; only a container whose unit 2024.1 code wrote is
  still flagged [CODE].
- [Q10](../troubleshooting/open-questions.md#q10) compares Ansible 2.8.20 and 2.9.27; for 2026.1, F1 and F2 are
  settled by the code cited in the items above.
- [F6](../reference/findings.md#f6), "Global inputs are rendered into per-host files": the `enable_*` flags of the
  OpenStack services (`fluentd_input_openstack_services`, `roles/fluentd/defaults/main.yml:76-124`) and the logrotate
  services list (`roles/cron/tasks/config.yml:35-78`) end up in `fluentd.conf` and `logrotate.conf` on every host of
  the two plays [CODE]. Flags worth knowing in 2026.1:
  - `enable_valkey` (default `false`, `group_vars/all/valkey.yml:2`) adds the valkey input to `fluentd.conf` and the
    valkey entry to `logrotate.conf` on every host (`roles/fluentd/tasks/config.yml:102-103`,
    `roles/cron/tasks/config.yml:73`). The Octavia jobboard (on by default with Octavia and the amphora driver,
    `group_vars/all/octavia.yml:4`) now requires Valkey (`roles/octavia/tasks/precheck.yml:69-75`), so enabling
    Octavia changes these files on every host;
  - `enable_letsencrypt` (default `false`, `group_vars/all/letsencrypt.yml:2`) adds the `11-letsencrypt.conf.j2` input
    to `fluentd.conf` on every fluentd host (`roles/fluentd/tasks/config.yml:96-97`). `letsencrypt` is still not in the
    logrotate list (`roles/cron/tasks/config.yml:35-78`);
  - `enable_ovn` (`group_vars/all/ovn.yml:2`) adds OVN log inputs to `fluentd.conf`, but only on the hosts of the
    `ovn-controller`, `ovn-nb-db`, `ovn-northd`, `ovn-sb-db` and `ovn-sb-db-relay` groups
    (`roles/fluentd/templates/conf/input/10-openvswitch.conf.j2:31-84`).
- [What is not known](../troubleshooting/what-is-not-known.md#running-vms-and-compute-hosts): the sources do not
  establish whether restarts that touch none of the containers the study traces to running VMs (the `common` containers,
  the control-plane services) affect running VMs, APIs or traffic another way.
- [What is not known](../troubleshooting/what-is-not-known.md#signals-the-container-runtime-and-image-start-behaviour),
  row "fluentd": the sources do not establish whether the tail read positions (in `/var/run/fluentd/`, on no volume,
  `roles/fluentd/templates/conf/input/00-global.conf.j2:13`, `roles/fluentd/defaults/main.yml:50-54`) survive a
  config-only restart, and whether they are lost on a recreate.
- Journal input: with `enable_fluentd_systemd`, `config.json` asks `kolla_set_configs` to chown `/var/log/journal`
  recursively to `fluentd` (`roles/fluentd/templates/fluentd.json.j2:44-49`), while the volume is mounted read-only
  (`roles/fluentd/defaults/main.yml:54`). A failed chown is logged and does not stop the start (kolla
  `kolla/docker/base/set_configs.py:441-445`) [CODE]; whether fluentd can then read the journal is [NOT AVAILABLE].
- [Kolla images §6](../concepts/kolla-images.md#6-day-2-consequences), item 9: a changed `rabbitmq_cluster_cookie`
  recreates the brokers but their cookie file keeps the old value, while `kolla_toolbox` gets the new one
  [CODE; consequences NOT AVAILABLE].

## Service card

The rows of the card are explained in [How to read a service card](index.md#how-to-read-a-service-card).

<!-- BEGIN GENERATED: tools/service_cards.py logs kolla_toolbox cron fluentd -->

### Log volume — role `logs`

| Item | Value |
|---|---|
| Play | site.yml:84 |
| Tags | common, logs |
| Play host patterns | kolla_logs |
| Node types in play (example inventory) | compute, control, monitoring, network, storage |
| Node types running its containers | – |
| Containers | – |
| deploy/reconfigure flow (`tasks/deploy.yml`) | – |
| Task files | main.yml |
| Templates |  |
| Handlers (definition order) | – |
| Key variables | `container_engine_volumes_path` |
| Role dependencies | none |

### kolla-toolbox — role `kolla_toolbox`

| Item | Value |
|---|---|
| Play | site.yml:98 |
| Tags | common, kolla_toolbox |
| Play host patterns | kolla_toolbox |
| Node types in play (example inventory) | compute, control, monitoring, network, storage |
| Node types running its containers | compute, control, monitoring, network, storage |
| Containers | `kolla_toolbox` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | task: Configure kolla_toolbox → task: Check kolla_toolbox containers → task: Bootstrap kolla_toolbox service → task: Flush handlers |
| Task files | bootstrap.yml, check-containers.yml, check.yml, config.yml, config_validate.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, main.yml, precheck.yml, pull.yml, reconfigure.yml, stop.yml, upgrade.yml |
| Templates | `clouds.yaml.j2`, `erl_inetrc.j2`, `kolla-toolbox.json.j2`, `rabbitmq-env.conf.j2`, `rabbitmq-erlang.cookie.j2` |
| Handlers (definition order) | Restart kolla-toolbox container; Initializing toolbox container using normal user |
| Key variables | `kolla_toolbox_image_full`, `kolla_toolbox_extra_volumes` |
| Role dependencies | none |

### Cron and logrotate — role `cron`

| Item | Value |
|---|---|
| Play | site.yml:113 |
| Tags | cron |
| Play host patterns | cron |
| Node types in play (example inventory) | compute, control, monitoring, network, storage |
| Node types running its containers | compute, control, monitoring, network, storage |
| Containers | `cron` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | task: Configure cron → task: Check cron containers → task: Bootstrap cron service → task: Flush handlers |
| Task files | bootstrap.yml, check-containers.yml, check.yml, config.yml, config_validate.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, main.yml, precheck.yml, pull.yml, reconfigure.yml, stop.yml, upgrade.yml |
| Templates | `cron-logrotate-ansible.conf.j2`, `cron-logrotate-default.conf.j2`, `cron-logrotate-global.conf.j2`, `cron-logrotate-neutron.conf.j2`, `cron-logrotate-nova-libvirt.conf.j2`, `cron.json.j2` |
| Handlers (definition order) | Restart cron container |
| Key variables | `cron_logrotate_*`, `enable_* (all, via logrotate)` |
| Role dependencies | none |

### Fluentd — role `fluentd`

| Item | Value |
|---|---|
| Play | site.yml:127 |
| Tags | fluentd |
| Play host patterns | fluentd |
| Node types in play (example inventory) | compute, control, monitoring, network, storage |
| Node types running its containers | compute, control, monitoring, network, storage |
| Containers | `fluentd` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | task: Configure fluentd → task: Check fluentd containers → task: Bootstrap fluentd service → task: Flush handlers |
| Task files | bootstrap.yml, check-containers.yml, check.yml, config.yml, config_validate.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, main.yml, precheck.yml, pull.yml, reconfigure.yml, stop.yml, upgrade.yml |
| Templates | `conf/filter/00-record_transformer.conf.j2`, `conf/filter/01-rewrite.conf.j2`, `conf/filter/02-parser.conf.j2`, `conf/input/00-global.conf.j2`, `conf/input/01-syslog.conf.j2`, `conf/input/02-mariadb.conf.j2`, `conf/input/03-rabbitmq.conf.j2`, `conf/input/04-apache.conf.j2`, `conf/input/05-libvirt.conf.j2`, `conf/input/08-prometheus.conf.j2`, `conf/input/10-openvswitch.conf.j2`, `conf/input/11-letsencrypt.conf.j2`, `conf/input/12-systemd.conf.j2`, `conf/input/13-uwsgi.conf.j2`, `conf/input/14-valkey.conf.j2`, `conf/output/00-local.conf.j2`, `conf/output/01-es.conf.j2`, `conf/output/03-opensearch.conf.j2`, `fluentd.conf.j2`, `fluentd.json.j2` |
| Handlers (definition order) | Restart fluentd container |
| Key variables | `enable_fluentd`, `fluentd_*`, `enable_opensearch`, `enable_* (all, via inputs)` |
| Role dependencies | none |

<!-- END GENERATED -->

## Related

- [Apply `common` changes (fluentd, cron, kolla_toolbox)](../operations/apply-common-changes.md) — the commands that
  push `common` changes, what restarts and how to verify
- [Chrony](chrony.md) — `-t chrony`, the Ussuri way to push `common` changes; no chrony role or play in 2026.2
- [Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code) — the tag semantics that make
  `-t common` work in 2026.1
- [Repository architecture §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard) —
  the `common_run` guard (gone since 2023.1) and the global `fluentd` and `cron` configs
- [Findings F16](../reference/findings.md#f16) — the first 2026.1 check of a container whose unit 2024.1 wrote
- [Why a small change creates a large workload](../risk/small-change-large-workload.md) — `enable_<new service>: yes`
  changes fluentd/logrotate on every host
- [Components](index.md) — the other component pages
