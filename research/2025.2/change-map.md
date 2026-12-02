# Change map 2025.1 → 2025.2 (working notes for the 2025.2 re-study)

Working document, not a site page. It lists what changed between the two studied trees in the parts of the code that
decide what Day-2 commands do, and which 2025.1 pages each change touches. Every item below was checked by reading or
diffing the two source trees; it is a map for the re-study, not a substitute for it: each 2025.2 page must still
re-read its own statements in the 2025.2 sources (CONTRIBUTING.md, "Adding a release").

2025.2 (Flamingo) is the release between the two SLURP releases 2025.1 and 2026.1. The 2026.1 study jumped over it;
this study goes forward from 2025.1 by one release. Many items of `research/2026.1/change-map.md` (written for the jump
2025.1 → 2026.1) already happen in 2025.2; each item below says so when it does, and what 2025.2 does **not** have yet.
The 33 release notes added between the two tags were read as pointers only.

## 0. Sources and conventions

2025.2 is still maintained, so it has no `-eom` tag. The study is pinned to the last point release.

| Source | 2025.2 (studied) | 2025.1 (compared against) |
|---|---|---|
| kolla-ansible | tag `21.3.0`, commit `50d85c5` (2026-08-31), `openstack_release: "2025.2"` (`ansible/group_vars/all/common.yml:308`) | tag `2025.1-eom`, commit `7222f0f` (`openstack_release: "2025.1"`, `group_vars/all.yml:795`) |
| kolla (images) | tag `21.3.0`, commit `7fdda0c` (2026-08-31) | tag `2025.1-eom`, commit `c4b53a2` |
| ansible-collection-kolla | no 2025.2 tag; kolla-ansible `requirements.yml:5` pins `stable/2025.2`; studied at commit `30de60c` (2026-11-23), what `kolla-ansible install-deps` fetches today | tag `2025.1-eom`, commit `09189c7` |
| ansible-core | 2.19.15, the last 2.19, within `ansible-core>=2.18,!=2.19.0,<2.20` (`requirements.txt:14`) | 2.18.20 |

`stable/2025.2` has 24 commits after `21.3.0` (at `0d64609`, 2026-11-30). They are not part of the study; the fixes
that change operator-visible behaviour are listed in X19 so the pages can say "fixed after 21.3.0".

Note on dates: `2025.1-eom` (2026-10-22) is later than `21.3.0` (2026-08-31). A few fixes backported to
`stable/2025.1` after August 2026 are in the base study but not in 21.3.0 (for example the operator-provided
`qemu.conf` and `libvirtd.conf` templates, X19). The pages must not carry them over as 2025.2 behaviour.

Conventions of this file:

- kolla-ansible paths are repository-relative (`ansible/site.yml:87`, `kolla_ansible/cli/commands.py:22`); kolla paths
  start with `docker/` or `kolla/`; collection paths start with `roles/` and are marked "collection". "2025.2 `x:n`"
  is a 2025.2 line, "2025.1 `x:n`" the old behaviour.
- Labels: [CODE] = read in the code; [NOT AVAILABLE] = the sources do not establish it. Items marked "re-read" are
  pointers for the re-study, not conclusions.
- `diff -rq` of the two kolla-ansible trees (excluding `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`): 434 entries;
  the largest role diffs are `neutron` (603 lines), `ironic` (536), `common` (414), `keystone` (260), `mariadb` (232)
  and `valkey` (180).

## 1. Cross-cutting changes 2025.1 → 2025.2

Short IDs (X1…X19) are used in the impact table (§2). The lots add their own items from X20 on.

### X1 — `group_vars/all.yml` is split into 56 files [CODE]

- **No longer holds:** "the defaults live in `ansible/group_vars/all.yml`". In 2025.2 the file is gone; the defaults
  are in `ansible/group_vars/all/<topic>.yml`, 56 files (`common.yml`, `database.yml`, `haproxy.yml`, `nova.yml`, …).
  `group_vars/baremetal.yml` becomes `group_vars/baremetal/ansible-python-interpreter.yml`.
- Unlike 2026.1, the values keep their 2025.1 YAML style: `enable_fluentd: "yes"` (`group_vars/all/fluentd.yml:2`).
- Parsed with a YAML loader, the old file holds 831 variables and the new set 810: 32 removed (Redis, Venus,
  ironic-inspector, VMware, `neutron_legacy_iptables`, `mariadb_clustercheck_port`, `proxysql_version`; X8, X9), 11
  added (`docker_image_url`, `enable_ironic_pxe_filter`, `keystone_listen_port`, the `nova_database_*` and
  `nova_cell0_database_*` variables moved from the nova roles), 19 with another value (X9, X13 and the coordination
  backends of X8).
- Two `database_*` variables are defined twice, in `common.yml` and `database.yml`, with the same value
  (`database_enable_tls_backend` and `database_enable_tls_internal`, `group_vars/all/common.yml:366-367` and
  `group_vars/all/database.yml:10-11`). Ansible loads the directory in alphabetical order, so `database.yml` wins.
- `docker_image_url` (`group_vars/all/common.yml:31`) replaces the long registry expression in every
  `*_image` default; same value.
- Operator impact: none by itself, but every page that tells the reader where a default lives must point to the new
  file. 550 citations of `group_vars/all.yml` in the 2025.1 pages have no target any more (§2).

### X2 — ansible-core 2.18 or 2.19; override templates marked trusted [CODE]

- `requirements.txt:14`: `ansible-core>=2.18,!=2.19.0,<2.20` (2025.1 `>=2.17,<2.19`). The prechecks enforce it:
  `ansible_version_min: '2.18'`, `ansible_version_max: '2.19'` (`ansible/roles/prechecks/vars/main.yml:4-5`). The
  `kolla_toolbox` image carries `ansible-core==2.19.*` (kolla `docker/kolla-toolbox/Dockerfile.j2:81`).
- ansible-core 2.19 brought the new templating engine ("data tagging"). `merge_configs` and `merge_yaml` mark the
  override file as trusted when the function exists (`ansible/action_plugins/merge_configs.py:23-32,164`,
  `merge_yaml.py:31-34,104`). Unlike 2026.1, there is **no** `lstrip_blocks` change: overrides render as in 2025.1.
- Task names keep their 2025.1 form (`"{{ kolla_role_name | default(project_name) }} | Check containers"`,
  `ansible/roles/service-check-containers/tasks/main.yml:4`); the 2026.1 rename has not happened yet.
- `lib/ansible` citations of the 2025.1 pages (ansible-core 2.18.20) need a re-read in 2.19.15.

### X3 — CLI: `migrate-valkey` removed, nothing else [CODE]

- `kolla_ansible/cli/commands.py` differs from 2025.1 only by the removal of the `MigrateValkey` class (2025.1
  `commands.py:520-532`, `setup.cfg:77`) and of `ansible/migrate-valkey.yml`. `kolla_ansible/ansible.py` is unchanged.
- **Still holds:** `ANSIBLE_SERIAL = 0`, `reconfigure` and `upgrade` force `kolla_serial=0`, the extra-vars order of
  2025.1, the playbook names `mariadb_backup.yml` / `mariadb_recovery.yml`. The `kolla_action` additions of 2026.1 are
  not in 2025.2.

### X4 — `cron` and `fluentd` leave the `common` role [CODE]

- 2025.1 had one play "Apply role common" on `cron`, `fluentd`, `kolla-logs`, `kolla-toolbox`, tag `common`
  (2025.1 `ansible/site.yml:88-103`). In 2025.2:

  | Play | Hosts | Tags |
  |---|---|---|
  | `common` (`site.yml:87-100`) | `kolla-logs`, `kolla-toolbox` | `common` |
  | `cron` (`site.yml:102-114`) | `cron` | `cron` |
  | `fluentd` (`site.yml:116-129`) | `fluentd` and `enable_fluentd_True` | `fluentd` |

- **No longer holds:** "`-t common` updates fluentd, cron and kolla-toolbox". In 2025.2 `-t common` reaches the
  `kolla_logs` volume and `kolla_toolbox`; `cron` and `fluentd` need their own tags. The inventory group names stay
  `kolla-logs` and `kolla-toolbox` (renamed only in 2026.1).
- The `common` role keeps `kolla_toolbox` (`ansible/roles/common/defaults/main.yml:2-13`), the log volume
  (`tasks/bootstrap.yml:2-16`) and the openrc / `clouds.yaml` templates. The logrotate templates move to
  `ansible/roles/cron/templates/`, the Fluentd templates and filter plugin to `ansible/roles/fluentd/`.
- `kolla.target` is no longer written by kolla-ansible: ansible-collection-kolla writes it in `bootstrap-servers`
  (collection `roles/baremetal/tasks/post-install.yml:44-49`, X17).
- Pages hit hardest: `components/common.md`, `operations/apply-common-changes.md`, `risk/tags.md`.

### X5 — Prechecks: EL9 hosts refused [CODE]

- Host OS (`ansible/roles/prechecks/vars/main.yml:11-19`): CentOS `10`, Debian `bookworm`, Rocky `10`, Ubuntu `noble`.
  2025.1 also accepted CentOS and Rocky `9`. A Rocky 9 cloud must move its hosts to Rocky 10 before the 2025.2
  prechecks pass; how is outside Kolla-Ansible [NOT AVAILABLE].
- No registry check (the `--use-test-images` precheck of 2026.1 does not exist in 2025.2).

### X6 — Images: Rocky 10 and CentOS Stream 10 [CODE]

- kolla `kolla/common/config.py:27-32`: base images Rocky Linux `10`, CentOS `stream10`, Debian `bookworm`, Ubuntu
  `24.04` (2025.1: `9`, `stream9`, `bookworm`, `24.04`). Kolla-Ansible follows
  (`kolla_base_distro_version_default_map`, `ansible/group_vars/all/common.yml:223-228`), so the default tag is
  `2025.2-rocky-10` (`openstack_tag`, `common.yml:310`).
- On Rocky the image OS changes under every container at the upgrade. The per-distribution repository files of
  2025.1 (`docker/base/*.repo`, `kolla/template/repos-el10.yaml`) are folded into `kolla/template/repos.yaml`.

### X7 — Plays added, removed and moved [CODE]

- Removed: `redis`, `venus` (X8).
- Added: `cron`, `fluentd` (X4), `prometheus-node-exporters` (`site.yml:473`, X14).
- Moved: `opensearch` now runs right after `loadbalancer` (`site.yml:350`; in 2025.1 after `keystone`).
- The `common` play changes hosts (X4). The play order of the other services is unchanged.
- The listings, the generated inventory and the tag index of lot 2 must be regenerated.

### X8 — Removed services and options [CODE]

- Services: Redis (Valkey only; the `redis` role and group are gone, `cinder`, `designate`, `ironic`, `masakari`
  coordination and Octavia's jobboard use `valkey`), Venus, ironic-inspector (replaced by `ironic-pxe-filter`, off by
  default, `group_vars/all/ironic.yml:6`; inventory group `ironic-dnsmasq`, `inventory/multinode:362`).
- Options: VMware drivers (`glance_backend_vmware`, `cinder_backend_vmwarevc_vmdk`, the NSX/DVS Neutron plugins),
  `neutron_legacy_iptables`.
- **Still present in 2025.2** (removed only in 2026.1): Zun, Kuryr, InfluxDB, Telegraf; `cloudkitty_storage_backend`
  still defaults to `influxdb` (`group_vars/all/cloudkitty.yml:12`); `distro_python_version`.

### X9 — MariaDB: ProxySQL only, `clustercheck` removed, MariaDB 11.4 [CODE]

- `enable_proxysql: "{{ enable_mariadb }}"` (`group_vars/all/proxysql.yml:2`; 2025.1 `"yes"`), `mariadb_loadbalancer:
  proxysql` and `mariadb_backup_target: replica` (`group_vars/all/mariadb.yml:32-33`; 2025.1 chose with
  `enable_proxysql`). The internal HAProxy service of the `mariadb` role is gone; HAProxy remains only for an external
  load balancer (`external_haproxy_members`, `ansible/roles/mariadb/defaults/main.yml:34`).
- `mariadb_clustercheck` is gone: the health check is MariaDB's `healthcheck.sh` with a `healthcheck.cnf`
  (`mariadb/defaults/main.yml:58`, kolla `docker/mariadb-server/Dockerfile.j2:42-45`). The upgrade removes the old
  containers (`ansible/roles/mariadb/tasks/upgrade.yml:24-33`).
- kolla moves the image to `docker/mariadb-server/` and to **MariaDB 11.4** (`Dockerfile.j2:43`,
  `kolla/template/repos.yaml:44,86,156`; 2025.1 used 10.11). The upgrade switches Galera's SST to `rsync` during the
  run, then back to `mariabackup` (`mariadb/tasks/upgrade.yml:2-22`). The rolling 10.11 → 11.4 Galera upgrade:
  **to be confirmed by the community**.

### X10 — RabbitMQ 4.1 [CODE]

- kolla installs `rabbitmq-server-4.1.*` from one image directory (`docker/rabbitmq/Dockerfile.j2:27`; 2025.1 4.0, in
  `docker/rabbitmq/rabbitmq/`). 4.0 → 4.1 is a minor step accepted by the version check
  (`ansible/roles/rabbitmq/tasks/version-check.yml`, re-read in lot 6).
- **Still holds:** `om_rabbitmq_qos_prefetch_count: "1"` (`group_vars/all/common.yml:291`) and
  `rabbitmq_monitoring_user: ""` (`group_vars/all/rabbitmq.yml:8`); the 2026.1 changes are not in 2025.2.

### X11 — uWSGI for most APIs; Neutron TLS proxy removed [CODE]

- Roles that include `service-uwsgi-config`: 3 in 2025.1 (cinder, nova, placement), 13 in 2025.2 (aodh, cinder,
  gnocchi, heat, horizon, ironic, keystone, masakari, neutron, nova, octavia, placement). Each of them except Neutron
  keeps a `*_wsgi_provider` variable, default `"uwsgi"` (e.g. `ansible/roles/heat/defaults/main.yml:274`); Apache stays
  available. Barbican, Glance, Manila, Designate and the others still run as in 2025.1.
- `neutron-server` runs under uWSGI (`ansible/roles/neutron/defaults/main.yml:12`); `neutron_tls_proxy` is removed by
  the upgrade (`ansible/roles/neutron/tasks/upgrade.yml:3-10`). `glance_tls_proxy` remains
  (`ansible/roles/glance/defaults/main.yml:39`).
- Keystone federation needs Apache (`mod_auth_openidc`): a `keystone_httpd` container runs beside uWSGI Keystone when
  federation is on (`ansible/roles/keystone/defaults/main.yml:47-50`). Re-read in lot 6.
- API downtime when each API moves from Apache to uWSGI at the upgrade: **to be confirmed by the community**.

### X12 — Neutron: three new server containers, agent wrappers on by default [CODE]

- New services `neutron-rpc-server`, `neutron-periodic-worker`, `neutron-ovn-maintenance-worker`
  (`ansible/roles/neutron/defaults/main.yml:33-59`), each with its inventory group (`inventory/multinode:273,276,286`).
- `neutron_agents_wrappers: "yes"` (`defaults/main.yml:709`; 2025.1 `"no"`): the DHCP, L3 and metadata helpers run
  in wrapper containers. What changes on the network nodes at the first 2025.2 run: **to be confirmed by the
  community**.
- NSX/DVS plugin conditions and `KOLLA_LEGACY_IPTABLES` are gone (X8).

### X13 — HAProxy, Horizon and TLS details [CODE]

- Horizon listens on `8080` when HAProxy is enabled (`horizon_listen_port`, `group_vars/all/horizon.yml:48`).
- On EL images the CA bundle path is `ca-bundle.crt`, no longer `ca-bundle.trust.crt` (`haproxy_backend_cacert`,
  `group_vars/all/haproxy.yml:18`; `rabbitmq_cacert`, `group_vars/all/rabbitmq.yml:12`).
- **Still holds:** `kolla_haproxy_ssl_settings: "modern"` written with the `no-tlsv12` list
  (`group_vars/all/haproxy.yml:24,42-44`).

### X14 — Logging and monitoring [CODE]

- The `fluentd` role (X4). Fluentd sends to the OpenSearch nodes of the `opensearch` group directly
  (`ansible/roles/fluentd/templates/conf/output/03-opensearch.conf.j2:6`); 2025.1 sent to `opensearch_address`
  (2025.1 `roles/common/templates/conf/output/03-opensearch.conf.j2:6`). A cloud that set `elasticsearch_address` to an
  external cluster loses its log shipping; the fix (`9a49b33` on `stable/2026.1`) is not on `stable/2025.2` at
  `0d64609`.
- `prometheus_node_exporter` and `prometheus_cadvisor` move to the `prometheus-node-exporters` role and play (X7).

### X15 — Container module details [CODE]

- `kolla_container_facts` gets `args.get_all_containers` to list stopped containers too
  (`ansible/library/kolla_container_facts.py:166-170`).
- Null or empty entries in `volumes` are filtered out by both workers (`ansible/module_utils/kolla_docker_worker.py:480-484`,
  `kolla_podman_worker.py:735-739`).
- `compare_container` is unchanged (no `comparison_failures` before 2026.1).

### X16 — `kolla-ansible check` never reports unhealthy containers [CODE]

- The task filters on `value.Status` (`ansible/roles/service-check/tasks/main.yml:31-32`), but
  `kolla_container_facts` returns the inspect data, where the health is under `State.Health.Status`
  (`ansible/library/kolla_container_facts.py:178-179`). 2025.1 used `value.State.Health.Status`. Missing or stopped
  containers are still reported (`service-check/tasks/main.yml:12-24`). Fixed after 21.3.0 by `68d82d9` (X19). The
  2026.1 study attributed the break to the 2026.1 lint rework; it is already in 2025.2 (§5).

### X17 — bootstrap-servers (ansible-collection-kolla) [CODE]

- `kolla.target` is written by the collection (`roles/baremetal/tasks/post-install.yml:44-49`, collection).
- The Docker handlers are merged: "Restart docker" now does the daemon reload itself (collection
  `roles/docker/handlers/main.yml:2-8`); 2025.1 had a separate "Reload docker service file" handler that notified it.
- Podman gets `kolla.conf` in `containers.conf.d` and a tmpfiles `kolla.conf` (collection
  `roles/podman/tasks/config.yml:68-73,88-94`). `/etc/hosts` lines can take `etc_hosts_api_address`
  (`roles/etc_hosts/tasks/etc-hosts.yml:33-43`). Re-read in lot 9.

### X18 — Nova [CODE, re-read]

- The `nova-manage cell_v2` bootstrap commands run `kolla_copy_cacerts` first (e.g.
  `ansible/roles/nova-cell/tasks/create_cells.yml`, `nova/tasks/map_cell0.yml`). The `nova_database_*` variables move
  to `group_vars/all/nova.yml` (X1). Re-read in lot 7; no change to the compute upgrade order was found.

### X19 — Fixed on `stable/2025.2` after 21.3.0 [CODE for the two read; commit titles for the rest]

Read in the code:

- `kolla-ansible check` unhealthy containers (X16), fixed by `68d82d9`.
- The trailing comma in `DockerWorker.generate_tls()` (`ansible/module_utils/kolla_docker_worker.py:44-45`) makes the
  certificate a tuple; fixed by `019466a`. The 2026.1 study found the function is never called; re-read in lot 3.

From commit titles, to be read in the lots concerned: MariaDB cluster recovery (`c2a77b3`), ProxySQL left the backup
writer out of reads (`78847e8`), MariaDB backup without the CA for database TLS (`b8ed362`), RabbitMQ precheck without
the backend TLS certificate fallback (`bf500bb`), ProxySQL CAs split for internal and backend TLS (`c1a37af`,
stable-only), uWSGI `need-app` (`7725249`), `OS_CACERT` in `octavia-openrc.sh` (`4f39f0f`), operator-provided
`qemu.conf` / `libvirtd.conf` templates (`57fa78f`, already in `2025.1-eom`).

## 2. Impact on the 2025.1 pages

69 pages. "Citations" counts the `path:line` citations of the 2025.1 page; then how the mechanical carry-over
(`remap.py` plus a relocation pass) left them: **same** = every cited line unchanged in the same file, carried over by
line identity; **relocated** = the cited lines found, identical, exactly once elsewhere (another line of the same
file, a `group_vars/all/*.yml` file of X1, or a moved file with the same name); **similar** = the cited lines found in
the same file with every line at least 85 % alike, re-pointed and listed for a re-read; **by hand** = left for the
lot. "Changes" lists the X items whose keywords appear at least twice in the page: a pointer for the writer, not a
judgement. "Rework": heavy = 30 % or more by hand (and at least 15), or 12 X items or more; medium = 15 % or more by
hand, or 7 X items or more; light = the rest.

| Page | Changes (keywords) | Citations total / same / relocated / similar / by hand | Rework |
|---|---|---|---|
| `index.md` | X1, X2, X10, X17 | 3 / 0 / 0 / 0 / 3 | medium |
| `components/barbican.md` | X1, X4, X7, X11 | 42 / 35 / 3 / 0 / 4 | light |
| `components/chrony.md` | X1, X4, X5, X7, X17 | 26 / 21 / 1 / 0 / 4 | medium |
| `components/cinder.md` | X1, X5, X7, X8, X11, X15, X16 | 89 / 71 / 9 / 2 / 7 | medium |
| `components/common.md` | X1, X2, X4, X7, X8, X11, X14, X16 | 52 / 12 / 15 / 2 / 23 | heavy |
| `components/dependencies.md` | X1, X4, X5, X7, X8, X9, X12, X17, X18 | 137 / 85 / 20 / 2 / 30 | medium |
| `components/glance.md` | X1, X7, X8, X11, X15, X16 | 75 / 46 / 15 / 2 / 12 | medium |
| `components/haproxy-keepalived.md` | X1, X4, X7, X9, X16 | 65 / 52 / 8 / 0 / 5 | light |
| `components/heat.md` | X1, X7, X15 | 45 / 36 / 7 / 0 / 2 | light |
| `components/horizon.md` | X1, X4, X7, X8 | 39 / 28 / 5 / 0 / 6 | medium |
| `components/index.md` | X1, X4, X7, X9, X11, X17, X18 | 13 / 11 / 1 / 0 / 1 | medium |
| `components/iscsi.md` | X1, X7, X15, X16, X17 | 39 / 32 / 4 / 0 / 3 | light |
| `components/keystone.md` | X1, X4, X7, X16 | 41 / 35 / 5 / 0 / 1 | light |
| `components/manila.md` | X1, X7 | 49 / 45 / 3 / 0 / 1 | light |
| `components/mariadb.md` | X1, X2, X7, X9, X16 | 83 / 60 / 4 / 0 / 19 | medium |
| `components/memcached.md` | X1, X4, X7, X15, X16 | 30 / 24 / 3 / 0 / 3 | light |
| `components/neutron.md` | X1, X2, X4, X7, X11, X12, X15 | 72 / 51 / 3 / 1 / 17 | medium |
| `components/nova-deep-dive.md` | X1, X2, X4, X7, X9, X11, X15, X16, X17, X18 | 233 / 191 / 22 / 0 / 20 | medium |
| `components/nova.md` | X1, X3, X4, X7, X11, X15, X17, X18 | 80 / 76 / 2 / 0 / 2 | medium |
| `components/octavia.md` | X1, X3, X5, X7, X8, X16 | 93 / 66 / 11 / 2 / 14 | medium |
| `components/openvswitch.md` | X2, X7, X12 | 48 / 48 / 0 / 0 / 0 | light |
| `components/ovn.md` | X1, X7, X16 | 58 / 45 / 10 / 1 / 2 | light |
| `components/placement.md` | X1, X4, X7, X11, X16 | 45 / 36 / 6 / 0 / 3 | light |
| `components/rabbitmq.md` | X1, X3, X4, X5, X7, X10, X16, X18 | 67 / 50 / 7 / 1 / 9 | medium |
| `components/swift.md` | X1, X4, X5, X7 | 3 / 3 / 0 / 0 / 0 | light |
| `concepts/compute-scaling-and-performance.md` | X1, X2, X3, X4, X5, X7, X15, X16, X17, X18 | 172 / 125 / 14 / 2 / 31 | medium |
| `concepts/deployment-execution-flow.md` | X1, X2, X3, X4, X5, X7, X8, X9, X15, X16, X18 | 178 / 155 / 6 / 1 / 16 | medium |
| `concepts/index.md` | X7 | 0 / 0 / 0 / 0 / 0 | light |
| `concepts/kolla-images.md` | X1, X2, X3, X4, X6, X7, X8, X9, X12, X15, X16, X17, X18 | 398 / 332 / 25 / 4 / 37 | heavy |
| `concepts/repository-architecture.md` | X1, X2, X3, X4, X5, X7, X8, X9, X11, X12, X14, X15, X16, X17, X18 | 237 / 191 / 12 / 3 / 31 | heavy |
| `operations/add-a-compute-node.md` | X1, X2, X4, X7, X17, X18 | 52 / 39 / 5 / 2 / 6 | light |
| `operations/apply-common-changes.md` | X1, X2, X3, X4, X7, X8, X14, X15, X16 | 62 / 25 / 11 / 1 / 25 | heavy |
| `operations/change-control-plane-membership.md` | X1, X4, X7, X15, X18 | 50 / 44 / 6 / 0 / 0 | light |
| `operations/command-quick-lookup.md` | X1, X2, X3, X4, X7, X9, X16, X18 | 73 / 61 / 2 / 1 / 9 | medium |
| `operations/controlled-batches.md` | X1, X2, X3, X4, X7, X15, X16, X18 | 91 / 86 / 2 / 1 / 2 | medium |
| `operations/database-operations.md` | X1, X3, X7, X9 | 44 / 30 / 6 / 0 / 8 | medium |
| `operations/index.md` | X1, X2, X4, X5, X7, X15, X16, X17, X18 | 12 / 8 / 3 / 0 / 1 | medium |
| `operations/pre-execution-checklist.md` | X1, X2, X3, X4, X5, X7, X15, X16, X17 | 35 / 28 / 2 / 0 / 5 | medium |
| `operations/predict-a-run.md` | X1, X2, X3, X4, X5, X7, X15, X18 | 37 / 29 / 1 / 1 / 6 | medium |
| `operations/reconfigure-a-service.md` | X1, X3, X4, X7, X9, X15, X17, X18 | 70 / 60 / 2 / 0 / 8 | medium |
| `operations/reconfigure-neutron.md` | X1, X2, X4, X7, X12, X15 | 68 / 49 / 3 / 1 / 15 | medium |
| `operations/reconfigure-nova.md` | X1, X2, X3, X4, X7, X15, X16, X18 | 126 / 114 / 1 / 0 / 11 | medium |
| `operations/stop-and-destroy.md` | X1, X2, X3, X7, X15 | 36 / 32 / 3 / 0 / 1 | light |
| `operations/update-container-images.md` | X1, X2, X3, X4, X7, X9, X15, X16, X18 | 85 / 72 / 4 / 0 / 9 | medium |
| `reference/findings.md` | X1, X2, X3, X4, X5, X7, X12, X15, X16, X18 | 103 / 84 / 3 / 4 / 12 | medium |
| `reference/generated-inventory.md` | X1, X4, X5, X7, X8, X9, X11, X12, X14, X16, X18 | 0 / 0 / 0 / 0 / 0 | medium |
| `reference/glossary.md` | X1, X2, X3, X4, X7, X15, X16, X18 | 58 / 48 / 4 / 0 / 6 | medium |
| `reference/index.md` | X2, X7, X9, X10, X17 | 0 / 0 / 0 / 0 / 0 | light |
| `reference/method-and-limits.md` | X1, X2, X3, X7, X9, X17 | 18 / 12 / 0 / 0 / 6 | medium |
| `reference/factsheets/a-infra-lb-ovn.md` | X1, X2, X3, X4, X5, X7, X9, X15, X16, X17, X18 | 330 / 267 / 39 / 4 / 20 | medium |
| `reference/factsheets/b-mariadb-rabbitmq-keystone.md` | X1, X2, X3, X4, X5, X7, X9, X10, X15, X16, X18 | 380 / 272 / 33 / 3 / 72 | medium |
| `reference/factsheets/c-glance-placement-cinder-horizon-heat.md` | X1, X2, X3, X4, X5, X7, X8, X11, X15, X16, X17, X18 | 421 / 309 / 33 / 8 / 71 | heavy |
| `reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md` | X1, X2, X3, X4, X5, X7, X8, X14, X15, X16, X17, X18 | 449 / 345 / 48 / 5 / 51 | heavy |
| `reference/factsheets/e-host-bootstrap-ops-playbooks.md` | X1, X2, X3, X4, X5, X7, X12, X14, X15, X17, X18 | 457 / 329 / 57 / 3 / 68 | medium |
| `reference/factsheets/index.md` | X1, X2, X3, X4, X5, X7, X9, X15, X17, X18 | 52 / 42 / 3 / 0 / 7 | medium |
| `reference/listings/index.md` | X2, X7, X17 | 4 / 3 / 0 / 0 / 1 | medium |
| `risk/index.md` |  | 0 / 0 / 0 / 0 / 0 | light |
| `risk/risk-register.md` | X1, X2, X3, X4, X5, X7, X8, X9, X10, X11, X12, X15, X16, X17, X18 | 187 / 138 / 11 / 1 / 37 | heavy |
| `risk/small-change-large-workload.md` | X1, X4, X7, X15, X16, X18 | 39 / 28 / 5 / 0 / 6 | medium |
| `risk/tag-index.md` | X1, X3, X4, X7, X17, X18 | 14 / 9 / 3 / 0 / 2 | light |
| `risk/tags.md` | X1, X2, X4, X7, X9, X15, X16, X17, X18 | 202 / 163 / 7 / 1 / 31 | medium |
| `start/conventions.md` | X2, X3, X4, X5, X7, X11, X15, X16, X17, X18 | 23 / 20 / 0 / 1 / 2 | medium |
| `start/find-it-fast.md` | X1, X4, X7, X10, X15, X18 | 10 / 8 / 1 / 0 / 1 | light |
| `start/learning-journey.md` | X2, X4, X5, X7, X8 | 0 / 0 / 0 / 0 / 0 | light |
| `start/ten-things-to-know.md` | X1, X2, X3, X4, X7, X15, X16, X18 | 26 / 21 / 3 / 0 / 2 | medium |
| `troubleshooting/index.md` | X2, X4, X5, X7, X9, X12, X17, X18 | 1 / 1 / 0 / 0 / 0 | medium |
| `troubleshooting/known-bugs-and-limitations.md` | X1, X3, X4, X7, X8, X9, X12, X15, X17, X18 | 81 / 61 / 3 / 1 / 16 | medium |
| `troubleshooting/open-questions.md` | X1, X2, X4, X5, X7, X10, X12, X15, X16, X17, X18 | 53 / 43 / 2 / 1 / 7 | medium |
| `troubleshooting/what-is-not-known.md` | X1, X2, X4, X7, X10, X12, X14, X15, X17 | 4 / 2 / 1 / 0 / 1 | medium |


Summary: 7 heavy, 42 medium, 20 light. Of 6265 citations, 4844 were carried over unchanged, 528 relocated,
62 re-pointed as similar and 831 left for the lots; the fact sheets B to E, `concepts/kolla-images.md`,
`risk/risk-register.md`, `concepts/repository-architecture.md` and `components/dependencies.md` hold most of them.

## 3. Suggested lots for the re-study

Same order and same pages as the 2026.1 re-study (`research/2026.1/change-map.md` §3), so each lot can be compared
with its 2025.1 and 2026.1 versions.

1. **Lot 1 — Method and foundations:** `reference/method-and-limits.md`, `concepts/repository-architecture.md`
   (X1, X3, X4, X7), `reference/glossary.md`, `start/conventions.md`. ansible-core 2.19.15 (X2).
2. **Lot 2 — Regenerated material:** `reference/listings/`, `reference/generated-inventory.md`, component service
   cards / `components/index.md`, `risk/tag-index.md` (X2, X7, X8).
3. **Lot 3 — Execution model:** `concepts/deployment-execution-flow.md`, `risk/tags.md`,
   `operations/controlled-batches.md`, `concepts/compute-scaling-and-performance.md`, `reference/findings.md`
   (X2, X4, X7, X15, X16).
4. **Lot 4 — Images and start path:** `concepts/kolla-images.md`, `troubleshooting/open-questions.md` (X6, X9, X10, X11).
5. **Lot 5 — Shared infrastructure:** `components/common.md`, `operations/apply-common-changes.md`,
   `components/haproxy-keepalived.md`, `reference/factsheets/a-infra-lb-ovn.md`, `components/openvswitch.md`,
   `components/ovn.md`, `components/chrony.md`, `components/iscsi.md`, `components/memcached.md` (X4, X13, X14).
6. **Lot 6 — Stateful services:** `components/rabbitmq.md`, `components/mariadb.md`, `operations/database-operations.md`,
   `operations/change-control-plane-membership.md`, `components/keystone.md`,
   `reference/factsheets/b-mariadb-rabbitmq-keystone.md` (X9, X10, X11).
7. **Lot 7 — Nova and Neutron:** `components/nova-deep-dive.md`, `components/nova.md`, `operations/reconfigure-nova.md`,
   `components/neutron.md`, `operations/reconfigure-neutron.md`, `operations/add-a-compute-node.md` (X11, X12, X18).
8. **Lot 8 — Other services:** `components/cinder.md`, `glance.md`, `manila.md`, `horizon.md`, `octavia.md`,
   `placement.md`, `heat.md`, `barbican.md`, `swift.md`, `reference/factsheets/c-…md`, `reference/factsheets/d-…md`,
   `reference/factsheets/index.md`, `components/dependencies.md` (X8, X11, X13).
9. **Lot 9 — Host and ops playbooks:** `reference/factsheets/e-host-bootstrap-ops-playbooks.md`,
   `operations/update-container-images.md`, `operations/stop-and-destroy.md`, `operations/predict-a-run.md`,
   `operations/reconfigure-a-service.md`, `operations/pre-execution-checklist.md`, `operations/command-quick-lookup.md`
   (X3, X5, X17).
10. **Lot 10 — Synthesis pages (last):** `risk/risk-register.md`, `risk/small-change-large-workload.md`,
    `troubleshooting/*`, `start/*`, the index pages, with the release steps (`docs/day2/2025.2.toml`, `academy.toml`,
    README). The default release of the site stays as it is.

## 4. To be confirmed by the community

The study rests on reading code; no lab run is planned. These points stay [NOT AVAILABLE] in the pages, to be confirmed
by the community through an [issue on the repository](https://github.com/OzarLand/ozarland-academy/issues).

| Test | Change | What the code does not settle |
|---|---|---|
| Upgrade 2025.1 → 2025.2, then `-t common` | X4 | that `cron` and `fluentd` are left untouched by `-t common` and need their own tags |
| Upgrade of a three-node Galera cluster from MariaDB 10.11 to 11.4 | X9 | duration, SST method used, client errors through ProxySQL |
| Upgrade with the `mariadb_clustercheck` containers present, or a cloud that used HAProxy for MariaDB | X9 | that they are removed, and how clients move to ProxySQL |
| Upgrade with APIs moving from Apache to uWSGI | X11 | API downtime per service, and the leftover Apache files |
| First 2025.2 run on network nodes (agent wrappers on, three new server containers) | X12 | data-plane effect on routers and DHCP |
| RabbitMQ 4.0 → 4.1 upgrade | X10 | duration, and what clients see |
| Redis → Valkey for a cloud that still ran Redis in 2025.1 | X8 | what happens to coordination when the `redis` role is gone |
| Hosts on Rocky 9 with 2025.2 | X5, X6 | whether containers on Rocky 10 images run on a Rocky 9 host while the hosts are moved |
| `kolla-ansible check` with one unhealthy container (fresh) | X16 | that 21.3.0 does not fail, and that `stable/2025.2` does |
| Fluentd with `elasticsearch_address` set to an external cluster | X14 | that 21.3.0 ships the logs to the `opensearch` group instead |
| Horizon behind HAProxy (port 8080) | X13 | firewall or monitoring rules that expected the old port |
| `bootstrap-servers` after a `docker_http_proxy` change, and on a host whose 2025.1 drop-in was never applied | X17 | that every changed host restarts Docker in the same flush, and what dockerd runs with on the other |

## 5. Found during the lots

The lots read more of the 2025.2 tree than the change map did. What they added, with the page that now holds the
evidence; the pages are the reference, this list is the working record.

| Item | Change | Where it is now |
|---|---|---|
| X4 | `-t common` no longer reaches cron and fluentd: R25 applies again, F2 holds again in part; R2 now names the `fluentd` and `cron` plays | [R25, R2](../../docs/day2/2025.2/risk/risk-register.md), [F2](../../docs/day2/2025.2/reference/findings.md), [Tags](../../docs/day2/2025.2/risk/tags.md) |
| X20 (new) | `genconfig` can also restart `prometheus_node_exporter` and `prometheus_cadvisor`: the `prometheus-node-exporters` config task notifies unguarded handlers (`roles/prometheus-node-exporters/tasks/config.yml:18-30`, handlers `:2-27`); three narrow cases instead of two | [Conventions](../../docs/day2/2025.2/start/conventions.md), [Execution flow §4](../../docs/day2/2025.2/concepts/deployment-execution-flow.md) |
| X16 | Now F23, which also notes that `prometheus-node-exporters/tasks/check.yml` is empty | [F23](../../docs/day2/2025.2/reference/findings.md) |
| X21 (new) | 21.3.0 renders `qemu.conf` and `libvirtd.conf` from the role templates only (`roles/nova-cell/tasks/config.yml:150-161`); 2025.1-eom honoured operator `qemu.conf.j2` / `libvirtd.conf.j2`; restored by `57fa78f` after the tag. F24, R34 | [F24](../../docs/day2/2025.2/reference/findings.md), [R34](../../docs/day2/2025.2/risk/risk-register.md), [Compute scaling](../../docs/day2/2025.2/concepts/compute-scaling-and-performance.md) |
| X7 | Loadbalancer includes: 37 (only `venus` removed); `site.yml` has 51 `Apply role` plays and 72 plays with the imports; 159 container definitions (161 in 2025.1) | [Execution flow §2](../../docs/day2/2025.2/concepts/deployment-execution-flow.md), [Repository architecture](../../docs/day2/2025.2/concepts/repository-architecture.md) |
| – | `reconfigure` is `deploy` in 54 of 55 roles (skyline includes `deploy.yml`); `nova_cell_database_user` becomes `nova_<cell>` when `nova_cell_name` is set (`roles/nova-cell/defaults/main.yml:161`), for lot 7 | [F5](../../docs/day2/2025.2/reference/findings.md) |
| – | Inherited error fixed: `mariadb` does not render `wsrep-notify.sh` (it did not in 2025.1 either) | [Tags §3.1](../../docs/day2/2025.2/risk/tags.md) |
| X22 (new) | Lot 5: `haproxy` and ProxySQL details: `writer_is_also_reader: 0`, no `proxysql_version`, no `proxysql-ca.pem` (the CA comes with internal database TLS); ProxySQL users carry `shard_id` | [HAProxy and keepalived](../../docs/day2/2025.2/components/haproxy-keepalived.md), [fact sheet A](../../docs/day2/2025.2/reference/factsheets/a-infra-lb-ovn.md) |
| X9 | Lot 6: the MariaDB check goes through the VIP; recovery uses `pc.bootstrap` in `galera.cnf` and waits for every node to be `Synced`; backup only on a host of the default shard (`mariadb_backup_possible`, `roles/mariadb/defaults/main.yml:87`); `upgrade` deploys twice (rsync, then mariabackup); `enable_proxysql: no` leaves no internal database frontend | [MariaDB](../../docs/day2/2025.2/components/mariadb.md), [fact sheet B](../../docs/day2/2025.2/reference/factsheets/b-mariadb-rabbitmq-keystone.md), [fact sheet E §9](../../docs/day2/2025.2/reference/factsheets/e-host-bootstrap-ops-playbooks.md) |
| X10 | Lot 6: the RabbitMQ TLS prechecks no longer fall back to the backend certificate (restored by `bf500bb` after the tag); the CA copy follows `kolla_copy_ca_into_containers` only | [RabbitMQ](../../docs/day2/2025.2/components/rabbitmq.md), [R28](../../docs/day2/2025.2/risk/risk-register.md) |
| X11 | Lot 6: Keystone runs under uWSGI by default; with federation a new `keystone_httpd` container runs Apache in front of it | [Keystone](../../docs/day2/2025.2/components/keystone.md) |
| X12 | Lot 7: the neutron play hosts (`site.yml:689-711`) do not list the three new groups; an inventory carried over from 2025.1 needs them, since the role reads them with no default. F12 no longer holds with the defaults; R6 applies only with the wrappers off | [Neutron](../../docs/day2/2025.2/components/neutron.md), [F12](../../docs/day2/2025.2/reference/findings.md), [R6](../../docs/day2/2025.2/risk/risk-register.md) |
| X8 | Lot 8: the Glance VMware store is removed with no check, so a VMware-only Glance falls back to the file store on its first 2025.2 run (as Swift did in 2025.1); Redis is gone and the Octavia jobboard is Valkey only, with the sentinel name from `valkey_sentinel_monitor_name`; Cinder coordination is Valkey or etcd | R21, R30, [Glance](../../docs/day2/2025.2/components/glance.md), [Octavia](../../docs/day2/2025.2/components/octavia.md), [Cinder](../../docs/day2/2025.2/components/cinder.md) |
| X13 | Lot 8: Horizon listens on 8080 behind HAProxy (`group_vars/all/horizon.yml:48`); the ACME rules apply only with `enable_letsencrypt` | [Horizon](../../docs/day2/2025.2/components/horizon.md) |
| X17 | Lot 9: with the merged Docker handlers, both systemd drop-in tasks notify "Restart docker" (collection `roles/docker/tasks/config.yml:89-126`), so a proxy or Zun drop-in change now restarts Docker at the second flush, on every notified host at once; a drop-in written by 2025.1 and never applied stays unapplied (the task reports unchanged). The registry CA tasks are skipped when `docker_registry_insecure` is set; the Red Hat GPG key is imported with `rpm --import` | R14, [fact sheet E §2](../../docs/day2/2025.2/reference/factsheets/e-host-bootstrap-ops-playbooks.md), [Pre-execution checklist §2](../../docs/day2/2025.2/operations/pre-execution-checklist.md) |
| X5 | Lot 9: the prechecks also fail while `enable_redis` is true (`roles/prechecks/tasks/service_checks.yml:67-72`) and accept ansible-core 2.18 to 2.19; the CI upgrade job no longer skips the RabbitMQ queue checks; `tests/upgrade.sh` is replaced by the `kolla-ansible-upgrade` CI role | [fact sheet E §5](../../docs/day2/2025.2/reference/factsheets/e-host-bootstrap-ops-playbooks.md), R27 |
| – | Inherited error fixed (F16, R26): the unit template and `default_container_dimensions` are unchanged from 2025.1, so on a cloud that ran 2025.1 they no longer cause drift; the first 2025.2 run drifts for the image tag, the uWSGI moves and the neutron agent wrappers. Q20 is re-asked for that step | [F16](../../docs/day2/2025.2/reference/findings.md), [R26](../../docs/day2/2025.2/risk/risk-register.md), [Predict and inspect a run §2](../../docs/day2/2025.2/operations/predict-a-run.md) |

Corrections for the 2026.1 study: the `kolla-ansible check` health filter (2026.1 X20) is already broken in 21.3.0
(X16); the Fluentd `opensearch_address` regression (2026.1 X17) is already in 21.3.0 (X14); the merged Docker handlers, which 2026.1 records as
new (a proxy change restarts Docker), are already in the `stable/2025.2` collection studied here (X17); `kolla.target`
is already written by `bootstrap-servers` in 2025.2.

Findings F23 and F24, risk R34 and items X20 to X22 come from the lots; no new open question was needed (Q20 and Q21
are re-asked for the 2025.1 to 2025.2 step).
