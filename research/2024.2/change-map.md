# Change map 2024.1 → 2024.2 (working notes for the 2024.2 re-study)

Working document, not a site page. It lists what changed between the two studied trees in the parts of the code that
decide what Day-2 commands do, and which 2024.1 pages each change touches. Every item below was checked by reading or
diffing the two source trees; it is a map for the re-study, not a substitute for it: each 2024.2 page must still
re-read its own statements in the 2024.2 sources (CONTRIBUTING.md, "Adding a release").

The study goes forward by one release, from 2024.1 (Caracal, a SLURP release) to 2024.2 (Dalmatian, a non-SLURP
release). Many of the changes the 2025.1 study found against 2024.1 (`research/2025.1/change-map.md`) already landed in
2024.2: the Python CLI, the fixed `kolla_serial`, ProxySQL by default, the HAProxy TLS profiles, the new Open vSwitch
commands. Others did not (generic `service-check-containers` role, `kolla-ansible check`, Valkey, uWSGI, the removal of
Swift); this map says which. The 47 release notes added between the two tags were read as pointers only.

## 0. Sources and conventions

2024.2 is end of life upstream: the study is pinned to the `2024.2-eol` tag.

| Source | 2024.2 (studied) | 2024.1 (compared against) |
|---|---|---|
| kolla-ansible | tag `2024.2-eol`, commit `e3f40c8` (2026-04-24), 19.x, `openstack_release: "2024.2"` (`ansible/group_vars/all.yml:798`) | tag `2024.1-eom`, commit `890396f` (`openstack_release: "2024.1"`, `group_vars/all.yml:679`) |
| kolla (images) | tag `2024.2-eol`, commit `a77ec9d` (2026-02-12) | tag `2024.1-eom`, commit `ed7a36a` |
| ansible-collection-kolla | tag `2024.2-eol`, commit `73bc3fa` (2026-03-18); kolla-ansible `requirements.yml:5` pins `stable/2024.2` | tag `2024.1-eom`, commit `82a0f5c` |
| ansible-core | 2.17.14, the last 2.17 release: `requirements.txt:14` accepts `ansible-core>=2.16,<2.18`, and the prechecks accept 2.16 to 2.17 (`ansible/roles/prechecks/vars/main.yml:4-5`) | 2.16.20 |

Conventions of this file:

- kolla-ansible paths are repository-relative (`ansible/site.yml:669`, `kolla_ansible/cli/commands.py:20`); kolla paths
  start with `docker/` or `kolla/`; collection paths start with `roles/` and are marked "collection". "2024.2 `x:n`"
  is a 2024.2 line, "2024.1 `x:n`" the old behaviour.
- Labels: [CODE] = read in the code; [NOT AVAILABLE] = the sources do not establish it. Items marked "re-read" are
  pointers for the re-study, not conclusions.
- `diff -r` of the two kolla-ansible trees (without `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`): 342 entries
  (329 files changed, 7 added, 6 removed). After removing the mechanical changes of X4 and X5 (filter instead of
  `when`, image name prefix, dev-mode volumes), about 2,100 changed lines remain. kolla: 56 entries. Collection: 27.

## 1. Cross-cutting changes 2024.1 → 2024.2

Short IDs (X1…X19) are used in the impact table (§2). The lots add their own items from X20 on.

### X1 — CLI rewritten in Python (cliff); `tools/kolla-ansible` is gone [CODE]

- **No longer holds:** "the CLI is the Bash script `tools/kolla-ansible`" (2024.1 `setup.cfg:43-44`, `scripts =`). In
  2024.2 the file does not exist; `kolla-ansible` is a console script (`setup.cfg:47`,
  `kolla-ansible = kolla_ansible.cmd.kolla_ansible:main`) built on `cliff` (`requirements.txt:26-27`;
  `kolla_ansible/cmd/kolla_ansible.py:15-30`). Each sub-command is a class in `kolla_ansible/cli/commands.py`,
  registered under `kolla_ansible.cli` (`setup.cfg:49-73`). 138 citations of `tools/kolla-ansible` in the 2024.1 pages
  have no target any more (§2).
- `kolla_ansible/ansible.py` builds the `ansible-playbook` command (`build_args`, `:232-282`) and runs it
  (`run_playbooks`, `:285-304`). Order: verbosity, inventories, `-e @globals.yml`, `-e @passwords.yml`, vault options,
  `-e @globals.d/*` (sorted; `.yml`, `.yaml`, `.json`, `:209-229`), the user's `-e` (`:261-263`), the command's own
  extra vars (`:264-266`), `-e CONFIG_DIR=…`, `--become`, `--check`, `--diff`, `--limit`, `--skip-tags`, `--tags`,
  then the playbooks. 2024.1 put `globals.d` before `passwords.yml` and accepted only `*.yml`
  (2024.1 `tools/kolla-ansible:600-604`).
- **Breaking syntax:** `mariadb_backup` / `mariadb_recovery` become `mariadb-backup` / `mariadb-recovery`
  (`setup.cfg:71-72`; the playbooks keep their names, `commands.py:444,458`); `--key` is gone (vault options at
  `ansible.py:102-124`). **Options gone:** `--forks` and the `EXTRA_OPTS` environment variable (2024.1
  `tools/kolla-ansible:171,181,381-382`). **New options:** `-b/--become`, `-J/--ask-vault-password`
  (`ansible.py:32-37,118-124`). **Commands gone:** `rabbitmq-upgrade` and `bash-completion` (not in `setup.cfg:49-73`;
  the playbook `ansible/rabbitmq-upgrade.yml` is still shipped). No new command: `check`, `migrate-container-engine`
  and `migrate-valkey` arrive in 2025.1.
- `stop`, `destroy` and `prune-images` refuse to run without `--yes-i-really-really-mean-it` through `argparse`
  (`required=True`, `commands.py:278-283,303-308,347-352`). `destroy` now passes `kolla_action=destroy`,
  `destroy_include_dev` and `destroy_include_images` (`:327-334`); the host cleanup reads the inventories from
  `ansible_inventory_sources` instead of the 2024.1 `inventories_comma_separated`
  (`ansible/roles/destroy/tasks/cleanup_host.yml:17`).
- **No runtime ansible-core check:** 2024.1 refused to run outside 2.15-2.16 (2024.1 `tools/kolla-ansible:10-11,78-82`).
  In 2024.2 the range is a pip requirement (`requirements.txt:14`) and a precheck (X3).
- `install-deps` always installs `requirements.yml` and `requirements-core.yml` (`ansible.py:307-318`), with five
  attempts each (`kolla_ansible/utils.py:96-127`); 2024.1 installed `requirements-core.yml` only when the `ansible`
  package was absent (2024.1 `tools/kolla-ansible:133-138`).
- `KOLLA_CONFIG_PATH` still sets the default `--configdir` (`ansible.py:23-25,127-136`); the default inventory is
  `<configdir>/ansible/inventory/all-in-one` (`:144-152`). Python 3.10 minimum (`setup.cfg:9`).

### X2 — `ANSIBLE_SERIAL` is a constant; `upgrade` and `reconfigure` always pass `kolla_serial=0` [CODE]

- 2024.1: `ANSIBLE_SERIAL=${ANSIBLE_SERIAL:-0}` (2024.1 `tools/kolla-ansible:296`), passed as `-e kolla_serial=…` by
  `upgrade` and `reconfigure` (`:522,531`). The 2024.1 pages tell the reader to use the environment variable.
- 2024.2: `ANSIBLE_SERIAL = 0` is a module constant (`kolla_ansible/cli/commands.py:18-20`), not read from the
  environment; `Reconfigure` and `Upgrade` set `extra_vars["kolla_serial"] = ANSIBLE_SERIAL` (`:126,265`).
- The command's extra vars come after the user's `-e` (X1), and with ansible-core the last `-e` wins (re-read in
  2.17.14, `lib/ansible/utils/vars.py`), so `kolla-ansible upgrade -e kolla_serial=30%` runs with `kolla_serial=0`.
  The only way left to roll `reconfigure` or `upgrade` in batches is `--limit`. Other commands set no `kolla_serial`,
  so a user `-e kolla_serial=…` still reaches the plays of `deploy` or `bootstrap-servers`.
- Plays are unchanged: `site.yml` still reads `serial: '{{ kolla_serial|default("0") }}'`.

### X3 — ansible-core 2.16-2.17, Python, host and image operating systems [CODE]

- `requirements.txt:14`: `ansible-core>=2.16,<2.18`; prechecks: `ansible_version_min: '2.16'`, `ansible_version_max:
  '2.17'` (`ansible/roles/prechecks/vars/main.yml:4-5`, checked in `ansible/roles/prechecks/tasks/package_checks.yml`).
  The study reads ansible-core 2.17.14; every `lib/ansible` citation of the 2024.1 pages (2.16.20) is re-read there.
- Host OS (`prechecks/vars/main.yml:11-21`): CentOS `9`, Debian `bookworm`, Rocky `9`, Ubuntu `jammy` and `noble`.
  Debian `bullseye` and openEuler `22.03` are dropped.
- Images: Ubuntu images move from 22.04 to 24.04 (kolla `kolla/common/config.py`, `ubuntu` tag `24.04`;
  `kolla_base_distro_version_default_map` `ubuntu: "noble"`, `ansible/group_vars/all.yml:1364-1369`). On Ubuntu the OS
  under every container changes at the upgrade. `distro_python_version: "3"` (`group_vars/all.yml:1371`).
- The `kolla-toolbox` image ships `ansible-core==2.17.*` and, on EL, Python 3.12 (kolla
  `docker/kolla-toolbox/Dockerfile.j2`).

### X4 — Service selection: one filter replaces the per-task `when` conditions [CODE]

- In 2024.2, 112 files of `ansible/` use `select_services_enabled_and_mapped_to_host` (8 in 2024.1): tasks that looped
  `with_dict: "{{ <project>_services }}"` with `when: inventory_hostname in groups[item.value.group]` and
  `item.value.enabled | bool` now loop over the filtered dict, and single-service tasks use
  `service | service_enabled_and_mapped_to_host` with a `service` variable. `host_in_groups` disappears from the task
  conditions. The filters themselves are unchanged (`kolla_ansible/filters.py:100`).
- Behaviour: the same services are selected. Effect on a run: fewer "skipping" lines, so the task counts of
  `reference/listings/` and the task line numbers quoted by the pages move. This is the bulk of the "changed"
  citations of §2: the cited block is the same task with its `when` lines gone.

### X5 — Image names and dev mode [CODE]

- Every image variable gains `{{ docker_image_name_prefix }}` (`group_vars/all.yml:102`, default `""`), e.g.
  `ansible/roles/aodh/defaults/main.yml:101`. With the default the image names are the same as in 2024.1.
- Dev mode mounts the project at `/dev-mode/<project>` and kolla installs it at start (kolla `docker/base/start.sh`,
  `kolla_install_projects`), instead of mounting into `site-packages`.

### X6 — `kolla_set_configs --check` also compares the running command [CODE]

- kolla `docker/base/set_configs.py:63,572-578,598`: with `--check`, a `command` in `config.json` that differs from the
  saved `/run_command` raises `ConfigFileCommandDiffers`. A container whose command changes is therefore seen as
  changed by `compare_container`, even when no file changed. Lot 3 re-reads which 2024.2 commands changed (OVS, X10;
  neutron-server, X11; not Fluentd with the 2024.1 image, X9).
- Permissions get an `exclude` list (`set_configs.py`, `handle_exclusion`). `StateMismatch` (2025.1) is not there yet.
- **Still holds:** handlers are still notified by each role's `config.yml` and `check-containers.yml`; there is no
  generic `service-check-containers` role (2025.1).

### X7 — ProxySQL is the default database load balancer [CODE]

- `enable_proxysql: "yes"` (`group_vars/all.yml:958`; 2024.1 `"no"`). `mariadb_loadbalancer` follows it (`:569`),
  `mariadb_monitor_user` becomes `monitor` (`:539`), `mariadb_backup_target` becomes `replica` (`:570`), and
  `enable_mariadb_clustercheck` is set in the role to `'True' if mariadb_loadbalancer == 'haproxy' else 'False'`
  (`ansible/roles/mariadb/defaults/main.yml:132`).
- A 2024.1 cloud that never set `enable_proxysql` therefore moves its database traffic from HAProxy to ProxySQL at the
  first 2024.2 `upgrade` or `deploy`. What happens to the `mariadb_clustercheck` containers and to the HAProxy
  `mariadb` frontend, and the connection cut: re-read in lot 6; **to be confirmed by the community**.
- New ProxySQL tuning variables (`group_vars/all.yml`, `mariadb_monitor_*`, `mariadb_shun_on_failures`,
  `mariadb_connect_retries_*`), rendered in `ansible/roles/loadbalancer/templates/proxysql/proxysql.yaml.j2`; a
  Prometheus exporter in ProxySQL (`enable_prometheus_proxysql_exporter`, port 6070). kolla no longer deletes the
  ProxySQL database at start; `proxysql_run.sh` passes `--initial` (`ansible/roles/loadbalancer/templates/proxysql/proxysql_run.sh.j2:7`).
- Database TLS: `database_enable_tls_backend` and `database_enable_tls_internal` (`group_vars/all.yml:88-89`), on
  when `kolla_enable_tls_backend` and ProxySQL are both on; certificates copied to MariaDB and ProxySQL.

### X8 — HAProxy: TLS profiles, TLS 1.3 only by default [CODE]

- `kolla_haproxy_ssl_settings: "modern"` (`group_vars/all.yml:440`) selects `ssl_modern_settings` (`:456-460`):
  `no-tlsv12` on bind and server sides, so only TLS 1.3 is accepted. `intermediate` and `legacy` (`:444-454`) restore
  older settings. 2024.1 wrote `ssl-default-bind-ciphers DEFAULT:!MEDIUM:!3DES` and `no-sslv3 no-tlsv10 no-tlsv11`
  (TLS 1.2 accepted). The same settings go into `glance-tls-proxy` and `neutron-tls-proxy`.
- `haproxy_run.sh` now `exec`s HAProxy with `-f /etc/haproxy/services.d/` (`ansible/roles/loadbalancer/templates/haproxy/haproxy_run.sh.j2:38`);
  `validate-config` runs `haproxy -c` in the container (`ansible/roles/loadbalancer/tasks/config_validate.yml`).
- `haproxy_external_single_frontend_public_port` is renamed `haproxy_single_external_frontend_public_port`
  (`group_vars/all.yml:1051`): an override of the old name is silently ignored.
- Which clients break on TLS 1.3 only: **to be confirmed by the community**.

### X9 — Fluentd: `td-agent` is gone [CODE]

- The common role no longer reads the Fluentd image labels: the command is
  `fluentd -c /etc/fluentd/fluentd.conf` (`ansible/roles/common/templates/fluentd.json.j2:2`), the file is
  `fluentd.conf` (`ansible/roles/common/tasks/config.yml:88,144-145`; 2024.1 `td-agent.conf`), positions are kept in
  `/var/run/fluentd/*.pos`, and `enable_watch_timer` is a variable (`fluentd_enable_watch_timer`,
  `ansible/roles/common/defaults/main.yml:140`).
- Consequence: the host file becomes `/etc/kolla/fluentd/fluentd.conf`, so `config.json` changes and the `fluentd`
  container restarts at the first 2024.2 run. Its command does not change when the running 2024.1 image carries the
  `fluentd` labels, as the 2024.1 kolla image does (kolla 2024.1 `docker/fluentd/Dockerfile.j2:3,6`).

### X10 — Open vSwitch: the start scripts are gone [CODE]

- `ansible/roles/openvswitch/templates/start-ovs.j2` and `start-ovsdb-server.j2` are removed; both containers run
  `ovs_wrapper …` with `config_files: []` (`ansible/roles/openvswitch/templates/openvswitch-db-server.json.j2:2`,
  `openvswitch-vswitchd.json.j2:2`). kolla `ovs_ensure_configured.sh` is gone; the database creation and conversion
  are in kolla `docker/openvswitch/openvswitch-db-server/extend_start.sh`.
- The OVSDB remote is now bound to `127.0.0.1` in the command itself. Both OVS containers change command at the first
  2024.2 run (X6): an OVS restart on every network and compute node. **To be confirmed by the community.**

### X11 — Neutron physical networks and agent mappings [CODE]

- New `neutron_physical_networks` (`group_vars/all.yml:1199`), same default names (`physnet1`, `physnet2`, …), used
  for `bridge_mappings`, `physical_interface_mappings`, `flat_networks` and `network_vlan_ranges`, and for the OVN
  `ovn-bridge-mappings`. `network_vlan_ranges` was hard-coded `physnet1` in 2024.1: with several bridges,
  `ml2_conf.ini` changes at the first 2024.2 run.
- `neutron-server` command spacing changed (`ansible/roles/neutron/templates/neutron-server.json.j2`), which X6 sees as
  a changed command.

### X12 — Removed services, backends and platforms [CODE]

- `prometheus-msteams` (role parts, inventory group, kolla image), the Cinder Hitachi HNAS NFS backend, openEuler and
  Debian bullseye hosts (X3). The set of roles and playbooks is otherwise unchanged (71 roles, same playbooks).

### X13 — New options and checks [CODE]

- **Cinder clustering precheck:** with more than one host in `cinder-volume` and `cinder_cluster_name: ""` (the
  default), `prechecks` fails (`ansible/roles/cinder/tasks/precheck.yml:71-93`; `defaults/main.yml:350-351`), unless
  `cinder_cluster_skip_precheck: true`. Setting a cluster name writes `cluster =` into `cinder.conf` for
  `cinder-volume` (`templates/cinder.conf.j2:23-24`).
- Cinder Huawei and Pure NVMe/TCP backends; Grafana extra files and home dashboard; Ironic inspector
  `known_devices.yaml`; OpenSearch waits for a non-red cluster in post-config; Prometheus blackbox endpoints generated
  by default; Heat `backups_enabled`; Keystone `keystone_federation_oidc_claim_delimiter`; `memcache_security_strategy`
  as a variable (`group_vars/all.yml`, default `ENCRYPT`); Ceilometer health checks off.

### X14 — Nova [CODE]

- `ansible/roles/nova/tasks/rolling_upgrade.yml` is removed; its tasks are inlined in `nova/tasks/upgrade.yml`, which
  now renders the configuration before `nova-status upgrade check`. Order otherwise unchanged.
- `site.yml` imports `nova.yml` after the Open vSwitch and OVN plays (`ansible/site.yml:669`; 2024.1 before them,
  `:609`).
- libvirt TLS keys are copied in one looped task for `nova-compute` and `nova-libvirt`.

### X15 — MariaDB [CODE]

- Handlers renamed `Restart mariadb container` / `Restart mariadb-clustercheck container`
  (`ansible/roles/mariadb/handlers/main.yml`).
- Backup scripts (kolla `docker/mariadb/mariadb-server/backup.sh`, `backup_replica.sh`): full backups go into
  `full-<date>` directories and are recorded in `last_full_file`; an incremental backup unpacks the last full one into
  a temporary directory and fails when there is no full backup. `mariadb_backup_target: replica` with ProxySQL (X7)
  selects `kolla_mariadb_backup_replica.sh` (`ansible/roles/mariadb/tasks/backup.yml`).
- The monitor user gets `REPLICATION CLIENT`; Galera can use TLS (`galera.cnf.j2`, X7).

### X16 — Container modules [CODE]

- `kolla_container_facts` takes a required `action` (only `get_containers`, `ansible/library/kolla_container_facts.py:147-148`)
  and is split into Docker and Podman workers. A custom playbook that calls the module without `action` fails.
- `kolla_toolbox` logs the inner module's stderr; Podman worker fixes (health check, volumes).

### X17 — bootstrap-servers (ansible-collection-kolla) [CODE]

- When Docker uses the containerd image store, the collection writes `/etc/containerd/config.toml` and notifies
  `Restart containerd` (collection `roles/docker/tasks/config.yml:57-87`, `handlers/main.yml:17-21`).
- openEuler support removed; the SDK virtualenv is created with the host's Python executable; osbpo repository for
  the Docker SDK on Debian. The rest is YAML style (`true`/`false`, quoted modes).

### X18 — Other playbooks [CODE]

- Octavia `upgrade.yml` no longer creates the persistence database (2024.1 did; 2024.2 creates it in bootstrap only).
- `destroy` host cleanup: X1.

### X19 — kolla images [CODE]

- ProxySQL 2.7 repositories; RabbitMQ repositories moved (still 3.13, with the 4.1 image beside it); MariaDB 10.11
  unchanged; Ubuntu noble (X3).

## 2. Impact on the 2024.1 pages

69 pages. "Citations" counts the `path:line` citations of the page. The three counts come from the report of
`remap.py`, which carried a citation over only when every cited line is unchanged in the same file of the 2024.2 tree:
**changed** = at least one cited line differs or moved (mostly X4); **gone** = the file no longer exists (mostly X1);
**other** = a short path that matches several files, or a path outside the indexed trees (doc pages). Totals: 6,233
citations, 935 flagged (661 changed, 162 gone, 112 other).

"Changes" lists the X items whose keywords appear at least twice in the page: a pointer for the writer, not a
judgement. "Rework": heavy = 20 or more flagged citations, or 7 X items or more; medium = 8 or more flagged, or 4 X
items or more; light = the rest.

| Page | Changes (keywords) | Citations | changed / gone / other flagged | Rework |
|---|---|---|---|---|
| `components/barbican.md` | X9, X16 | 47 | 2 / 0 / 0 | light |
| `components/chrony.md` | X16 | 25 | 1 / 1 / 0 | light |
| `components/cinder.md` | X2, X6 | 102 | 14 / 0 / 0 | medium |
| `components/common.md` | X2, X3, X6, X9, X16 | 63 | 14 / 0 / 0 | medium |
| `components/dependencies.md` | X1, X7, X14, X16 | 129 | 11 / 0 / 0 | medium |
| `components/glance.md` | X2, X6, X14 | 89 | 4 / 0 / 0 | light |
| `components/haproxy-keepalived.md` | X7, X8 | 81 | 12 / 0 / 0 | medium |
| `components/heat.md` | X2 | 51 | 3 / 0 / 0 | light |
| `components/horizon.md` | X2 | 32 | 3 / 0 / 0 | light |
| `components/index.md` | X7, X16 | 12 | 0 / 0 / 0 | light |
| `components/iscsi.md` |  | 34 | 1 / 0 / 0 | light |
| `components/keystone.md` | X2 | 57 | 1 / 0 / 0 | light |
| `components/manila.md` |  | 40 | 4 / 0 / 0 | light |
| `components/mariadb.md` | X1, X2, X3, X7, X15 | 93 | 18 / 2 / 0 | heavy |
| `components/memcached.md` | X2, X6 | 28 | 3 / 0 / 0 | light |
| `components/neutron.md` | X1, X2, X14 | 42 | 10 / 0 / 0 | medium |
| `components/nova-deep-dive.md` | X1, X2, X3, X6, X7, X8, X14, X16 | 216 | 28 / 5 / 9 | heavy |
| `components/nova.md` | X2, X6, X14 | 97 | 16 / 0 / 0 | medium |
| `components/octavia.md` | X1, X18 | 105 | 6 / 4 / 0 | medium |
| `components/openvswitch.md` | X1, X2, X3, X10, X11, X16 | 54 | 6 / 6 / 0 | medium |
| `components/ovn.md` | X2, X6, X16 | 48 | 5 / 0 / 0 | light |
| `components/placement.md` | X2 | 34 | 2 / 0 / 0 | light |
| `components/rabbitmq.md` | X1, X2, X16 | 62 | 2 / 2 / 0 | light |
| `components/swift.md` | X2, X6, X14 | 59 | 1 / 0 / 0 | light |
| `concepts/compute-scaling-and-performance.md` | X1, X2, X3, X6, X14, X16, X18 | 126 | 11 / 2 / 3 | heavy |
| `concepts/deployment-execution-flow.md` | X1, X2, X3, X6, X7, X14, X16 | 181 | 16 / 11 / 0 | heavy |
| `concepts/index.md` |  | 0 | 0 / 0 / 0 | light |
| `concepts/kolla-images.md` | X1, X3, X6, X7, X8, X10, X14, X15, X16, X18 | 358 | 28 / 6 / 0 | heavy |
| `concepts/repository-architecture.md` | X1, X2, X3, X4, X6, X7, X9, X14, X16, X18 | 180 | 19 / 6 / 2 | heavy |
| `index.md` | X3 | 3 | 1 / 1 / 1 | light |
| `operations/add-a-compute-node.md` | X3, X14, X16 | 45 | 3 / 1 / 0 | light |
| `operations/apply-common-changes.md` | X1, X2, X3, X6, X9, X16 | 72 | 12 / 2 / 1 | medium |
| `operations/change-control-plane-membership.md` | X2 | 48 | 2 / 0 / 0 | light |
| `operations/command-quick-lookup.md` | X1, X2, X3, X7, X14, X16 | 73 | 5 / 3 / 0 | medium |
| `operations/controlled-batches.md` | X1, X2, X3, X6, X14 | 106 | 5 / 6 / 0 | medium |
| `operations/database-operations.md` | X1, X7, X15 | 53 | 7 / 4 / 0 | medium |
| `operations/index.md` | X1, X2, X3, X6, X16 | 13 | 1 / 1 / 0 | medium |
| `operations/pre-execution-checklist.md` | X1, X2, X3, X6 | 41 | 6 / 3 / 0 | medium |
| `operations/predict-a-run.md` | X1, X3, X6, X16 | 51 | 7 / 2 / 0 | medium |
| `operations/reconfigure-a-service.md` | X1, X2, X6, X7, X16 | 75 | 3 / 2 / 0 | medium |
| `operations/reconfigure-neutron.md` | X1, X2 | 49 | 13 / 0 / 1 | medium |
| `operations/reconfigure-nova.md` | X1, X2, X3, X6, X14 | 105 | 11 / 2 / 0 | medium |
| `operations/stop-and-destroy.md` | X1, X3, X18 | 31 | 2 / 3 / 0 | light |
| `operations/update-container-images.md` | X1, X2, X3, X7, X14, X16 | 84 | 8 / 1 / 2 | medium |
| `reference/factsheets/a-infra-lb-ovn.md` | X1, X2, X3, X4, X6, X7, X8, X10, X11, X16, X18 | 294 | 19 / 7 / 4 | heavy |
| `reference/factsheets/b-mariadb-rabbitmq-keystone.md` | X1, X2, X3, X6, X7, X15, X16 | 358 | 33 / 7 / 19 | heavy |
| `reference/factsheets/c-glance-placement-cinder-horizon-heat.md` | X1, X2, X3, X4, X14, X16 | 302 | 20 / 7 / 26 | heavy |
| `reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md` | X1, X2, X3, X4, X6, X14, X16, X18 | 409 | 42 / 7 / 15 | heavy |
| `reference/factsheets/e-host-bootstrap-ops-playbooks.md` | X1, X2, X3, X6, X12, X14, X16, X17, X18 | 411 | 85 / 20 / 23 | heavy |
| `reference/factsheets/index.md` | X1, X2, X3, X7, X14 | 49 | 3 / 2 / 0 | medium |
| `reference/findings.md` | X1, X2, X3, X6, X14, X16 | 104 | 13 / 1 / 0 | medium |
| `reference/generated-inventory.md` | X2, X4, X7, X12, X13, X14 | 0 | 0 / 0 / 0 | medium |
| `reference/glossary.md` | X1, X2, X3, X6, X16 | 54 | 3 / 5 / 0 | medium |
| `reference/index.md` | X3, X7 | 0 | 0 / 0 / 0 | light |
| `reference/listings/index.md` | X3 | 2 | 0 / 0 / 0 | light |
| `reference/method-and-limits.md` | X1, X3, X6 | 15 | 1 / 3 / 1 | light |
| `risk/index.md` |  | 0 | 0 / 0 / 0 | light |
| `risk/risk-register.md` | X1, X2, X3, X6, X9, X10, X14, X16, X18 | 188 | 30 / 10 / 4 | heavy |
| `risk/small-change-large-workload.md` | X16 | 36 | 11 / 0 / 0 | medium |
| `risk/tag-index.md` | X16 | 11 | 0 / 0 / 0 | light |
| `risk/tags.md` | X1, X2, X3, X6, X7, X9, X14, X16 | 219 | 21 / 2 / 0 | heavy |
| `start/conventions.md` | X1, X3, X16 | 20 | 1 / 4 / 0 | light |
| `start/find-it-fast.md` | X2, X6, X16 | 9 | 1 / 0 / 0 | light |
| `start/learning-journey.md` | X2, X3, X6, X7, X8, X14 | 1 | 0 / 0 / 0 | medium |
| `start/ten-things-to-know.md` | X1, X2, X3, X6, X16 | 35 | 5 / 3 / 0 | medium |
| `troubleshooting/index.md` | X1, X2, X3, X6, X7, X8, X9, X14, X16, X18 | 248 | 28 / 3 / 1 | heavy |
| `troubleshooting/known-bugs-and-limitations.md` | X1, X2, X3, X6, X7, X14, X16 | 112 | 17 / 3 / 0 | heavy |
| `troubleshooting/open-questions.md` | X1, X3, X16 | 53 | 1 / 1 / 0 | light |
| `troubleshooting/what-is-not-known.md` | X1, X3, X6, X16 | 9 | 0 / 1 / 0 | medium |

Summary: 15 heavy, 27 medium, 27 light. The heaviest are fact sheet E (bootstrap and ops playbooks, the CLI), the
other fact sheets, `risk/risk-register.md`, `components/nova-deep-dive.md`, `concepts/kolla-images.md` and the
troubleshooting index.

## 3. Lots for the re-study

Same order and same pages as the 2025.1 and 2026.1 re-studies.

1. **Lot 1 — Method and foundations:** `reference/method-and-limits.md`, `concepts/repository-architecture.md`
   (X1, X2, X3, X4), `reference/glossary.md`, `start/conventions.md`. Re-read the extra-vars merge in 2.17.14.
2. **Lot 2 — Regenerated material:** `reference/listings/index.md` and the two listings, `reference/generated-inventory.md`,
   component service cards / `components/index.md`, `risk/tag-index.md` (X4, X12).
3. **Lot 3 — Execution model:** `concepts/deployment-execution-flow.md`, `risk/tags.md`,
   `operations/controlled-batches.md` (X2), `concepts/compute-scaling-and-performance.md`, `reference/findings.md`
   (X6: which containers change command).
4. **Lot 4 — Images and start path:** `concepts/kolla-images.md`, `troubleshooting/open-questions.md` (X3, X6, X19).
5. **Lot 5 — Shared infrastructure:** `components/common.md` (X9), `operations/apply-common-changes.md`,
   `components/haproxy-keepalived.md` (X7, X8), `reference/factsheets/a-infra-lb-ovn.md`, `components/openvswitch.md`
   (X10), `components/ovn.md` (X11), `components/chrony.md`, `components/iscsi.md`, `components/memcached.md`.
6. **Lot 6 — Stateful services:** `components/rabbitmq.md`, `components/mariadb.md` (X7, X15),
   `operations/database-operations.md`, `operations/change-control-plane-membership.md`, `components/keystone.md`,
   `reference/factsheets/b-mariadb-rabbitmq-keystone.md`.
7. **Lot 7 — Nova and Neutron:** `components/nova-deep-dive.md`, `components/nova.md`, `operations/reconfigure-nova.md`,
   `components/neutron.md`, `operations/reconfigure-neutron.md`, `operations/add-a-compute-node.md` (X11, X14).
8. **Lot 8 — Other services:** `components/cinder.md` (X13), `glance.md`, `manila.md`, `horizon.md`, `octavia.md`
   (X18), `placement.md`, `heat.md`, `barbican.md`, `swift.md`, `reference/factsheets/c-…md`,
   `reference/factsheets/d-…md`, `reference/factsheets/index.md`, `components/dependencies.md` (X12).
9. **Lot 9 — Host and ops playbooks:** `reference/factsheets/e-host-bootstrap-ops-playbooks.md` (X1, X17),
   `operations/update-container-images.md`, `operations/stop-and-destroy.md`, `operations/predict-a-run.md`,
   `operations/reconfigure-a-service.md`, `operations/pre-execution-checklist.md`, `operations/command-quick-lookup.md`.
10. **Lot 10 — Synthesis pages (last):** `risk/risk-register.md`, `risk/small-change-large-workload.md`,
    `troubleshooting/*`, `start/*`, the index pages, `index.md`, with the release steps (`docs/day2/2024.2.toml`,
    `academy.toml`, README). The default release of the site stays as it is.

## 4. To be confirmed by the community

The study rests on reading code; no lab run is planned. These points stay [NOT AVAILABLE] in the pages. Most need a
cloud installed in 2024.1 and upgraded to 2024.2. Feedback goes through an
[issue on the repository](https://github.com/OzarLand/ozarland-academy/issues).

| Test | Change | What the code does not settle |
|---|---|---|
| Upgrade 2024.1 → 2024.2 with `enable_proxysql` never set | X7 | the order in which ProxySQL takes over from HAProxy, the connection cut, and what is left of `mariadb_clustercheck` |
| `kolla-ansible upgrade -e kolla_serial=…` | X2 | that the run uses `kolla_serial=0` (the code says so) |
| First 2024.2 run on network and compute nodes, no config change | X6, X10, X11 | which containers restart because their command changed (OVS, neutron-server) |
| Clients of the public and internal endpoints after the upgrade | X8 | which clients fail on TLS 1.3 only |
| `prechecks` on a cloud with several `cinder-volume` hosts | X13 | the failure, and the effect of setting `cinder_cluster_name` on existing volumes |
| `bootstrap-servers` on a host whose Docker uses the containerd image store | X17 | whether the containerd restart stops the running containers |
| Incremental MariaDB backup after the upgrade, with only 2024.1 full backups present | X15 | that it fails until a new full backup is taken |
| Ubuntu cloud upgraded to the noble images | X3 | behaviour of 24.04-based containers on 22.04 hosts |

## 5. Found during the lots

The lots read more of the 2024.2 tree than the change map did. What they added, with the page that now holds the
evidence; the pages are the reference, this list is the working record.

| Item | Change | Where it is now |
|---|---|---|
| F18, R31 | `reconfigure` and `upgrade` put `kolla_serial=0` after the user's `-e`, so they cannot be batched; the `ANSIBLE_SERIAL` environment variable is not read | `reference/findings.md`, `risk/risk-register.md`, `operations/controlled-batches.md` §1.2 |
| F19 | `kolla_set_configs --check` compares the command with `/run_command`; a container started before the 2024.2 image wrote it returns 2 | `concepts/kolla-images.md` §3, `operations/predict-a-run.md` §1 |
| F20 | The Open vSwitch containers run under kolla's `ovs_wrapper`, whose stop handler builds the control-socket path from an empty `$1`, so the daemons are not asked to exit; the effect on flows and `conf.db` is to be confirmed by the community | `reference/findings.md`, `components/openvswitch.md`, `troubleshooting/known-bugs-and-limitations.md` |
| R32 | A first `deploy`/`reconfigure` with 2024.2 code before the upgrade restarts both Open vSwitch containers and fluentd on every host, changes HAProxy, `neutron_server`, Heat and `cinder_backup` (`ipc_mode: host`), and moves every service not yet upgraded to its 2024.2 image (Critical) | `risk/risk-register.md`, `operations/predict-a-run.md` §2, `operations/pre-execution-checklist.md` §2 |
| R33 | `enable_proxysql` now defaults to `yes`: a first run deploys ProxySQL and removes the HAProxy database frontend | `risk/risk-register.md`, `components/haproxy-keepalived.md`, `components/mariadb.md` |
| R34 | HAProxy TLS settings default to `modern` (TLS 1.3 only) | `risk/risk-register.md`, `components/haproxy-keepalived.md` |
| Q22 | Open database connections during the switch from HAProxy to ProxySQL | `troubleshooting/open-questions.md` |
| X2 | Python CLI: no `--forks`, no `EXTRA_OPTS`, no `--list-tags` or `--list-hosts` (run `ansible-playbook` for them); several `--playbook` values are joined into one argument; without `-i` the default inventory is `<configdir>/ansible/inventory/all-in-one` | fact sheet E §11, `operations/predict-a-run.md` §1, `troubleshooting/known-bugs-and-limitations.md` |
| X2 | `destroy` passes every inventory source to `cleanup-host`, which compares only top-level `/etc/kolla` entries, so the default inventory does not keep `/etc/kolla/ansible` | `operations/stop-and-destroy.md`, fact sheet E §6 |
| X14 | Nova: the nova role has no `rolling_upgrade.yml`; `upgrade.yml` renders the config before the upgrade check; nova-cell keeps its own. `site.yml` now runs Open vSwitch, ovs-dpdk and OVN before `nova.yml`, and Neutron after it | `components/nova-deep-dive.md` §7, `concepts/deployment-execution-flow.md` |
| X11 | `network_vlan_ranges` follows `neutron_physical_networks` instead of a fixed `physnet1` | `components/neutron.md`, `operations/reconfigure-neutron.md` |
| X15 | `mariadb_clustercheck` is not removed by the upgrade; a full backup is needed after the upgrade before an incremental one; the recovery loops are filtered and `lookup_cluster.yml` names `mariadb_recovery` | `components/mariadb.md`, `operations/database-operations.md`, `operations/pre-execution-checklist.md` §2 |
| X13 | Heat renders `[volumes] backups_enabled`; `cinder_backup` runs with `ipc_mode: host` and is recreated; Cinder cluster precheck; HNAS removed, Pure NVMe/TCP added | `components/heat.md`, `components/cinder.md`, fact sheet C |
| X18 | The RabbitMQ version check still tells the operator to run `kolla-ansible rabbitmq-upgrade`, a command the Python CLI does not have; the playbook is still shipped | Q21, `components/rabbitmq.md`, `troubleshooting/known-bugs-and-limitations.md` |
| X18 | Octavia: `upgrade.yml` no longer creates the persistence database; `bootstrap.yml` does | `components/octavia.md` |
| X12 | Cyborg: the FQDN variables, the HAProxy key and the loadbalancer include are fixed, so the 2024.1 Cyborg bug is gone; the `serial` oddity of its play remains | fact sheet D §5.9, `troubleshooting/known-bugs-and-limitations.md` |
| X9 | The common config step no longer pulls the fluentd image, so `genconfig` no longer needs the registry | `operations/predict-a-run.md` §1, `components/common.md` |

Corrections to sections 1 to 4: X2, the CLI forces `kolla_serial` only for `reconfigure` and `upgrade`; `deploy`,
`deploy-containers`, `pull` and `genconfig` honour `-e kolla_serial=N`. The systemd unit template did not change
between 2024.1 and 2024.2, so the unit drift of F16 does not come back on the first 2024.2 run.

Findings F18 to F20, risks R31 to R34 and open question Q22 come from the lots. The default release of the module is
unchanged.
