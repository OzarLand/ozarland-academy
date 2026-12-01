---
title: RabbitMQ
description: "The 2026.2 study of RabbitMQ: quorum and stream queues always on, RabbitMQ 4.2, the monitoring user, prechecks, the version check, membership and upgrade risks."
tags: [rabbitmq, serial, upgrade, inventory, risk, dependencies, bugs, unknowns]
---

# RabbitMQ

This page is the starting point for RabbitMQ, the `rabbitmq` role: one container, `rabbitmq` (the container is named
after `project_name`, `roles/rabbitmq/defaults/main.yml:4`, which the role sets to `rabbitmq`,
`roles/rabbitmq/vars/main.yml:2`), on the control nodes of the example inventory (`inventory/multinode:80-81`). The
role is not applied by a play of `site.yml` itself: `site.yml:521-522` imports `rabbitmq.yml`, whose three plays all carry
the tag `rabbitmq`: apply the role (no `serial`), restart the hosts the handler put in the `rabbitmq_restart` group
(`serial: "33%"`), then post-configuration (`rabbitmq.yml:3-72`) [CODE]. Every play sets `max_fail_percentage`, default
100 (`rabbitmq.yml:8-11,38-41,58-61`), which never stops a play early
([Tags §2.5](../risk/tags.md#25-run_once-with-serial-code)).

**Since 2025.1** [CODE]:
- **Queues:** `om_enable_rabbitmq_high_availability`, `om_enable_rabbitmq_quorum_queues` and
  `om_enable_rabbitmq_transient_quorum_queue` are gone; every service renders `use_queue_manager = true`,
  `rabbit_quorum_queue = true` and `rabbit_transient_quorum_queue = true`, and `rabbit_stream_fanout = true` while
  `om_enable_rabbitmq_stream_fanout` keeps its default `true` (`group_vars/all/common.yml:298`;
  `roles/nova/templates/nova.conf.j2:142-156`) ([F17](../reference/findings.md#f17)).
- **Version:** the default image moved from RabbitMQ 3.13 to 4.0 (kolla 2025.1), and there is no
  `kolla-ansible rabbitmq-upgrade` command any more.
- **Restarts:** no config task notifies; the shared `service-check-containers` role compares the container and
  notifies `Restart rabbitmq container` (`roles/rabbitmq/tasks/check-containers.yml:2-4`); `check.yml` runs the
  `service-check` role of `kolla-ansible check` (`roles/rabbitmq/tasks/check.yml:2-4`).

**Since 2026.1** [CODE]:
- **Version:** kolla builds a single `rabbitmq` image with RabbitMQ 4.2 and Erlang 27; the 2025.1 `rabbitmq-4-1`
  image is gone. The version check reads its allowed jumps from `rabbitmq_allowed_upgrades`
  (`roles/rabbitmq/defaults/main.yml:131-138`).
- **Monitoring user:** `rabbitmq_monitoring_user` defaults to `openstack-monitoring` (`group_vars/all/rabbitmq.yml:8`;
  2025.1 `""`). `definitions.json` now declares that user, with the `monitoring`
  tag and read-only permissions (`roles/rabbitmq/templates/definitions.json.j2:6-13`), and the HAProxy backend of the
  management API checks `GET /api/overview` with its credentials (`roles/rabbitmq/defaults/main.yml:20-30`). Its
  password, `rabbitmq_monitoring_password`, was already in the 2025.1 `passwords.yml` (now
  `etc/kolla/passwords.yml:180`).
- **Stream retention policy:** while `om_enable_rabbitmq_stream_fanout` keeps its default `true`,
  `definitions.json` renders a `stream-retention-policy` for streams (`roles/rabbitmq/templates/definitions.json.j2:14-30`,
  sizes at `roles/rabbitmq/defaults/main.yml:91-102`), and the precheck validates the two values
  (`roles/rabbitmq/tasks/precheck.yml:167-186`).
- **Prefetch:** `om_rabbitmq_qos_prefetch_count` moves from `1` to `50` (`group_vars/all/common.yml:296`;
  commit `4232989db`). It is rendered inside the stream fanout block of the
  `[oslo_messaging_rabbit]` sections (`roles/nova/templates/nova.conf.j2:153-156`), in the same 24 templates of 23
  roles as the quorum options (grep of `roles/*/templates`).
- **TLS:** with `rabbitmq_enable_tls`, the management listener also uses TLS (`roles/rabbitmq/templates/rabbitmq.conf.j2:13-17`)
  and HAProxy talks TLS to it (`roles/rabbitmq/defaults/main.yml:25`); the 2026.1 precheck no longer
  accepted `kolla_tls_backend_cert`/`kolla_tls_backend_key` as the RabbitMQ certificate; 2026.2 accepts them again
  (below).
- **Image and volumes:** the image name is built from `docker_image_url` (`roles/rabbitmq/defaults/main.yml:35`), and
  the volume list no longer mounts `/etc/timezone` on Debian and Ubuntu.
- **Reset:** `rabbitmq-reset-state` falls back to `rabbitmqctl reset` when `force_reset` fails, which the code comment
  ties to Khepri (`roles/rabbitmq/tasks/reset-state.yml:7-15`).

**Changed in 2026.2** [CODE]:
- **Version:** kolla installs **RabbitMQ 4.3** with Erlang 27 (kolla `kolla/docker/rabbitmq/Dockerfile.j2:27-30`,
  `kolla/docker/rabbitmq/apt_preferences_rabbitmq.ubuntu:1-7`). 4.2 → 4.3 is a standard minor step and passes the
  version check (`roles/rabbitmq/tasks/version-check.yml:66-95`); `rabbitmq_allowed_upgrades` was not extended, so a
  cloud still on 4.0 or 4.1 is refused (`roles/rabbitmq/defaults/main.yml:131-138`).
- **TLS certificate:** the precheck accepts `kolla_tls_backend_cert`/`kolla_tls_backend_key` again as the last
  candidates for the RabbitMQ certificate (`roles/rabbitmq/tasks/precheck.yml:81-110`).
- **Restart:** "Waiting for rabbitmq to start" retries `rabbitmqctl wait` up to 10 times, 5 s apart
  (`roles/rabbitmq/tasks/restart_services.yml:44-55`).
- **Volumes and logs:** `/etc/localtime` is no longer mounted (`roles/rabbitmq/defaults/main.yml:53-55`) and `TZ` is
  passed instead, so the first 2026.2 run recreates the container on every node
  ([F35](../reference/findings.md#f35)); `config.json` creates `/var/log/kolla/rabbitmq` (`rabbitmq:kolla`, `2775`)
  and sets `0664` on its `*.log` (`roles/rabbitmq/templates/rabbitmq.json.j2:59-76`).

The service card below summarises these plays. The lists below say where the study covers how to operate it, its
impact, its dependencies and the evidence, what to check around a run and what stays open; the service card follows
them.

## Where to look

### Operate

- **Scenario:** [Change control-plane membership
  §2](../operations/change-control-plane-membership.md#2-change-control-plane-membership-add-or-remove-a-controller)
- **Command:** [Change control-plane membership
  §1.1](../operations/change-control-plane-membership.md#11-remove-or-replace-a-controller), [Command quick lookup by
  tag](../operations/command-quick-lookup.md)
- **RabbitMQ version step** [CODE]: since 2025.1 the CLI has no `rabbitmq-upgrade` command (`pyproject.toml:39-65`). The
  playbook `rabbitmq-upgrade.yml` is still in the 2026.2 tree: it imports `rabbitmq.yml` with `kolla_action: upgrade`
  and the image `rabbitmq-<rabbitmq_version_suffix with dots replaced by hyphens>` (`rabbitmq-upgrade.yml:19-23`;
  `rabbitmq_version_suffix` defaults to `""`, `roles/rabbitmq/defaults/main.yml:118`). **Since 2026.1:** kolla
  builds one RabbitMQ image only, `rabbitmq`, with RabbitMQ 4.3 in 2026.2 (kolla
  `kolla/docker/rabbitmq/Dockerfile.j2:27-30`), so no suffixed image exists for that playbook to use. The normal
  `upgrade` (or `deploy`) of the `rabbitmq` image is the version step: from the 2026.1 image (4.2) the version check
  lets the step to 4.3 pass (below). [NOT AVAILABLE] Whether the cliff CLI can run `rabbitmq-upgrade.yml` some other
  way; the commands of `kolla_ansible/cli/commands.py` each name their playbook.
- **Reset the state:** `kolla-ansible rabbitmq-reset-state` runs `stop_app`, `force_reset` (or `reset` when
  `force_reset` fails, since 2026.1), `start_app` and `await_online_nodes` on every rabbitmq host at once
  (`kolla_ansible/cli/commands.py:451-462`; `roles/rabbitmq/tasks/reset-state.yml:1-24`) [CODE].

### Impact and risk

- **What the tag executes (`rabbitmq`):** [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table) and [Tags
  §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), rows `rabbitmq`
- **Risks:** [R3](../risk/risk-register.md#r3), [R10](../risk/risk-register.md#r10)
- **Quorum, transient quorum and stream fanout always on:** [F17](../reference/findings.md#f17). The
  `[oslo_messaging_rabbit]` section of 24 templates in 23 roles renders `rabbit_quorum_queue = true` (grep of
  `roles/*/templates`; 26 templates in 24 roles in 2025.1, the ironic-inspector and zun templates are gone; e.g.
  `roles/nova/templates/nova.conf.j2:151-157`, `roles/nova-cell/templates/nova.conf.j2:222-228`,
  `roles/neutron/templates/neutron.conf.j2:116-122`) [CODE]. A 2025.1 cloud already renders these options.
  **Since 2026.1:** the same sections render `rabbit_qos_prefetch_count = 50` instead of `1` while stream fanout is
  on (`roles/nova/templates/nova.conf.j2:153-156`, `group_vars/all/common.yml:296`), so the first 2026.1 run that renders
  configs changes the messaging config of those services, computes included, and restarts them. [NOT AVAILABLE] What a
  prefetch of 50 changes for the services' RPC behaviour; to be confirmed by the community.

### Dependencies

- **Dependencies:** [Component dependencies
  §1](dependencies.md#1-the-shared-substrate-what-every-openstack-service-uses), [Component dependencies
  §2](dependencies.md#2-infrastructure-components)
- **Transport URLs:** `rpc_transport_url` and `notify_transport_url` list every host of the `rabbitmq` group one by
  one (`group_vars/all/common.yml:274-277,287-290`); nova-cell builds its own URLs from the same group by default
  (`roles/nova-cell/defaults/main.yml:252,267-282`) [CODE]. Still holds in 2026.2: a change of the `rabbitmq`
  membership changes the `transport_url` of every service that uses them.

### Evidence

- **Fact sheet:** [fact sheet B
  §2](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#2-rabbitmq-ansiblerolesrabbitmq-used-twice)
- **Image side:** [Kolla images
  §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run) (row `rabbitmq`), [Kolla
  images §5](../concepts/kolla-images.md#5-per-image-start-behaviour)
- **Also:** handlers: [Tags §5](../risk/tags.md#5-role--handler-map-core-services). The only handler, "Restart rabbitmq
  container", restarts nothing; it adds the host to the group `rabbitmq_restart` (`roles/rabbitmq/handlers/main.yml:2-4`),
  and the restart play then, when a `rabbitmq` container is listed, drains the node with
  `community.rabbitmq.rabbitmq_upgrade` `drain` if the group has more than one host, or runs `rabbitmqctl stop_app` on a
  single-node broker (since 2025.1), recreates or restarts it and waits with `rabbitmqctl wait --timeout 60`
  (`roles/rabbitmq/tasks/restart_services.yml:2-51`), in `serial: "33%"` batches (`rabbitmq.yml:31-51`) [CODE].

### Before and after a run

- [Pre-execution checklist](../operations/pre-execution-checklist.md), step 3 (batch size): **since 2025.1**,
  `reconfigure` and `upgrade` always pass `kolla_serial=0` ([F19](../reference/findings.md#f19)) and only `deploy -e
  kolla_serial=N` batches; mariadb and rabbitmq ignore it anyway: the RabbitMQ plays set no `serial` except the restart
  play, which has its own `serial: "33%"` (`rabbitmq.yml:3-72`, `:37`) [CODE].
- [Pre-execution checklist](../operations/pre-execution-checklist.md), step 5 (health gates): before the run, check
  RabbitMQ: cluster status, no partitions. Repeat after each batch. **Since 2025.1:** `kolla-ansible check -t rabbitmq`
  fails when the `rabbitmq` container is missing, stopped or `unhealthy` (`roles/rabbitmq/tasks/check.yml:2-4`,
  `roles/service-check/tasks/main.yml:3-40`); it does not look at the cluster itself.
- **`kolla-ansible prechecks`, since 2025.1** ([F17](../reference/findings.md#f17)) [CODE]:
  - The `prechecks` role no longer compares HA and quorum settings; the variables are gone.
  - When a `rabbitmq` container exists, the RabbitMQ precheck lists the queues once and asserts, with no switch, that
    every queue whose name contains neither `reply_` nor `_fanout` is a quorum queue, that `reply_` queues are quorum
    queues, and that `_fanout` queues are streams while stream fanout is on
    (`roles/rabbitmq/tasks/precheck.yml:111-165`). A cloud that still has classic `reply_` or fanout queues (the 2024.1
    defaults) fails the precheck until they are migrated; the message calls the migration manual and
    says it may take several hours (`:125-129`). The `ha-all` assert is gone. The block carries the tag
    `rabbitmq-ha-precheck` (`:109-114`).
  - These checks run only for `kolla_action` `precheck`, set by `kolla-ansible prechecks`
    (`kolla_ansible/cli/commands.py:102-125`; the prechecks play, `site.yml:73-82`; the role entry point includes
    `<kolla_action>.yml`, `roles/rabbitmq/tasks/main.yml:2-4`). `deploy`, `reconfigure` and `upgrade` do not run them.
- [Tags §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), row `rabbitmq`:
  safe on its own "yes on a healthy cluster; membership changes are R3"; prerequisites: no partitions, all nodes
  running.
- [R3](../risk/risk-register.md#r3), precautions for a change of RabbitMQ group membership, password or port: plan as a
  maintenance; batch with `--limit`; verify RabbitMQ cluster health first.
- [R10](../risk/risk-register.md#r10), precautions for a RabbitMQ image change (`upgrade`): maintenance window; watch
  for agent and compute services reported down. Still holds in 2026.2: `upgrade` does not stop every broker; the role
  renders the config, enables all stable feature flags on the running brokers, then checks the containers
  (`roles/rabbitmq/tasks/upgrade.yml:1-15`, `feature-flags.yml:2-5`), and the restart play drains, recreates and waits
  for each node in `serial: "33%"` batches (`rabbitmq.yml:31-51`, `roles/rabbitmq/tasks/restart_services.yml:10-55`)
  [CODE].
- **The version check** [CODE]: `deploy.yml` and `upgrade.yml` import `version-check.yml` first
  (`roles/rabbitmq/tasks/deploy.yml:2-3`, `upgrade.yml:2-3`), and so does `reconfigure` (`reconfigure.yml:2-3`). When a
  `rabbitmq` container exists, once, on the first host of the group (`version-check.yml:2-20`), it reads the running
  version with `rabbitmqctl --version` and the new one from a one-shot `rabbitmq_version_check` container of the
  target image (`:22-47`). **Since 2026.1:** it then splits both into major and minor (`:49-64`) and asserts that
  the step is one minor version within the same major, a jump listed in `rabbitmq_allowed_upgrades`, or no step at all
  (`:66-80`). The list allows 3.13 → 4.0, 4.1 or 4.2 and 4.0 → 4.1 or 4.2 (`roles/rabbitmq/defaults/main.yml:131-138`).
  Otherwise it fails with "Invalid upgrade path detected!" and the allowed jumps for the running version (`:81-95`);
  the 2025.1 message that named the missing `rabbitmq-upgrade` command is gone. The downgrade assert follows
  (`:97-102`). The whole block carries the tag `rabbitmq-version-check` (`:5`), so `--skip-tags rabbitmq-version-check`
  skips it.
- **Consequence for an upgrade from 2026.1** [CODE, from the image pins]: the 2026.1 image pinned RabbitMQ 4.2 and the
  2026.2 image pins 4.3 (kolla `kolla/docker/rabbitmq/apt_preferences_rabbitmq.ubuntu:2`); 4.2 → 4.3 is a standard
  minor step and passes. The list still allows only 3.13 → 4.0, 4.1 or 4.2 and 4.0 → 4.1 or 4.2, so a cloud that
  skipped 2026.1 and still runs 4.0 or 4.1 is refused and must go through 4.2 first. [NOT AVAILABLE] Which RabbitMQ
  version a given cloud runs, and whether the brokers go from 4.2 to 4.3 in one rolling step without trouble; to be
  confirmed by the community.
- **First 2026.2 run after an upgrade from 2026.1** [CODE]: the image changes and the volume list loses
  `/etc/localtime` while `TZ` is added, so every broker goes through the drained restart play in `serial: "33%"`
  batches ([F35](../reference/findings.md#f35)). In 2026.1, the first run also changed `definitions.json` (the
  monitoring user and, with stream fanout on, the retention policy;
  `roles/rabbitmq/templates/definitions.json.j2:6-30`). RabbitMQ reads `definitions.json` through `management.load_definitions`
  (`roles/rabbitmq/templates/rabbitmq.conf.j2:18`); whether the restarted brokers import the new user and policy into
  the existing cluster is [NOT AVAILABLE: RabbitMQ semantics]. If the user is missing, HAProxy's `GET /api/overview`
  check of the management backends fails (`roles/rabbitmq/defaults/main.yml:28-30`) and the management API behind the
  internal VIP is down; AMQP clients connect to the brokers directly (transport URLs above) and are not affected by
  that check [CODE reasoning].

### Known limits and open points

- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md), row `rabbitmq`: the image writes
  `.erlang.cookie` only in the bootstrap container (kolla `kolla/docker/rabbitmq/extend_start.sh:7-18`), which runs
  only when the volume was just created (`roles/rabbitmq/tasks/bootstrap.yml:2-26`); a cookie change recreates the
  brokers (env compare, `roles/rabbitmq/defaults/main.yml:13-16`, `roles/service-check-containers/tasks/main.yml:19`)
  but they keep the old cookie, while `kolla_toolbox` gets the new one. Status: still holds in 2026.2 [CODE];
  consequences [NOT AVAILABLE].
- The data volume is `rabbitmq_datadir_volume` (default `rabbitmq`, `group_vars/all/rabbitmq.yml:13`;
  `roles/rabbitmq/defaults/main.yml:55`), but the bootstrap still creates, and gates on, the volume named after
  `project_name` (`roles/rabbitmq/tasks/bootstrap.yml:2-8,26`). With the default the two are the same volume
  [CODE]. [NOT AVAILABLE] What happens to the cookie when `rabbitmq_datadir_volume` is changed on an existing cloud.
- **Since 2025.1, `ha-all` removal on every run** [CODE]: `remove-ha-all-policy.yml` now runs on every deploy,
  reconfigure and upgrade, with no condition, and clears an `ha-all` policy found on the first rabbitmq host
  (`roles/rabbitmq/tasks/deploy.yml:5-6`, `remove-ha-all-policy.yml:18-32`).
- **The HA tuning variables are dead** [CODE]: `rabbitmq_ha_replica_count`, `rabbitmq_ha_promote_on_shutdown`,
  `rabbitmq_message_ttl_ms` and `rabbitmq_queue_expiry_ms` are still defined (`roles/rabbitmq/defaults/main.yml:68-88`),
  but no template reads them: `definitions.json.j2` renders only the stream retention policy, or `"policies": []`
  when stream fanout is off (`roles/rabbitmq/templates/definitions.json.j2:14-30`).
- [What is not
  known](../troubleshooting/what-is-not-known.md#control-plane-haproxy-mariadb-rabbitmq-keystone-memcached-heat), row
  "RabbitMQ": the sources do not establish whether nova-compute heartbeats are lost and services are reported down
  while brokers are drained and restarted on upgrade ([R10](../risk/risk-register.md#r10)); whether, during a
  one-by-one restart, nova-compute and the agents lose RPC and reconnect by themselves; the consequences of a changed
  Erlang cookie; what oslo.messaging does with existing classic transient queues once transient quorum queues and
  stream fanout are rendered ([F17](../reference/findings.md#f17)). These points are to be confirmed by the community.
- [Q14](../troubleshooting/open-questions.md#q14), answered from the source [CODE]: RabbitMQ writes the Erlang cookie
  only in its bootstrap container (kolla `kolla/docker/rabbitmq/extend_start.sh:7-18`).
- [F6](../reference/findings.md#f6), "Global inputs are rendered into per-host files": `enable_*` flags,
  RabbitMQ/memcached membership, service passwords and the external FQDN end up in compute-side files [CODE].
- [F17](../reference/findings.md#f17), "RabbitMQ quorum queues are on by default": the only choice in 2026.2 [CODE].
- [fact sheet B
  §2.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#28-operationally-notable-behaviour-risks-and-oddities),
  "Operationally notable behaviour, risks and oddities". Checked against 2026.2 [CODE]: reconfigure with a config
  change is a drained restart in `serial: "33%"` batches (`roles/rabbitmq/tasks/reconfigure.yml:2-3`,
  `rabbitmq.yml:31-51`); `upgrade` is not a full outage of the message bus: `roles/rabbitmq/tasks/upgrade.yml:1-15` has
  no cluster-wide stop ([R10](../risk/risk-register.md#r10)); uncontrolled full stop (the brokers come back through the
  same batched restart play; which node starts first is [NOT AVAILABLE], `group_by` order); scaling the rabbitmq group
  changes `transport_url` (the templates of 23 roles reference `rpc_transport_url`, 25 in 2025.1, grep of `roles/*/templates`;
  `group_vars/all/common.yml:274-277,287-290`); password change; the precheck still runs `getent` for every rabbit host on every
  rabbit host, N² lookups (`roles/rabbitmq/tasks/precheck.yml:63-79`).
- [Kolla images §6](../concepts/kolla-images.md#6-day-2-consequences), items 9 and 10: the RabbitMQ cookie is fixed at
  bootstrap [CODE; consequences NOT AVAILABLE]; `kolla_toolbox` gets the new cookie only when the `common` play runs
  (an untagged run or `-t common`; `roles/kolla_toolbox/templates/rabbitmq-erlang.cookie.j2:1`,
  `roles/kolla_toolbox/tasks/config.yml:28-36`, `site.yml:98-111`); recursive chown on data volumes at every start, the
  RabbitMQ mnesia directory among them (`roles/rabbitmq/templates/rabbitmq.json.j2:71-82`) [CODE].

## Service card

The rows of the card are explained in [How to read a service card](index.md#how-to-read-a-service-card).

<!-- BEGIN GENERATED: tools/service_cards.py rabbitmq -->

| Item | Value |
|---|---|
| Play | rabbitmq.yml (`import_playbook` at site.yml:522; 3 plays) |
| Tags | rabbitmq |
| Play host patterns | rabbitmq, rabbitmq_restart |
| Node types in play (example inventory) | control |
| Node types running its containers | – |
| Containers | `rabbitmq` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | task: Import tasks from version-check.yml → task: Include tasks from remove-ha-all-policy.yml → task: Configure rabbitmq → task: Check rabbitmq containers → task: Bootstrap rabbitmq service |
| Task files | bootstrap.yml, check-containers.yml, check.yml, config.yml, config_validate.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, feature-flags.yml, loadbalancer.yml, main.yml, post-deploy.yml, precheck.yml, pull.yml, reconfigure.yml, remove-ha-all-policy.yml, reset-state.yml, restart_services.yml, stop.yml, upgrade.yml, version-check.yml |
| Templates | `advanced.config.j2`, `definitions.json.j2`, `enabled_plugins.j2`, `erl_inetrc.j2`, `rabbitmq-env.conf.j2`, `rabbitmq.conf.j2`, `rabbitmq.json.j2` |
| Handlers (definition order) | Restart rabbitmq container |
| Key variables | `enable_rabbitmq`, `om_rpc_*`, `rabbitmq_*`, `rpc_transport_url` |
| Role dependencies | none |

<!-- END GENERATED -->

## Related

- [Change control-plane membership](../operations/change-control-plane-membership.md) — changing the `rabbitmq`
  membership changes the transport URL everywhere
- [Update container images §4](../operations/update-container-images.md#4-risks) — with a tag change, `deploy` and
  `upgrade` both restart RabbitMQ in batches of 33 %, each node drained first; both run the version check first
- [Component dependencies §1](dependencies.md#1-the-shared-substrate-what-every-openstack-service-uses) — RabbitMQ hosts
  are listed one by one in the configs of the services that use them
- [Common: logs, kolla_toolbox, cron, fluentd](common.md) — `kolla_toolbox` gets the new cookie when
  `rabbitmq_cluster_cookie` changes and the `kolla_toolbox` play runs
- [Technical findings F17](../reference/findings.md#f17) — quorum queues, the only choice in 2026.2
- [Pre-execution checklist](../operations/pre-execution-checklist.md) — the eight checks before every production run
- [Components](index.md) — the other component pages
