# Change map 2025.1 → 2026.1 (working notes for the 2026.1 re-study)

Working document, not a site page. It lists what changed between the two studied trees in the parts of the code that
decide what Day-2 commands do, and which 2025.1 pages each change touches. Every item below was checked by reading or
diffing the two source trees; it is a map for the re-study, not a substitute for it: each 2026.1 page must still
re-read its own statements in the 2026.1 sources (CONTRIBUTING.md, "Adding a release").

2025.1 and 2026.1 are both SLURP releases, so the study jumps over 2025.2 (Flamingo), as an upgrade may. The 96
release notes added between the two tags therefore cover 2025.2 and 2026.1; they were read as pointers only, and every
item below was checked in the code unless it says otherwise.

## 0. Sources and conventions

2026.1 (Gazpacho) is still maintained, so it has no `-eom` tag. The study is pinned to the last point release.

| Source | 2026.1 (studied) | 2025.1 (compared against) |
|---|---|---|
| kolla-ansible | tag `22.2.0`, commit `a3badc9` (2026-09-03), `openstack_release: "2026.1"` (`ansible/group_vars/all/common.yml:310`) | tag `2025.1-eom`, commit `7222f0f` (`openstack_release: "2025.1"`, `group_vars/all.yml:795`) |
| kolla (images) | tag `22.2.0`, commit `c4e2308` | tag `2025.1-eom`, commit `c4b53a2` |
| ansible-collection-kolla | no 2026.1 tag; kolla-ansible `requirements.yml` pins `stable/2026.1`; studied at commit `0662888` (2026-11-23), what `kolla-ansible install-deps` fetches today | tag `2025.1-eom`, commit `09189c7` |
| ansible-core | to be chosen in lot 1 within `ansible-core>=2.19,!=2.19.0,<2.21` (`requirements.txt:14`); proposal: 2.20.12, the last 2.20 | 2.18.20 |

`stable/2026.1` has 50 commits after `22.2.0` (at `67b91cb`, 2026-11-30). They are not part of the study; the fixes
that change operator-visible behaviour are listed in X20 so the pages can say "fixed after 22.2.0".

Conventions of this file:

- kolla-ansible paths are repository-relative (`ansible/site.yml:84`, `kolla_ansible/cli/commands.py:22`); kolla paths
  start with `docker/` or `kolla/`; collection paths start with `roles/` and are marked "collection". "2026.1 `x:n`"
  is a 2026.1 line, "2025.1 `x:n`" the old behaviour.
- Labels: [CODE] = read in the code; [NOT AVAILABLE] = the sources do not establish it. Items marked "re-read" are
  pointers for the re-study, not conclusions.
- `git diff --stat 2025.1-eom 22.2.0`: 1795 files changed, 20104 insertions, 18185 deletions (679 commits, merges
  excluded); `-- ansible/`: 1481 files.

## 1. Cross-cutting changes 2025.1 → 2026.1

Short IDs (X1…X20) are used in the impact table (§2). The lots add their own items from X21 on, as in 2025.1.

### X1 — `group_vars/all.yml` is split into 52 files; booleans become `true`/`false` [CODE]

- **No longer holds:** "the defaults live in `ansible/group_vars/all.yml`". In 2026.1 the file is gone; the defaults
  are in `ansible/group_vars/all/<topic>.yml`, 52 files (`common.yml`, `database.yml`, `haproxy.yml`, `nova.yml`, …).
  `group_vars/baremetal.yml` becomes `group_vars/baremetal/ansible-python-interpreter.yml`. 488 citations of
  `group_vars/all.yml` or `all.yml` in the 2025.1 pages have no target any more (§2).
- Parsed with a YAML loader, the old file holds 831 variables and the new set 813: 63 removed (mostly the services of
  X10), 45 added, 147 with another value. Most of the 147 are YAML style only: `"yes"`/`"no"` become `true`/`false`
  (e.g. `enable_fluentd: true`, `group_vars/all/fluentd.yml:2`; 2025.1 `enable_fluentd: "yes"`), or a long
  expression is folded over several lines. The value changes that matter are in X5, X10, X11, X12, X15 and X16.
- Seven `database_*` variables are defined twice, in `common.yml` and `database.yml`, with the same value (e.g.
  `database_enable_tls_internal`, `group_vars/all/common.yml:369` and `group_vars/all/database.yml:11`). Ansible
  loads the directory in alphabetical order, so `database.yml` is the one that wins; a page that cites one of them
  should cite both. Re-read in lot 1.
- Operator impact: none by itself (group_vars are not edited by operators), but every page that tells the reader where
  a default lives must point to the new file.

### X2 — ansible-core 2.19 and 2.20; templates of overrides are rendered differently [CODE]

- `requirements.txt:14`: `ansible-core>=2.19,!=2.19.0,<2.21` (2025.1 `>=2.17,<2.19`, `requirements.txt:14`). The
  prechecks enforce it: `ansible_version_min: '2.19'`, `ansible_version_max: '2.20'`
  (`ansible/roles/prechecks/vars/main.yml:4-5`). A 2025.1 control host on ansible-core 2.18 must upgrade Ansible before
  the upgrade, as the upstream doc says for SLURP (`doc/source/user/operating-kolla.rst:107-112`).
- ansible-core 2.19 brought a new templating engine ("data tagging"). Kolla-Ansible's two action plugins adapt to it:
  `merge_configs` and `merge_yaml` mark the override file as trusted (`trust_as_template`,
  `ansible/action_plugins/merge_configs.py:28-31,164`, `merge_yaml.py:31-34,104`) and render it with a copy of the
  templar and **`lstrip_blocks=True`** (`merge_configs.py:172-177`, `merge_yaml.py:112-117`).
- Consequence to re-read in lot 3 and lot 9: an operator override in `/etc/kolla/config/` that uses `{% if %}` or
  `{% for %}` blocks with leading spaces renders with less whitespace than in 2025.1. If the merged file differs,
  `kolla_set_configs --check` sees a change and the container restarts at the first 2026.1 run. Which overrides are
  affected: **to be confirmed by the community**.
- ansible-lint work renamed most tasks (e.g. `"{{ project_name }} | Check containers"` becomes
  `"Check containers for {{ kolla_role_name | default(project_name) }}"`,
  `ansible/roles/service-check-containers/tasks/main.yml:2`) and moved every module to its FQCN
  (`ansible.builtin.copy`, …). Every page that quotes a task name or shows run output must take the new names; the
  listings of `reference/listings/` must be regenerated (lot 2). This is the bulk of the 1234 "lint" citations of §2.
- `lib/ansible` citations of the 2025.1 pages (267, ansible-core 2.18.20) all need a re-read in the chosen 2.20 tree,
  in particular the extra-vars merge that X3 relies on.

### X3 — CLI: every command now sets `kolla_action`; `migrate-valkey` is gone [CODE]

- The Python CLI of 2025.1 stays (`kolla_ansible/ansible.py` is unchanged). `kolla_ansible/cli/commands.py` changes by
  65 lines:
  - `gather-facts`, `certificates`, `octavia-certificates`, `post-deploy`, `prune-images`, `rabbitmq-reset-state`,
    `nova-libvirt-cleanup` and `migrate-container-engine` now pass their own `kolla_action` (`commands.py:87,209,232,
    285,402,458,519,549`). As every command's extra vars come after the user's `-e` (2025.1 X1), `-e kolla_action=…`
    can no longer change what these commands do. Of the 26 command classes, only `install-deps` sets no `kolla_action`.
  - `prechecks` gets `--use-test-images`, which sets `kolla_test_images` (`commands.py:105-121`); see X7.
  - `migrate-valkey` is removed, with its playbook `ansible/migrate-valkey.yml` (Redis → Valkey was a 2025.1 step).
  - The playbooks `mariadb_backup.yml` / `mariadb_recovery.yml` are renamed `ansible/mariadb-backup.yml` /
    `ansible/mariadb-recovery.yml` (`commands.py:493,507`); the commands keep their names (`setup.cfg:71-72`).
- **Still holds:** `ANSIBLE_SERIAL = 0` (`commands.py:22`), and `reconfigure` and `upgrade` still force
  `kolla_serial=0` (`commands.py:151,300`). The 2025.1 statement on batches (2025.1 X2) carries over; only its ansible-core
  citations need the re-read of X2.

### X4 — The `common` role is split into `logs`, `kolla_toolbox`, `cron` and `fluentd`; two inventory groups are renamed [CODE]

- 2025.1 had one play, "Apply role common", on the groups `cron`, `fluentd`, `kolla-logs`, `kolla-toolbox`, tag
  `common` (2025.1 `ansible/site.yml:88-103`). In 2026.1 the role `common` is gone and four plays replace it
  (`ansible/site.yml:84-140`):

  | Play | Hosts | Tags |
  |---|---|---|
  | `logs` (`site.yml:84`) | `kolla_logs` | `common`, `logs` |
  | `kolla_toolbox` (`site.yml:98`) | `kolla_toolbox` | `common`, `kolla_toolbox` |
  | `cron` (`site.yml:113`) | `cron` | `cron` |
  | `fluentd` (`site.yml:127`) | `fluentd` and `enable_fluentd_True` | `fluentd` |

- **No longer holds:** "`-t common` updates fluentd, cron and kolla-toolbox". In 2026.1 `-t common` reaches only `logs`
  and `kolla_toolbox`; `cron` and `fluentd` need their own tags.
- The inventory groups `kolla-logs` and `kolla-toolbox` become `kolla_logs` and `kolla_toolbox`
  (`ansible/inventory/multinode:193,196`; 2025.1 `:208,211`). No precheck looks for them:
  `ansible/roles/prechecks/tasks/inventory_checks.yml:2-12` only checks `loadbalancer`, and the inventory-group check of
  `service-precheck` runs inside each service's own play (`ansible/roles/service-precheck/tasks/main.yml:2-15`), which
  has no host when its group is missing. Reading of the code: with a 2025.1 inventory, the `logs` and
  `kolla_toolbox` plays match no host and are skipped without error. With X5, that leaves a 2025.1 `kolla_toolbox`
  container in place. What an upgrade with an old inventory actually does: **to be confirmed by the community**.
- The `logs` role only creates the `kolla_logs` volume and the `/var/log/kolla` link, for `deploy` and `reconfigure`
  (`ansible/roles/logs/tasks/main.yml:2-17`).
- Host tasks of the 2025.1 `common` role move to ansible-collection-kolla (X19): `kolla.target` (2025.1
  `ansible/roles/common/tasks/config.yml:54-58`, now collection `roles/baremetal/tasks/post-install.yml:47-52`), and the
  EL10 `/var/log/journal` directory (now the collection `journal` role, X19).
- Pages hit hardest: `components/common.md` (39 of 45 citations point to files that no longer exist) and
  `operations/apply-common-changes.md`. Decision for lot 5: keep the URL `components/common.md` for one page that
  covers the four roles, or split it. Proposal: keep the URL.

### X5 — The `kolla_toolbox` module runs `ansible-runner`; OpenStack calls go through `clouds.yaml` [CODE]

- 2025.1: the module ran `ansible localhost -m <module> -a <args>` inside the `kolla_toolbox` container (2025.1
  `ansible/library/kolla_toolbox.py:142-143`), arguments in the command line.
- 2026.1: it pushes a private data dir (inventory and a one-task playbook) into the container as a tar archive, runs
  `/opt/ansible/bin/ansible-runner run <dir> --playbook main.json`, reads the result from the runner events and
  removes the directory (`ansible/library/kolla_toolbox.py:355-419`). Secrets no longer appear in the process list.
- It first checks that `ansible-runner` exists in the container and fails with "The 'ansible-runner' binary was not
  found in the kolla_toolbox container" otherwise (`kolla_toolbox.py:369-376`). The 2026.1 image has it
  (kolla `docker/kolla-toolbox/Dockerfile.j2:86`); the 2025.1 image does not. Consequence: every task that uses the
  module (Keystone registration, MariaDB users, RabbitMQ users, …) fails until the `kolla_toolbox` container runs the
  2026.1 image. In `site.yml` that play is second (X4), so a full run is safe; a tag or `--limit` run that skips it,
  or an inventory without the `kolla_toolbox` group (X4), is not. **To be confirmed by the community.**
- `openstack_auth` is reduced to the admin password (`ansible/group_vars/all/common.yml:301-302`; 2025.1 had
  `auth_url`, `username`, `project_name`, domains, `group_vars/all.yml:1126-1132`). The `openstack.cloud` modules now
  use the clouds `kolla-admin-internal` and `kolla-admin-system-internal` (`common.yml:304-305`) of a `clouds.yaml`
  written into the toolbox (`ansible/roles/kolla_toolbox/templates/clouds.yaml.j2:1-57`), e.g.
  `ansible/roles/service-ks-register/tasks/main.yml:16`. An operator who overrode `openstack_auth` in `globals.yml`
  loses that override for these modules. Re-read in lot 6 (Keystone).

### X6 — `compare_container` now says why a container will restart [CODE]

- 2025.1: `compare_container` returned changed or not (2025.1 `ansible/module_utils/kolla_container_worker.py`, one
  `or` chain).
- 2026.1: it runs all 16 checks (`kolla_container_worker.py:103-120`: `cap_add`, `security_opt`, `image`, …,
  `command`, `healthcheck`), plus the config check and the systemd unit check, and returns the list in
  `comparison_failures`, each entry with `name`, `current` and `desired` (`kolla_container_worker.py:61-85`). The
  config entry carries the output of `kolla_set_configs --check` (`kolla_docker_worker.py:174-175`).
- `service-check-containers` now prints the handlers it notifies: "Notifying handlers: …" or "Nothing changed - not
  notifying handlers" (`ansible/roles/service-check-containers/tasks/main.yml:34-41`).
- Consequence for `operations/predict-a-run.md` and `concepts/deployment-execution-flow.md`: with `--check` or a
  verbose run, the operator can read why each container restarts. Whether `comparison_failures` shows without `-v`:
  re-read in lot 3 (callback output).
- `compare_labels` no longer fails when the image is not pulled yet (`kolla_container_worker.py:316-321`).

### X7 — Prechecks: test images refused by default, EL9 hosts refused [CODE]

- New `registry_checks.yml`: the prechecks fail when `docker_registry == "quay.io"` and
  `docker_namespace == "openstack.kolla"`, unless `--use-test-images` is given
  (`ansible/roles/prechecks/tasks/registry_checks.yml:2-8`). Those are the defaults
  (`ansible/group_vars/all/common.yml:28-29`), so **`kolla-ansible prechecks` fails out of the box** on a cloud that
  never set its own registry. `deploy` and `upgrade` do not run this check.
- Host OS (`prechecks/vars/main.yml:12-21`): CentOS `10`, Debian `bookworm` and `trixie`, Rocky `10`, Ubuntu `noble`.
  2025.1 also accepted CentOS and Rocky `9` (2025.1 `prechecks/vars/main.yml:11-20`). A Rocky 9 cloud must move its
  hosts to Rocky 10 before the 2026.1 prechecks pass; how (reinstall or in-place) is outside Kolla-Ansible
  [NOT AVAILABLE].
- New check: `enable_redis` must be off (`ansible/roles/prechecks/tasks/service_checks.yml:67-72`).

### X8 — Images: Rocky 10, CentOS Stream 10, Debian trixie [CODE]

- kolla `kolla/common/config.py:28-31`: base images Rocky Linux `10`, CentOS `stream10`, Debian `trixie`, Ubuntu `24.04`
  (2025.1: `9`, `stream9`, `bookworm`, `24.04`). Kolla-Ansible follows: `kolla_base_distro_version_default_map`
  (`ansible/group_vars/all/common.yml:226-231`), so the default tag is `2026.1-rocky-10`
  (`openstack_tag`, `common.yml:312`).
- On Rocky the image OS changes under every container at the upgrade, besides the OpenStack code. MariaDB moves from
  10.11 to 11.4 (X11).
- kolla `docker/base/set_configs.py` gains a `directories` key in `config.json` (create a directory with owner and
  mode). Re-read in lot 4.

### X9 — Plays added, removed and moved [CODE]

Compared play by play (`grep '^- name:' ansible/site.yml`):

- Removed: `common` (X4), `influxdb`, `telegraf`, `redis`, `kuryr`, `zun`, `venus` (X10).
- Added: `logs`, `kolla_toolbox`, `cron`, `fluentd` (X4), `prometheus-node-exporters` (`site.yml:480`, X17).
- Moved: `opensearch` now runs right after `loadbalancer` (`site.yml:388`; in 2025.1 it ran after `keystone`).
- Every play has a name now ("Gather facts", "Apply role mariadb", …), including the `import_playbook` lines
  (`site.yml:2-3,442-443,521-522,682-683`). The play order of the other services is unchanged.
- The listings, the generated inventory and the tag index of lot 2 must be regenerated.

### X10 — Removed services and options [CODE]

- Services: Zun and Kuryr, InfluxDB and Telegraf, Venus, Redis (Valkey only), ironic-inspector (replaced by
  `ironic-pxe-filter`; inventory group `ironic-dnsmasq`). Their variables are gone from group_vars (X1), their
  passwords from `etc/kolla/passwords.yml`.
- Options: VMware drivers (`glance_backend_vmware`, `cinder_backend_vmwarevc_vmdk`, …), `neutron_legacy_iptables`,
  `distro_python_version`, every `*_wsgi_provider` (X13).
- Default changed: `cloudkitty_storage_backend` from `influxdb` to `sqlalchemy`
  (`ansible/group_vars/all/cloudkitty.yml:7`; 2025.1 `group_vars/all.yml:1193`). A CloudKitty cloud that relied on the
  default changes backend at the upgrade; what happens to the rated data: **to be confirmed by the community**.
- Re-read for each page that names one of them (`components/dependencies.md`, `concepts/kolla-images.md`,
  `reference/factsheets/c-…`, `d-…`).

### X11 — MariaDB: ProxySQL only, `clustercheck` removed, MariaDB 11.4 [CODE]

- `enable_proxysql: "{{ enable_mariadb }}"` (`ansible/group_vars/all/proxysql.yml:2`; 2025.1 `"yes"`,
  `group_vars/all.yml:958`) and `mariadb_loadbalancer: proxysql`, `mariadb_backup_target: replica`
  (`group_vars/all/mariadb.yml:41-42`; 2025.1 chose with `enable_proxysql`, `group_vars/all.yml:554`). The HAProxy path
  for MariaDB is gone: the `mariadb.cfg` HAProxy file is removed (`ansible/roles/loadbalancer/tasks/config.yml:63-67`).
- The upgrade removes the `mariadb_clustercheck` containers (`ansible/roles/mariadb/tasks/upgrade.yml:28-37`); kolla
  no longer builds that image. The health check is MariaDB's `healthcheck.sh` (kolla
  `docker/mariadb-server/Dockerfile.j2:48`).
- kolla moves the image to `docker/mariadb-server/` and to **MariaDB 11.4** (`Dockerfile.j2:46`; 2025.1 used the 10.11
  repository, `kolla/template/repos.yaml:78`). The upgrade switches Galera's SST to `rsync` during the run, then back
  to `mariabackup` (`mariadb/tasks/upgrade.yml:2-26`). The rolling 10.11 → 11.4 Galera upgrade: **to be confirmed by
  the community**.
- TLS for every service's database connection when ProxySQL is used (`database_enable_tls_internal`,
  `group_vars/all/database.yml:11`). Re-read in lot 6 with the stable-only fix that splits the ProxySQL CAs (commit
  `6c16ce6`, in 22.2.0).

### X12 — RabbitMQ 4.2, monitoring user, prefetch 50 [CODE]

- kolla installs `rabbitmq-server-4.2.*` (`docker/rabbitmq/Dockerfile.j2:27`; 2025.1 4.1). The version check allows a
  minor step (+1) or a jump listed in `rabbitmq_allowed_upgrades` (`ansible/roles/rabbitmq/defaults/main.yml:132-139`,
  `tasks/version-check.yml:66-80`): 4.1 → 4.2 is a minor step, so 2025.1 → 2026.1 passes.
- `rabbitmq_monitoring_user: "openstack-monitoring"` (`group_vars/all/rabbitmq.yml:8`; 2025.1 `""`,
  `group_vars/all.yml:1044`): a monitoring user is now created, with `rabbitmq_monitoring_password` from
  `passwords.yml` (`etc/kolla/passwords.yml:180`). An operator who does not run `kolla-mergepwd` before the upgrade
  lacks this password. Re-read in lot 6.
- `om_rabbitmq_qos_prefetch_count: "50"` (`group_vars/all/common.yml:297`; 2025.1 `"1"`, `group_vars/all.yml:290`).
  It goes into the `[oslo_messaging_rabbit]` section of the services, so the first 2026.1 run changes the
  configuration of every service that uses it and restarts those containers (X6). Which services: re-read in lot 3.
- Management TLS (`rabbitmq_enable_tls`) and stream retention options are new. Re-read in lot 6.

### X13 — uWSGI for every API; Apache WSGI and the TLS proxies removed [CODE]

- Roles that include `service-uwsgi-config`: 3 in 2025.1 (cinder, nova, placement), 22 in 2026.1 (aodh, barbican,
  blazar, cinder, cloudkitty, cyborg, designate, glance, gnocchi, heat, horizon, ironic, keystone, magnum, manila,
  masakari, mistral, neutron, nova, octavia, placement, trove). The `*_wsgi_provider` variables are removed
  (`ansible/releasenotes/notes/drop-apache-wsgi-provider-5049b660249d0f20.yaml`, pointer).
- `glance_tls_proxy` and `neutron_tls_proxy` are removed by the upgrade (`ansible/roles/glance/tasks/upgrade.yml:3`,
  `ansible/roles/neutron/tasks/upgrade.yml:3`) and by `stop`; not by `deploy`. Whether a `deploy` on a 2025.1 cloud with
  `glance_tls_proxy` leaves it running: re-read in lot 8.
- The uWSGI template adds chunked input, `socket-timeout = 30` and optional `threads`
  (`ansible/roles/service-uwsgi-config/templates/uwsgi.ini.j2:17,37,42`).
- Keystone still has Apache files for federation (`mod_auth_openidc`); re-read in lot 6. API downtime when each API
  moves from Apache to uWSGI: **to be confirmed by the community**.

### X14 — Neutron: three new server containers, agent wrappers on by default [CODE]

- New services `neutron-rpc-server`, `neutron-periodic-worker`, `neutron-ovn-maintenance-worker`
  (`ansible/roles/neutron/defaults/main.yml:35,44,53`), each with its inventory group (`inventory/multinode:260,263,
  273`). The service precheck fails when the group is missing (`service-precheck/tasks/main.yml:2-15`), so an old
  inventory is caught by `prechecks` here, unlike X4.
- `neutron-ovn-vpn-agent` (`defaults/main.yml:218`), VPNaaS for OVN.
- `neutron_agents_wrappers: "yes"` (`defaults/main.yml:749`; 2025.1 `"no"`, `:646`): the DHCP, L3 and metadata
  helpers run in wrapper containers. What changes on the network nodes at the first 2026.1 run: **to be confirmed by
  the community**.
- `neutron_tls_proxy` removed (X13).

### X15 — Cinder: `cinder-volume` and `cinder-backup` move to the `cinder` group [CODE]

- In the shipped inventories, `cinder-volume` and `cinder-backup` now inherit from `cinder` (= `control`), no longer
  from `storage` (`ansible/inventory/multinode:287-288,300-301`; 2025.1 `:290-291,296-297`). New groups
  `cinder-volume-lvm`, `cinder-volume-multiple`, `cinder-backup-lvm`, `cinder-backup-multiple`
  (`:290-308`); with the LVM backend the `cinder-volume` service uses `cinder-volume-lvm` or
  `cinder-volume-multiple` (`ansible/roles/cinder/defaults/main.yml:45-47`).
- An operator keeps their own inventory, so nothing moves unless they copy the new groups. One who does would get new
  `cinder_volume` containers on the controllers; the old ones on the storage hosts are not removed by any task found.
  **To be confirmed by the community.**

### X16 — HAProxy and TLS details [CODE]

- `kolla_haproxy_ssl_settings` is still `modern` (`group_vars/all/haproxy.yml:24`), now written with
  `ssl-min-ver TLSv1.3` (`haproxy.yml:62-64`) instead of the `no-tlsv12` list of 2025.1: same intent, new text, so the
  HAProxy configuration changes at the first run.
- Horizon listens on `8080` when HAProxy is enabled (`group_vars/all/horizon.yml:53`; 2025.1 on `horizon_port`,
  `group_vars/all.yml:485`).
- On EL images the CA bundle path is `ca-bundle.crt`, no longer `ca-bundle.trust.crt` (`haproxy_backend_cacert`,
  `group_vars/all/haproxy.yml:18`; `rabbitmq_cacert`, `group_vars/all/rabbitmq.yml:12`).

### X17 — Logging and monitoring [CODE]

- Fluentd sends to the OpenSearch nodes directly, not through the internal VIP
  (`ansible/roles/fluentd/templates/conf/output/03-opensearch.conf.j2:6`); OpenSearch Dashboards connects to the data
  nodes (`ansible/roles/opensearch/templates/opensearch_dashboards.yml.j2:5`). In 22.2.0 this ignores
  `opensearch_address`, so a cloud that ships to an external OpenSearch or Elasticsearch loses its logs; fixed after
  22.2.0 (X20).
- `prometheus_node_exporter` and `prometheus_cadvisor` move to the `prometheus-node-exporters` role and play (X9). New
  exporters: OpenStack Network Exporter (OVS/OVN) and Valkey.
- The collection configures a persistent journald when `enable_fluentd_systemd` is on (collection
  `roles/journal/defaults/main.yml:2`, X19).

### X18 — Nova [CODE, re-read]

- `nova-compute-ironic` can run several instances per host (`iterate`, `ansible/roles/nova-cell/defaults/main.yml:75`;
  `service-check-containers/tasks/iterated.yml`).
- New filters `kolla_ansible/nova_filters.py` (cell extraction from `nova-manage cell_v2 list_cells`) replace inline
  parsing. SPICE options are exposed. Re-read in lot 7; no change to the compute upgrade order was found.

### X19 — bootstrap-servers (ansible-collection-kolla) [CODE]

- `kolla.target` is now written by the collection (`roles/baremetal/tasks/post-install.yml:47-52`, collection), as is
  the new `journal` role (`roles/baremetal/tasks/main.yml:6-8`, collection). Zun-specific Docker and containerd
  settings are removed. Podman gets its own `kolla.conf` and systemd service templates.
- A host added after the upgrade gets `kolla.target` only from `bootstrap-servers`. Re-read in lot 9.

### X20 — Fixed on `stable/2026.1` after 22.2.0 [CODE for the two read; commit titles for the rest]

Read in the code:

- **`kolla-ansible check` never reports unhealthy containers in 22.2.0.** The task filters on `value.Status`
  (`ansible/roles/service-check/tasks/main.yml:31-32`), but `kolla_container_facts` returns the container's inspect
  data, where the health is under `State.Health.Status` (`ansible/library/kolla_container_facts.py:170-179`). 2025.1
  used `value.State.Health.Status`; the ansible-lint rework of 2026.1 broke it, commit `15ce366` fixes it after the tag.
  Missing or stopped containers are still reported (`service-check/tasks/main.yml:12-24`).
- Fluentd and `opensearch_address` (X17), fixed by `9a49b33`.

From commit titles, to be read in the lots concerned: MariaDB cluster recovery started members in parallel
(`5b2ae62`), ProxySQL left the backup writer out of reads (`a0d97b7`), MariaDB backup without the CA for database TLS
(`ed01be2`), MariaDB health check `start_period` raised to 120 s (`ee8a3f5`), `kolla_toolbox` module arguments with
unset values (`f4c0724`), RabbitMQ precheck without the backend TLS certificate fallback (`022c6f1`), etcd health
check forced to HTTP (`8ca92bc`), Cinder `keystone_authtoken` service type (`751186b`), and a trailing comma in
`DockerWorker.generate_tls()` (`89e9c59`; the function is never called, so no effect).

## 2. Impact on the 2025.1 pages

69 pages (`find docs/day2/2025.1 -name '*.md'`). "Cited lines" counts the `path:line` citations of the page that
resolve in the 2025.1 trees (kolla-ansible root or `ansible/`, kolla, collection), compared with the same path in
2026.1: **same** = identical text at the same lines; **moved** = the cited text exists elsewhere in the 2026.1 file
(for `group_vars/all.yml`: in one of the `group_vars/all/*.yml` files, X1); **lint** = found only after ignoring the
style changes of X1 and X2 (`ansible.builtin.` prefixes, quotes, `yes`/`true`, task names); **changed** = not found
(edited, removed, or file gone). Citations relative to a role directory (most of the fact sheets) and `lib/ansible`
citations are not counted (1176); `lib/ansible` always needs a re-read (X2). Totals: 1017 same, 1260 moved, 1234 lint,
1576 changed (31 %).

"Changes" lists the X items whose keywords appear at least twice in the page: a pointer for the writer, not a
judgement. "Rework": heavy = 30 % or more of the cited lines changed (and at least 15), or 9 X items or more; medium =
15 % or more changed, or 5 X items or more; light = the rest. Every page, light ones included, needs its citations
re-pointed: a moved or lint citation still carries a 2025.1 line number. "Files gone" names up to three cited files
that no longer exist.

| Page | Changes (keywords) | Cited lines same / moved / lint / changed | Rework | Files gone |
|---|---|---|---|---|
| `components/barbican.md` | X1, X3, X4, X13, X17 | 11 / 16 / 9 / 6 | medium | `roles/common/defaults/main.yml`, `roles/common/tasks/config.yml` |
| `components/chrony.md` | X3, X4, X17, X19 | 4 / 6 / 4 / 9 | medium |  |
| `components/cinder.md` | X1, X8, X13, X15 | 24 / 21 / 17 / 27 | heavy |  |
| `components/common.md` | X1, X2, X4, X5, X6, X8, X13, X17 | 1 / 5 / 2 / 37 | heavy | `roles/common/defaults/main.yml`, `roles/common/handlers/main.yml`, `roles/common/tasks/check-containers.yml` |
| `components/dependencies.md` | X1, X4, X5, X9, X10, X11, X14, X17 | 15 / 36 / 36 / 49 | heavy | `roles/common/tasks/config.yml`, `roles/ironic/templates/ironic-inspector.conf.j2`, `roles/telegraf/templates/telegraf.conf.j2` |
| `components/glance.md` | X1, X8, X10, X13 | 11 / 28 / 13 / 23 | heavy |  |
| `components/haproxy-keepalived.md` | X1, X3, X6, X11, X16 | 13 / 15 / 21 / 12 | medium |  |
| `components/heat.md` | X1, X13, X15 | 18 / 19 / 5 / 3 | light |  |
| `components/horizon.md` | X1, X9 | 6 / 13 / 8 / 11 | medium |  |
| `components/index.md` | X9, X13, X15, X17, X18 | 1 / 5 / 4 / 3 | medium |  |
| `components/iscsi.md` | X1, X3, X8, X15, X19 | 10 / 10 / 12 / 5 | medium |  |
| `components/keystone.md` | X1 | 10 / 13 / 11 / 7 | medium |  |
| `components/manila.md` | X1 | 5 / 23 / 16 / 5 | light |  |
| `components/mariadb.md` | X1, X2, X5, X11 | 11 / 17 / 21 / 28 | heavy | `docker/mariadb/mariadb-server/Dockerfile.j2`, `roles/mariadb/templates/mariadb-clustercheck.json.j2` |
| `components/memcached.md` | X1, X3, X6, X8 | 4 / 9 / 9 / 7 | medium |  |
| `components/neutron.md` | X1, X2, X13, X14 | 7 / 22 / 17 / 24 | heavy |  |
| `components/nova-deep-dive.md` | X1, X2, X5, X8, X12, X13, X18 | 41 / 60 / 32 / 70 | heavy |  |
| `components/nova.md` | X1, X8, X12, X13, X18, X19 | 25 / 21 / 12 / 22 | medium |  |
| `components/octavia.md` | X1, X3, X9 | 18 / 26 / 23 / 26 | medium |  |
| `components/openvswitch.md` | X2, X3, X4, X5, X14 | 22 / 6 / 11 / 3 | medium |  |
| `components/ovn.md` | X1, X4, X5, X8, X14 | 12 / 18 / 17 / 9 | medium |  |
| `components/placement.md` | X1, X13, X17 | 11 / 12 / 10 / 12 | medium | `roles/common/defaults/main.yml`, `roles/placement/templates/placement-api-wsgi.conf.j2` |
| `components/rabbitmq.md` | X1, X3, X4, X5, X12 | 7 / 8 / 17 / 28 | heavy | `docker/rabbitmq/rabbitmq-4-1/rabbitmq_packages_rpm.rocky`, `docker/rabbitmq/rabbitmq/apt_preferences_rabbitmq.ubuntu`, `docker/rabbitmq/rabbitmq/extend_start.sh` |
| `components/swift.md` | X1, X4 | 1 / 1 / 1 / 0 | light |  |
| `concepts/compute-scaling-and-performance.md` | X1, X2, X4, X5, X6, X8, X12, X17, X19 | 28 / 32 / 36 / 45 | heavy | `roles/common/defaults/main.yml`, `roles/common/tasks/bootstrap.yml`, `roles/common/tasks/config.yml` |
| `concepts/deployment-execution-flow.md` | X1, X2, X3, X4, X5, X6, X8, X9, X12, X14, X17 | 21 / 26 / 63 / 49 | heavy | `roles/common/handlers/main.yml`, `roles/common/tasks/config.yml`, `roles/common/tasks/deploy.yml` |
| `concepts/index.md` |  | 0 / 0 / 0 / 0 | light |  |
| `concepts/kolla-images.md` | X1, X2, X3, X4, X5, X6, X8, X10, X11, X12, X14, X15, X17, X18 | 143 / 70 / 47 / 101 | heavy | `docker/base/httpd_setup.sh`, `docker/heat/heat-api-cfn/extend_start.sh`, `docker/mariadb/mariadb-base/Dockerfile.j2` |
| `concepts/repository-architecture.md` | X1, X2, X3, X4, X5, X6, X8, X9, X11, X12, X13, X14, X17, X19 | 40 / 50 / 32 / 53 | heavy | `roles/common/defaults/main.yml`, `roles/common/tasks/check-containers.yml`, `roles/common/tasks/config.yml` |
| `index.md` | X2 | 0 / 0 / 0 / 3 | medium |  |
| `operations/add-a-compute-node.md` | X1, X2, X5, X6, X12, X19 | 5 / 10 / 13 / 21 | heavy | `roles/common/defaults/main.yml` |
| `operations/apply-common-changes.md` | X1, X2, X3, X4, X5, X6, X8, X17 | 3 / 11 / 2 / 34 | heavy | `roles/common/defaults/main.yml`, `roles/common/handlers/main.yml`, `roles/common/tasks/bootstrap.yml` |
| `operations/change-control-plane-membership.md` | X1, X14 | 4 / 21 / 12 / 13 | medium |  |
| `operations/command-quick-lookup.md` | X1, X2, X3, X4, X11, X13, X17 | 7 / 10 / 30 / 11 | medium | `roles/common/tasks/check-containers.yml` |
| `operations/controlled-batches.md` | X1, X2, X3, X4, X6, X8, X17 | 19 / 25 / 23 / 11 | medium |  |
| `operations/database-operations.md` | X1, X3, X11 | 4 / 10 / 11 / 19 | heavy | `docker/mariadb/mariadb-server/Dockerfile.j2`, `docker/mariadb/mariadb-server/backup.sh`, `mariadb_backup.yml` |
| `operations/index.md` | X1, X2, X4, X8, X17, X19 | 2 / 5 / 0 / 5 | medium |  |
| `operations/pre-execution-checklist.md` | X1, X2, X3, X4, X8, X17, X19 | 0 / 13 / 5 / 16 | heavy | `mariadb_backup.yml`, `roles/common/tasks/main.yml`, `tests/upgrade.sh` |
| `operations/predict-a-run.md` | X1, X2, X3, X4, X5, X6, X8, X12, X17 | 5 / 9 / 5 / 17 | heavy | `roles/common/tasks/config.yml` |
| `operations/reconfigure-a-service.md` | X1, X3, X4, X8, X12, X17, X19 | 6 / 14 / 31 / 17 | medium | `roles/common/tasks/main.yml` |
| `operations/reconfigure-neutron.md` | X1, X2, X8, X14 | 5 / 15 / 24 / 23 | heavy |  |
| `operations/reconfigure-nova.md` | X2, X3, X4, X8, X12, X17 | 29 / 25 / 35 / 35 | medium | `roles/common/defaults/main.yml`, `roles/common/tasks/config.yml` |
| `operations/stop-and-destroy.md` | X1, X2, X3 | 12 / 11 / 7 / 2 | light |  |
| `operations/update-container-images.md` | X1, X2, X3, X4, X6, X11, X12, X14, X17 | 14 / 23 / 26 / 21 | heavy |  |
| `reference/factsheets/a-infra-lb-ovn.md` | X1, X2, X3, X4, X5, X6, X8, X11, X14, X17 | 67 / 68 / 89 / 61 | heavy | `roles/certificates/templates/openssl-kolla-backend.cnf.j2`, `roles/certificates/templates/openssl-kolla.cnf.j2`, `roles/common/defaults/main.yml` |
| `reference/factsheets/b-mariadb-rabbitmq-keystone.md` | X1, X2, X3, X4, X5, X6, X8, X11, X12, X13 | 28 / 59 / 65 / 115 | heavy | `docker/mariadb/mariadb-base/Dockerfile.j2`, `docker/mariadb/mariadb-server/Dockerfile.j2`, `docker/mariadb/mariadb-server/backup.sh` |
| `reference/factsheets/c-glance-placement-cinder-horizon-heat.md` | X1, X2, X3, X4, X6, X8, X9, X10, X13, X15 | 43 / 41 / 59 / 54 | heavy | `ansible/roles/heat/templates/wsgi-heat-api.conf.j2`, `ansible/roles/placement/templates/placement-api-wsgi.conf.j2`, `ansible/roles/zun/templates/zun.conf.j2` |
| `reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md` | X1, X2, X3, X4, X9, X15, X17, X19 | 45 / 86 / 62 / 107 | heavy | `ansible/roles/common/templates/conf/output/01-es.conf.j2`, `ansible/roles/common/templates/conf/output/03-opensearch.conf.j2`, `ansible/roles/kuryr/defaults/main.yml` |
| `reference/factsheets/e-host-bootstrap-ops-playbooks.md` | X1, X2, X3, X4, X7, X8, X9, X14, X17, X19 | 50 / 59 / 25 / 44 | heavy | `docker/mariadb/mariadb-server/extend_start.sh`, `roles/certificates/templates/openssl-kolla-backend.cnf.j2`, `roles/common/tasks/config.yml` |
| `reference/factsheets/index.md` | X1, X2, X9, X19 | 16 / 10 / 11 / 13 | medium | `docker/rabbitmq/rabbitmq/extend_start.sh`, `roles/telegraf/templates/telegraf.conf.j2` |
| `reference/findings.md` | X1, X2, X3, X4, X6, X8, X12, X14, X17 | 24 / 18 / 25 / 23 | heavy | `roles/common/tasks/config.yml`, `roles/common/tasks/main.yml` |
| `reference/generated-inventory.md` | X4, X9, X10, X11, X13, X14, X15, X17, X18 | 0 / 0 / 0 / 0 | heavy |  |
| `reference/glossary.md` | X1, X2, X3, X6, X8 | 9 / 16 / 7 / 16 | heavy | `roles/common/tasks/config.yml` |
| `reference/index.md` | X2 | 0 / 0 / 0 / 0 | light |  |
| `reference/listings/index.md` | X2 | 2 / 1 / 0 / 1 | medium |  |
| `reference/method-and-limits.md` | X1, X2, X8 | 7 / 1 / 1 / 7 | medium |  |
| `risk/index.md` |  | 0 / 0 / 0 / 0 | light |  |
| `risk/risk-register.md` | X1, X2, X3, X4, X6, X9, X11, X12, X13, X14, X15, X17, X19 | 32 / 39 / 36 / 73 | heavy | `docker/rabbitmq/rabbitmq-4-1/rabbitmq_packages_rpm.rocky`, `docker/rabbitmq/rabbitmq/apt_preferences_rabbitmq.ubuntu`, `mariadb_recovery.yml` |
| `risk/small-change-large-workload.md` | X1, X4, X6, X14 | 4 / 10 / 11 / 14 | medium | `roles/common/defaults/main.yml`, `roles/common/tasks/check-containers.yml`, `roles/common/tasks/config.yml` |
| `risk/tag-index.md` | X1, X17, X19 | 0 / 1 / 9 / 4 | medium |  |
| `risk/tags.md` | X1, X2, X3, X4, X5, X6, X8, X11, X12, X14, X17, X18, X19 | 14 / 29 / 65 / 45 | heavy | `mariadb_backup.yml`, `mariadb_recovery.yml`, `roles/common/handlers/main.yml` |
| `start/conventions.md` | X2, X3, X4, X13, X15, X17 | 2 / 6 / 5 / 10 | medium |  |
| `start/find-it-fast.md` | X4, X8, X17 | 0 / 1 / 4 / 5 | medium |  |
| `start/learning-journey.md` | X2, X4, X8 | 0 / 0 / 0 / 0 | light |  |
| `start/ten-things-to-know.md` | X1, X2, X4, X6, X8, X17 | 4 / 9 / 7 / 5 | medium |  |
| `troubleshooting/index.md` | X2, X3, X4, X8, X11, X14, X17, X19 | 0 / 0 / 1 / 0 | medium |  |
| `troubleshooting/known-bugs-and-limitations.md` | X1, X4, X5, X8, X14, X19 | 17 / 10 / 13 / 41 | heavy | `docker/rabbitmq/rabbitmq/extend_start.sh`, `roles/certificates/templates/openssl-kolla-backend.cnf.j2`, `roles/common/tasks/config.yml` |
| `troubleshooting/open-questions.md` | X2, X12, X14, X19 | 17 / 5 / 8 / 15 | heavy | `docker/rabbitmq/rabbitmq/apt_preferences_rabbitmq.ubuntu`, `docker/rabbitmq/rabbitmq/extend_start.sh` |
| `troubleshooting/what-is-not-known.md` | X2, X3, X8, X9, X14, X17 | 1 / 1 / 1 / 1 | medium |  |

Summary: 31 heavy, 30 medium, 8 light. The heaviest are the fact sheets A, B, C, D (about 100 to 180 citations to
rewrite each), `concepts/kolla-images.md`, `concepts/deployment-execution-flow.md`, `risk/tags.md`,
`risk/risk-register.md`, `components/nova-deep-dive.md` and `components/common.md`.

## 3. Suggested lots for the re-study

Same order and same pages as the 2025.1 re-study, so each lot can be compared with its 2025.1 version.

1. **Lot 1 — Method and foundations:** `reference/method-and-limits.md`, `concepts/repository-architecture.md`
   (X1, X3, X4, X5, X9), `reference/glossary.md`, `start/conventions.md`. Choose the ansible-core version (proposal:
   2.20.12) and re-read the extra-vars merge in it (X2, X3). Decide here whether `components/common.md` keeps its URL
   (X4).
2. **Lot 2 — Regenerated material:** `reference/listings/index.md` and the two listings (new ansible-core, new task
   names), `reference/generated-inventory.md`, component service cards / `components/index.md`, `risk/tag-index.md`
   (X2, X9, X10: `logs`, `kolla_toolbox`, `cron`, `fluentd`, `prometheus-node-exporters` added; seven roles removed).
3. **Lot 3 — Execution model:** `concepts/deployment-execution-flow.md`, `risk/tags.md`,
   `operations/controlled-batches.md`, `concepts/compute-scaling-and-performance.md`, `reference/findings.md`
   (X2, X3, X4, X6, X9, X12: which containers the prefetch change restarts).
4. **Lot 4 — Images and start path:** `concepts/kolla-images.md`, `troubleshooting/open-questions.md` (X8, X11,
   X12, X13).
5. **Lot 5 — Shared infrastructure:** `components/common.md` (the four roles of X4), `operations/apply-common-changes.md`,
   `components/haproxy-keepalived.md`, `reference/factsheets/a-infra-lb-ovn.md`, `components/openvswitch.md`,
   `components/ovn.md`, `components/chrony.md`, `components/iscsi.md`, `components/memcached.md` (X4, X5, X16, X17).
6. **Lot 6 — Stateful services:** `components/rabbitmq.md`, `components/mariadb.md`, `operations/database-operations.md`,
   `operations/change-control-plane-membership.md`, `components/keystone.md`,
   `reference/factsheets/b-mariadb-rabbitmq-keystone.md` (X5, X11, X12, X13).
7. **Lot 7 — Nova and Neutron:** `components/nova-deep-dive.md`, `components/nova.md`, `operations/reconfigure-nova.md`,
   `components/neutron.md`, `operations/reconfigure-neutron.md`, `operations/add-a-compute-node.md` (X13, X14, X18).
8. **Lot 8 — Other services:** `components/cinder.md`, `glance.md`, `manila.md`, `horizon.md`, `octavia.md`,
   `placement.md`, `heat.md`, `barbican.md`, `swift.md` (kept as the "removed" page of 2025.1),
   `reference/factsheets/c-…md`, `reference/factsheets/d-…md`, `reference/factsheets/index.md`,
   `components/dependencies.md` (X10, X13, X15, X16).
9. **Lot 9 — Host and ops playbooks:** `reference/factsheets/e-host-bootstrap-ops-playbooks.md`,
   `operations/update-container-images.md`, `operations/stop-and-destroy.md`, `operations/predict-a-run.md`,
   `operations/reconfigure-a-service.md`, `operations/pre-execution-checklist.md`, `operations/command-quick-lookup.md`
   (X3, X6, X7, X19).
10. **Lot 10 — Synthesis pages (last):** `risk/risk-register.md`, `risk/small-change-large-workload.md`,
    `troubleshooting/index.md`, `troubleshooting/known-bugs-and-limitations.md` (with X20),
    `troubleshooting/what-is-not-known.md`, `start/ten-things-to-know.md`, `start/learning-journey.md`,
    `start/find-it-fast.md`, `operations/index.md`, `concepts/index.md`, `components/index.md` (text),
    `reference/index.md`, `risk/index.md`, `index.md`, with the release steps (`docs/day2/2026.1.toml`, `academy.toml`,
    README). The default release of the site stays as it is; changing it is a separate decision.

## 4. To be confirmed by the community

The study rests on reading code, and no lab run is planned (decision of 2026-11-25): these points stay [NOT AVAILABLE]
in the pages, to be confirmed by the community. Most need a cloud installed in 2025.1 and upgraded to 2026.1; the
ones marked "fresh" can be checked on the Quick lab, which deploys 2026.1. Feedback goes through an
[issue on the repository](https://github.com/OzarLand/ozarland-academy/issues).

| Test | Change | What the code does not settle |
|---|---|---|
| Upgrade 2025.1 → 2026.1 with the 2025.1 inventory (`kolla-logs`, `kolla-toolbox`) | X4, X5 | whether the `logs` and `kolla_toolbox` plays are skipped, and whether the next task that uses the `kolla_toolbox` module fails on the missing `ansible-runner` |
| `kolla-ansible upgrade -t keystone` before any full run | X5 | the same failure when the toolbox is still the 2025.1 image |
| `kolla-ansible prechecks` with the default registry (fresh) | X7 | the failure message, and that `--use-test-images` passes |
| First 2026.1 run on a cloud with overrides that use `{% if %}` blocks | X2 | which rendered files change with `lstrip_blocks`, and which containers restart |
| First 2026.1 run after the upgrade, no config change | X6, X12, X16 | which containers restart (prefetch 50, HAProxy TLS text, CA bundle path), as listed by `comparison_failures` |
| Upgrade of a three-node Galera cluster from MariaDB 10.11 to 11.4 | X11 | duration, SST method used, client errors through ProxySQL |
| Upgrade with the `mariadb_clustercheck` containers present | X11 | that they are removed, and that the old clustercheck port is free afterwards |
| Upgrade with APIs moving from Apache to uWSGI | X13 | API downtime per service, and the leftover Apache files |
| `deploy` (not `upgrade`) on a 2025.1 cloud with `glance_tls_proxy` | X13 | whether the old proxy container stays and holds the port |
| First 2026.1 run on network nodes (agent wrappers on, three new server containers) | X14 | data-plane effect on routers and DHCP |
| Copy the new Cinder groups into an existing inventory | X15 | where `cinder_volume` runs afterwards, and what is left on the storage hosts |
| RabbitMQ 4.1 → 4.2 upgrade | X12 | duration, and what clients see |
| `kolla-mergepwd` skipped before the upgrade | X12 | the failure when `rabbitmq_monitoring_password` is missing |
| CloudKitty on the old default backend | X10 | what happens to the rated data when the default becomes `sqlalchemy` |
| Horizon behind HAProxy (port 8080) | X16 | firewall or monitoring rules that expected the old port |
| Hosts on Rocky 9 with 2026.1 | X7, X8 | whether containers on Rocky 10 images run on a Rocky 9 host while the hosts are moved |
| `kolla-ansible check` with one unhealthy container (fresh) | X20 | that 22.2.0 does not fail, and that `stable/2026.1` does |
| Fluentd with `opensearch_address` set to an external cluster | X17, X20 | that 22.2.0 ships the logs to the `opensearch` group instead |

## 5. Found during the lots

The lots read more of the 2026.1 tree than the change map did. What they added, with the page that now holds the
evidence; the pages are the reference, this list is the working record.

| Item | Change | Where it is now |
|---|---|---|
| X21 | `genconfig` can restart `cinder_volume` (Huawei), `neutron_ovn_vpn_agent`, and `prometheus_node_exporter` with `prometheus_cadvisor`; the 2025.1 Placement case is gone | F24, `concepts/deployment-execution-flow.md` |
| X22 | The Podman worker has no `compare_container` of its own; both engines use the shared one, which now runs every check and returns `comparison_failures` | `concepts/repository-architecture.md` §6 |
| X23 | `-t common` reaches only the `logs` and `kolla_toolbox` plays: F2 and R25 apply again in part | F2, R25, `operations/apply-common-changes.md` |
| X24 | `prechecks` requires ansible-core 2.19 or 2.20 | F26, fact sheet E |
| X25 | `prometheus-node-exporters` has an empty `check.yml`; 22.2.0's `check` misses unhealthy containers | F25 |
| X26 | MariaDB recovery re-renders `galera.cnf` with `pc.bootstrap` instead of an exec | `components/mariadb.md`, fact sheet B |
| X27 | The `/etc/timezone` volume is removed from the container definitions: on Debian and Ubuntu every 2025.1 container is recreated on the first 2026.1 run | R26, `operations/predict-a-run.md` §2 |
| X28 | ProxySQL 3 is the only image | R8, `components/haproxy-keepalived.md` |
| X29 | OVN: `/run/ovn` shared volume, relay arguments simplified | `components/ovn.md` |
| X30 | `openvswitch_vswitchd` runs with `pid_mode: host`: recreated on the first 2026.1 run | R7, `components/openvswitch.md` |
| X31 | The memcached HAProxy frontend is gone; `iscsid` for Cinder depends on the LVM backend | F28, R35 |
| X32 | The certificates role uses `community.crypto`; renewal behaviour is [NOT AVAILABLE] | `troubleshooting/known-bugs-and-limitations.md` |
| X33 | RabbitMQ 4.2 only, monitoring user, prefetch 50 rendered inside the stream fanout block; the version check lists the allowed jumps | R10, R26, R28 |
| X34 | Galera flush setting, `rsync` SST switch undone, clustercheck removed by the upgrade | F30, F31, R9 |

Corrections to sections 1 to 4: X11, the internal HAProxy path to MariaDB is gone (ProxySQL only, the HAProxy service
of the role is the external load balancer only); X12, Kolla-Ansible 2025.1 used RabbitMQ 4.0, not 4.1, and the
monitoring password already existed in 2025.1. Also new: Horizon listens on 8080 behind HAProxy; the `influxdb`,
`kuryr`, `redis`, `telegraf`, `venus`, `zun` and `ironic-inspector` roles are removed with no cleanup; the Docker
handlers of ansible-collection-kolla are merged, so a proxy change restarts Docker.

Findings F23 to F33, risks R34 and R35, and open questions Q24 and Q25 come from the lots. Lot 10 also made 2026.1 the
default release of the module, at Soufian's request (2026-11-30), instead of leaving the default as it was.
