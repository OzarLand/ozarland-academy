---
title: Barbican
description: Where the 2026.2 study covers Barbican (role barbican), which has no operation page of its own, from its fact sheet to the fleet-wide effect of enable_barbican.
tags: [barbican, one-shot, risk, dependencies, unknowns]
---

# Barbican

This page is the starting point for Barbican, the `barbican` role: the containers `barbican_api`,
`barbican_keystone_listener` and `barbican_worker` (`roles/barbican/defaults/main.yml:4`,
`roles/barbican/defaults/main.yml:35`, `roles/barbican/defaults/main.yml:43`), on the control nodes of the example
inventory, selected by the tag `barbican` (`site.yml:842-855`; group `barbican` is a child of `control`,
`inventory/multinode:112-113`). Its DB sync (`bootstrap_barbican`, `run_once`,
`roles/barbican/tasks/bootstrap_service.yml:2-20`) runs on every deploy and reconfigure, and `barbican_crypto_key`
comes from `passwords.yml` (`etc/kolla/passwords.yml:46`, rendered as `kek` in
`roles/barbican/templates/barbican.conf.j2:50` with the default `simple_crypto` plugin, `group_vars/all/barbican.yml:8`)
[CODE] ([Component dependencies §3](dependencies.md#3-control-plane-services)).

**Changed in 2026.2** [CODE]:

- **Volumes and logs:** `/etc/localtime` is no longer mounted and `TZ` is passed instead, so the first 2026.2 run
  recreates the barbican containers ([F35](../reference/findings.md#f35)); the log directory is created through `config.json`
  `directories` and only its `*.log` files get `0664`.
- Nothing else in the `barbican` role changes between 22.2.0 and 23.0.0 (diff of `ansible/roles/barbican`).

**Since 2026.1** [CODE]:

- **`barbican-api` no longer runs uWSGI in emperor mode:** the command is `uwsgi /etc/barbican/barbican-api-uwsgi.ini`
  (`roles/barbican/templates/barbican-api.json.j2:2`), rendered by `service-uwsgi-config` with the module
  `barbican.wsgi.api:application` (`roles/barbican/defaults/main.yml:11`, `roles/barbican/tasks/config.yml:36-52`).
  The `vassals/` directory and the role's `barbican-api.ini` are gone, and with them the override path
  `/etc/kolla/config/barbican-api/barbican-api.ini` and its per-host variant, which 2025.1 merged into the vassal file:
  an operator who tuned uWSGI there (processes, timeouts, buffers) loses those settings silently. The TLS backend is
  now served by uWSGI with `barbican_enable_tls_backend` (`roles/barbican/tasks/config.yml:36-52`).
- **Health checks:** both HAProxy backends check `GET /healthcheck` with an expected 200, and the API healthcheck calls
  `/healthcheck` (`roles/barbican/defaults/main.yml:21`, `:32`, `:112`).
- **Database:** TLS to the database (`roles/barbican/defaults/main.yml:230`, `:235`;
  `roles/barbican/templates/barbican.conf.j2:19`).
- **First 2026.1 run:** the three containers are recreated (new images, new API command); on Debian and Ubuntu the
  volume lists lose `/etc/timezone` (`roles/barbican/defaults/main.yml:147-162`); `barbican.conf` gets the prefetch
  of 50 ([RabbitMQ](rabbitmq.md)).

**Since 2025.1** [CODE]:
- **Restarts:** the config tasks notify nothing; `check-containers.yml` imports `service-check-containers`
  (`roles/barbican/tasks/check-containers.yml:2-4`), which restarts only the containers whose configuration or
  definition changed ([Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code)). The handlers have no
  `kolla_action != "config"` guard any more (`roles/barbican/handlers/main.yml:2-42`). New `check.yml`
  (`roles/barbican/tasks/check.yml:2-4`) for `kolla-ansible check`.
- **No rolling reconfigure or upgrade through the CLI** ([F19](../reference/findings.md#f19)); a batched reconfigure
  is `kolla-ansible deploy -t barbican -e kolla_serial=N`.
- **First 2025.1 run (done on a 2025.1 cloud):** the three containers always mount `/dev/shm` (`roles/barbican/defaults/main.yml:151`,
  `roles/barbican/defaults/main.yml:156`, `roles/barbican/defaults/main.yml:161`) and were recreated;
  `use_queue_manager` and the quorum settings are always rendered (`roles/barbican/templates/barbican.conf.j2:87-98`;
  [F17](../reference/findings.md#f17)); `www_authenticate_uri` is `keystone_public_url` and
  `memcache_security_strategy` a variable (`roles/barbican/templates/barbican.conf.j2:62,73`).
- **Other:** both HAProxy backends add `option httpchk` (`GET /healthcheck` in 2026.1), rendered by
  `-t barbican` without restarting HAProxy ([F18](../reference/findings.md#f18)); `barbican_copy_certs`
  (`roles/barbican/defaults/main.yml:235`); the image names take `docker_image_name_prefix`. On the image side, the
  `barbican` user joins the `hsmusers` group too, and uWSGI is no longer installed by `barbican-base` but by
  `openstack-base` (kolla `kolla/docker/barbican/barbican-base/Dockerfile.j2:12`, kolla
  `kolla/docker/openstack-base/Dockerfile.j2:179`); `barbican_api` still ran `uwsgi --emperor` in 2025.1 (since 2026.1,
  above).
- **Still holds from 2024.1 and in 2026.1:** the `[database]` section (`roles/barbican/templates/barbican.conf.j2:18`); `host_href`
  from the public endpoint (`roles/barbican/templates/barbican.conf.j2:10`), so turning the single external frontend on
  changes `barbican.conf`; the deploy and upgrade flows.

The lists below say where the study covers how to operate it, its impact, its dependencies and the evidence, what to
check around a run and what stays open; the service card follows them.

## Where to look

### Operate

No operation page gives a command line for the `barbican` tag, and the tag has no row of its own in [Tags
§3](../risk/tags.md#3-what-a-tag-really-executes-master-table) or in the [Tag index](../risk/tag-index.md). What the
study says about running it is in fact sheet D: the plays the tag selects
([§1.1](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#11-plays-in-siteyml)) and the task flow
per action
([§1.3](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#13-task-flow-per-kolla_action)). In
2025.1 the deploy flow is registration, config, check-containers, clone (dev mode only), bootstrap, then the handlers
(`roles/barbican/tasks/deploy.yml:2-19`); upgrade is config, check-containers, `bootstrap_service.yml`, then the
handlers (`roles/barbican/tasks/upgrade.yml:2-12`) [CODE].

### Dependencies

- **Dependencies:** [Component dependencies §3](dependencies.md#3-control-plane-services)

### Evidence

- **Fact sheet:** [fact sheet D §1](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#1-barbican)
- **Image side:** [Kolla images
  §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run) (row `barbican-api`), [Kolla
  images §5](../concepts/kolla-images.md#5-per-image-start-behaviour)

### Before and after a run

- [Pre-execution checklist](../operations/pre-execution-checklist.md), step 8 (rollback material): previous
  `/etc/kolla/config`, `globals.yml`, `passwords.yml` and inventory under git.
- [fact sheet D
  §1.6](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#16-operationally-notable): the crypto
  KEK lives in `passwords.yml` (`barbican_crypto_key`, `etc/kolla/passwords.yml:46`); this key must be in the
  `passwords.yml` backup.
- [fact sheet D
  §1.3](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#13-task-flow-per-kolla_action):
  `reconfigure` = `deploy` (`roles/barbican/tasks/reconfigure.yml:2-3`), so keystone registration and the DB bootstrap
  container re-run on every reconfigure [CODE].
- [R2](../risk/risk-register.md#r2), precautions for enabling or disabling a service that has a logrotate or fluentd
  input entry (`enable_X` for most OpenStack services, e.g. barbican: `roles/fluentd/defaults/main.yml:79-80` for the
  fluentd input, `roles/cron/tasks/config.yml:38` for logrotate): treat `enable_*` changes as fleet-wide changes;
  roll out with `--limit` batches; apply the logging side deliberately. **Since 2026.1:** `fluentd.conf` and
  `logrotate.conf` now belong to the `fluentd` and `cron` plays, tagged `fluentd` and `cron` only
  (`site.yml:113-140`), so they change on an untagged run, `-t fluentd` or `-t cron`, but neither under `-t barbican`
  nor under `-t common` any more [CODE] ([F2](../reference/findings.md#f2)).
- [Reconfigure Nova §3](../operations/reconfigure-nova.md#3-what-changes-per-type-of-change-code), row
  `enable_barbican: yes` (Barbican not even deployed): `nova.conf` is rewritten everywhere (adds `[barbican]`,
  `roles/nova/templates/nova.conf.j2:205-210`, `roles/nova-cell/templates/nova.conf.j2:270-275`); every nova container that reads `nova.conf`
  restarts, `nova_compute` on every compute, but not `nova_libvirt`, whose files do not include `nova.conf`
  (`roles/nova-cell/templates/nova-libvirt.json.j2:1-128`); `fluentd.conf` and `logrotate.conf` change too, but fluentd and cron
  restart only at the next run of their own plays (`-t fluentd`, `-t cron` or an untagged run), not under `-t nova`
  [CODE]. Cinder renders the same
  section (`roles/cinder/templates/cinder.conf.j2:270-275`).
- [R24](../risk/risk-register.md#r24), container stop timeout: the stop goes through the container's systemd unit,
  whose `ExecStop` is `/usr/bin/<engine> stop <name> -t <graceful_timeout>`
  (`module_utils/kolla_systemd_worker.py:33`), with `docker_graceful_timeout` 60 s (`group_vars/all/common.yml:55`). A unit written by
  2024.1 code that no 2025.1 run replaced still reports drift at the first 2026.1 check ([F16](../reference/findings.md#f16)).

### Known limits and open points

- [What is not known](../troubleshooting/what-is-not-known.md#storage-and-images): the sources do not establish whether
  a `[barbican]` section rendered before Barbican exists has any effect before encrypted volumes are used.
- [Execution flow §2.2](../concepts/deployment-execution-flow.md#22-openstack-control-plane-deployment-order): Barbican
  comes after Nova, Cinder and Glance in the deployment order; with `enable_barbican`, Nova and Cinder render a
  `[barbican]` section, and on a first deploy they start configured with it before Barbican exists [CODE].
- [fact sheet D
  §1.6](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#16-operationally-notable),
  "Operationally notable", four points: the crypto KEK lives in passwords.yml (NOT AVAILABLE: whether losing or changing
  `barbican_crypto_key` makes stored secrets undecryptable); p11_crypto: the library path is not mounted into the
  containers and no task generates the MKEK or HMAC keys (NOT AVAILABLE: what else an HSM setup needs); running
  `kolla-ansible deploy -t barbican` alone does not run the keystone play, so the `barbican_notifications` topic is not
  enabled in keystone.conf (NOT AVAILABLE: whether barbican-keystone-listener then receives project-deletion events);
  copying the policy file uses `become: true`. All four still hold in 2026.2 [CODE]: `etc/kolla/passwords.yml:46`;
  `roles/barbican/templates/barbican.conf.j2:34-46` sets `library_path`, `mkek_label` and `hmac_label`, while `barbican_library_path`
  (`group_vars/all/barbican.yml:9`) appears nowhere else under `ansible/` (no task, no volume); the topic is enabled from the
  keystone role (`roles/keystone/defaults/main.yml:233-234`); `roles/barbican/tasks/config.yml:99-104` copies the
  policy file with `become: true`.
- [fact sheet D
  §7](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#7-consolidated-bugs-and-oddities), item
  15: Barbican and other bootstraps (octavia, manila, ceilometer, masakari, zun, cyborg) re-run their DB sync container
  on every deploy/reconfigure. For Barbican, still holds in 2026.2: `bootstrap_barbican` has no `kolla_action` guard
  (`roles/barbican/tasks/bootstrap_service.yml:2-20`) [CODE].
- [F5](../reference/findings.md#f5), "`reconfigure` = `deploy`": a reconfigure re-runs Keystone registration, DB
  creation/grants and the DB-sync bootstrap containers of most services [CODE].
- [What is not known](../troubleshooting/what-is-not-known.md#in-the-fact-sheets): fact sheet D has its own
  NOT AVAILABLE list, and its §1.6 is among the sections that contain NOT AVAILABLE marks.
- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md), [Open
  questions](../troubleshooting/open-questions.md) and [Findings](../reference/findings.md) have no entry specific to
  Barbican.

## Service card

The rows of the card are explained on the [Components](index.md#how-to-read-a-service-card) page.

<!-- BEGIN GENERATED: tools/service_cards.py barbican -->

| Item | Value |
|---|---|
| Play | site.yml:842 |
| Tags | barbican |
| Play host patterns | barbican-api, barbican-keystone-listener, barbican-worker |
| Node types in play (example inventory) | control |
| Node types running its containers | control |
| Containers | `barbican_api`, `barbican_keystone_listener`, `barbican_worker` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | task: Register barbican in Keystone → task: Configure barbican → task: Check barbican containers → task: Clone barbican repository (if) → task: Bootstrap barbican service → task: Flush handlers |
| Task files | bootstrap.yml, bootstrap_service.yml, check-containers.yml, check.yml, clone.yml, config.yml, config_validate.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, loadbalancer.yml, main.yml, precheck.yml, pull.yml, reconfigure.yml, register.yml, stop.yml, upgrade.yml |
| Templates | `barbican-api.json.j2`, `barbican-keystone-listener.json.j2`, `barbican-worker.json.j2`, `barbican.conf.j2` |
| Handlers (definition order) | Restart barbican-api container; Restart barbican-keystone-listener container; Restart barbican-worker container |
| Key variables | `enable_barbican`, `barbican_crypto_key (passwords.yml)` |
| Role dependencies | none |

<!-- END GENERATED -->

## Related

- [fact sheet D §1](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#1-barbican) — the per-role
  evidence: plays, services, task flow, config files and dependencies
- [Keystone](keystone.md) — `-t barbican` alone does not run the keystone play, so the `barbican_notifications` topic is
  not enabled in keystone.conf
- [Nova](nova.md) — the compute `nova.conf` changes when barbican is enabled
- [Common: logs, kolla_toolbox, cron, fluentd](common.md) — enabling a service such as barbican changes `fluentd.conf` and/or
  `logrotate.conf` on every host of the `fluentd` and `cron` plays, when those plays run
- [RabbitMQ](rabbitmq.md) — the queue settings, always rendered into `barbican.conf` in 2026.1
- [Why a small change creates a large workload](../risk/small-change-large-workload.md) — `enable_<new service>: yes`
  changes fluentd/logrotate on every host and `nova.conf` sections on every compute
- [Components](index.md) — the other component pages
