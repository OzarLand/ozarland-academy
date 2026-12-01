---
title: Octavia
description: "Where the 2026.2 study covers Octavia (role octavia): the amphora resources it creates, the jobboard on Valkey, the persistence DB and known bugs."
tags: [octavia, upgrade, one-shot, prechecks, dependencies, bugs, unknowns]
---

# Octavia

This page is the starting point for Octavia, the `octavia` role: the containers `octavia_api`,
`octavia_health_manager`, `octavia_housekeeping` and `octavia_worker`, plus `octavia_driver_agent` when
`enable_octavia_driver_agent` (default: only with `neutron_plugin_agent: ovn`, `group_vars/all/octavia.yml:3`)
(`roles/octavia/defaults/main.yml:2-64`), on the control
nodes of the example inventory (`inventory/multinode:151-152`), selected by the tag `octavia` (`site.yml:962-976`).
**Still holds in 2026.2:** with `octavia_auto_configure` (default: true when `amphora` is in `octavia_provider_drivers`,
which it is by default, `group_vars/all/octavia.yml:12`, `roles/octavia/defaults/main.yml:389`), `deploy` and `reconfigure`
create the amphora flavor, SSH keypair, security groups, lb-mgmt network and subnet (and a router for IPv6), run_once
on `octavia-api[0]` (`roles/octavia/tasks/deploy.yml:5-7`, `roles/octavia/tasks/prepare.yml:2-169`) [CODE]. The amphora
image and the four certificate files are still the operator's ([Component dependencies
§3](dependencies.md#3-control-plane-services)). As in 2024.1, the amphora provider also turns on the Octavia
jobboard by default (`group_vars/all/octavia.yml:4`), which needs Valkey (Redis or Valkey in 2025.1, Redis alone in
2024.1), and a second database, `octavia_persistence` [CODE].

**Changed in 2026.2** [CODE]:

- **Volumes and logs:** `/etc/localtime` is no longer mounted and `TZ` is passed instead, so the first 2026.2 run
  recreates the octavia containers ([F35](../reference/findings.md#f35)); the log directory is created through `config.json`
  `directories` and only its `*.log` files get `0664`.
- Nothing else in the `octavia` role changes between 22.2.0 and 23.0.0 (diff of `ansible/roles/octavia`).

**Since 2026.1** [CODE]:

- **Jobboard on Valkey only:** the Redis role and `enable_redis` are gone; with the jobboard on, the `[task_flow]`
  section lists the `valkey` hosts with `valkey_master_password` and `valkey_sentinel_port`
  (`roles/octavia/templates/octavia.conf.j2:175-187`), and the precheck asks for `enable_valkey`
  (`roles/octavia/tasks/precheck.yml:69-75`). `enable_valkey` defaults to `no` (`group_vars/all/valkey.yml:2`), so a
  default Octavia configuration still fails `prechecks` until it is on or `enable_octavia_jobboard: no`. A 2025.1 cloud
  whose jobboard ran on Redis must move it to Valkey before the upgrade; what happens to jobs in flight and to the old
  `redis` containers is [NOT AVAILABLE], to be confirmed by the community. The sentinel name now follows
  `valkey_sentinel_monitor_name` (`roles/octavia/templates/octavia.conf.j2:184`; `kolla` in 2025.1).
- **`octavia-api` runs under uWSGI instead of Apache:** `uwsgi /etc/octavia/octavia-api-uwsgi.ini`
  (`roles/octavia/templates/octavia-api.json.j2:2`), rendered by `service-uwsgi-config` (`roles/octavia/defaults/main.yml:11`,
  `roles/octavia/tasks/config.yml:58-74`). The Apache virtual host `octavia-wsgi.conf` and its override path
  (`/etc/kolla/config/octavia/octavia-wsgi.conf` and the per-host variant) are gone: an override there is no longer
  read. Both HAProxy backends now check `GET /` with an expected 200 (`roles/octavia/defaults/main.yml:21-22`, `:32-33`).
- **Resource tasks authenticate through `clouds.yaml`:** `prepare.yml`, `get_resources_info.yml` and `hm-interface.yml`
  pass `cloud: kolla-octavia-internal` (`roles/octavia/defaults/main.yml:249`), an entry of the toolbox `clouds.yaml`
  with user `octavia` in `octavia_service_auth_project` (`roles/kolla_toolbox/templates/clouds.yaml.j2:46-56`), and
  `octavia_user_auth` now holds only the password (`roles/octavia/defaults/main.yml:308-309`). An override of
  `octavia_user_auth` with another user, project or URL is therefore no longer used; `octavia_service_auth_project`
  moved to `group_vars/all/octavia.yml:36`. The toolbox `clouds.yaml` comes from the `kolla_toolbox` play, not from
  `-t octavia` ([F23](../reference/findings.md#f23)). `[service_auth]` gets explicit credentials and `cafile`
  (`roles/octavia/templates/octavia.conf.j2:47-55`).
- **Database:** per-shard root users and TLS to both databases (`roles/octavia/templates/octavia.conf.j2:41-45`,
  `:186`).
- **First 2026.1 run:** every octavia container is recreated (new images; new API command); `octavia.conf` gets the
  prefetch of 50 ([RabbitMQ](rabbitmq.md)).

**Since 2025.1** [CODE]:
- **Jobboard on Valkey or Redis:** 2025.1 wrote the `valkey` hosts with `enable_valkey`, else the `redis` hosts, and
  the precheck accepted either; Redis is gone in 2026.1 (above).
- **`upgrade` no longer creates the persistence database:** the two persistence tasks added to `upgrade.yml` for the
  2023.2 → 2024.1 path are gone (`roles/octavia/tasks/upgrade.yml:1-12`); `deploy` and `reconfigure` still create it
  (`roles/octavia/tasks/bootstrap.yml:19-34`, `roles/octavia/tasks/bootstrap.yml:57-76`).
- **The OVN driver agent always talks to the OVN SB database directly:** `ovn_sb_connection` in `octavia.conf` is
  `ovn_sb_connection_no_relay` (`roles/octavia/templates/octavia.conf.j2:33`, `group_vars/all/ovn.yml:18-21`), so it does not
  follow the new OVN SB relays ([OVN](ovn.md)).
- **`[neutron] valid_interfaces = internal`** replaces `endpoint_type = internal`
  (`roles/octavia/templates/octavia.conf.j2:168`).
- **Resource tasks use the `openstack.cloud` collection:** `prepare.yml`, `get_resources_info.yml`, `hm-interface.yml`
  and `register.yml` call `openstack.cloud.*` modules instead of the old `os_*` names, and the openrc task's `become`
  follows `octavia_openrc_become` (default `true`).
- **Restarts:** the config tasks notify nothing; `check-containers.yml` imports `service-check-containers`, which
  restarts only the containers whose configuration or definition changed
  ([Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code)); the five handlers have no
  `kolla_action != "config"` guard any more. `check.yml`, empty in 2024.1, runs the `service-check` role
  (`roles/octavia/tasks/check.yml:2-4`).
- **No rolling reconfigure or upgrade through the CLI** ([F19](../reference/findings.md#f19)).
- **First 2025.1 run (done on a 2025.1 cloud):** the queue settings and `use_queue_manager` are always rendered
  (`roles/octavia/templates/octavia.conf.j2:133-147`; [F17](../reference/findings.md#f17)), the containers always
  mount `/dev/shm`, `www_authenticate_uri` is `keystone_public_url` and `memcache_security_strategy` a variable
  (`roles/octavia/templates/octavia.conf.j2:57,63,74`). Every octavia container was restarted or recreated.
- **CLI:** `kolla-ansible prechecks` and `kolla-ansible octavia-certificates --check-expiry <days>` are now Python
  commands (`kolla_ansible/cli/commands.py:102-125`, `kolla_ansible/cli/commands.py:216-247`); they pass the same
  variables as the 2024.1 shell script.

The lists below say where the study covers how to operate it, its impact, its dependencies and the evidence, what to
check around a run and what stays open; the service card follows them.

## Since 2024.1, still in 2026.2

- **The jobboard and its database** [CODE]: `octavia.conf` gets a `[task_flow]` section with
  `persistence_connection` to `octavia_persistence` (`roles/octavia/templates/octavia.conf.j2:175-187`,
  `roles/octavia/defaults/main.yml:87-90`); the backend SSL options are written as `ssl:False`
  (`roles/octavia/templates/octavia.conf.j2:183`, `roles/octavia/templates/octavia.conf.j2:185`). The password
  `octavia_persistence_database_password` is a key of `etc/kolla/passwords.yml:121`. The assert runs only in the
  precheck action: the role includes `<kolla_action>.yml` (`roles/octavia/tasks/main.yml:2-3`) and `prechecks` sets
  `kolla_action=precheck` (`kolla_ansible/cli/commands.py:119-121`); `deploy`, `reconfigure` and `upgrade` render the
  `[task_flow]` section whether or not the Valkey play runs (`site.yml:432-444`). How Octavia behaves when
  the jobboard points at hosts with no Valkey is [NOT AVAILABLE].
- **The bootstrap container also runs `upgrade_persistence`** [CODE]: with `KOLLA_BOOTSTRAP`, the `octavia-api` image
  runs `octavia-db-manage upgrade head` then `octavia-db-manage upgrade_persistence` (kolla
  `kolla/docker/octavia/octavia-api/extend_start.sh:5-9`), on every deploy, reconfigure and upgrade
  (`roles/octavia/tasks/bootstrap_service.yml:2-20`). What `upgrade_persistence` does when the jobboard is off is
  [NOT AVAILABLE].
- **`kolla-ansible octavia-certificates --check-expiry <days>`** [CODE]: it adds
  `-e octavia_certs_check_expiry=yes -e octavia_certs_expiry_limit=<days>` (`kolla_ansible/cli/commands.py:236-241`);
  the `octavia-certificates` role, unchanged since 2024.1, then only reads `server_ca.cert.pem`, `client_ca.cert.pem`
  and `client.cert-and-key.pem` in `/etc/kolla/config/octavia/` and asserts that each one is still valid in `<days>`
  days (`roles/octavia-certificates/tasks/main.yml:10-12`, `roles/octavia-certificates/tasks/check_expiry.yml:2-24`).
  The CA private key `server_ca.key.pem` is not checked. The default validity is 365 days for the client certificate
  and 3650 days for both CAs (`roles/octavia-certificates/defaults/main.yml:22`,
  `roles/octavia-certificates/defaults/main.yml:30`, `roles/octavia-certificates/defaults/main.yml:38`).
- **Notifications** [CODE]: `driver = messagingv2` and `topics = notifications` only with Ceilometer, otherwise
  `driver = noop` (`roles/octavia/templates/octavia.conf.j2:125-129`).

## Where to look

### Operate

No operation page gives a command line for the `octavia` tag, and the tag has no row of its own in [Tags
§3](../risk/tags.md#3-what-a-tag-really-executes-master-table) or in the [Tag index](../risk/tag-index.md). What the
study says about running it is in fact sheet D: the plays the tag selects
([§2.1](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#21-plays)) and the task flow per action
([§2.3](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#23-task-flow)). The certificate expiry
check is the command `kolla-ansible octavia-certificates --check-expiry <days>` (above); it runs on `localhost` only
(`ansible/octavia-certificates.yml:1-5`).

### Dependencies

- **Dependencies:** [Component dependencies §3](dependencies.md#3-control-plane-services)
- **Valkey** [CODE]: with the default jobboard, Octavia's config lists the `valkey` hosts
  (`roles/octavia/templates/octavia.conf.j2:178`), and `prechecks` requires `enable_valkey`
  (`roles/octavia/tasks/precheck.yml:69-75`). In `site.yml` the valkey play comes before the octavia play
  (`site.yml:432`, `site.yml:962-976`).

### Evidence

- **Fact sheet:** [fact sheet D §2](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#2-octavia)
- **Image side:** [Kolla images
  §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run) (row `octavia-api`), [Kolla
  images §5](../concepts/kolla-images.md#5-per-image-start-behaviour)

### Before and after a run

- Before `prechecks`, `deploy` or `upgrade` with the amphora provider, decide on the jobboard: `enable_valkey: yes`
  (deployed by its own play) or `enable_octavia_jobboard: no`; and make sure `passwords.yml`
  has `octavia_persistence_database_password` (see [Since 2024.1](#since-20241-still-in-20261)) [CODE]. Moving an
  existing jobboard from Redis to Valkey, required for 2026.1, changes `octavia.conf` on every octavia host; what
  happens to jobs in flight is [NOT AVAILABLE], to be confirmed by the community.
- [fact sheet D §2.5][sheet-d-25], "OpenStack resources: Kolla creates none": **still not true in 2026.1** with the
  default `octavia_auto_configure`. The role then creates the flavor (`amphora`, 1 vCPU, 1024 MB, 5 GB), the keypair,
  the security groups, `lb-mgmt-net`/`lb-mgmt-subnet` (`10.1.0.0/24` by default) and, for IPv6, `lb-mgmt-router`, and
  `octavia.conf` takes `amp_boot_network_list`, `amp_secgroup_list` and `amp_flavor_id` from what it looked up
  (`roles/octavia/tasks/prepare.yml:2-169`, `roles/octavia/tasks/get_resources_info.yml:2-79`,
  `roles/octavia/tasks/config.yml:2-4`, `roles/octavia/templates/octavia.conf.j2:91-109`,
  `roles/octavia/defaults/main.yml:322-327`, `roles/octavia/defaults/main.yml:372-385`) [CODE]. It does not create the
  amphora image (`amp_image_tag = amphora`, `roles/octavia/templates/octavia.conf.j2:89`,
  `roles/octavia/defaults/main.yml:302`). The certificates come from `kolla-ansible octavia-certificates` or the
  operator; a precheck fails when one of the four files is missing from `/etc/kolla/config/octavia/`
  (`roles/octavia/tasks/precheck.yml:42-56`). With `octavia_auto_configure: no`, the four `amp_*` options are written
  only if the operator defines them (`roles/octavia/templates/octavia.conf.j2:91-103`), with no precheck.
- `octavia_auto_configure` and older upgrades: the comment that says to set it to `no` when upgrading from Ussuri is
  still there (`group_vars/all/octavia.yml:10-11`), although 2026.1 upgrades from 2025.1. With it left at its default,
  `upgrade` runs `config.yml`, whose first step looks up the
  flavor, project, security groups and network by name (`roles/octavia/tasks/upgrade.yml:2-3`,
  `roles/octavia/tasks/config.yml:2-4`, `roles/octavia/tasks/get_resources_info.yml:2-79`) [CODE]; what happens when
  resources created by hand have other names is [NOT AVAILABLE] (the `openstack.cloud` modules are not in these
  sources).
- [fact sheet D §2.6][sheet-d-26], health-manager network requirements: every octavia host (api, worker and housekeeping
  too) must have `octavia_network_interface` with an address, or templating fails
  (`roles/octavia/templates/octavia.conf.j2:80-82`, `group_vars/all/octavia.yml:22`, `group_vars/all/octavia.yml:24`). With the
  default `octavia_network_type: provider` (`group_vars/all/octavia.yml:20`), the interface defaults to `api_interface` and
  Kolla creates nothing on the controllers. With `octavia_network_type: tenant` (and `octavia_auto_configure`), the
  interface defaults to `o-hm0`, and on each health-manager host Kolla creates a Neutron port, adds it to `br-int` with
  `<engine> exec openvswitch_vswitchd ovs-vsctl`, and installs and starts an `octavia-interface` systemd unit
  (`roles/octavia/tasks/config-host.yml:2-7`, `roles/octavia/tasks/hm-interface.yml:2-98`); a precheck rejects
  `tenant` unless `neutron_plugin_agent` is `openvswitch` (`roles/octavia/tasks/precheck.yml:58-67`) [CODE].
- [fact sheet D §2.3](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#23-task-flow):
  `reconfigure` = `deploy`, so the database creation (two databases), the DB sync, keystone registration and, with
  `octavia_auto_configure`, the resource creation re-run; `upgrade` runs neither `register.yml` nor `prepare.yml` nor
  `config-host.yml` (`roles/octavia/tasks/reconfigure.yml:2-3`, `roles/octavia/tasks/deploy.yml:2-26`,
  `roles/octavia/tasks/upgrade.yml:1-12`) [CODE].
- [fact sheet C §4.2][sheet-c-42]: enabling or disabling a service that has a horizon plugin (designate, octavia,
  magnum, …) changes the horizon container environment. For Octavia this is `ENABLE_OCTAVIA`, from
  `enable_horizon_octavia`, which follows `enable_octavia` (`roles/horizon/defaults/main.yml:20`,
  `group_vars/all/horizon.yml:14`); the horizon check compares the environment
  (`roles/service-check-containers/tasks/main.yml:19`, `module_utils/kolla_container_worker.py:105-123`), so the horizon
  container is recreated on the next deploy/reconfigure even if no horizon config changed [CODE].

### Known limits and open points

- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md), row `octavia`: both Ussuri items stay
  gone in 2026.1. `upgrade.yml` has no "Removing octavia user from admin project" task
  (`roles/octavia/tasks/upgrade.yml:1-12`), and amphora resources other than the image are created when
  `octavia_auto_configure` is on (above). Status: [CODE].
- Since 2024.1: the Redis (in 2025.1, Redis or Valkey; in 2026.1, Valkey) requirement of the jobboard is checked only
  by `prechecks`; an `upgrade` or `deploy` run without `prechecks` renders a jobboard configuration whether or not
  Valkey is deployed (`roles/octavia/tasks/precheck.yml:69-75`, `roles/octavia/templates/octavia.conf.j2:175-187`) [CODE]. The effect on
  the Octavia services is [NOT AVAILABLE].
- [fact sheet D §2.6][sheet-d-26]: adding or removing a health-manager host changes octavia.conf on all octavia hosts
  and restarts them (`controller_ip_port_list` loops over `octavia-health-manager`,
  `roles/octavia/templates/octavia.conf.j2:82`) [CODE]. NOT AVAILABLE: whether the controller list is written into an
  amphora at boot, so that existing amphorae keep the old list until failover. Likewise, a change of the `valkey` group
  changes `jobboard_backend_hosts` (`roles/octavia/templates/octavia.conf.j2:178`) and so octavia.conf on all octavia
  hosts [CODE].
- [fact sheet D
  §7](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#7-consolidated-bugs-and-oddities), item
  5, read against 2026.2: `heartbeat_key = insecure` is still hard-coded (`roles/octavia/templates/octavia.conf.j2:81`);
  the amp network, secgroup and flavor are filled in by default (`octavia_auto_configure`) and stay unchecked only with
  it off; the admin-role removal on upgrade is gone; the HM precheck still tests the port on `api_interface_address`
  while the health manager binds `octavia_network_interface_address` (`roles/octavia/tasks/precheck.yml:31-40`,
  `roles/octavia/templates/octavia.conf.j2:80`), which differ only when `octavia_network_interface` is not
  `api_interface` (e.g. `tenant`); the CA private key (`server_ca.key.pem`) is still copied to worker, housekeeping and
  health-manager (`roles/octavia/tasks/config.yml:92-143`) [CODE]. Since 2024.1: the jobboard section writes
  `ssl:False` for both the Redis-protocol backend and the sentinel (`roles/octavia/templates/octavia.conf.j2:183`,
  `roles/octavia/templates/octavia.conf.j2:185`) [CODE].
- [fact sheet D §2.5][sheet-d-25]: if `enable_barbican`, the region and endpoint for the cert manager are set in
  `octavia.conf` (`roles/octavia/templates/octavia.conf.j2:21-25`). NOT AVAILABLE: whether TLS-terminated listeners
  need barbican.
- [fact sheet D §8](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#8-not-available-list):
  NOT AVAILABLE: Octavia amphora behaviour after a change in the health-manager host list.
- [fact sheet D
  §7](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#7-consolidated-bugs-and-oddities), item
  15: Barbican and other bootstraps (octavia, manila, ceilometer, masakari, zun, cyborg) re-run their DB sync container
  on every deploy/reconfigure. For Octavia this now includes `upgrade_persistence` (kolla
  `kolla/docker/octavia/octavia-api/extend_start.sh:5-9`) [CODE].
- [F5](../reference/findings.md#f5), "`reconfigure` = `deploy`": a reconfigure re-runs Keystone registration, DB
  creation/grants and the DB-sync bootstrap containers of most services [CODE].
- [What is not known](../troubleshooting/what-is-not-known.md#in-the-fact-sheets): fact sheet D has its own
  NOT AVAILABLE list, and its §2.3, §2.5 and §2.6 are among the sections that contain NOT AVAILABLE marks.
- [Open questions](../troubleshooting/open-questions.md) and [Findings](../reference/findings.md) have no entry on
  Octavia. What the amphora resources created by `prepare.yml` do when they already exist with other settings (the
  `openstack.cloud` modules run with `state: present`, `roles/octavia/tasks/prepare.yml:13`) is [NOT AVAILABLE]: the modules are
  not in these sources.

## Service card

The rows of the card are explained on the [Components](index.md#how-to-read-a-service-card) page.

<!-- BEGIN GENERATED: tools/service_cards.py octavia -->

| Item | Value |
|---|---|
| Play | site.yml:962 |
| Tags | octavia |
| Play host patterns | octavia-api, octavia-health-manager, octavia-housekeeping, octavia-worker |
| Node types in play (example inventory) | control |
| Node types running its containers | control |
| Containers | `octavia_api`, `octavia_driver_agent`, `octavia_health_manager`, `octavia_housekeeping`, `octavia_worker` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | task: Register octavia in Keystone → task: Include tasks from prepare.yml (if) → task: Import tasks from config-host.yml → task: Configure octavia → task: Check octavia containers → task: Clone octavia repository (if) → task: Bootstrap octavia service → task: Flush handlers |
| Task files | bootstrap.yml, bootstrap_service.yml, check-containers.yml, check.yml, clone.yml, config-host.yml, config.yml, config_validate.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, get_resources_info.yml, hm-interface.yml, loadbalancer.yml, main.yml, openrc.yml, precheck.yml, prepare.yml, pull.yml, reconfigure.yml, register.yml, stop.yml, upgrade.yml |
| Templates | `octavia-api.json.j2`, `octavia-driver-agent.json.j2`, `octavia-health-manager.json.j2`, `octavia-housekeeping.json.j2`, `octavia-interface.service.j2`, `octavia-openrc.sh.j2`, `octavia-ssh-key.j2`, `octavia-worker.json.j2`, `octavia.conf.j2` |
| Handlers (definition order) | Restart octavia-api container; Restart octavia-driver-agent container; Restart octavia-health-manager container; Restart octavia-housekeeping container; Restart octavia-worker container |
| Key variables | `enable_octavia`, `octavia_amp_*`, `octavia_network_interface` |
| Role dependencies | none |

<!-- END GENERATED -->

## Related

- [fact sheet D §2](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#2-octavia) — the per-role
  evidence: plays, services, task flow, config files and handlers, health-manager network requirements
- [Horizon](horizon.md) — octavia is one of the services with a horizon plugin: enabling or disabling it recreates the
  horizon container on the next deploy/reconfigure
- [Barbican](barbican.md) — if `enable_barbican`, `octavia.conf` gets the region and endpoint for the cert manager
- [Component dependencies §3](dependencies.md#3-control-plane-services) — Octavia's config references Nova, Neutron and
  Glance, and Valkey for the jobboard
- [Execution flow §2.2](../concepts/deployment-execution-flow.md#22-openstack-control-plane-deployment-order) — Octavia
  is near the end of the deployment order
- [Kolla images §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run) — what the
  `bootstrap_octavia` container runs, including `upgrade_persistence`
- [Components](index.md) — the other component pages

[sheet-c-42]: ../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#42-horizon_services-ansibleroleshorizondefaultsmainyml2-75
[sheet-d-25]: ../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#25-openstack-resources-kolla-creates-none
[sheet-d-26]: ../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#26-health-manager-network-requirements
