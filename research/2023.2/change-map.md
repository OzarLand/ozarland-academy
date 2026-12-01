# Change map 2023.1 → 2023.2 (working notes for the 2023.2 re-study)

Working document, not a site page. It lists what changed between the two studied trees in the parts of the code that
decide what Day-2 commands do, and which 2023.1 pages each change touches. Every item below was checked by reading or
diffing the two source trees; it is a map for the re-study, not a substitute for it: each 2023.2 page must still
re-read its own statements in the 2023.2 sources (CONTRIBUTING.md, "Adding a release").

2023.2 (Bobcat) is the release right after 2023.1 (Antelope): the study goes forward by one release. 2023.2 is not a
SLURP release; an upgrade to it starts from 2023.1 (`openstack_previous_release_name: "2023.1"`,
`ansible/group_vars/all.yml:722`). The 52 release notes added between the two tags were read as pointers only; every
item below was checked in the code unless it says otherwise.

## 0. Sources and conventions

| Source | 2023.2 (studied) | 2023.1 (compared against) |
|---|---|---|
| kolla-ansible | tag `2023.2-eol`, commit `94ecb2e` (2025-04-15), 17.x, `openstack_release: "2023.2"` (`ansible/group_vars/all.yml:713`) | tag `2023.1-eol`, commit `4891a21` (`openstack_release: "2023.1"`, `group_vars/all.yml:578`) |
| kolla (images) | tag `2023.2-eol`, commit `00d434e` (2025-03-26) | tag `2023.1-eol`, commit `de82941` |
| ansible-collection-kolla | tag `2023.2-eol`, commit `d0f2345` (2024-09-25); kolla-ansible `requirements.yml` pins `stable/2023.2` | tag `2023.1-eol`, commit `aa0a0da` |
| ansible-core | 2.15.13, the last 2.15: `tools/kolla-ansible:10-11` and `ansible/roles/prechecks/vars/main.yml:4-5` accept `2.14`-`2.15`; `requirements.txt` names no Ansible | 2.14.18 |

Conventions of this file:

- kolla-ansible paths are repository-relative (`ansible/site.yml:87`, `tools/kolla-ansible:10`); kolla paths start with
  `docker/` or `kolla/`; collection paths start with `roles/` and are marked "collection". "2023.2 `x:n`" is a 2023.2
  line, "2023.1 `x:n`" the old behaviour.
- "Rename-normalised diff": the 2023.1 `ansible/` tree with every `kolla_docker:` replaced by `kolla_container:`,
  diffed against 2023.2 `ansible/`. 178 files differ after normalisation; 195 files used `kolla_docker:` in 2023.1.
  `diff -r` of the trees (excluding `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`): 393 entries, 27 files or
  directories only on one side.
- Labels: [CODE] = read in the code; [NOT AVAILABLE] = the sources do not establish it. Items marked "re-read" are
  pointers for the re-study, not conclusions.

## 1. Cross-cutting changes 2023.1 → 2023.2

Short IDs (X1…X17) are used in the impact table (§2). The lots add their own items from X18 on.

### X1 — CLI: still the bash `tools/kolla-ansible`; ansible-core 2.14-2.15 [CODE]

- **Still holds:** the CLI is the bash script `tools/kolla-ansible`; it builds one `ansible-playbook` command, and
  `upgrade` / `reconfigure` still pass `-e kolla_serial=${ANSIBLE_SERIAL}`. Line numbers after line 133 shift by +5 to
  +11.
- **Changed:** accepted range `2.14`-`2.15` (`tools/kolla-ansible:10-11`; 2023.1 `2.13`-`2.14`), the same in the
  prechecks (`ansible/roles/prechecks/vars/main.yml:4-5`). A 2023.1 control host on ansible-core 2.14 can stay on it.
- **Changed:** `install-deps` also installs `requirements-core.yml` (pinned galaxy collections, among them
  `community.docker <4` and `containers.podman <2`) when the `ansible` package is not installed
  (`tools/kolla-ansible:133-139`).
- **Removed:** the `monasca_cleanup` command and `ansible/monasca_cleanup.yml` (2023.1 `tools/kolla-ansible:184,235,447-451`).
- **New:** `octavia-certificates --check-expiry <days>` (`tools/kolla-ansible:207,411-415,545-547`;
  `ansible/roles/octavia-certificates/tasks/check_expiry.yml`).

### X2 — Container module: `kolla_docker` → `kolla_container`, with a Podman worker [CODE]

- `ansible/library/kolla_docker.py` is gone; `ansible/library/kolla_container.py` replaces it (195 files used
  `kolla_docker:` in 2023.1, none in 2023.2). Same actions. The engine is chosen in `main()`: `DockerWorker` for
  `docker`, otherwise `PodmanWorker` (`kolla_container.py:410-421`); `container_engine` defaults to `'docker'`
  (`:372`) and reaches the module through `docker_common_options.container_engine`
  (`ansible/group_vars/all.yml:143-154`). `kolla_container_engine` still defaults to `"docker"` (`:92`).
- **No longer holds:** "Docker only". 2023.1 imported only `DockerWorker`. 2023.2 has a Podman worker
  (`ansible/module_utils/kolla_podman_worker.py`, 678 lines, socket `http+unix:/run/podman/podman.sock`, `:21`).
  Podman behaviour as a whole is outside what the pages cover: [NOT AVAILABLE] beyond reading that file.
- `kolla_toolbox` and `kolla_container_facts` gain a Podman path (`ansible/library/kolla_toolbox.py:245-321`); the
  Docker path is unchanged (`exec_start(job, demux=True)`, `:184`).
- Podman-only host side effects: `/etc/tmpfiles.d/kolla.conf` (`ansible/roles/common/tasks/config.yml:30-40`),
  `/run/openvswitch` (`ansible/roles/openvswitch/tasks/config-host.yml:8-20`), `/run` mounts without `:shared` plus
  `run_default_volumes_podman` (`group_vars/all.yml:166-180`), volume paths via `container_engine_volumes_path`
  (`:156-159`), used by `common/tasks/bootstrap.yml:13` and `mariadb/tasks/recover_cluster.yml:47,106`.
- Operator impact with Docker: none in behaviour; every page that names the module or quotes a task must say
  `kolla_container`.

### X3 — Docker worker and compare logic: unchanged [CODE]

- `ansible/module_utils/kolla_container_worker.py` is byte-identical between the tags; `kolla_docker_worker.py` only
  loses a two-line comment at the top, so its line numbers shift by -2. `compare_container`, the 16 checks,
  `compare_config` (`kolla_set_configs --check`) and `recreate_or_restart_container` behave as in 2023.1.
- The API-version guards on `cgroupns` and `kernel_memory` are still there; they were removed only in 2024.1.

### X4 — systemd unit template text changed: the first 2023.2 check flags every unit [CODE]

- `ansible/module_utils/kolla_systemd_worker.py:20-39`: `Description=${engine} …`, `After=/Wants=${deps}`,
  `StartLimitInterval=` (no blank line after it), `ExecStart/ExecStop=/usr/bin/${engine} …`; `deps` is
  `docker.service` for Docker (`:50-55`). 2023.1 had `StartLimitIntervalSec=` followed by a blank line and a literal
  `docker`.
- `check_unit_change` compares the whole file text (`:154-167`) and is part of `compare_container`
  (`kolla_container_worker.py:59-66`). For a unit written by 2023.1 code, the first 2023.2 check returns changed even
  with Docker and no other difference. In an upgrade most containers are recreated anyway (new image); a container
  that is not (a service not upgraded in the same run) is flagged at its next `deploy` or `reconfigure`. What this
  does on a live host: **to be confirmed by the community**.

### X5 — etcd: rolling handlers, no `serial` [CODE]

- The etcd play no longer has `serial: kolla_serial` (`ansible/site.yml:456-463`; 2023.1 `:440-449`).
- Handlers are rewritten as `include_tasks` with `listen` (`ansible/roles/etcd/handlers/main.yml:1-72`): look up the
  leader, bootstrap new members, upgrade non-leaders one by one, otherwise restart non-leaders in four groups by
  `index % 4`, then the leader, then remove deleted members. 2023.1 had one `recreate_or_restart_container` handler.
- `max_fail_percentage` and `any_errors_fatal` additions are 2024.1 changes: **do not hold yet in 2023.2**.

### X6 — common play: fluentd, cron, kolla_toolbox [CODE]

- Play unchanged in shape (`ansible/site.yml:87-98`; 2023.1 `:86-97`), handlers unchanged.
- **New in `config.yml` (so also in `genconfig`):** `ensure_image` of the fluentd image, then
  `docker_image_info` / `podman_image_info` and `set_fact fluentd_cmd/fluentd_user` from image labels, default
  `td-agent` (`ansible/roles/common/tasks/config.yml:42-91`). A config-only run can pull the fluentd image.
- fluentd command now `{{ fluentd_cmd }} -c /etc/<cmd>/<cmd>.conf -o …` (`common/templates/fluentd.json.j2:1-5`); new
  input `11-letsencrypt.conf.j2` (`config.yml:166-167`); `placement` added to the fluentd input list
  (`common/defaults/main.yml:189-190`).
- kolla_toolbox: command `kolla_toolbox` instead of `sleep infinity` (`common/templates/kolla-toolbox.json.j2:2`),
  i.e. kolla `docker/kolla-toolbox/kolla_toolbox.sh`; toolbox image ships `ansible-core==2.15.*`
  (kolla `docker/kolla-toolbox/Dockerfile.j2:73`).
- The fluentd and kolla_toolbox containers differ from 2023.1 ones (command, image), so they are recreated at the
  first 2023.2 run that reaches them.

### X7 — loadbalancer: Let's Encrypt, haproxy-ssh, single external frontend [CODE]

- **New play** "Apply role letsencrypt" after loadbalancer (`ansible/site.yml:349-357`; `enable_letsencrypt: "no"`,
  `group_vars/all.yml:838`), its `group_by` key (`site.yml:44`) and per-service loadbalancer include
  (`site.yml:205-209`).
- **New container `haproxy_ssh`**, only with Let's Encrypt (`ansible/roles/loadbalancer/defaults/main.yml:29-36`),
  its files (`tasks/config.yml:289-304`) and handler (`handlers/main.yml:331-345`).
- haproxy volumes always include `letsencrypt_certificates:/etc/haproxy/certificates` (`defaults/main.yml:121`), so
  the haproxy container differs from a 2023.1 one. `haproxy_processes`/`haproxy_process_cpu_map` are renamed
  `haproxy_threads`/`haproxy_thread_cpu_map` (`:66-67`): an old override name is no longer read.
- **Single external frontend** (off by default, `group_vars/all.yml:979`): an extra template
  (`loadbalancer/tasks/config.yml:162-176`) and an `external-frontend-map` block per service
  (`ansible/roles/haproxy-config/tasks/main.yml:25-54`); every `<svc>_public_port` now depends on it.
- Keepalived: the "stop/remove disabled services" tasks also require `keepalived_track_script_enabled`
  (`loadbalancer/tasks/config.yml:83,103`). kolla `docker/keepalived/check_alive.sh` lost the legacy single `socat`
  check (2023.1 `:33-37`).
- **Does not hold yet:** the `sysctl` role and the removal of `prometheus_haproxy_exporter` are 2024.1 changes.

### X8 — MariaDB [CODE]

- **Still holds:** `ansible/mariadb.yml` and the role's handlers and `restart_services.yml` are unchanged after the
  rename.
- Mariabackup: schema `mysql` instead of `PERCONA_SCHEMA` (`ansible/roles/mariadb/defaults/main.yml:124`); the task
  "Creating the Mariabackup database" is gone; the backup user gets `mysql.mariadb_backup_history:CREATE`
  (`roles/mariadb/tasks/register.yml:49`).
- `recover_cluster.yml` uses `container_engine_volumes_path` (`:47,106`) and passes `common_options` (`:24`).
- kolla `docker/mariadb/mariadb-server/extend_start.sh:55` logs `mysql_upgrade` to `mariadb-upgrade.log`.

### X9 — RabbitMQ: quorum queues on by default [CODE]

- **Default flipped:** `om_enable_rabbitmq_quorum_queues: true` (`ansible/group_vars/all.yml:268`; 2023.1 `false`,
  `:231`); `rabbit_quorum_queue = true` is rendered in 30 role templates (e.g.
  `ansible/roles/nova/templates/nova.conf.j2:150-152`).
- **Precheck stricter:** "Validate rabbitmq variables" fails when HA and quorum are equal, so also when both are false
  (`ansible/roles/prechecks/tasks/service_checks.yml:76-81`); 2023.1 failed only when both were true.
- **Consequence:** the existing queue-type assertion (`ansible/roles/rabbitmq/tasks/precheck.yml:227-254`, tag
  `rabbitmq-ha-precheck`) now runs by default on a cloud that has a `rabbitmq` container: every queue except `reply_`
  and `_fanout_` must be `quorum`, so a 2023.1 cloud that kept the defaults fails `prechecks` until it migrates its
  queues by hand or sets `om_enable_rabbitmq_quorum_queues: false`. What oslo.messaging does with existing classic
  queues if `prechecks` is skipped: [NOT AVAILABLE].
- Images: kolla 2023.2 has one `docker/rabbitmq` image with `rabbitmq-server-3.12.*` (`docker/rabbitmq/Dockerfile.j2:25`);
  2023.1 had `rabbitmq` (3.11), `rabbitmq-3-12` and `rabbitmq-3-13`. The image directory moves
  (`docker/rabbitmq/rabbitmq/extend_start.sh` → `docker/rabbitmq/extend_start.sh`).
- Data volume name now `rabbitmq_datadir_volume` (default `rabbitmq`, `group_vars/all.yml:961`;
  `roles/rabbitmq/defaults/main.yml:75`); `remove-ha-all-policy.yml` uses `{{ kolla_container_engine }} exec`
  (`:14,20`). Outward RabbitMQ is still there (removed in 2024.1).

### X10 — Keystone admin port gone; `kolla_url`; public ports [CODE]

- `keystone_admin_port`, `keystone_admin_listen_port`, `keystone_admin_url` and `admin_protocol` are removed, with the
  `keystone_admin` HAProxy entry "kept only for upgrade" (2023.1 `roles/keystone/defaults/main.yml:30-40`). New
  `keystone_internal_port: "5000"` (`group_vars/all.yml:441`); URLs built with the `kolla_url` filter (`:1008-1009`;
  `kolla_ansible/kolla_url.py`).
- `keystone/tasks/upgrade.yml` now also runs `service-ks-register` with the Keystone roles (`:36-42`).
- Every `<svc>_public_port` follows the single external frontend option (X7). Loop labels of `service-ks-register`
  and `service-rabbitmq` are now strings (output changes only).

### X11 — Removed, blocked and new services [CODE]

- **Removed roles:** `monasca`, `kafka`, `storm`, `zookeeper` (with their inventory groups, plays and variables).
  Freezer, Murano, Sahara, Senlin, Solum and Vitrage are still there (removed in 2024.1).
- **Blocked:** "Validate that enable_zun is disabled" fails the prechecks when `enable_zun` is true
  (`ansible/roles/prechecks/tasks/service_checks.yml:67-74`); the role is still in the tree.
- **New:** `letsencrypt` (X7), `ironic-prometheus-exporter` (`enable_ironic_prometheus_exporter`,
  `group_vars/all.yml:835`), Octavia jobboard (`enable_octavia_jobboard`, `:873`, default true with the amphora driver)
  whose precheck requires `enable_redis` (default `no`, `:881`; `roles/octavia/tasks/precheck.yml:67-73`), and an
  Octavia persistence database created in `upgrade.yml` (`roles/octavia/tasks/upgrade.yml:6-41`); Glance S3 backend
  and Cinder backup S3 driver, with prechecks.
- **New required passwords:** `prometheus_password`, `prometheus_grafana_password`, `prometheus_bcrypt_salt`,
  `haproxy_ssh_key`, `octavia_persistence_database_password` (`etc/kolla/passwords.yml`); Prometheus now uses basic
  auth and its prechecks assert the passwords (`ansible/roles/prometheus/tasks/precheck.yml:28-48`). A 2023.1
  `passwords.yml` needs `kolla-mergepwd` before the upgrade.

### X12 — External Ceph: multi-cluster layout [CODE]

- `cinder`, `glance`, `manila`, `gnocchi`, `nova-cell`, `zun` `external_ceph.yml` changed: a `ceph/` sub-directory
  per service and one `<cluster>.conf` per backend (e.g. `ansible/roles/cinder/tasks/external_ceph.yml:2-42`,
  `cinder_ceph_backends` with `cluster: "ceph"`, `roles/cinder/defaults/main.yml:268-271`); keyrings named
  `<cluster>.client.<user>.keyring` (`ceph_cinder_keyring: "client.{{ ceph_cinder_user }}.keyring"`,
  `group_vars/all.yml:1237`). For the default cluster `ceph` the operator's source file names stay the same, but the
  destination inside the service config directory moves, so the copies differ and the services restart on the
  first run.
- Nova: per-host Ceph files (`/etc/kolla/config/nova/<host>/…`) are looked up first, and the per-host keyring checks
  lose `run_once` (`roles/nova-cell/tasks/external_ceph.yml:2-26`).

### X13 — kolla images [CODE]

- **Still holds:** `docker/base/set_configs.py` and `docker/base/start.sh` are byte-identical, so `kolla_set_configs`
  (with `--check`, F14) and the start path are unchanged.
- Debian base becomes `bookworm` (kolla `kolla/common/config.py:28`; `group_vars/all.yml` python `3.11`). CentOS repos
  move to Bobcat and Ceph Reef (`docker/base/Dockerfile.j2:133,149`). kolla can build with Podman.
- Start scripts: fluentd always `fluentd:kolla` (`docker/fluentd/extend_start.sh:12-19`); OVS db-server creates its log
  file (`docker/openvswitch/openvswitch-db-server/extend_start.sh:7-11`); new `extend_start.sh` for dnsmasq and the
  Neutron DHCP agent; RabbitMQ image layout (X9); keepalived `check_alive.sh` (X7); kolla-toolbox (X6); MariaDB
  upgrade log (X8).

### X14 — ansible-core 2.14 → 2.15 [CODE]

- Handler notification is rewritten: a changed result's notifications are saved per host
  (`iterator.add_notification`) and matched to handlers when the handlers are flushed, so the last handler defined
  with a name wins (`lib/ansible/plugins/strategy/__init__.py:657-683`, `search_handlers_by_notification` `:510-567`).
  A task still notifies only when the task result `is_changed()` (`:658`), so F1 (loop-notify) must be re-read here.
- Every `lib/ansible` citation of the 2023.1 pages (2.14.18) is re-read in 2.15.13; most are unchanged lines that the
  mechanical pass carried over.
- The listings (`reference/listings/`) must be regenerated with 2.15.13.

### X15 — bootstrap-servers (ansible-collection-kolla) [CODE]

- `kolla-host.yml` unchanged. Collection `roles/baremetal/defaults/main.yml:38`
  `container_engine: "{{ kolla_container_engine | default('docker') }}"`; `roles/baremetal/tasks/install.yml:38` imports
  `openstack.kolla.{{ container_engine }}` and `roles/baremetal/tasks/post-install.yml:7`
  `openstack.kolla.{{ container_engine }}_sdk`. New roles `podman`, `podman_sdk`.
- `docker` role: new `docker_registry_mirrors` and `docker_debug` merged into `daemon.json` only when set
  (collection `roles/docker/tasks/config.yml:15-16,33-34,39,46`); `docker_sdk` and `packages` add dbus Python packages.

### X16 — Nova specifics [CODE]

- Per-host override `{{ node_custom_config }}/nova/{{ inventory_hostname }}/<service>.conf` added to the merge of
  `nova.conf` (`ansible/roles/nova-cell/tasks/config.yml:80`).
- Console base URLs use `kolla_url` and the public ports (`roles/nova-cell/templates/nova.conf.j2:57,69,82`).
- `nova-libvirt`/`nova-compute` handler volumes gain the Podman `/run` sub-mounts (`handlers/main.yml:201-206`);
  `nova_ks_roles` is no longer passed in `nova/tasks/upgrade.yml`.

### X17 — Other rendered-config changes [CODE]

- Neutron OVN: `ovn_emit_need_to_frag = True` (`ansible/roles/neutron/templates/ml2_conf.ini.j2:43`).
- iSCSI: the `tgtd` portal uses the new `tgtd_interface_address` (default `api_interface_address`,
  `ansible/roles/iscsi/defaults/main.yml:22`); `iscsid` and `tgtd` mount `/run` per engine.
- Horizon: `HORIZON_IMAGES_UPLOAD_MODE = 'direct'` (`ansible/roles/horizon/templates/local_settings.j2:419`).
- `haproxy_enable_http2: "yes"` (`group_vars/all.yml:968`).

## 2. Impact on the 2023.1 pages

69 pages. "Flagged" is the number of citations that `remap.py` could not carry over (the cited lines changed, the file
is gone, or the short path is ambiguous); they are resolved in the lots. "X items" are those whose subject the page
discusses.

| Page | X items | Flagged | Weight |
|---|---|---|---|
| `components/barbican.md` | X6, X7, X11, X16 | 1 | light |
| `components/chrony.md` | X1, X6, X7, X11, X13, X15 | 1 | light |
| `components/cinder.md` | X2, X3, X4, X5, X7, X8, X9, X12, X13, X17 | 8 | medium |
| `components/common.md` | X6, X8, X9, X11, X13, X14 | 4 | medium |
| `components/dependencies.md` | X5, X6, X7, X8, X9, X10, X11, X12, X13, X15, X16, X17 | 6 | medium |
| `components/glance.md` | X2, X3, X4, X7, X8, X9, X12, X13 | 5 | medium |
| `components/haproxy-keepalived.md` | X7, X8, X9 | 2 | light |
| `components/heat.md` | X2, X3, X4, X7, X8, X9, X11, X13 | 1 | light |
| `components/horizon.md` | X7, X8, X9, X11, X17 | 0 | light |
| `components/index.md` | X6, X7, X8, X9, X11, X15, X16, X17 | 0 | light |
| `components/iscsi.md` | X11, X15, X16, X17 | 2 | light |
| `components/keystone.md` | X7, X8, X9, X10, X13 | 1 | light |
| `components/manila.md` | X7, X11, X12 | 2 | light |
| `components/mariadb.md` | X7, X8, X9, X14 | 6 | medium |
| `components/memcached.md` | X7, X8, X9, X13, X16, X17 | 0 | light |
| `components/neutron.md` | X7, X8, X9, X13, X16, X17 | 5 | medium |
| `components/nova-deep-dive.md` | X1, X2, X3, X4, X6, X7, X8, X9, X12, X13, X15, X16 | 28 | heavy |
| `components/nova.md` | X4, X6, X7, X8, X9, X12, X13, X15, X16 | 1 | light |
| `components/octavia.md` | X7, X11 | 4 | medium |
| `components/openvswitch.md` | X6, X7, X13, X16 | 0 | light |
| `components/ovn.md` | X6, X13 | 2 | light |
| `components/placement.md` | X7, X8, X9, X13, X16 | 1 | light |
| `components/rabbitmq.md` | X6, X7, X8, X9, X14, X16 | 1 | light |
| `components/swift.md` | X7, X8, X9, X11, X12, X13 | 3 | medium |
| `concepts/compute-scaling-and-performance.md` | X2, X3, X4, X6, X7, X8, X9, X13, X14, X15, X16, X17 | 18 | heavy |
| `concepts/deployment-execution-flow.md` | X1, X2, X3, X4, X5, X6, X7, X8, X9, X11, X12, X13, X14, X16 | 28 | heavy |
| `concepts/index.md` |  | 0 | light |
| `concepts/kolla-images.md` | X1, X2, X3, X4, X6, X7, X8, X9, X10, X11, X12, X13, X14, X16, X17 | 50 | heavy |
| `concepts/repository-architecture.md` | X1, X2, X3, X4, X5, X6, X7, X8, X9, X11, X12, X13, X14, X15, X16, X17 | 27 | heavy |
| `index.md` | X1 | 2 | light |
| `operations/add-a-compute-node.md` | X2, X3, X6, X9, X14, X15, X16 | 3 | medium |
| `operations/apply-common-changes.md` | X2, X3, X4, X6, X7, X8, X9, X11, X13, X14 | 7 | medium |
| `operations/change-control-plane-membership.md` | X7, X8, X9, X16 | 0 | light |
| `operations/command-quick-lookup.md` | X6, X7, X8, X9, X14, X16 | 3 | medium |
| `operations/controlled-batches.md` | X1, X3, X7, X8, X9, X13, X14, X16 | 1 | light |
| `operations/database-operations.md` | X1, X8, X9 | 2 | light |
| `operations/index.md` | X1, X2, X3, X4, X6, X7, X8, X13, X15, X16 | 1 | light |
| `operations/pre-execution-checklist.md` | X1, X6, X7, X8, X9, X13, X16 | 0 | light |
| `operations/predict-a-run.md` | X1, X2, X3, X7, X13, X14, X16 | 2 | light |
| `operations/reconfigure-a-service.md` | X2, X3, X4, X6, X7, X8, X9, X13, X15, X16 | 4 | medium |
| `operations/reconfigure-neutron.md` | X6, X7, X8, X9, X13, X17 | 2 | light |
| `operations/reconfigure-nova.md` | X2, X3, X4, X6, X7, X9, X13, X14, X16 | 4 | medium |
| `operations/stop-and-destroy.md` | X1, X8, X9 | 0 | light |
| `operations/update-container-images.md` | X2, X3, X4, X6, X7, X8, X9, X13, X16 | 8 | medium |
| `reference/factsheets/a-infra-lb-ovn.md` | X1, X2, X3, X4, X6, X7, X8, X9, X11, X13, X14, X15, X16, X17 | 27 | heavy |
| `reference/factsheets/b-mariadb-rabbitmq-keystone.md` | X1, X2, X3, X4, X6, X7, X8, X9, X10, X11, X13, X14, X16 | 62 | heavy |
| `reference/factsheets/c-glance-placement-cinder-horizon-heat.md` | X1, X2, X3, X4, X5, X6, X7, X8, X9, X11, X12, X13, X14, X16, X17 | 71 | heavy |
| `reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md` | X1, X2, X3, X5, X6, X7, X8, X9, X10, X11, X12, X13, X14, X15, X16, X17 | 71 | heavy |
| `reference/factsheets/e-host-bootstrap-ops-playbooks.md` | X1, X2, X3, X4, X5, X6, X7, X8, X9, X10, X11, X12, X13, X14, X15, X16 | 48 | heavy |
| `reference/factsheets/index.md` | X1, X2, X3, X4, X7, X8, X9, X11, X12, X13, X14, X15, X16, X17 | 9 | medium |
| `reference/findings.md` | X1, X2, X3, X4, X6, X7, X9, X11, X13, X14, X16, X17 | 11 | medium |
| `reference/generated-inventory.md` | X5, X6, X7, X8, X9, X10, X11, X12, X16, X17 | 0 | light |
| `reference/glossary.md` | X2, X3, X4, X7, X13 | 0 | light |
| `reference/index.md` | X7, X8, X9, X11, X15 | 0 | light |
| `reference/listings/index.md` | X7, X8, X9, X13, X16 | 0 | light |
| `reference/method-and-limits.md` | X1, X2, X6, X7, X8, X9, X11, X13, X15, X16, X17 | 3 | medium |
| `risk/index.md` |  | 0 | light |
| `risk/risk-register.md` | X1, X2, X3, X4, X6, X7, X8, X9, X11, X12, X13, X14, X15, X16, X17 | 31 | heavy |
| `risk/small-change-large-workload.md` | X2, X3, X6, X7, X9, X13, X16, X17 | 2 | light |
| `risk/tag-index.md` | X6, X7, X8, X9, X15, X16, X17 | 0 | light |
| `risk/tags.md` | X1, X2, X3, X4, X6, X7, X8, X9, X11, X12, X13, X14, X15, X16, X17 | 24 | heavy |
| `start/conventions.md` | X8, X9, X13, X15 | 0 | light |
| `start/find-it-fast.md` | X2, X3, X4, X6, X7, X9, X11, X13, X16 | 0 | light |
| `start/learning-journey.md` | X1, X6, X7, X9, X13, X16 | 1 | light |
| `start/ten-things-to-know.md` | X2, X6, X7, X8, X9, X13, X16 | 0 | light |
| `troubleshooting/index.md` | X1, X2, X3, X4, X5, X6, X7, X8, X9, X11, X12, X13, X14, X15, X16, X17 | 28 | heavy |
| `troubleshooting/known-bugs-and-limitations.md` | X1, X2, X3, X4, X5, X6, X7, X8, X9, X11, X12, X13, X14, X15, X16 | 14 | medium |
| `troubleshooting/open-questions.md` | X1, X2, X6, X7, X8, X9, X13, X14, X15 | 3 | medium |
| `troubleshooting/what-is-not-known.md` | X6, X7, X8, X9, X11, X13, X15, X16, X17 | 0 | light |

Summary: 13 heavy, 19 medium, 37 light; 651 flagged citations in all.

## 3. Lots for the re-study

Same order and same pages as research/2026.1/change-map.md section 3.

1. **Lot 1 — Method and foundations:** `reference/method-and-limits.md`, `concepts/repository-architecture.md`
   (X1, X2, X3, X4), `reference/glossary.md`, `start/conventions.md`; ansible-core 2.15.13 (X14).
2. **Lot 2 — Regenerated material:** `reference/listings/`, `reference/generated-inventory.md`, component service
   cards, `risk/tag-index.md` (X7, X11).
3. **Lot 3 — Execution model:** `concepts/deployment-execution-flow.md`, `risk/tags.md`,
   `operations/controlled-batches.md`, `concepts/compute-scaling-and-performance.md`, `reference/findings.md`
   (X2, X4, X5, X14).
4. **Lot 4 — Images and start path:** `concepts/kolla-images.md`, `troubleshooting/open-questions.md` (X4, X9, X13).
5. **Lot 5 — Shared infrastructure:** `components/common.md`, `operations/apply-common-changes.md`,
   `components/haproxy-keepalived.md`, fact sheet A, `components/openvswitch.md`, `ovn.md`, `chrony.md`, `iscsi.md`,
   `memcached.md` (X6, X7, X17).
6. **Lot 6 — Stateful services:** `components/rabbitmq.md`, `mariadb.md`, `operations/database-operations.md`,
   `operations/change-control-plane-membership.md`, `components/keystone.md`, fact sheet B (X8, X9, X10).
7. **Lot 7 — Nova and Neutron:** `components/nova-deep-dive.md`, `nova.md`, `operations/reconfigure-nova.md`,
   `components/neutron.md`, `operations/reconfigure-neutron.md`, `operations/add-a-compute-node.md` (X12, X16, X17).
8. **Lot 8 — Other services:** `components/cinder.md`, `glance.md`, `manila.md`, `horizon.md`, `octavia.md`,
   `placement.md`, `heat.md`, `barbican.md`, `swift.md`, fact sheets C, D and index, `components/dependencies.md`
   (X11, X12).
9. **Lot 9 — Host and ops playbooks:** fact sheet E, `operations/update-container-images.md`, `stop-and-destroy.md`,
   `predict-a-run.md`, `reconfigure-a-service.md`, `pre-execution-checklist.md`, `command-quick-lookup.md`
   (X1, X4, X15).
10. **Lot 10 — Synthesis pages and release steps:** risk register, `risk/small-change-large-workload.md`,
    troubleshooting pages, `start/*`, section index pages, `index.md`; `docs/day2/2023.2.toml`, `academy.toml`,
    README. The default release of the site does not change.

## 4. To be confirmed by the community

No lab run is planned: these points stay [NOT AVAILABLE] in the pages. Feedback goes through an
[issue on the repository](https://github.com/OzarLand/ozarland-academy/issues).

| Test | Change | What the code does not settle |
|---|---|---|
| `kolla-ansible prechecks` on a 2023.1 cloud with default RabbitMQ settings, before the upgrade | X9 | the failure on classic queues, and how long the manual migration to quorum queues takes |
| Upgrade with `prechecks` skipped and quorum queues on | X9 | what the services do with their existing classic queues |
| First 2023.2 `deploy` or `reconfigure` on a service not recreated by the upgrade | X4 | that every unit file is rewritten, and whether any container restarts because of it |
| Upgrade with an existing external Ceph setup | X12 | which services restart on the moved Ceph files, and that the keyrings are found |
| Upgrade without `kolla-mergepwd` | X11 | the Prometheus precheck failure on the missing passwords |
| `kolla-ansible upgrade` of an etcd cluster | X5 | that the non-leaders are upgraded one by one, and the client impact |
| An override that sets `haproxy_processes` | X7 | that it is silently ignored |

## 5. Found during the lots

The lots read more of the 2023.2 tree than the change map did. What they added, with the page that now holds the
evidence.

| Item | Change | Where it is now |
|---|---|---|
| X18 | `kolla_container_facts` lists running containers only with Docker (`client.containers()`, `ansible/library/kolla_container_facts.py:76`) but every container, stopped ones included, with Podman (`list(all=True)`, `:96`); the checks gated on `container_facts[...]` therefore differ between engines | fact sheet B §2 and §3 |
| X19 | The new `letsencrypt` role adds a `reconfigure.yml` (60 roles, 58 of them run `deploy.yml`), a `stop.yml` (57 roles in `service-stop`) and a `group_by` key (57 items, `site.yml:16-77`) | `concepts/repository-architecture.md` §4.2 and §5, `concepts/compute-scaling-and-performance.md`, F5 |
| X20 | Octavia jobboard: `jobboard_backend_hosts` lists every host of the `redis` group, which the example inventories fill from `control` whether Redis is enabled or not (`octavia.conf.j2:157-164`, `inventory/multinode:203-204`); only `prechecks` asserts `enable_redis`; the `octavia-api` bootstrap runs `upgrade_persistence` (kolla `docker/octavia/octavia-api/extend_start.sh:5-9`) | R28, `components/octavia.md` |
| X21 | etcd: on `upgrade` the non-leader handler loops over `groups.etcd` without using `item` (`roles/etcd/handlers/main.yml:28-36`); each restart waits for the client port and `etcdctl endpoint health` (`roles/etcd/tasks/restart_services.yml:16-41`) | Q17, `concepts/repository-architecture.md` §3 |
| X22 | Podman worker: a systemd unit is written and enabled at creation for every container, one-shots included (`kolla_podman_worker.py:498-506`), and long-running containers are stopped through their unit (`:576-597`) | Q15 |

Corrections to sections 1 to 4: none of the X items changed. The global replacement of the release name in the carried
pages also turned 2023.1 phrases such as "new in 2023.1" (meaning new since Ussuri) into wrong 2023.2 claims; they were
rewritten as "new since Ussuri" / "changed since Ussuri" by hand.

Findings F16 (the first 2023.2 check restarts containers whose unit 2023.1 wrote, X4) and F17 (quorum queues on by
default, X9), risks R26 (X4), R27 (X9) and R28 (X20), and open questions Q15 (Podman path, X2/X22), Q16 (existing
classic queues, X9), Q17 (order of the staged etcd restarts, X5/X21) and Q18 (containers of removed services, X11)
come from the lots.
