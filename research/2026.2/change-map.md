# Change map 2026.1 → 2026.2 (working notes for the 2026.2 re-study)

Working document, not a site page. It lists what changed between the two studied trees in the parts of the code that
decide what Day-2 commands do, and which 2026.1 pages each change touches. Every item below was checked by reading or
diffing the two source trees; it is a map for the re-study, not a substitute for it: each 2026.2 page must still
re-read its own statements in the 2026.2 sources (CONTRIBUTING.md, "Adding a release").

2026.2 (Hibiscus) follows 2026.1 (Gazpacho) directly. It is not a SLURP release: a cloud reaches it from 2026.1 only.
The 37 release notes added between the two tags were read as pointers only; every item below was checked in the code
unless it says otherwise.

## 0. Sources and conventions

2026.2 is the current release; `23.0.0` is the only release of the series so far. The study is pinned to it.

| Source | 2026.2 (studied) | 2026.1 (compared against) |
|---|---|---|
| kolla-ansible | tag `23.0.0`, commit `4b493ef` (2026-10-12), `openstack_release: "2026.2"` (`ansible/group_vars/all/common.yml:309`) | tag `22.2.0`, commit `a3badc9` (`openstack_release: "2026.1"`, `common.yml:310`) |
| kolla (images) | tag `23.0.0`, commit `27e4241` (2026-10-12); code name `Hibiscus` (`kolla/common/config.py:40`) | tag `22.2.0`, commit `c4e2308` |
| ansible-collection-kolla | no 2026.2 tag; kolla-ansible `requirements.yml:5` pins `stable/2026.2`; studied at commit `ab3f6c2` (2026-10-21), what `kolla-ansible install-deps` fetches today | `stable/2026.1` at `0662888` |
| ansible-core | 2.21.7, the last patch of the highest minor accepted by `ansible-core>=2.20,<2.22` (`requirements.txt:14`) | 2.20.12 |

`stable/2026.2` has 12 commits after `23.0.0` (at `c0130cc`, 2026-11-23). They are not part of the study; the fixes
that change operator-visible behaviour are listed in X18 so the pages can say "fixed after 23.0.0".

Conventions of this file:

- kolla-ansible paths are repository-relative (`ansible/site.yml:144`, `kolla_ansible/cli/commands.py:22`); kolla paths
  start with `kolla/docker/` or `kolla/` (kolla moved its `docker/` tree under `kolla/`, X2); collection paths start with
  `roles/` and are marked "collection". "2026.2 `x:n`" is a 2026.2 line, "2026.1 `x:n`" the old behaviour.
- Labels: [CODE] = read in the code; [NOT AVAILABLE] = the sources do not establish it.
- `diff -r` of the two kolla-ansible trees (without `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`): 322 files differ,
  3359 lines added and 1683 removed. kolla: 203 image directories differ, most of them only by the removed
  `build-date` label.

## 1. Cross-cutting changes 2026.1 → 2026.2

Short IDs (X1…X18) are used in the impact table (§2). The lots add their own items from X19 on.

### X1 — ansible-core 2.20 or 2.21, Python 3.12, `pyproject.toml` [CODE]

- `requirements.txt:14`: `ansible-core>=2.20,<2.22` (2026.1 `>=2.19,!=2.19.0,<2.21`). The prechecks enforce it:
  `ansible_version_min: '2.20'`, `ansible_version_max: '2.21'` (`ansible/roles/prechecks/vars/main.yml:4-5`). A 2026.1
  control host on ansible-core 2.19 must upgrade Ansible first; one on 2.20 can keep it.
- The package metadata moves from `setup.cfg` to `pyproject.toml`; `requires-python = ">=3.12"` (`pyproject.toml:14`;
  2026.1 `python_requires = >=3.11`, `setup.cfg:9`). The command names are unchanged (`pyproject.toml:32-65`). A control
  host on Python 3.11 cannot install 23.0.0.
- `merge_configs` and `merge_yaml` import `trust_as_template` directly (`ansible/action_plugins/merge_configs.py:23`):
  the fallback for older ansible-core is gone, nothing else changes in override rendering.
- The `kolla_toolbox` image installs `ansible-core==2.21.*` (`kolla/docker/kolla-toolbox/Dockerfile.j2:87`).
- `lib/ansible` citations are re-pointed from 2.20.12 to 2.21.7; the ones whose lines changed need a re-read.

### X2 — kolla: `docker/` moves to `kolla/docker/`; no `build-date` label; CentOS Stream gone [CODE]

- Every image directory is now under `kolla/docker/` (e.g. `kolla/docker/base/set_configs.py`). Every kolla citation of
  the 2026.1 pages changes path.
- The `build-date` label is removed from every Dockerfile (`kolla/docker/base/Dockerfile.j2:3`). The image tag
  default becomes `<release>-<base>-<base_tag>` (`kolla/common/config.py`).
- CentOS Stream is no longer a base (`BASE_OS_DISTRO`, `kolla/common/config.py`), nor in Kolla-Ansible
  (`kolla_base_distro_version_default_map`, `ansible/group_vars/all/common.yml`); templates test `kolla_base_distro ==
  'rocky'` where they tested `in ['centos', 'rocky']`.
- `set_configs.py` accepts a `files` section beside `directories` and refuses null keys and glob paths (X13).

### X3 — Prechecks: Debian bookworm and CentOS refused; two checks removed [CODE]

- Host OS (`ansible/roles/prechecks/vars/main.yml:11-17`): Debian `trixie`, Rocky `10`, Ubuntu `noble`. 2026.1 also
  accepted CentOS `10` and Debian `bookworm`. A bookworm cloud must move its hosts to trixie before the 2026.2
  prechecks pass [NOT AVAILABLE: how].
- `inventory_checks.yml` (the `loadbalancer` group check) and the `enable_ceph` check are removed
  (`ansible/roles/prechecks/tasks/main.yml:1-32`).

### X4 — `/etc/localtime` is no longer mounted; `kolla_container` passes `TZ` [CODE]

- 54 role files of 2026.1 mounted `/etc/localtime:/etc/localtime:ro` in their containers; 23.0.0 mounts it nowhere.
- `kolla_container` adds `TZ` to every container's environment, read on the host from `/etc/timezone` or the
  `/etc/localtime` link, `UTC` otherwise (`ansible/module_utils/kolla_container_worker.py:726-749`).
- Consequence: the volumes and the environment of every container differ from what 2026.1 created, so
  `compare_container` reports a change and every container is recreated at the first 2026.2 run, upgrade or not
  (2026.1 X6). The image change of an upgrade restarts them anyway; a `deploy` or `reconfigure` with the 2026.2 code on
  2026.1 images does too. **To be confirmed by the community.**

### X5 — Keystone: the `keystone` container becomes `keystone_api` [CODE]

- Service key `keystone-api`, container `keystone_api`, image `keystone-api`, config directory
  `/etc/kolla/keystone-api/` (`ansible/roles/keystone/defaults/main.yml:3-11`); log file
  `/var/log/kolla/keystone/keystone-api.log` (`ansible/roles/keystone/templates/keystone.conf.j2:7`). kolla builds
  `keystone-api` (`kolla/docker/keystone/keystone-api/`).
- `upgrade` first removes the `keystone` container on every Keystone host (`ansible/roles/keystone/tasks/upgrade.yml:2-8`,
  `ignore_missing`), then configures and starts `keystone_api`. With `kolla_serial=0` (forced by `upgrade`), all hosts
  remove it at the same time: the Keystone API is down on every node until `keystone_api` starts. Duration: **to be
  confirmed by the community**.
- Only `upgrade` removes the old container. The precheck skips the port check when either container exists
  (`ansible/roles/keystone/tasks/precheck.yml:22-33`), so a `deploy` with the 2026.2 code on a 2026.1 cloud leaves
  `keystone` running beside a new `keystone_api` on the same port [NOT AVAILABLE: what happens].
- The HAProxy file `services.d/keystone.cfg` is removed and rewritten under the new service name
  (`ansible/roles/keystone/tasks/loadbalancer.yml:3-7`).
- Operator impact: scripts, monitoring and log shipping that name `keystone` or `keystone.log` must follow.

### X6 — Keystone service user passwords are no longer updated on each run [CODE]

- `update_keystone_service_user_passwords: false` (`ansible/group_vars/all/keystone.yml:19`; 2026.1 `true`). The
  `service-ks-register` role sets `update_password: on_create` unless the variable is true
  (`ansible/roles/service-ks-register/tasks/main.yml:81-85`).
- Consequence: a service password changed in `passwords.yml` reaches the service configuration on `reconfigure` but
  no longer the Keystone user, so the service fails to authenticate unless the operator sets the variable to `true`
  for that run.

### X7 — MariaDB and ProxySQL [CODE]

- The `mariadb` play now runs right after `fluentd`, before `loadbalancer` (`ansible/site.yml:144`; in 2026.1 it ran
  after `loadbalancer`, 2026.1 `site.yml:442`).
- `check.yml` queries `wsrep_cluster_status`, `wsrep_local_state_comment`, `wsrep_ready`, `wsrep_connected` on each node
  directly and asserts Primary/Synced/ON/ON (`ansible/roles/mariadb/tasks/check.yml`); 2026.1 ran `SHOW DATABASES`
  through the VIP.
- `mariadb_healthcheck_start_period: 120` (`ansible/roles/mariadb/defaults/main.yml:57`).
- ProxySQL CA: the precheck now **requires** `proxysql-ca.pem` in `kolla_certificates_dir` when
  `database_enable_tls_internal` and ProxySQL are on and certificates are not externally managed
  (`ansible/roles/loadbalancer/tasks/precheck.yml:99-121`), and the file is always copied
  (`ansible/roles/loadbalancer/tasks/copy-certs.yml:34-45`). A 2026.1 cloud with internal TLS must create it before the
  upgrade.
- `writer_is_also_reader: 2` (`ansible/roles/loadbalancer/templates/proxysql/proxysql.yaml.j2:114`; 2026.1 `0`): the
  backup writer also serves reads.
- `recover_cluster_slave.yml` is new; the backup copies the CA for database TLS; kolla drops
  `backup_replica.sh`. MariaDB stays 11.4.

### X8 — RabbitMQ 4.3 [CODE]

- kolla installs `rabbitmq-server-4.3.*` (`kolla/docker/rabbitmq/Dockerfile.j2:29`; 2026.1 4.2). 4.2 → 4.3 is a minor
  step, allowed by the version check (`ansible/roles/rabbitmq/tasks/version-check.yml`). Restart and container-facts
  tasks retry (release note `bug-2141675`, pointer). The precheck accepts the shared backend certificate
  (`ansible/roles/rabbitmq/tasks/precheck.yml`).

### X9 — Neutron: legacy upgrade, Infoblox and the OVN DHCP agent removed [CODE]

- `neutron_enable_rolling_upgrade` and `legacy_upgrade.yml` are gone: the rolling upgrade is the only path
  (`ansible/roles/neutron/tasks/upgrade.yml`).
- `neutron-infoblox-ipam-agent` (service, inventory group, play host) and `neutron_ovn_dhcp_agent` are removed; with
  OVN the DHCP agent is never enabled (`ansible/roles/neutron/defaults/main.yml`). No task removes an existing
  `neutron_dhcp_agent` or `neutron_infoblox_ipam_agent` container [NOT AVAILABLE: what is left].
- The uWSGI API gets `OS_NEUTRON_CONFIG_FILES` from `neutron_config_files` (`ansible/roles/neutron/tasks/config.yml`,
  `ansible/roles/service-uwsgi-config/templates/uwsgi.ini.j2:49-51`).

### X10 — Nova: aggregates and AZ from the inventory; `nova-mnt` path [CODE]

- New `aggregate.yml`, imported by `deploy.yml:52-53` of `nova-cell` (so by `deploy` and `reconfigure`): with
  `nova_compute_availability_zone` or `nova_compute_aggregates` set (`ansible/roles/nova-cell/defaults/main.yml:537,542`),
  aggregates are created and their hosts reconciled with `purge_hosts: true`
  (`ansible/roles/nova-cell/tasks/aggregate.yml:23-51,78-95`). Reading of the code: once one host has an AZ, every Nova
  aggregate with an AZ loses the hosts that the current cell's inventory does not place in it, including aggregates
  made by hand and hosts of other cells. **To be confirmed by the community.**
- NFS/Quobyte mount base `/var/lib/nova/mnt` → `/var/lib/nova-mnt` (`ansible/roles/nova-cell/defaults/main.yml`).
- The `nova_libvirt` image script check of 2026.1 is removed from `version-check.yml`; SPICE TLS
  (`nova_spice_require_secure`) is new.

### X11 — Removed migration code and options [CODE]

- Redis → Valkey migration (`[redis:children]`, `redis_master_password`, `kolla-mergepwd` copy), the JSON policy files
  (`policy.json`), networking-infoblox, the Horizon `TEMPLATE_DEBUG` and `enable_lb/firewall/vpn` settings.
- The one-time cleanups of the 2025.1 → 2026.1 upgrade are removed: `glance_tls_proxy`, `neutron_tls_proxy`,
  `prometheus_haproxy_exporter`, `mariadb_clustercheck`, the `cinderv3` catalog entries, the `prometheus_v2` volume.
  A cloud that skipped 2026.1 cannot rely on them (2026.2 is reached from 2026.1 only).
- The `common` role directory is gone entirely (2026.1 kept one template).

### X12 — Container module [CODE]

- `group_add` option, compared like `cap_add` (`ansible/module_utils/kolla_container_worker.py`).
- `stop_and_remove_container` also removes the `multi-user.target.wants` symlink of the systemd unit
  (`ansible/module_utils/kolla_systemd_worker.py`).
- The Podman worker creates missing bind-mount source directories (`ansible/module_utils/kolla_podman_worker.py`).

### X13 — Log directories created by `config.json` [CODE]

- Most `*.json.j2` templates now declare `/var/log/kolla` (`fluentd:kolla`, `2775`) and the service log directory in
  `directories`, and set `0664` on `*.log` instead of a recursive `chown` (e.g.
  `ansible/roles/rabbitmq/templates/rabbitmq.json.j2`). `kolla_set_configs` creates each `directories` entry
  (`os.makedirs`) and each `files` entry, then sets owner and mode (kolla `kolla/docker/base/set_configs.py:378-410`);
  a `permissions` path is a glob, so every existing `*.log` of the directory is set to `0664` and the new owner at
  each start (`set_configs.py:488-489`). The directory itself is no longer chowned recursively, so files other than
  `*.log` keep their owner. 34 templates still use `recurse: true` somewhere; `iscsid`, `tgtd` and `ovsdb-relay`
  have no `directories`.

### X14 — Glance privileged mode [CODE]

- `enable_cinder_backend_privileged` (true with iSCSI, Ceph or VAST) decides whether `glance_api` is privileged with
  `/dev` (`ansible/roles/glance/defaults/main.yml`). Clouds with another os-brick backend must set it.

### X15 — Other services [CODE, re-read]

- Alertmanager container health check and HAProxy `GET /-/healthy`; Grafana proxy; CloudKitty HAProxy timeouts; VAST
  Cinder and Manila backends; Ironic per-architecture agent images; OpenSearch `--quiet`; etcd health check follows
  `etcd_protocol`.

### X16 — bootstrap-servers (ansible-collection-kolla `stable/2026.2`) [CODE]

- `docker_metrics_addr` (collection `roles/docker/defaults/main.yml`); Zun Ceph and the Debian osbpo SDK repository
  are gone.
- The Docker GPG key on EL is imported with `ansible.builtin.rpm_key` again (collection `roles/docker/tasks/repo-RedHat.yml`):
  the `rpm --import` workaround of `stable/2026.1` for OpenPGP v6 keys (Rocky Linux 10.3) is not on `stable/2026.2` at
  `ab3f6c2`. **To be confirmed by the community.**

### X17 — Two 2026.1 bugs are still in 23.0.0 [CODE]

- `kolla-ansible check` still filters on `value.Status` (`ansible/roles/service-check/tasks/main.yml:29-32`), so it does
  not report unhealthy containers; fixed after the tag (`6a25bc9`).
- Fluentd still ships to the `opensearch` group and ignores `opensearch_address`
  (`ansible/roles/fluentd/templates/conf/output/03-opensearch.conf.j2:6`); fixed after the tag (`e9c4ff3`).

### X18 — Fixed on `stable/2026.2` after 23.0.0 [commit titles]

`service-uwsgi-config` sets `need-app` (`1170df4`), Designate bind9 on Debian trixie (`cbce677`), trove-api process
name (`35733e3`), `OS_CACERT` in `octavia-openrc.sh` (`74b57de`), the `letsencrypt_cert_server` sample (`1e09905`), and
the two fixes of X17. The other commits are CI only.

## 2. Impact on the 2026.1 pages

69 pages. The citations were first carried over by `remap.py` (a citation is rewritten only when every cited line is
unchanged in the same file). "Carried" counts those; the flagged ones are split by the second pass: **A** = the same
text found elsewhere in the file (or with only `/etc/localtime`, Infoblox or CentOS lines removed); **B** = a close
match with changed text, to re-read; **C** = not found, to rewrite by hand. "Changes" lists the X items whose keywords
appear at least twice in the page, a pointer only. Rework: heavy = 10 C or 30 flagged or more; medium = 3 C or 8
flagged or more.

| Page | Changes (keywords) | Carried / A / B / C | Rework |
|---|---|---|---|
| `components/barbican.md` | X2, X12 | 47 / 1 / 1 / 0 | light |
| `components/chrony.md` | X4 | 27 / 0 / 1 / 1 | light |
| `components/cinder.md` | X2, X4, X11, X12, X13, X17 | 101 / 1 / 5 / 4 | medium |
| `components/common.md` | X2, X12, X13, X17 | 46 / 2 / 3 / 0 | light |
| `components/dependencies.md` | X2, X7, X11 | 146 / 1 / 3 / 2 | light |
| `components/glance.md` | X2, X7, X9, X11, X12, X13, X17 | 78 / 0 / 5 / 4 | medium |
| `components/haproxy-keepalived.md` | X2, X4, X7, X17 | 82 / 1 / 0 / 2 | light |
| `components/heat.md` | X2, X12 | 51 / 1 / 0 / 0 | light |
| `components/horizon.md` | X2, X12 | 43 / 1 / 3 / 0 | light |
| `components/index.md` | X5, X7, X11 | 14 / 1 / 0 / 0 | light |
| `components/iscsi.md` | X2, X4, X13, X17 | 43 / 1 / 1 / 0 | light |
| `components/keystone.md` | X5, X7, X12, X17 | 43 / 2 / 7 / 0 | medium |
| `components/manila.md` |  | 52 / 4 / 0 / 0 | light |
| `components/mariadb.md` | X1, X2, X4, X7, X11, X17 | 88 / 5 / 2 / 8 | medium |
| `components/memcached.md` | X2, X4, X13, X17 | 27 / 4 / 3 / 0 | light |
| `components/neutron.md` | X2, X9 | 75 / 6 / 9 / 4 | medium |
| `components/nova-deep-dive.md` | X1, X2, X4, X7, X8, X9, X10, X12, X13, X17 | 235 / 2 / 11 / 5 | medium |
| `components/nova.md` | X1, X2, X4, X8, X9, X10, X12, X13 | 96 / 1 / 2 / 1 | light |
| `components/octavia.md` | X2, X11, X17 | 96 / 0 / 1 / 1 | light |
| `components/openvswitch.md` | X2, X4, X17 | 52 / 2 / 0 / 0 | light |
| `components/ovn.md` | X2, X4, X13, X17 | 65 / 3 / 2 / 0 | light |
| `components/placement.md` | X2, X12, X17 | 44 / 0 / 0 / 1 | light |
| `components/rabbitmq.md` | X2, X4, X7, X8, X17 | 79 / 1 / 6 / 6 | medium |
| `components/swift.md` |  | 3 / 0 / 0 / 0 | light |
| `concepts/compute-scaling-and-performance.md` | X1, X2, X8, X12, X13, X17 | 180 / 12 / 8 / 5 | medium |
| `concepts/deployment-execution-flow.md` | X1, X2, X7, X8, X9, X10, X12, X13, X17 | 191 / 3 / 8 / 2 | medium |
| `concepts/index.md` |  | 0 / 0 / 0 / 0 | light |
| `concepts/kolla-images.md` | X1, X2, X3, X5, X7, X8, X9, X10, X11, X12, X13, X17 | 360 / 7 / 28 / 9 | heavy |
| `concepts/repository-architecture.md` | X1, X2, X3, X5, X7, X8, X9, X11, X12, X13, X17 | 267 / 7 / 14 / 10 | heavy |
| `index.md` | X1, X7 | 0 / 0 / 1 / 2 | light |
| `operations/add-a-compute-node.md` | X1, X2, X8 | 57 / 1 / 0 / 2 | light |
| `operations/apply-common-changes.md` | X2, X12, X13, X17 | 66 / 1 / 1 / 0 | light |
| `operations/change-control-plane-membership.md` | X5, X7 | 49 / 2 / 1 / 0 | light |
| `operations/command-quick-lookup.md` | X2, X7, X11 | 73 / 1 / 2 / 1 | light |
| `operations/controlled-batches.md` | X1, X2, X7, X13, X17 | 92 / 1 / 4 / 0 | light |
| `operations/database-operations.md` | X2, X7, X11 | 41 / 2 / 2 / 3 | medium |
| `operations/index.md` | X1, X4, X7, X12, X13, X17 | 10 / 0 / 1 / 1 | light |
| `operations/pre-execution-checklist.md` | X1, X3, X4, X7, X13, X17 | 37 / 1 / 5 / 0 | light |
| `operations/predict-a-run.md` | X1, X4, X8, X12, X13 | 37 / 1 / 5 / 2 | medium |
| `operations/reconfigure-a-service.md` | X4, X5, X7, X8, X11, X12, X13 | 70 / 2 / 4 / 1 | light |
| `operations/reconfigure-neutron.md` | X2, X9, X13 | 64 / 4 / 5 / 2 | medium |
| `operations/reconfigure-nova.md` | X2, X4, X8, X12, X13, X17 | 120 / 0 / 0 / 3 | medium |
| `operations/stop-and-destroy.md` | X1, X7, X12 | 44 / 0 / 0 / 1 | light |
| `operations/update-container-images.md` | X1, X2, X7, X8, X9, X12, X17 | 90 / 2 / 3 / 2 | light |
| `reference/factsheets/a-infra-lb-ovn.md` | X1, X2, X4, X7, X12, X13, X17 | 365 / 3 / 5 / 3 | medium |
| `reference/factsheets/b-mariadb-rabbitmq-keystone.md` | X1, X2, X4, X5, X7, X8, X11, X12, X13, X17 | 442 / 7 / 35 / 20 | heavy |
| `reference/factsheets/c-glance-placement-cinder-horizon-heat.md` | X1, X2, X4, X9, X11, X12, X13, X17 | 384 / 11 / 17 / 16 | heavy |
| `reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md` | X1, X2, X4, X5, X7, X11, X12, X17 | 402 / 18 / 3 / 3 | medium |
| `reference/factsheets/e-host-bootstrap-ops-playbooks.md` | X1, X2, X3, X4, X7, X11, X12, X13 | 441 / 24 / 22 / 19 | heavy |
| `reference/factsheets/index.md` | X1, X2, X7, X11, X12 | 47 / 0 / 3 / 1 | light |
| `reference/findings.md` | X1, X2, X7, X8, X9, X12, X13, X17 | 157 / 8 / 7 / 7 | medium |
| `reference/generated-inventory.md` | X5, X7, X9, X17 | 0 / 0 / 0 / 0 | light |
| `reference/glossary.md` | X1, X2, X7, X12, X13, X17 | 50 / 0 / 10 / 3 | medium |
| `reference/index.md` | X1, X7 | 0 / 0 / 0 / 0 | light |
| `reference/listings/index.md` | X1 | 6 / 0 / 0 / 0 | light |
| `reference/method-and-limits.md` | X1, X2, X7, X13 | 14 / 1 / 2 / 3 | medium |
| `risk/index.md` |  | 0 / 0 / 0 / 0 | light |
| `risk/risk-register.md` | X1, X2, X4, X5, X7, X8, X9, X11, X12, X17 | 188 / 4 / 9 / 6 | medium |
| `risk/small-change-large-workload.md` | X12, X17 | 38 / 2 / 0 / 1 | light |
| `risk/tag-index.md` | X7, X11 | 20 / 0 / 0 / 1 | light |
| `risk/tags.md` | X1, X2, X5, X7, X8, X10, X11, X12, X13, X17 | 210 / 3 / 10 / 5 | medium |
| `start/conventions.md` | X1, X7, X17 | 26 / 0 / 1 / 2 | light |
| `start/find-it-fast.md` | X12, X13 | 10 / 1 / 0 / 0 | light |
| `start/learning-journey.md` | X1, X4, X12, X13 | 0 / 0 / 0 / 0 | light |
| `start/ten-things-to-know.md` | X4, X7, X12, X13, X17 | 25 / 1 / 1 / 0 | light |
| `troubleshooting/index.md` | X1, X4, X5, X7, X11, X12, X13, X17 | 4 / 0 / 0 / 1 | light |
| `troubleshooting/known-bugs-and-limitations.md` | X1, X2, X7, X9, X11, X12, X13, X17 | 104 / 0 / 6 / 3 | medium |
| `troubleshooting/open-questions.md` | X1, X2, X7, X8, X10, X12, X17 | 54 / 1 / 6 / 4 | medium |
| `troubleshooting/what-is-not-known.md` | X1, X7, X8, X12, X13 | 3 / 0 / 0 / 1 | light |

Summary: 5 heavy (`concepts/kolla-images.md`, `concepts/repository-architecture.md`, fact sheets B, C and E), 22
medium, 42 light. 6471 citations carried, 171 A, 294 B, 184 C.

## 3. Suggested lots for the re-study

Same order and pages as the 2026.1 re-study.

1. **Lot 1 — Method and foundations:** `reference/method-and-limits.md`, `concepts/repository-architecture.md`,
   `reference/glossary.md`, `start/conventions.md` (X1, X2: kolla paths, X3).
2. **Lot 2 — Regenerated material:** listings, `reference/generated-inventory.md`, service cards,
   `risk/tag-index.md` (X5, X7 play order, X9, X11).
3. **Lot 3 — Execution model:** `concepts/deployment-execution-flow.md`, `risk/tags.md`,
   `operations/controlled-batches.md`, `concepts/compute-scaling-and-performance.md`, `reference/findings.md` (X4, X7).
4. **Lot 4 — Images and start path:** `concepts/kolla-images.md`, `troubleshooting/open-questions.md` (X2, X13).
5. **Lot 5 — Shared infrastructure:** `components/common.md`, `operations/apply-common-changes.md`,
   `components/haproxy-keepalived.md`, fact sheet A, `components/openvswitch.md`, `ovn.md`, `chrony.md`, `iscsi.md`,
   `memcached.md` (X4, X7 ProxySQL).
6. **Lot 6 — Stateful services:** `components/rabbitmq.md`, `mariadb.md`, `operations/database-operations.md`,
   `operations/change-control-plane-membership.md`, `components/keystone.md`, fact sheet B (X5, X6, X7, X8).
7. **Lot 7 — Nova and Neutron:** `components/nova-deep-dive.md`, `nova.md`, `operations/reconfigure-nova.md`,
   `components/neutron.md`, `operations/reconfigure-neutron.md`, `operations/add-a-compute-node.md` (X9, X10).
8. **Lot 8 — Other services:** the other component pages, fact sheets C and D, `reference/factsheets/index.md`,
   `components/dependencies.md` (X11, X14, X15).
9. **Lot 9 — Host and ops playbooks:** fact sheet E and the operations pages (X1, X3, X16).
10. **Lot 10 — Synthesis pages and release steps:** risk register, troubleshooting, start pages, indexes (X17, X18),
    `docs/day2/2026.2.toml`, `academy.toml`, README. The default release of the module stays 2026.1.

## 4. To be confirmed by the community

No lab run is planned: these points stay [NOT AVAILABLE] in the pages. Feedback goes through an
[issue on the repository](https://github.com/OzarLand/ozarland-academy/issues).

| Test | Change | What the code does not settle |
|---|---|---|
| Upgrade 2026.1 → 2026.2 of a three-node Keystone | X5 | how long the Keystone API is down between the removal of `keystone` and the start of `keystone_api` |
| `deploy` (not `upgrade`) with the 2026.2 code on a 2026.1 cloud | X5 | what `keystone_api` does while `keystone` still holds the port |
| First 2026.2 run, no config change | X4 | that every container is recreated (volumes and `TZ`), and the time each host takes |
| `reconfigure` after changing a service password, default settings | X6 | the authentication failure, and that `update_keystone_service_user_passwords: true` fixes it |
| Upgrade with internal TLS and no `proxysql-ca.pem` | X7 | the precheck failure, and an upgrade run without prechecks |
| `nova_compute_availability_zone` set on a cloud with hand-made AZ aggregates, or with several cells | X10 | which hosts are removed from which aggregates |
| Upgrade of a cloud that ran the OVN DHCP agent or Infoblox | X9 | the containers left behind |
| RabbitMQ 4.2 → 4.3 upgrade | X8 | duration and client impact |
| Hosts on Debian bookworm | X3 | the path to trixie while the cloud runs |
| `bootstrap-servers` on Rocky Linux 10.3 with Docker | X16 | whether the Docker GPG key import fails without the 2026.1 workaround |
| `kolla-ansible check` with one unhealthy container | X17 | that 23.0.0 does not fail |

## 5. Found during the lots

The lots read more of the 2026.2 tree than the change map did. What they added, with the page that now holds the
evidence.

| Item | Change | Where it is now |
|---|---|---|
| F34, R36, Q26 | `upgrade` removes `keystone` on every Keystone host before `keystone_api` starts: a cloud-wide Keystone outage | findings, risk register, open questions, [Keystone] |
| F35, R26 (rewritten), Q20 (re-asked) | Every container created by 2026.1 is recreated at the first 2026.2 run (`/etc/localtime` mount gone, `TZ` added), on every OS family | findings, risk register, predict-a-run §2, pre-execution checklist §2 |
| F36 | `update_keystone_service_user_passwords` defaults to `false`: a rotated service password no longer reaches the Keystone user | findings, Keystone, troubleshooting index |
| F37, R37, Q27 | An availability zone in the inventory makes every `deploy`/`reconfigure` purge hosts from all AZ aggregates | findings, risk register, Nova, open questions |
| F38 | Internal database TLS with ProxySQL requires `proxysql-ca.pem` (precheck) | findings, pre-execution checklist, known bugs |
| F29 | No longer holds: 23.0.0 tests `enable_letsencrypt \| bool` | findings, Horizon, fact sheet A, known bugs, troubleshooting |
| R34 | Does not arise on a cloud deployed by 2026.1 (its toolbox image has `ansible-runner`) | risk register |
| Glance | With Ceph, 2026.1 gave the privilege without `/dev`; 2026.2 adds `/dev`, so `glance_api` is recreated | Glance |
| OVN | `/run/ovn` is created by the Podman worker's `create_missing_bind_directories` | OVN |
| Correction | `compare_container` runs every comparison (the "stops at the first difference" sentence was stale since 2026.1) | predict-a-run, small change, large workload |
| Correction | `reconfigure` = `deploy` in 50 of 51 roles (51 roles have `reconfigure.yml` in 22.2.0 and 23.0.0; "53 of 54" was a miscount) | findings F5, ten things, execution flow |
| Correction | Two services are marked `iterate`: the OVN relays and `nova-compute-ironic` with `nova_multi_compute_ironic_config` | fact sheet A |
| Clustercheck | The 2026.1 removal task of `mariadb_clustercheck` is gone from `upgrade.yml` | troubleshooting index, known bugs, command quick lookup |
| X17 | The fluentd OpenSearch output line is `03-opensearch.conf.j2:6` | known bugs |
| Method | Relative citations (`:N` after a full path) are not handled by `remap.py`: 153 were re-pointed by line identity with a script, about 15 by hand | method and limits |
