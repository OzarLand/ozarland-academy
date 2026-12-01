---
title: Glance
description: Where the 2026.2 study covers Glance (role glance), from the file-backend outage risk and the Swift store removal to per-backend Ceph users and open points.
tags: [glance, reconfigure, one-shot, inventory, risk, dependencies, bugs, unknowns]
---

# Glance

This page is the starting point for Glance, the `glance` role: the container `glance_api`
(`roles/glance/defaults/main.yml:2-42`; the `glance_tls_proxy` container of 2025.1 is gone), on the control nodes of the example
inventory (`inventory/multinode:86-87`, `inventory/multinode:203-204`), selected by the tag `glance`
(`site.yml:564-575`). With the file backend on the default named volume (`glance_file_datadir_volume: "glance"`), only
the first host of `glance-api` runs glance (`glance_api_hosts`, `group_vars/all/glance.yml:9`, `group_vars/all/glance.yml:13`,
`group_vars/all/glance.yml:17`; the role's `host_in_groups` still takes precedence over `group`,
`roles/glance/defaults/main.yml:6`, `kolla_ansible/filters.py:76-100`; [Component dependencies
§3](dependencies.md#3-control-plane-services)), and any restart is then a full Image API outage
([R20](../risk/risk-register.md#r20)).

**Changed in 2026.2** [CODE]:

- **Privileged with `/dev` for more backends:** `glance_api_privileged` is true with Cinder and the iSCSI, Ceph or
  VAST backend, and now also mounts `/dev` (`roles/glance/defaults/main.yml:10`, `:184`, `:242-247`); with Ceph,
  2026.1 gave the privilege without `/dev`, so such a cloud sees `glance_api` recreated.
- **No `glance_tls_proxy` clean-up any more:** the removal at `upgrade` and `stop` is gone (below).
- **Volumes and logs:** `/etc/localtime` is no longer mounted and `TZ` is passed ([F35](../reference/findings.md#f35)).

**Since 2026.1** [CODE]:

- **`glance-api` runs under uWSGI, and the TLS proxy container is gone.** The command is
  `uwsgi /etc/glance/glance-api-uwsgi.ini` (`roles/glance/templates/glance-api.json.j2:2`), configured by
  `service-uwsgi-config` with a 64 MB chunked-input limit (`roles/glance/tasks/config.yml:49-70`). With
  `glance_enable_tls_backend`, uWSGI itself serves HTTPS on `api_interface_address:glance_api_listen_port`
  (`roles/service-uwsgi-config/templates/uwsgi.ini.j2:11-14`), where in 2025.1 a `glance_tls_proxy` HAProxy container
  listened and `glance-api` bound to `127.0.0.1`. The HAProxy frontends now point straight at `glance-api`,
  with `ssl verify` on the members when the TLS backend is on (`roles/glance/defaults/main.yml:60-65`).
  In 2026.1 `upgrade.yml` and `stop.yml` removed `glance_tls_proxy`; **in 2026.2 both tasks are gone**
  (`roles/glance/tasks/upgrade.yml:1-8`, `roles/glance/tasks/stop.yml:1-7`), so a proxy container that a cloud still
  carries is no longer removed.
- **Health checks:** the HAProxy backends check `GET /healthcheck` with an expected 200, and the container
  healthcheck calls `/healthcheck`, over HTTPS with the TLS backend (`roles/glance/defaults/main.yml:25-26`, `:39-40`,
  `:145-150`).
- **`[cinder]` section:** with Cinder enabled, `glance-api.conf` gets a `[cinder]` section with
  `cinder_catalog_info = block-storage::internalURL` and the Glance service user
  (`roles/glance/templates/glance-api.conf.j2:135-144`). The `cinder` store is enabled with Cinder, as in 2025.1
  (`roles/glance/defaults/main.yml:204-206`), which then had no `[cinder]` section at all.
- **Removed:** the VMware store (`glance_backend_vmware`, the `[vmware]` section; `group_vars/all/glance.yml:9`,
  `roles/glance/defaults/main.yml:221`).
- **Database:** per-shard root user and TLS to the database (`roles/glance/defaults/main.yml:103-114`, `:250`, `:255`;
  `roles/glance/templates/glance-api.conf.j2:30`).
- **First 2026.1 run:** `glance_api` is recreated (new image and command); on Debian and Ubuntu its volume list loses
  `/etc/timezone` (`roles/glance/defaults/main.yml:177-185`); `glance-api.conf` gets the prefetch of 50
  ([RabbitMQ](rabbitmq.md)).

**Since 2025.1** [CODE]:
- **The Swift store is gone, with no check:** `glance_backend_swift` and the `swift` entry of `glance_backends` are
  removed (`roles/glance/defaults/main.yml:194-206`), with the `[swift]` section, `glance-swift.conf` and its
  `config.json` entry. `glance_backend_file` is now true unless Ceph or S3 is on (VMware too in 2025.1; `group_vars/all/glance.yml:9`) and
  `glance_default_backend` is the first Ceph entry, else `s3`, else `file` (`vmware` first in 2025.1)
  (`roles/glance/defaults/main.yml:221`). No precheck looks at `enable_swift` or at a 2024.1 `glance_backend_swift`
  (no match for `swift` under `roles/glance/`, `roles/prechecks/` or `group_vars/all/`). A cloud whose images were
  in Swift therefore got, on its first 2025.1 run, a Glance whose default store is `file`, on the first `glance-api`
  host only, and with no `swift` store configured ([Swift](swift.md)). What then happens to the images whose
  locations are in Swift is service-side: [NOT AVAILABLE], to be confirmed by the community.
- **Ceph: user and pool per backend:** each entry of `glance_ceph_backends` now carries `cluster` (default
  `ceph_cluster`, `"ceph"`), `pool` and `user` (`roles/glance/defaults/main.yml:208-214`, `group_vars/all/ceph.yml:8`,
  `group_vars/all/ceph.yml:13`, `group_vars/all/ceph.yml:19`); the store section writes `rbd_store_user` and
  `rbd_store_pool` from the entry (`roles/glance/templates/glance-api.conf.j2:63-70`), and the keyring is
  `<cluster>.client.<user>.keyring`, built in the task (`roles/glance/tasks/external_ceph.yml:25-34`). The variable
  `ceph_glance_keyring` is removed: with the defaults the file name is still `ceph.client.glance.keyring`, but an
  override of `ceph_glance_keyring` is no longer read. The Ceph tasks notify nothing any more
  (`roles/glance/tasks/external_ceph.yml:14-34`); a changed `ceph.conf` or keyring restarts `glance_api` through the
  container check (below).
- **`cinder_catalog_info` was gone** from `glance-api.conf` in 2025.1; 2026.1 writes it again in a `[cinder]` section
  (above).
- **Restarts:** the config tasks notify nothing; `check-containers.yml` imports `service-check-containers`, which
  notifies `Restart <service> container` only for the container whose configuration or definition changed, so a change
  of `glance-api.conf` no longer restarted `glance_tls_proxy` ([Tags
  §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code)). The handlers have no `kolla_action != "config"` guard
  any more (`roles/glance/handlers/main.yml:2-16`). New `check.yml` for `kolla-ansible check`
  (`roles/glance/tasks/check.yml:2-4`).
- **No rolling reconfigure or upgrade through the CLI:** `reconfigure` and `upgrade` force `kolla_serial=0`
  ([F19](../reference/findings.md#f19)); a batched reconfigure is `kolla-ansible deploy -t glance -e kolla_serial=N`.
- **First 2025.1 run (done on a 2025.1 cloud):** both containers always mount `/dev/shm` (`roles/glance/defaults/main.yml:182`),
  so both were recreated; `use_queue_manager`, `rabbit_quorum_queue` and
  `rabbit_transient_quorum_queue` are always rendered (`roles/glance/templates/glance-api.conf.j2:102,108,113`;
  [F17](../reference/findings.md#f17)); `www_authenticate_uri` is `keystone_public_url` and
  `memcache_security_strategy` is a variable (`roles/glance/templates/glance-api.conf.j2:37,48`). The HAProxy
  backends add `option httpchk` (two in 2026.1, `roles/glance/defaults/main.yml:25`, `:39`), which a `-t glance` run renders but no
  longer applies by restarting HAProxy ([F18](../reference/findings.md#f18)).
- **Other:** `glance_copy_certs` drives the CA copy into the containers (`roles/glance/defaults/main.yml:261`); image
  names take `docker_image_name_prefix`, through `docker_image_url` in 2026.1 (`roles/glance/defaults/main.yml:137`); the glance-api image adds
  `systemd-udev` (kolla `kolla/docker/glance/glance-api/Dockerfile.j2:12-19`).
- **Still holds from 2024.1 and in 2026.1:** the per-cluster layout under `glance-api/ceph/` and the copy of that directory over
  `/etc/ceph` (`roles/glance/templates/glance-api.json.j2:33-39`); the `merge_configs` copy of `<cluster>.conf`, which
  skips a missing source (`roles/glance/tasks/external_ceph.yml:14-23`); the quoted `default_backend`
  (`roles/glance/templates/glance-api.conf.j2:56`), whose parsing is [NOT AVAILABLE]; the S3 store and its precheck;
  the `[cors]` section
  (`roles/glance/templates/glance-api.conf.j2:146-147`); the upgrade task files.

The lists below say where the study covers how to operate it, its impact, its dependencies and the evidence, what to
check around a run and what stays open; the service card follows them.

## Where to look

### Operate

- **Scenario:** [Reconfigure a single service
  §2](../operations/reconfigure-a-service.md#2-execute-a-service-specific-tag-implicit-effects), [Reconfigure a single
  service §3](../operations/reconfigure-a-service.md#3-sequence-impact-risks-and-verification-of--t-svc-reconfigure)
- **Command:** [Command quick lookup by tag](../operations/command-quick-lookup.md)

### Impact and risk

- **What the tag executes (`glance`):** [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table), row
  `<svc>`; [Tags §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), row
  `<svc>` API service
- **Sequence** [CODE]: `reconfigure` imports `deploy.yml` (`roles/glance/tasks/reconfigure.yml:2-3`), which runs
  registration, config, check-containers, the clone in dev mode, bootstrap, then a flush of the handlers
  (`roles/glance/tasks/deploy.yml:1-20`).
- **Risks:** [R20](../risk/risk-register.md#r20), [R21](../risk/risk-register.md#r21),
  [R8](../risk/risk-register.md#r8), [R24](../risk/risk-register.md#r24)

### Dependencies

- **Dependencies:** [Component dependencies §3](dependencies.md#3-control-plane-services)

### Evidence

- **Fact sheet:** [fact sheet C §1](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#1-glance)
- **Image side:** [Kolla images
  §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run) (row `glance-api`), [Kolla
  images §5](../concepts/kolla-images.md#5-per-image-start-behaviour)
- **Bootstrap one-shots** [CODE]: on deploy and reconfigure, the database and its user are created from the first
  `glance-api` host unless `use_preconfigured_databases` (`roles/glance/tasks/bootstrap.yml:2-38`); then, on
  `glance_api_hosts[0]`, the MariaDB global variable `log_bin_trust_function_creators` is set to 1, one
  `bootstrap_glance` container runs `run_once` with `KOLLA_BOOTSTRAP`, and the variable is set back to 0
  (`roles/glance/tasks/bootstrap_service.yml:2-56`). The container runs `glance-manage db_sync`, then
  `glance-manage db_load_metadefs` (kolla `kolla/docker/glance/glance-api/extend_start.sh:5-9`).
- **Handlers:** [Tags §5](../risk/tags.md#5-role--handler-map-core-services); since 2025.1, a change that concerns
  one container restarts only that container ([Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code)).

### Before and after a run

- [Pre-execution checklist](../operations/pre-execution-checklist.md), step 6 (workload gates): no live migrations,
  resizes, image uploads or volume migrations in flight on the targeted hosts.
- [Tags §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), row `<svc>` API
  service: safe on its own "yes, it is the intended unit; it still runs Keystone registration and DB sync"; batch with
  `deploy -e kolla_serial=N` (`reconfigure` forces `kolla_serial=0`, [F19](../reference/findings.md#f19)); the glance file
  backend has one host ([R20](../risk/risk-register.md#r20)). Prerequisites: MariaDB,
  RabbitMQ, memcached, Keystone (registration), HAProxy VIP. Glance and cinder transfers in progress are SIGKILLed after
  60 s (`docker_graceful_timeout`, `group_vars/all/common.yml:55`; [R24](../risk/risk-register.md#r24)).
- **First run after the upgrade from 2025.1** [CODE]: expect `glance_api` to be recreated (uWSGI, new image), and
  `glance_tls_proxy` to be removed by `upgrade` when the TLS backend is on (Since 2026.1 above). On a cloud that
  used the VMware store, stop before the run: the store is gone and the default backend falls back to `file`.
- [R20](../risk/risk-register.md#r20), precautions for a Glance reconfigure or deploy: avoid during image-heavy
  operations.
- [R21](../risk/risk-register.md#r21), precautions for enabling `glance_backend_ceph` or `glance_backend_s3`
  on a running cloud: set `glance_backend_*` explicitly. Since 2025.1 [CODE]: Swift is no longer one of the flags, and
  **since 2026.1**, VMware neither; `glance_backend_file` is true only when neither ceph nor s3 is
  (`group_vars/all/glance.yml:9`); removing the Swift store is itself a backend switch (above).
- [R22](../risk/risk-register.md#r22), precautions for an inventory reordering, after which glance moves (file backend):
  treat inventory order as configuration; never reorder casually. Still holds: `glance_api_hosts` is then the first
  host of `glance-api` (`group_vars/all/glance.yml:17`) [CODE].
- [fact sheet C §3.8](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#38-operational-notes), item 7:
  enabling `enable_cinder_backend_iscsi`/LVM also flips glance-api to privileged with `/dev`, so glance-api is
  recreated. **Changed in 2026.2:** one variable, `glance_api_privileged`, now sets both: with Cinder enabled and the
  iSCSI, Ceph or the new VAST backend, glance-api is privileged **and** mounts `/dev`
  (`roles/glance/defaults/main.yml:10`, `:184`, `:242-247`). A cloud with `cinder_backend_ceph` therefore sees
  glance-api recreated with `/dev` at the first 2026.2 run (2026.1 made it privileged without `/dev`) [CODE].
- [R8](../risk/risk-register.md#r8), precautions for a HAProxy config change: `--skip-tags haproxy` when you don't
  intend to change frontends; a `-t glance` run renders the frontends without restarting HAProxy
  ([F18](../reference/findings.md#f18)).
- [R24](../risk/risk-register.md#r24), container stop timeout: the stop goes through the container's systemd unit,
  whose `ExecStop` is `/usr/bin/<engine> stop <name> -t <graceful_timeout>`
  (`module_utils/kolla_systemd_worker.py:33`), with `docker_graceful_timeout` 60 s (`group_vars/all/common.yml:55`,
  `group_vars/all/common.yml:67`) ([F3](../reference/findings.md#f3)). Precautions: drain long operations before restarts;
    raise `docker_graceful_timeout` if needed.
- [Reconfigure a single service
  §3](../operations/reconfigure-a-service.md#3-sequence-impact-risks-and-verification-of--t-svc-reconfigure),
  verification of `-t <svc> reconfigure`: before, `kolla-ansible genconfig -t <svc>`, then `kolla_set_configs --check`
  in each `<svc>` container and a diff of `/etc/kolla/haproxy/services.d/<svc>*.cfg` against the previous version;
  after, `openstack endpoint list --service <name>` is unchanged for each Keystone service the role registers (for
  glance an `internal` and a `public` endpoint, `roles/glance/defaults/main.yml:75-76`), the API answers through the
    VIP and the container start times show which hosts restarted; HAProxy no longer restarts on a service tag
  ([F18](../reference/findings.md#f18)).

### Known limits and open points

- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md), row `glance`: global
  `log_bin_trust_function_creators` toggle on every deploy/reconfigure; file backend = single host; backend switches
  silently when another store is enabled. Status: all three still hold in 2026.2 [CODE]
  (`roles/glance/tasks/bootstrap_service.yml:2-18`, `roles/glance/tasks/bootstrap_service.yml:40-56`;
  `group_vars/all/glance.yml:17`; `group_vars/all/glance.yml:9`, `roles/glance/defaults/main.yml:221`), with Ceph, S3 and VMware as the
  flags that turn the file store off; the Swift removal adds a silent switch to `file` for clouds that used Swift.
- [Q12](../troubleshooting/open-questions.md#q12): "Glance backend switch on enabling Swift". Status in 2026.1: no
  longer applies as asked (Kolla Ansible no longer deploys Swift); the reverse question, what Glance does with images
  stored in Swift once its `swift` store is gone, is [NOT AVAILABLE], to be confirmed by the community.
- [What is not known](../troubleshooting/what-is-not-known.md#storage-and-images), row "Glance": the sources do not
  establish whether snapshots in progress fail ([R20](../risk/risk-register.md#r20)); whether existing file-store images
  stay readable, and boots from them still work, after another store is enabled ([R21](../risk/risk-register.md#r21),
  [Q12](../troubleshooting/open-questions.md#q12)).
- [What is not known](../troubleshooting/what-is-not-known.md#upgrades-and-database-migrations): the sources do not
  establish whether `glance-manage db_load_metadefs`, without `--merge`, only adds namespaces that are not yet in the
  DB.
- [What is not known](../troubleshooting/what-is-not-known.md#signals-the-container-runtime-and-image-start-behaviour):
  the sources do not establish the cost of the recursive chown on large trees (the glance store among them).
- Multi-cluster Ceph: what Glance does with several `rbd` stores on different clusters is service-side behaviour that
  the role does not establish: [NOT AVAILABLE].
- [Q14](../troubleshooting/open-questions.md#q14), answered from the source [CODE]: "Glance adds `db_load_metadefs`";
  [Kolla images §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run), row
  `glance-api`: `glance-manage db_load_metadefs` runs on every deploy/reconfigure (kolla
  `kolla/docker/glance/glance-api/extend_start.sh:5-9`; `bootstrap_glance` runs once, on `glance_api_hosts[0]`,
  `roles/glance/tasks/bootstrap_service.yml:20-38`).
- [F3](../reference/findings.md#f3), "`docker_graceful_timeout` and `docker_client_timeout` are ignored": an Ussuri
  finding that still does not hold in 2026.2. The role handlers pass `docker_common_options`
  (`roles/glance/handlers/main.yml:7-9`), which carries `graceful_timeout: "{{ docker_graceful_timeout }}"` (60 s) and
  `client_timeout` (120 s) (`group_vars/all/common.yml:37`, `group_vars/all/common.yml:55`, `group_vars/all/common.yml:58-69`), and the
  container's systemd unit stops it with `<engine> stop <name> -t <graceful_timeout>`
  (`module_utils/kolla_systemd_worker.py:33`). On every restart, a service still running 60 s after SIGTERM is killed
  with its in-flight work (heat-engine, cinder copies, glance uploads); the 10 s value is only the fallback when no
  `graceful_timeout` is passed (`library/kolla_container.py:373`, `module_utils/kolla_docker_worker.py:456-460`)
  [CODE] ([R24](../risk/risk-register.md#r24)).
- [F5](../reference/findings.md#f5), "`reconfigure` = `deploy`": a reconfigure re-runs Keystone registration, DB
  creation/grants and the DB-sync bootstrap containers of most services [CODE].
- [fact sheet C §1.8](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#18-operational-notes),
  "Operational notes", seven items: backend switch via unrelated flags; inventory order matters; restart impact; rolling
  upgrade; the image cache is never pruned (no task or image of 2025.1 runs a glance cache pruner or cleaner: no match
  under `roles/glance/` or kolla `kolla/docker/glance/`); the sanity check (if enabled) creates and deletes an image on every
  deploy/reconfigure; Glance does not touch compute hosts. The image sanity check still does not exist in 2026.2: the new
  `check.yml` only runs the `service-check` role, which looks at the containers (`roles/glance/tasks/check.yml:2-4`),
  `tasks/deploy.yml` has no check step (`roles/glance/tasks/deploy.yml:1-20`), and `kolla_enable_sanity_glance` is not
  defined in `group_vars/all.yml` [CODE].
- **Upgrade paths** [CODE]: `upgrade.yml` runs `rolling_upgrade.yml` when `glance_enable_rolling_upgrade` (default
  `no`, `group_vars/all/glance.yml:14`), else `legacy_upgrade.yml` (`roles/glance/tasks/upgrade.yml:1-8`). The legacy path
  renders the config, checks the containers, runs the `db_sync` bootstrap, then flushes the handlers
  (`roles/glance/tasks/legacy_upgrade.yml:1-12`), so every `glance_api` restarts at once; in 2026.2 `upgrade` always
  runs with `kolla_serial=0` ([F19](../reference/findings.md#f19)). The
  rolling path stops `glance_api` on `glance_api_hosts[0]` after rendering its config, runs the `expand` and `migrate`
  one-shots there (`KOLLA_UPGRADE` with `GLANCE_DB_EXPAND` or `GLANCE_DB_MIGRATE`), renders the config of the other
  hosts, checks the containers and flushes the handlers, then runs `contract`
  (`roles/glance/tasks/rolling_upgrade.yml:6-107`, kolla `kolla/docker/glance/glance-api/extend_start.sh:13-27`).
- [fact sheet C §8](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#8-not-available-list),
  "NOT AVAILABLE list", items 1 to 4: NOT AVAILABLE: whether an existing glance file-store image stays readable after
  `glance_backend_ceph: yes` is applied by reconfigure (and, since 2025.1, what happens to Swift-stored images once the
  store is gone); glance-api start time with a large NFS `glance_file_datadir_volume`; whether the glance cinder store
  works with no `[cinder]` store section. **Since 2026.1** [CODE]: the section is written with Cinder enabled
  (above), so the 2025.1 question is moot; whether the store works with these settings is [NOT AVAILABLE]. Since 2025.1
  [CODE]: the 2024.1 answer "a rolling upgrade with `ANSIBLE_SERIAL=1` runs the contract at the end of batch 1" no
  longer applies through the CLI, since `upgrade` runs every host at once ([F19](../reference/findings.md#f19)); the
  contract container is still `run_once`, delegated to `glance_api_hosts[0]`, after the flush of handlers
  (`roles/glance/tasks/rolling_upgrade.yml:85-86`, `roles/glance/tasks/rolling_upgrade.yml:88-107`).
- [Kolla images §6](../concepts/kolla-images.md#6-day-2-consequences), item 10: recursive chown on data volumes at every
  start: `kolla_set_configs` makes one `chown` per file of the glance image store on every `COPY_ALWAYS` start
  (`roles/glance/templates/glance-api.json.j2:66-70`, `group_vars/all/common.yml:177`) [CODE].

## Service card

The rows of the card are explained on the [Components](index.md#how-to-read-a-service-card) page.

<!-- BEGIN GENERATED: tools/service_cards.py glance -->

| Item | Value |
|---|---|
| Play | site.yml:564 |
| Tags | glance |
| Play host patterns | glance-api |
| Node types in play (example inventory) | control |
| Node types running its containers | control |
| Containers | `glance_api` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | task: Register glance in Keystone → task: Configure glance → task: Check glance containers → task: Clone glance repository (if) → task: Bootstrap glance service → task: Flush handlers |
| Task files | bootstrap.yml, bootstrap_service.yml, check-containers.yml, check.yml, clone.yml, config.yml, config_validate.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, external_ceph.yml, legacy_upgrade.yml, loadbalancer.yml, main.yml, precheck.yml, pull.yml, reconfigure.yml, register.yml, rolling_upgrade.yml, stop.yml, stop_service.yml, upgrade.yml |
| Templates | `glance-api.conf.j2`, `glance-api.json.j2`, `glance-cache.conf.j2` |
| Handlers (definition order) | Restart glance-api container |
| Key variables | `enable_glance`, `glance_backend_*`, `glance_api_hosts`, `glance_enable_rolling_upgrade` |
| Role dependencies | none |

<!-- END GENERATED -->

## Related

- [Reconfigure a single service](../operations/reconfigure-a-service.md) — what `-t <svc> reconfigure` runs for an API
  service such as glance, with the risks and the verification
- [MariaDB/Galera](mariadb.md) — a Glance deploy or reconfigure toggles the global MariaDB variable
  `log_bin_trust_function_creators`
- [Swift](swift.md) — removed in 2025.1; a cloud that used the Swift store falls back to `file`
- [Cinder](cinder.md) — enabling its iSCSI/LVM or Ceph backend flips glance-api to privileged, so glance-api is
  recreated; Cinder has the same per-cluster Ceph layout, with the user per backend in 2026.1
- [Nova](nova.md) — Nova needs Glance for image-backed boots
- [RabbitMQ](rabbitmq.md) — the queue settings, always on in 2026.2, that change `glance-api.conf`
  ([F17](../reference/findings.md#f17))
- [Pre-execution checklist](../operations/pre-execution-checklist.md) — the checks before every production run
- [Components](index.md) — the other component pages
