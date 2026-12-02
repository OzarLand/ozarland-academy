# Change map Victoria → Wallaby (working notes for the Wallaby re-study)

Working document, not a site page. It lists what changed between the two studied trees in the parts of the code that
decide what Day-2 commands do, and which Victoria pages each change touches. Every item below was checked by reading or
diffing the two source trees; it is a map for the re-study, not a substitute for it: each Wallaby page must still
re-read its own statements in the Wallaby sources (CONTRIBUTING.md, "Adding a release").

The study goes forward by one release, from Victoria (Kolla-Ansible 11.x) to Wallaby (Kolla-Ansible 12.x). The 87
release notes added between the two tags were read as pointers only; every item below was checked in the code unless it
says otherwise.

## 0. Sources and conventions

| Source | Wallaby (studied) | Victoria (compared against) |
|---|---|---|
| kolla-ansible | tag `wallaby-eol`, commit `9090418` (2023-06-19), `openstack_release: "wallaby"` (`ansible/group_vars/all.yml:543`) | tag `victoria-eol`, commit `0ea4146` (2022-12-07), `openstack_release: "victoria"` (`group_vars/all.yml:541`) |
| kolla (images) | tag `wallaby-eol`, commit `6c6adfc` (2023-06-21) | tag `victoria-eol`, commit `346ac3e` (2022-11-17) |
| ansible-collection-kolla | does not exist for this release | does not exist for this release |
| Ansible | ansible-base 2.10.17, the last 2.10: `tools/kolla-ansible:58-59` sets `ANSIBLE_VERSION_MIN=2.9` and `ANSIBLE_VERSION_MAX=2.10` | 2.9.27 (Victoria accepted 2.9 only) |

Wallaby is end of life, so the study is pinned to the `-eol` tags, which are the last state of `stable/wallaby`.

Conventions of this file:

- kolla-ansible paths are repository-relative (`ansible/site.yml:107`, `tools/kolla-ansible:270`); kolla paths start
  with `docker/` or `kolla/`; Ansible paths start with `lib/ansible/`. "Wallaby `x:n`" is a Wallaby line, "Victoria
  `x:n`" the old behaviour.
- Labels: [CODE] = read in the code; [NOT AVAILABLE] = the sources do not establish it. Items marked "re-read" are
  pointers for the re-study, not conclusions.
- `diff -r` of the two kolla-ansible trees (excluding `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`): 356 files
  differ or exist on one side only, 34 of them on one side only (mostly the removed and added roles of X7 and X8).

## 1. Cross-cutting changes Victoria → Wallaby

Short IDs (X1…X14) are used in the impact table (§2). The lots add their own items from X15 on.

### X1 — Ansible 2.10 (ansible-base) [CODE]

- `tools/kolla-ansible:58-59` raises `ANSIBLE_VERSION_MAX` from 2.9 to 2.10; `roles/prechecks/vars/main.yml:4-5` says
  `ansible_version_min: '2.9'`, `ansible_version_max: '2.10'`. The studied version becomes ansible-base 2.10.17, the last
  2.10, so every `lib/ansible` citation of Victoria (Ansible 2.9.27) must be re-checked in the 2.10.17 tree.
- ansible-base 2.10 is the first release after the collections split: only the `ansible.builtin` modules stay in
  `lib/ansible/modules/`, and they lose their category directories (`modules/system/systemd.py` becomes
  `modules/systemd.py`, `modules/commands/command.py` becomes `modules/command.py`, and so on). Modules that moved to
  collections (`mysql_user` to `community.mysql`, `docker_prune` to `community.docker`) are no longer in the studied
  Ansible tree: a citation of their source becomes [NOT AVAILABLE] unless another tree settles it.
- The kolla-toolbox image installs `ansible==2.10.*` and the `openvswitch.openvswitch` collection 2.0.0 (kolla
  `docker/kolla-toolbox/Dockerfile.j2:79,91,96`, `requirements.yml`), and its `ansible.cfg` moves to
  `/etc/ansible/ansible.cfg` (`:101`).

### X2 — CLI: `--check`, `--diff`, `chrony-cleanup`, `monasca_cleanup` [CODE]

- `tools/kolla-ansible:270-278` adds `--check`/`-C` and `--diff`/`-D`, passed to `ansible-playbook` as `--check` and
  `--diff`. The read-only tasks of the prechecks and of several roles get `check_mode: false` so that they still run in
  check mode. `kolla_docker` still does not declare check-mode support (no `supports_check_mode` in
  `ansible/library/kolla_docker.py`), so the container tasks are skipped under `--check` (re-read: the pages that say
  `--check` is no substitute keep that conclusion, but the CLI now offers the option).
- New commands `chrony-cleanup` (`tools/kolla-ansible:502-504`, `ansible/chrony-cleanup.yml`) and `monasca_cleanup`
  (`:397-400`).

### X3 — chrony deprecated and off by default [CODE]

- `enable_chrony: "no"` (`group_vars/all.yml:611`, Victoria `yes`); the role prints a deprecation warning
  (`roles/chrony/tasks/main.yml`) and `chrony-cleanup` removes the container on the chrony hosts when `enable_chrony` is
  false (`roles/chrony/tasks/cleanup.yml`).
- `timesync_checks.yml` (run when `enable_chrony` is false, `roles/prechecks/tasks/main.yml:5-7`) now first **fails if a
  `chrony` container is running**, then, unless `prechecks_enable_host_ntp_checks` is false, fails when none of
  chrony, chronyd, ntp, ntpd or systemd-timesyncd is active, and when `timedatectl` does not report a synchronized
  clock. A Victoria cloud that kept the default (chrony container) fails `prechecks` in Wallaby until it either sets
  `enable_chrony: yes` or runs `chrony-cleanup` and installs a host NTP daemon.
- `enable_host_ntp` (bootstrap-servers) is deprecated with a warning (`roles/baremetal/tasks/post-install.yml`).

### X4 — Healthchecks on many more containers [CODE]

Victoria defined healthchecks for glance, heat, horizon, keystone, neutron, nova, nova-cell and placement. Wallaby adds
them for haproxy, memcached, openvswitch (db and vswitchd), rabbitmq (`healthcheck_rabbitmq`, a new kolla script),
keystone-fernet (`fernet-healthcheck.sh`, `fernet-node-sync.sh --check`), nova-spicehtml5proxy, cinder, barbican,
octavia, manila and most other OpenStack roles (34 roles have `*_healthcheck_test` in `defaults/main.yml`). As in
Victoria (F16), `compare_healthcheck` (`ansible/library/kolla_docker.py:603`) makes the first Wallaby run recreate every
container that gains a healthcheck, even with the same image.

### X5 — `kolla_docker`: `cgroupns_mode`, `tmpfs`; nova-libvirt dimensions [CODE]

- New parameters `cgroupns_mode` (Docker API 1.41+, Docker 20.10) and `tmpfs`, with `compare_cgroupns_mode` and
  `compare_tmpfs` in the container comparison (`ansible/library/kolla_docker.py:372-373,428,480`); `kernel_memory` is
  no longer compared on Docker API 1.42+ (`:295`).
- `nova_libvirt` gets `cgroupns_mode: "host"` and a default `memlock` ulimit of 64 MiB
  (`roles/nova-cell/defaults/main.yml:9,236-246`): its dimensions change, so the first Wallaby run recreates
  `nova_libvirt` on every compute (re-read: the pages on nova-libvirt restarts).
- `cinder_volume` gets an optional conversion tmpfs (`cinder_enable_conversion_tmpfs`, default false).

### X6 — Docker host configuration (bootstrap-servers) [CODE]

- `docker_disable_default_iptables_rules: "yes"` by default, and `docker_disable_default_network` and
  `docker_disable_ip_forward` follow it (`group_vars/all.yml:121-123`): `bootstrap-servers` writes `"iptables": false`,
  `"bridge": "none"` and `"ip-forward": false` into `daemon.json` (`roles/baremetal/tasks/post-install.yml:102-133`).
  On a host bootstrapped by Victoria with the old defaults the file changes, and the "Restart docker" task
  (`:251-257`) restarts Docker on every host of the run.
- New `docker_http_proxy`, `docker_https_proxy`, `docker_no_proxy` (systemd drop-in), `docker_apt_package_pin`,
  `docker_yum_package_pin`; the prechecks require Docker 18.09 and docker-py 3.4.1 (`roles/prechecks/vars/main.yml:2-3`).

### X7 — Removed services, endpoints and platforms [CODE]

- Roles `karbor`, `qinling` and `searchlight` removed, with their plays, groups, HAProxy prechecks, logrotate files and
  `enable_*` flags; the monasca grafana and log-transformer parts removed. Nova and Neutron no longer switch
  `notification_format` for Searchlight.
- Cinder v2: the `cinderv2` service and endpoints are gone from `cinder_ks_services`, and `upgrade` deletes the
  `cinderv2` Keystone service (`roles/cinder/tasks/upgrade.yml:39`).
- Hosts: Ubuntu `bionic` dropped and Debian `bullseye` added (`roles/prechecks/vars/main.yml:16`); CentOS Linux refused,
  only CentOS Stream accepted (`roles/prechecks/tasks/host_os_checks.yml:21-35`); the `Check CentOS variant` play and
  the `-centos8s` tag suffix are gone from `site.yml` and `group_vars/all.yml`.
- Kolla drops the `certmonger`, `ec2-api`, `karbor`, `novajoin`, `ptp`, `qinling`, `rsyslog`, `searchlight`, `zaqar`,
  `nova-mksproxy`, `heat-all` and legacy `mariadb` images.

### X8 — New features [CODE]

- `hacluster` role (pacemaker, pacemaker-remote, corosync) for Masakari host monitoring (`site.yml`, groups
  `hacluster` and `hacluster-remote`), `enable_hacluster: "no"`.
- Keystone identity federation (OIDC): `keystone_identity_providers`, `enable_keystone_federation`
  (`group_vars/all.yml:590`), `config-federation-oidc.yml`, `register_identity_providers.yml`, `balance source` on the
  Keystone back ends when enabled, Horizon WebSSO.
- Octavia: `octavia_network_type` (`provider` default, or `tenant` with an `o-hm0` interface on the workers,
  `config-host.yml`, `hm-interface.yml`), `octavia-api` under Apache (`octavia-wsgi.conf.j2`), backend TLS;
  `octavia_auto_configure` moves to `group_vars/all.yml`.
- `kolla_externally_managed_cert` skips the certificate copy and checks; per-host HAProxy service overrides
  (`roles/haproxy-config/tasks/main.yml`); custom `multipath.conf`, `user_friendly_names no`.

### X9 — MariaDB shards [CODE]

- Every MariaDB host belongs to a shard (`mariadb_shard_id`, default 0; `mariadb_shard_group` = `mariadb_shard_0`,
  `group_vars/all.yml:383-389`); `roles/mariadb/tasks/main.yml:2` builds the shard groups with `add_host`, and the
  bootstrap, recovery, lookup and restart logic uses `groups[mariadb_shard_group]` and per-shard dynamic groups
  (`mariadb_shard_0_port_alive_True`, …) instead of `groups['mariadb']`.
- The `haproxy` monitor user is no longer created by a "Bootstrap MariaDB cluster" handler but by `register.yml:18`
  (`mariadb_monitor_user`), on the first host of the shard; the database, backup and monitor users are created on
  `mariadb_backup_host` against `api_interface_address` instead of the VIP, and `wait_for_loadbalancer.yml` is gone
  (`recover_cluster.yml` imports `check.yml`).
- The recovery temp file becomes per shard (`/tmp/kolla_mariadb_recover_inventory_name_<shard>`); `wsrep-notify.sh` is
  deprecated (used only without clustercheck, and not on Debian).

### X10 — RabbitMQ [CODE]

- `om_enable_rabbitmq_high_availability: false` (`group_vars/all.yml:231`): when true, `definitions.json` holds an
  `ha-all` policy that excludes `amq.*`, fanout and reply queues and the services set `amqp_durable_queues = true`; when
  false and `rabbitmq_remove_ha_all_policy` is false (both defaults), the Victoria `ha-all` policy on `.*` is kept.
- Healthcheck `healthcheck_rabbitmq` (X4). The kolla image moves from RabbitMQ 3.8 / Erlang 23 to RabbitMQ 3.9 / Erlang
  25 (kolla `docker/rabbitmq/Dockerfile.j2:23,25`): an image upgrade is a RabbitMQ minor upgrade (re-read: the upgrade
  path in fact sheet B).

### X11 — OVN bootstrap through `kolla_toolbox` [CODE]

`roles/ovn/tasks/bootstrap.yml:2,12` creates `br-int` and sets the `external_ids` of the chassis with the
`openvswitch_bridge` and `openvswitch_db` modules run in `kolla_toolbox`, instead of `docker exec openvswitch_vswitchd
ovs-vsctl`; keys that no longer apply are removed (`state: absent`). `upgrade.yml` no longer imports `bootstrap.yml`.

### X12 — Service configuration changes [CODE]

`[service_user] send_service_user_token = true` in `nova.conf` (nova and nova-cell); `service_token_roles_required =
true` in `cinder.conf` (OSSA-2023-003); `heartbeat_in_pthread`; `[scheduler] max_attempts = 10` for the cell
conductor; `service_type` in the `[keystone_authtoken]` sections; `TimeOut {{ kolla_httpd_timeout }}` (60) and fixed
`display-name` in the Apache WSGI configs (`TimeOut` in nova-api, cinder, placement, heat, keystone and the other
Apache-hosted APIs; `display-name` also in horizon). The first Wallaby
run changes these files and restarts the services that use them.

### X13 — Images [CODE]

`set_configs.py` reads only `/var/lib/kolla/config_files/config.json` (the `KOLLA_CONFIG` and `KOLLA_CONFIG_FILE`
environment variables are gone, kolla `docker/base/set_configs.py:275-290`); Debian base is `bullseye`; the base image
checks the distribution by `PRETTY_NAME`; CentOS images use the Wallaby RDO repositories; `kolla_sanity.py` is gone
from kolla-toolbox.

### X14 — Smaller role changes [CODE, re-read]

`service-precheck` no longer filters on `service.enabled`; Octavia uses `groups[item.value.group]` (strict) instead of
`groups.get(...)`; `horizon_use_keystone_public_url`; the common fluentd output gets `request_timeout` and
`suppress_type_name`; `admin-openrc.sh` quotes its values; `prometheus_openstack_exporter_timeout` 45s.

## 2. Impact on the Victoria pages

69 pages. "Citations" counts the `path:line` citations of the Victoria page. "Flagged" counts the citations that the
mechanical passes could not carry over by line identity (cited lines changed, file gone, ambiguous, unresolved, bare
`:N` tokens whose file the page context does not settle, ranges located only by their end lines), after a second pass
that matched unchanged blocks and resolved relative paths from the page context. "Changes" lists the X items whose
keywords appear at least twice in the page: a pointer for the writer, not a judgement. "Rework": heavy = 15 flagged or
more, or 9 X items or more; medium = 5 flagged or more, or 5 X items or more; light = the rest.

| Page | Citations | Flagged | Changes | Rework |
|---|---|---|---|---|
| `components/barbican.md` | 0 | 0 | X13 | light |
| `components/chrony.md` | 4 | 2 | X3, X12, X13 | light |
| `components/cinder.md` | 0 | 0 | X6, X13 | light |
| `components/common.md` | 1 | 0 | X2, X10, X12, X13 | light |
| `components/dependencies.md` | 37 | 6 | X3, X5, X10, X11, X12, X13, X14 | medium |
| `components/glance.md` | 0 | 0 | X6, X13 | light |
| `components/haproxy-keepalived.md` | 0 | 0 | X3, X6, X7, X12, X14 | medium |
| `components/heat.md` | 0 | 0 | X6, X10, X12 | light |
| `components/horizon.md` | 0 | 0 | X10, X12 | light |
| `components/index.md` | 0 | 0 | X3, X5, X10, X11, X12, X13 | medium |
| `components/iscsi.md` | 0 | 0 | X6 | light |
| `components/keystone.md` | 0 | 0 | X10, X12 | light |
| `components/manila.md` | 0 | 0 |  | light |
| `components/mariadb.md` | 0 | 0 | X9, X10, X12 | light |
| `components/memcached.md` | 0 | 0 | X2, X10, X13 | light |
| `components/neutron.md` | 0 | 0 | X10 | light |
| `components/nova-deep-dive.md` | 96 | 25 | X4, X5, X7, X10, X12, X13 | heavy |
| `components/nova.md` | 0 | 0 | X5, X6, X10 | light |
| `components/octavia.md` | 0 | 0 | X8 | light |
| `components/openvswitch.md` | 0 | 0 | X11 | light |
| `components/ovn.md` | 2 | 1 | X11 | light |
| `components/placement.md` | 0 | 0 |  | light |
| `components/rabbitmq.md` | 0 | 0 | X10, X13 | light |
| `components/swift.md` | 0 | 0 | X2, X13 | light |
| `concepts/compute-scaling-and-performance.md` | 67 | 6 | X1, X2, X3, X5, X6, X10, X13 | medium |
| `concepts/deployment-execution-flow.md` | 44 | 2 | X1, X2, X3, X5, X7, X10, X11, X12, X13, X14 | heavy |
| `concepts/index.md` | 0 | 0 |  | light |
| `concepts/kolla-images.md` | 257 | 23 | X1, X2, X3, X4, X5, X6, X7, X8, X9, X10, X11, X12, X13 | heavy |
| `concepts/repository-architecture.md` | 74 | 13 | X1, X2, X3, X4, X5, X6, X7, X9, X10, X11, X12, X13, X14 | heavy |
| `index.md` | 1 | 1 | X1, X9 | light |
| `operations/add-a-compute-node.md` | 9 | 0 | X1, X6 | light |
| `operations/apply-common-changes.md` | 12 | 0 | X1, X3, X10, X13 | light |
| `operations/change-control-plane-membership.md` | 3 | 0 | X10 | light |
| `operations/command-quick-lookup.md` | 0 | 0 | X3, X10, X13 | light |
| `operations/controlled-batches.md` | 12 | 0 | X1, X2, X3, X10, X13 | medium |
| `operations/database-operations.md` | 0 | 0 | X9, X10 | light |
| `operations/index.md` | 1 | 0 | X1, X2, X3, X6, X9, X13 | medium |
| `operations/pre-execution-checklist.md` | 3 | 0 | X2, X10, X13 | light |
| `operations/predict-a-run.md` | 6 | 1 | X1, X2, X13 | light |
| `operations/reconfigure-a-service.md` | 12 | 2 | X2, X6, X10, X12, X13 | medium |
| `operations/reconfigure-neutron.md` | 13 | 0 | X11 | light |
| `operations/reconfigure-nova.md` | 26 | 2 | X1, X2, X5, X10, X13 | medium |
| `operations/stop-and-destroy.md` | 0 | 0 | X9 | light |
| `operations/update-container-images.md` | 30 | 1 | X3, X4, X10, X12 | light |
| `reference/factsheets/a-infra-lb-ovn.md` | 209 | 23 | X1, X2, X3, X6, X7, X10, X11, X12, X13, X14 | heavy |
| `reference/factsheets/b-mariadb-rabbitmq-keystone.md` | 219 | 135 | X1, X4, X6, X7, X9, X10, X12, X13, X14 | heavy |
| `reference/factsheets/c-glance-placement-cinder-horizon-heat.md` | 228 | 40 | X1, X4, X7, X10, X12, X13, X14 | heavy |
| `reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md` | 340 | 104 | X1, X2, X3, X5, X6, X7, X8, X10, X11, X12, X13, X14 | heavy |
| `reference/factsheets/e-host-bootstrap-ops-playbooks.md` | 219 | 73 | X1, X2, X3, X5, X6, X7, X9, X10, X13, X14 | heavy |
| `reference/factsheets/index.md` | 24 | 1 | X1, X3, X6, X10, X12, X14 | medium |
| `reference/findings.md` | 74 | 6 | X1, X2, X4, X5, X6, X10, X13 | medium |
| `reference/generated-inventory.md` | 0 | 0 | X3, X7, X8, X10, X11, X12, X13, X14 | medium |
| `reference/glossary.md` | 1 | 0 | X2, X13 | light |
| `reference/index.md` | 0 | 0 | X1, X10 | light |
| `reference/listings/index.md` | 0 | 0 | X1 | light |
| `reference/method-and-limits.md` | 2 | 2 | X1, X2, X4, X7, X10, X13 | medium |
| `risk/index.md` | 0 | 0 |  | light |
| `risk/risk-register.md` | 51 | 9 | X1, X3, X5, X6, X9, X10, X12, X13 | medium |
| `risk/small-change-large-workload.md` | 7 | 1 |  | light |
| `risk/tag-index.md` | 0 | 0 | X3, X6, X10, X12, X13 | medium |
| `risk/tags.md` | 99 | 11 | X1, X2, X3, X5, X6, X10, X11, X12, X13, X14 | heavy |
| `start/conventions.md` | 1 | 0 | X1, X9 | light |
| `start/find-it-fast.md` | 0 | 0 | X2, X5, X10, X13 | light |
| `start/learning-journey.md` | 0 | 0 | X2, X10, X13 | light |
| `start/ten-things-to-know.md` | 0 | 0 | X2, X3, X6, X10, X13 | medium |
| `troubleshooting/index.md` | 0 | 1 | X1, X2, X3, X4, X5, X6, X7, X9, X10, X11, X12, X13, X14 | heavy |
| `troubleshooting/known-bugs-and-limitations.md` | 33 | 6 | X1, X2, X6, X10, X12, X13 | medium |
| `troubleshooting/open-questions.md` | 5 | 3 | X1, X2, X5, X6, X10 | medium |
| `troubleshooting/what-is-not-known.md` | 0 | 0 | X2, X5, X6, X7, X10, X11, X12, X13 | medium |

## 3. Suggested lots for the re-study

Same order and same pages as research/2026.1/change-map.md section 3, so each lot can be compared with its Victoria
version.

1. **Lot 1 — Method and foundations:** `reference/method-and-limits.md`, `concepts/repository-architecture.md`
   (X1, X2, X5), `reference/glossary.md`, `start/conventions.md`.
2. **Lot 2 — Regenerated material:** `reference/listings/index.md` and the listings, `reference/generated-inventory.md`,
   component service cards / `components/index.md`, `risk/tag-index.md` (X1, X7, X8).
3. **Lot 3 — Execution model:** `concepts/deployment-execution-flow.md`, `risk/tags.md`,
   `operations/controlled-batches.md`, `concepts/compute-scaling-and-performance.md`, `reference/findings.md`
   (X1, X2, X4, X5).
4. **Lot 4 — Images and start path:** `concepts/kolla-images.md`, `troubleshooting/open-questions.md` (X4, X10, X13).
5. **Lot 5 — Shared infrastructure:** `components/common.md`, `operations/apply-common-changes.md`,
   `components/haproxy-keepalived.md`, `reference/factsheets/a-infra-lb-ovn.md`, `components/openvswitch.md`,
   `components/ovn.md`, `components/chrony.md`, `components/iscsi.md`, `components/memcached.md` (X3, X4, X11).
6. **Lot 6 — Stateful services:** `components/rabbitmq.md`, `components/mariadb.md`, `operations/database-operations.md`,
   `operations/change-control-plane-membership.md`, `components/keystone.md`,
   `reference/factsheets/b-mariadb-rabbitmq-keystone.md` (X4, X8, X9, X10).
7. **Lot 7 — Nova and Neutron:** `components/nova-deep-dive.md`, `components/nova.md`, `operations/reconfigure-nova.md`,
   `components/neutron.md`, `operations/reconfigure-neutron.md`, `operations/add-a-compute-node.md` (X4, X5, X12).
8. **Lot 8 — Other services:** `components/cinder.md`, `glance.md`, `manila.md`, `horizon.md`, `octavia.md`,
   `placement.md`, `heat.md`, `barbican.md`, `swift.md`, `reference/factsheets/c-…md`, `reference/factsheets/d-…md`,
   `reference/factsheets/index.md`, `components/dependencies.md` (X4, X7, X8, X12).
9. **Lot 9 — Host and ops playbooks:** `reference/factsheets/e-host-bootstrap-ops-playbooks.md`,
   `operations/update-container-images.md`, `operations/stop-and-destroy.md`, `operations/predict-a-run.md`,
   `operations/reconfigure-a-service.md`, `operations/pre-execution-checklist.md`, `operations/command-quick-lookup.md`
   (X1, X2, X3, X6).
10. **Lot 10 — Synthesis pages (last):** `risk/risk-register.md`, `risk/small-change-large-workload.md`,
    `troubleshooting/index.md`, `troubleshooting/known-bugs-and-limitations.md`, `troubleshooting/what-is-not-known.md`,
    `start/*.md`, `operations/index.md`, `concepts/index.md`, `components/index.md` (text), `reference/index.md`,
    `risk/index.md`, `index.md`, with the release steps (`docs/day2/wallaby.toml`, `academy.toml`, README).

## 4. To be confirmed by the community

No lab run is planned: these points stay [NOT AVAILABLE] in the pages, to be confirmed by the community. Most need a
cloud installed in Victoria and upgraded to Wallaby. Feedback goes through an
[issue on the repository](https://github.com/OzarLand/ozarland-academy/issues).

| Test | Change | What the code does not settle |
|---|---|---|
| `bootstrap-servers` re-run on Victoria hosts with the Wallaby defaults | X6 | what the Docker restart does to the running containers, and to instance or tenant traffic that relied on the Docker iptables rules or `ip-forward` |
| First Wallaby `deploy` or `upgrade` with the same image tag | X4, X5 | how long each recreated container (HAProxy, RabbitMQ, memcached, Open vSwitch, `nova_libvirt`) is away, and what instances see while `nova_libvirt` is recreated |
| `prechecks` on a cloud that kept the chrony container | X3 | the clock behaviour between `chrony-cleanup` and the start of the host NTP daemon |
| RabbitMQ 3.8 → 3.9 image upgrade | X10 | whether the rolling restart keeps the cluster, and what clients see |
| `om_enable_rabbitmq_high_availability: true` on a running cloud | X10 | how existing non-durable queues and exchanges behave when the services restart with `amqp_durable_queues = true` |
| MariaDB upgrade into the shard layout | X9 | that the dynamic groups and the per-shard users change nothing on a single-shard cloud |
| OVN chassis settings through `kolla_toolbox` | X11 | whether removing a key (`state: absent`) on a chassis changes its datapath |
| Cinder upgrade with `cinderv2` removed | X7 | which clients still call the v2 endpoint |
| `kolla-ansible --check` | X2 | which reports of a check-mode run are reliable, given that `kolla_docker` is skipped |

## 5. Found during the lots

The lots read more of the Wallaby tree than the change map did. What they added, with the page that now holds the
evidence; the pages are the reference, this list is the working record.

| Item | Change | Where it is now |
|---|---|---|
| X15 | In ansible-base 2.10 the modules and filters `docker_prune`, `mysql_user`, `openvswitch_db` and `random_mac` are redirected to `community.*` collections (`lib/ansible/config/ansible_builtin_runtime.yml`), whose sources are not in the trees read: their behaviour is [NOT AVAILABLE] | fact sheet E §7, fact sheets A and C, `components/ovn.md` |
| X16 | `bootstrap-servers`: Docker HTTP(S)/no-proxy lines in the systemd drop-in, apt and yum package pins, `requests`/`urllib3` pins next to the Docker SDK, `apparmor` and `iputils` installed, `iptables` no longer installed with the new default, `enable_host_ntp` deprecated | fact sheet E §1 |
| X17 | Prechecks: Docker ≥ 18.09 and Docker SDK ≥ 3.4.1, CentOS Stream required, Debian bullseye added, Ubuntu bionic dropped; the "Check CentOS variant" play and the `-centos8s` tag suffix are gone, so question H12 of fact sheet E no longer applies | fact sheet E §5, §9, §13 |
| X18 | Octavia: API under Apache, health-manager interface `o-hm0` on a tenant network (`hm-interface.yml`), auto-configuration defaults in `group_vars/all.yml` | fact sheet D §2, `components/octavia.md`, F17 |
| X19 | Masakari host monitor rewritten around the `hacluster` role (`restrict_to_remotes`) | fact sheet D |
| X20 | `multipathd`: first-found override of `multipath.conf`, `user_friendly_names no`; `iscsid` no longer mounts `/sys/fs/cgroup` | fact sheet D, `components/iscsi.md` |
| X21 | `kolla-ansible chrony-cleanup` (new subcommand) and the chrony container check of the prechecks | F20, fact sheet E §11, `operations/command-quick-lookup.md` |

Corrections to the Victoria pages, found while re-reading: the Ubuntu libvirt AppArmor task of `post-install.yml` runs
once per host (it checks the `disable/` symlink), not on every run; the operations index still gave the Ussuri
`-t chrony` command for `common` changes, now `-t common` as on the page it links to; `site.yml` has 44 loadbalancer
includes, 43 of them importing `haproxy-config`, and 36 roles use `service-ks-register`; `admin-openrc.sh` values are
single-quoted in Wallaby.

Findings F18 to F20 and risk R26 come from the lots: F18, the first Wallaby run recreates `nova_libvirt` on every
compute (X5); F19, `bootstrap-servers` rewrites `daemon.json` with the new Docker network defaults and restarts Docker
(X6); F20, chrony is off by default and the prechecks fail while its container runs (X3); R26, the first Wallaby
`bootstrap-servers` on a host bootstrapped by Victoria, rated Critical (F19). No new open question: the new unknowns are
[NOT AVAILABLE] items in the pages and section 4. F2, F11, R5 and R25 keep their Victoria status (no longer hold).
