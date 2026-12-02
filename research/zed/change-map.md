# Change map 2023.1 → Zed (working notes for the Zed re-study)

Working document, not a site page. It lists what is different between the two studied trees in the parts of the code
that decide what Day-2 commands do, and which pages each difference touches. Every item below was checked by reading
or diffing the two source trees; it is a map for the re-study, not a substitute for it: each Zed page must still
re-read its own statements in the Zed sources (CONTRIBUTING.md, "Adding a release").

**The base study is one release later than the studied one.** The Zed pages are re-studied *backwards* from the
2023.1 (Antelope) pages: this map lists what is different in Zed, that is what 2023.1 added (to be removed or reworded
for Zed) and what 2023.1 removed (to be put back). "Zed `x:n`" is a Zed line, "2023.1 `x:n`" the line of the base
study. Release notes were read as pointers only; every item was checked in the code unless it says otherwise.

## 0. Sources and conventions

Zed is end of life. Two closing tags exist on kolla-ansible: `zed-eom` (end of maintenance, commit `ce53129`) and
`zed-eol` (end of life). The study is pinned to `zed-eol`, the last state of the branch, as the 2023.1 study was
pinned to `2023.1-eol`.

| Source | Zed (studied) | 2023.1 (compared against) |
|---|---|---|
| kolla-ansible | tag `zed-eol`, commit `b1527cd` (2024-10-09), 15.x series, `openstack_release: "zed"` (`ansible/group_vars/all.yml:578`) | tag `2023.1-eol`, commit `4891a21` (2025-04-30), `openstack_release: "2023.1"` |
| kolla (images) | tag `zed-eol`, commit `ea0bfb6` (2024-08-21) | tag `2023.1-eol`, commit `de82941` |
| ansible-collection-kolla | tag `zed-eol`, commit `7802f5f` (2024-04-29); kolla-ansible `requirements.yml:5` pins `unmaintained/zed` | tag `2023.1-eol`, commit `aa0a0da` |
| ansible-core | 2.13.13, the last 2.13 release: `tools/kolla-ansible:10-11` accepts 2.12 to 2.13 | 2.14.18 |

Conventions of this file:

- kolla-ansible paths are repository-relative (`ansible/site.yml:383`); kolla paths start with `docker/` or `kolla/`;
  collection paths start with `roles/` and are marked "collection".
- Labels: [CODE] = read in the code; [NOT AVAILABLE] = the sources do not establish it. Items marked "re-read" are
  pointers for the re-study, not conclusions.
- `diff -r` of the two trees (excluding `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`): kolla-ansible 296 entries
  (65 of them the `config_validate.yml` files of X5), kolla 67, ansible-collection-kolla 20.

## 1. Cross-cutting differences (what Zed has or lacks compared with 2023.1)

Short IDs (X1…X16) are used in the impact table (§2). The lots add their own items from X17 on.

### X1 — Ansible 2.12 to 2.13; ansible-core 2.13.13 is read [CODE]

- `tools/kolla-ansible:10-11`: `ANSIBLE_VERSION_MIN=2.12`, `ANSIBLE_VERSION_MAX=2.13` (2023.1: 2.13 to 2.14). The
  prechecks enforce the same range (`ansible/roles/prechecks/vars/main.yml:4-5`, checked by a `fail` task,
  `ansible/roles/prechecks/tasks/package_checks.yml:15-21`). The study reads ansible-core 2.13.13.
- The kolla-toolbox image installs `ansible-core==2.13.*` (kolla `docker/kolla-toolbox/Dockerfile.j2:72`).
- Every `lib/ansible` citation of the 2023.1 pages (ansible-core 2.14.18) needs a re-read in 2.13.13: strategy
  (`plugins/strategy/linear.py`, `__init__.py`), `executor/play_iterator.py`, `playbook/block.py`, `taggable.py`.
  The 2.14 attribute refactor (`getattr(self, f'_{attr}')`) does not exist in 2.13 (`self._attributes.get(attr)`), so
  the cited lines move or read differently; the behaviour behind F1, F2, F7, F9 and F10 must be re-read, not assumed.
- Many 2023.1 `assert` tasks are `fail` + `when` in Zed (prechecks, loadbalancer, rabbitmq, iscsi): same outcome, other
  task names and lines.

### X2 — No systemd units: Docker's restart policy keeps containers running [CODE]

- 2023.1 wraps each long-running container in a systemd unit `kolla-<name>-container.service`
  (2023.1 `ansible/module_utils/kolla_systemd_worker.py:20-39`), with `Restart=always` for `unless-stopped`; one-shot
  containers use the special `restart_policy: oneshot`.
- **Zed has none of this.** `ansible/module_utils/` holds only `kolla_docker_worker.py`; `kolla_container_worker.py`
  and `kolla_systemd_worker.py` do not exist. `kolla_docker` accepts the restart policies `no`, `on-failure`,
  `always`, `unless-stopped` (`ansible/library/kolla_docker.py:302-306`), with no `oneshot`; every bootstrap/one-shot
  container uses `restart_policy: no` (e.g. `ansible/roles/neutron/tasks/bootstrap_service.yml:18`).
- Long-running containers get Docker's own restart policy, `docker_restart_policy: "unless-stopped"` with
  `docker_restart_policy_retry: "10"` (`ansible/group_vars/all.yml:125,128`, passed in `docker_common_options`,
  `:158-159`, built into the host config at `ansible/module_utils/kolla_docker_worker.py:583-593`). Starts, stops and
  restarts call the Docker API directly (`kolla_docker_worker.py:670-686,801-835`).
- Consequences to re-read: F3 (the stop timeout reaches `docker stop` directly, not a unit's `ExecStop`), R15/R16/R24,
  the `nova_libvirt` and host-reboot statements (what restarts containers after a reboot is the Docker daemon, not
  systemd), the libvirt-guests unit (Zed `tools/kolla-libvirt-guests.service`, Docker only).
- `compare_container` lives in `kolla_docker_worker.py` itself (`:111-136`), with the same list of comparisons as the
  2023.1 shared worker; re-read the citations of F4, F14 and the "what triggers a recreate" tables.

### X3 — MariaDB: one play in `site.yml`, restarts by the handlers in four waves [CODE]

- 2023.1 deploys MariaDB through its own playbook `ansible/mariadb.yml` (imported by `site.yml`), whose restart plays
  run with `serial: "33%"` on groups built by `group_by` (`mariadb_restart`, `mariadb_start`,
  `mariadb_bootstrap_restart`).
- **Zed:** no `mariadb.yml`. `site.yml:383-390` is a plain "Apply role mariadb" play (tag `mariadb`). The handlers
  (`ansible/roles/mariadb/handlers/main.yml:51-82`) `include_tasks: restart_services.yml` in a loop over `0..3`, each
  host restarting when its index in the `<shard>_port_alive_True` (or `_False`) group modulo 4 equals the item: hosts
  0, 4, 8… first, then 1, 5, 9… Reading of the linear strategy: each item's include runs for all its hosts before the
  next item. For a three-node cluster this is one node at a time. `restart_services.yml:1-51` restarts the container,
  waits for the port and for `wsrep_local_state_comment = Synced`.
- `deploy.yml` flushes the handlers, then runs `register.yml` and `check.yml` (`ansible/roles/mariadb/tasks/deploy.yml:1-13`);
  there is no `post-deploy.yml` or `post-upgrade.yml`. `upgrade.yml` starts a one-shot `upgrade_mariadb` container
  with `KOLLA_UPGRADE` (`ansible/roles/mariadb/tasks/upgrade.yml:4-26`).
- `mariadb_datadir_volume` does not exist (the volume is fixed: `"mariadb:/var/lib/mysql"`,
  `ansible/roles/mariadb/defaults/main.yml:85`). Backups use `mariabackup_image_full` (`defaults/main.yml:123-125`,
  `tasks/backup.yml:9`), not the image of the running server (2023.1 fix for bug 2058644).
- Re-read: `components/mariadb.md`, fact sheet B, `operations/database-operations.md`, R9, R18, Q6.

### X4 — RabbitMQ: one play in `site.yml`, no drain, full-stop upgrade, RabbitMQ 3.10 [CODE]

- 2023.1: own playbook `ansible/rabbitmq.yml` (restart plays with `serial: "33%"`), a drain ("maintenance mode") before
  each restart, `version-check.yml`, `feature-flags.yml`, `post-deploy.yml`, a `rabbitmq-upgrade <version>` command,
  quorum queues (`om_enable_rabbitmq_quorum_queues`), and three image variants.
- **Zed:** two plays in `site.yml:443-480` ("Apply role rabbitmq", "(outward)"), tag `rabbitmq`. Handlers
  (`ansible/roles/rabbitmq/handlers/main.yml:5-26`): restart the first host of the group, then the others one at a time
  (`loop` over the group, `inventory_hostname == item`). No drain: `restart_services.yml:1-22` recreates the container
  and waits with `rabbitmqctl wait`.
- `upgrade.yml` is a **full-stop upgrade** when the image differs (`ansible/roles/rabbitmq/tasks/upgrade.yml:1-48`):
  `compare_image`, stop every node but the first, stop the first, then flush the handlers (first node starts first).
- No `version-check.yml`, no `feature-flags.yml`, no `post-deploy.yml`; no `rabbitmq-upgrade` command
  (`tools/kolla-ansible`); no `om_enable_rabbitmq_quorum_queues` (`group_vars/all.yml:238` only has
  `om_enable_rabbitmq_high_availability: false`).
- HA policy defaults are empty (`ansible/roles/rabbitmq/defaults/main.yml:92-100`): with HA on, `ha-mode` is `all`,
  with no promote-on-shutdown, TTL or expiry (2023.1: `exactly` with a majority count, `always`, 10 min TTL, 1 h
  expiry).
- Image: one `docker/rabbitmq` with `rabbitmq-server-3.10.*` and `erlang-25.*` (kolla `docker/rabbitmq/Dockerfile.j2:18-19`).
- Re-read: `components/rabbitmq.md`, fact sheet B, R3, R10, `operations/update-container-images.md`.

### X5 — No `validate-config` [CODE]

- 2023.1 has `kolla-ansible validate-config` (`kolla_action=config_validate`), the `service-config-validate` role and
  a `config_validate.yml` in 65 roles. Zed has none of them (`tools/kolla-ansible` lists no such command).
- Re-read: the command lists (`concepts/deployment-execution-flow.md`, `operations/command-quick-lookup.md`, fact sheet E),
  and the `<role>_config_validation` defaults cited in the fact sheets.

### X6 — Skydive instead of Skyline [CODE]

- Zed has no `skyline` role; it has `skydive` (play `site.yml:953-962`, `enable_skydive: "no"`,
  `group_vars/all.yml:746`; enabling it enables OpenSearch, `:794`), inventory groups `skydive-analyzer` and
  `skydive-agent` (on `compute` and `network`).
- Re-read: role counts, play lists, the generated inventory, `components/dependencies.md`.

### X7 — Keystone: system scope for Kolla's own admin calls, admin endpoint on upgrade [CODE]

- `openstack_auth` holds `auth_url`, `username`, `password`, `user_domain_name` and **`system_scope: "all"`**
  (`ansible/group_vars/all.yml:895-900`); 2023.1 used project scope (`project_name`, `domain_name`). Calls such as
  `openstack compute service list` in `wait_discover_computes.yml` pass `--os-system-scope`.
- The Keystone admin endpoint is recreated during `upgrade` or when `keystone_create_admin_endpoint` is true
  (`ansible/roles/keystone/defaults/main.yml:203-210`); 2023.1 removes it (`state: absent`).
- No `<service>_ks_roles` (the `service` role given to Nova and Cinder service users in 2023.1).

### X8 — ansible-collection-kolla: no `etc_hosts` role; Docker always restarted [CODE]

- `/etc/hosts` handling is in `roles/baremetal/tasks/pre-install.yml:2-45` (collection), under `customize_etc_hosts`
  (`roles/baremetal/defaults/main.yml:21`); 2023.1 had a separate `etc_hosts` role.
- The Docker handler always restarts the daemon (`roles/docker/handlers/main.yml:13`, collection; 2023.1 had
  `docker_systemd_reload`). The Docker apt key is added with `apt_key` (`roles/docker/tasks/repo-Debian.yml`), and a
  defined `docker_custom_option` fails the run (`roles/docker/tasks/main.yml:2-8`).
- Docker SDK pin: `docker>=2.4.2,<5.0.0` (`roles/docker_sdk/defaults/main.yml`).

### X9 — Neutron and OVN [CODE]

- No `neutron-ovn-agent` service, image or inventory group; no `neutron_ovn_availability_zones`.
- **L3 agents:** the handler "Restart neutron-l3-agent container" (`ansible/roles/neutron/handlers/main.yml:90-106`)
  recreates the agent on every host of the batch at once; 2023.1's serial restart with
  `neutron_l3_agent_failover_delay` does not exist. Re-read R6, Q4.
- OVN DB: no "Wait for leader election" pause (2023.1 `ovn_leader_election_pause`).
- `openvswitch/tasks/post-config.yml`: the `external_ids` task has no `notify` of the vswitchd restart.

### X10 — Kolla images [CODE]

- `set_configs.py` (kolla `docker/base/set_configs.py`) has no "defaults state" handling (`/etc/kolla/defaults`,
  `handle_defaults`): a file removed from `config.json` is not restored or deleted at the next start. Re-read F14 and
  `concepts/kolla-images.md` §3.
- Base distributions: same as 2023.1 (Rocky 9, CentOS Stream 9, Debian bullseye, Ubuntu 22.04,
  `kolla/common/config.py:26-31`). Host OS accepted by the prechecks: CentOS 9, Debian bullseye, openEuler 22.03,
  Rocky 9, Ubuntu focal and jammy (`ansible/roles/prechecks/vars/main.yml:11-21`; 2023.1 adds bookworm, drops focal).
- The MariaDB bootstrap does not `tee` its output to `mariadb-bootstrap.log`
  (kolla `docker/mariadb/mariadb-server/extend_start.sh`).

### X11 — Fact gathering [CODE]

- `gather-facts.yml` has `any_errors_fatal: "{{ kolla_ansible_setup_any_errors_fatal | bool }}"` on both plays
  (`ansible/gather-facts.yml:7,32`, default `false`, `group_vars/all.yml:45`) and builds the `all_using_limit_*` group
  after the first `setup`. Re-read F9 and R23.

### X12 — Nova [CODE]

- `map_cell0.yml` only creates the cell0 mapping (no "Update cell0 mappings" step); Nova upgrade checks run only when
  the image has the `upgrade_check` label (`ansible/roles/nova/tasks/upgrade.yml`).
- `nova-cell` has no `post-config.yml` (2023.1 removed the old `nova_libvirt_secrets` volume); in Zed the volume is
  still mounted (`ansible/roles/nova-cell/defaults/main.yml:375`).
- The scheduler filter list rendered by `kolla_ansible/nova_filters.py` and the `nova_compute_ironic_custom_host`
  option differ; re-read the citations.

### X13 — Prechecks [CODE]

- No `dbus-python` check (it served the systemd worker of X2); Ansible range 2.12–2.13 (X1); host OS list (X10).

### X14 — Other services [CODE, re-read]

- OpenSearch: Zed is the release that moves from Elasticsearch/Kibana to OpenSearch. `opensearch/tasks/upgrade.yml`
  stops and removes Elasticsearch, Curator and Kibana, and moves their data (`:1-154`); the inventory keeps an
  `elasticsearch-curator` group for the cleanup.
- `haproxy-config`: the firewalld rule is added with `offline`/`permanent` and a "Reload firewalld" handler
  (`ansible/roles/loadbalancer/handlers/main.yml:2-6`) instead of `immediate: true`.
- Octavia: the `openstack.cloud` results are read as `openstack_networks`, `openstack_flavors`, `port_info.id`;
  `octavia-interface.service` has no `Restart=on-failure`.

### X15 — Tools [CODE]

- `tools/cleanup-containers`, `cleanup-images`, `validate-docker-execute.sh` are Docker-only (no engine argument).

### X16 — `group_vars` [CODE]

- Few differences besides X4, X6, X7, X11, X14: `kolla_same_external_internal_vip` compares the strings (no
  `ipaddr`), `openstack_previous_release_name: "yoga"`. Re-point `group_vars/all.yml` citations; most lines are the
  same.

## 2. Impact on the 2023.1 pages

69 pages. "Cited" counts the `path:line` citations of the page; "carried" those that `remap.py` rewrote mechanically
because every cited line is unchanged in the same file of the Zed tree; "changed", "gone" and "other" (ambiguous short
paths, documentation paths not indexed by the tool, out of range) are the entries of the remap report, all re-read in
the lots. "Changes" lists the X items whose keywords appear at least twice in the page: a pointer, not a judgement.

| Page | Changes (keywords) | Cited / carried / changed / gone / other | Rework |
|---|---|---|---|
| `components/barbican.md` | X2 | 13 / 12 / 1 / 0 / 0 | light |
| `components/chrony.md` |  | 16 / 15 / 1 / 0 / 0 | light |
| `components/cinder.md` | X2, X10 | 27 / 23 / 2 / 2 / 0 | medium |
| `components/common.md` | X1 | 12 / 11 / 1 / 0 / 0 | light |
| `components/dependencies.md` | X3, X4, X12, X14 | 64 / 53 / 6 / 3 / 2 | medium |
| `components/glance.md` | X2, X10 | 11 / 7 / 2 / 2 / 0 | medium |
| `components/haproxy-keepalived.md` | X14 | 20 / 19 / 1 / 0 / 0 | light |
| `components/heat.md` | X2 | 11 / 10 / 0 / 1 / 0 | light |
| `components/horizon.md` | X2 | 8 / 8 / 0 / 0 / 0 | light |
| `components/index.md` | X3, X4 | 4 / 1 / 1 / 1 / 1 | medium |
| `components/iscsi.md` |  | 10 / 9 / 1 / 0 / 0 | light |
| `components/keystone.md` | X2, X7 | 11 / 11 / 0 / 0 / 0 | light |
| `components/manila.md` | X2 | 13 / 13 / 0 / 0 / 0 | light |
| `components/mariadb.md` | X2, X3, X4, X11 | 26 / 20 / 2 / 4 / 0 | heavy |
| `components/memcached.md` | X10 | 8 / 8 / 0 / 0 / 0 | light |
| `components/neutron.md` | X2, X9 | 12 / 7 / 5 / 0 / 0 | medium |
| `components/nova-deep-dive.md` | X2, X8, X10, X11, X12 | 140 / 114 / 12 / 5 / 9 | heavy |
| `components/nova.md` | X2, X4, X5, X12 | 2 / 1 / 0 / 1 / 0 | medium |
| `components/octavia.md` | X2, X14 | 29 / 27 / 2 / 0 / 0 | light |
| `components/openvswitch.md` | X9 | 10 / 8 / 2 / 0 / 0 | light |
| `components/ovn.md` | X9 | 11 / 8 / 3 / 0 / 0 | medium |
| `components/placement.md` | X2 | 11 / 10 / 1 / 0 / 0 | light |
| `components/rabbitmq.md` | X3, X4, X7 | 19 / 10 / 3 / 6 / 0 | heavy |
| `components/swift.md` |  | 18 / 18 / 0 / 0 / 0 | light |
| `concepts/compute-scaling-and-performance.md` | X1, X2, X8, X10, X11, X12 | 83 / 54 / 22 / 4 / 3 | heavy |
| `concepts/deployment-execution-flow.md` | X1–X5, X10–X12 | 123 / 78 / 29 / 15 / 1 | heavy |
| `concepts/index.md` | X2 | 0 / 0 / 0 / 0 / 0 | light |
| `concepts/kolla-images.md` | X1, X2, X3, X7, X10, X12 | 299 / 245 / 43 / 11 / 0 | heavy |
| `concepts/repository-architecture.md` | X1–X6, X8, X10, X11 | 122 / 85 / 24 / 8 / 5 | heavy |
| `index.md` | X1 | 2 / 0 / 2 / 0 / 0 | medium |
| `operations/add-a-compute-node.md` | X1, X8, X11 | 16 / 7 / 8 / 1 / 0 | medium |
| `operations/apply-common-changes.md` | X1, X2, X14 | 28 / 24 / 3 / 1 / 0 | medium |
| `operations/change-control-plane-membership.md` | X3 | 12 / 10 / 1 / 1 / 0 | medium |
| `operations/command-quick-lookup.md` | X2–X5, X12 | 14 / 6 / 5 / 3 / 0 | medium |
| `operations/controlled-batches.md` | X3, X10, X11 | 17 / 16 / 1 / 0 / 0 | medium |
| `operations/database-operations.md` | X3 | 8 / 6 / 2 / 0 / 0 | medium |
| `operations/index.md` | X1, X2, X10 | 5 / 2 / 2 / 1 / 0 | medium |
| `operations/pre-execution-checklist.md` | X3, X10 | 7 / 7 / 0 / 0 / 0 | light |
| `operations/predict-a-run.md` | X10 | 13 / 13 / 0 / 0 / 0 | light |
| `operations/reconfigure-a-service.md` | X2, X4, X10, X11, X12 | 31 / 26 / 4 / 1 / 0 | medium |
| `operations/reconfigure-neutron.md` | X9 | 14 / 11 / 3 / 0 / 0 | medium |
| `operations/reconfigure-nova.md` | X2, X10, X12 | 28 / 26 / 0 / 2 / 0 | medium |
| `operations/stop-and-destroy.md` | X2, X15 | 7 / 7 / 0 / 0 / 0 | light |
| `operations/update-container-images.md` | X2, X3, X4 | 39 / 23 / 11 / 4 / 1 | heavy |
| `reference/factsheets/a-infra-lb-ovn.md` | X1, X2, X4, X7, X9, X10, X11, X14 | 239 / 211 / 21 / 3 / 4 | heavy |
| `reference/factsheets/b-mariadb-rabbitmq-keystone.md` | X1–X4, X7, X10, X11 | 302 / 199 / 42 / 38 / 23 | heavy |
| `reference/factsheets/c-glance-placement-cinder-horizon-heat.md` | X1, X2, X10 | 259 / 172 / 23 / 20 / 44 | heavy |
| `reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md` | X1, X2, X5, X10, X14 | 363 / 288 / 21 / 17 / 37 | heavy |
| `reference/factsheets/e-host-bootstrap-ops-playbooks.md` | X1–X4, X8, X10, X11, X13, X14 | 335 / 204 / 51 / 51 / 29 | heavy |
| `reference/factsheets/index.md` | X1, X2, X3, X8 | 40 / 30 / 6 / 4 / 0 | medium |
| `reference/findings.md` | X1, X2, X10, X12 | 74 / 58 / 15 / 1 / 0 | heavy |
| `reference/generated-inventory.md` | X3, X4, X6, X9, X14 | regenerated | heavy |
| `reference/glossary.md` | X1, X2, X10 | 2 / 2 / 0 / 0 / 0 | medium |
| `reference/index.md` |  | 0 / 0 / 0 / 0 / 0 | light |
| `reference/listings/index.md` | X1 | 2 / 2 / 0 / 0 / 0 | medium |
| `reference/method-and-limits.md` | X1, X2, X10 | 4 / 1 / 3 / 0 / 0 | medium |
| `risk/index.md` |  | 0 / 0 / 0 / 0 / 0 | light |
| `risk/risk-register.md` | X1–X4, X8, X9, X10, X14 | 120 / 85 / 27 / 7 / 1 | heavy |
| `risk/small-change-large-workload.md` |  | 12 / 10 / 2 / 0 / 0 | light |
| `risk/tag-index.md` | X5, X6 | 2 / 2 / 0 / 0 / 0 | light |
| `risk/tags.md` | X1–X4, X9–X12 | 154 / 110 / 34 / 9 / 1 | heavy |
| `start/conventions.md` |  | 2 / 1 / 1 / 0 / 0 | light |
| `start/find-it-fast.md` | X2, X10 | 0 / 0 / 0 / 0 / 0 | light |
| `start/learning-journey.md` | X2, X10 | 1 / 0 / 1 / 0 / 0 | light |
| `start/ten-things-to-know.md` | X10 | 0 / 0 / 0 / 0 / 0 | light |
| `troubleshooting/index.md` | X1–X4, X8, X10, X11, X14 | 187 / 147 / 27 / 12 / 1 | heavy |
| `troubleshooting/known-bugs-and-limitations.md` | X1–X4, X8, X10 | 90 / 76 / 9 / 5 / 0 | heavy |
| `troubleshooting/open-questions.md` | X1, X2, X3 | 14 / 9 / 3 / 2 / 0 | medium |
| `troubleshooting/what-is-not-known.md` | X2, X4, X10 | 1 / 1 / 0 / 0 / 0 | light |

Totals: 3577 cited, 2667 carried mechanically by `remap.py`, 910 in its report (492 changed, 246 gone, 172 other).
Two helper passes, run before any hand edit, then re-pointed the citations they could settle and kept a review list:
short paths resolved to the file the page names (212), cited blocks found verbatim elsewhere in the same file (8), and
blocks whose new text differs only slightly (334, each with its text diff, re-read in the lots). 346 entries were left
for the lots, mostly on files that do not exist in Zed (`mariadb.yml`, `rabbitmq.yml`, the systemd and container
workers, the collection's `etc_hosts` role).

## 3. Lots for the re-study

Same lots and order as the 2026.1 re-study (research/2026.1/change-map.md §3), adapted to the 2023.1 pages.

1. **Lot 1 — Method and foundations:** `reference/method-and-limits.md`, `concepts/repository-architecture.md`
   (X1, X2, X3, X4, X5, X6, X8), `reference/glossary.md`, `start/conventions.md`. Ansible: ansible-core 2.13.13.
2. **Lot 2 — Regenerated material:** `reference/listings/` (ansible-core 2.13.13), `reference/generated-inventory.md`,
   the component service cards, `risk/tag-index.md` (X5, X6).
3. **Lot 3 — Execution model:** `concepts/deployment-execution-flow.md`, `risk/tags.md`,
   `operations/controlled-batches.md`, `concepts/compute-scaling-and-performance.md`, `reference/findings.md`
   (X1, X2, X3, X4, X11).
4. **Lot 4 — Images and start path:** `concepts/kolla-images.md`, `troubleshooting/open-questions.md` (X2, X10).
5. **Lot 5 — Shared infrastructure:** `components/common.md`, `operations/apply-common-changes.md`,
   `components/haproxy-keepalived.md`, fact sheet A, `components/openvswitch.md`, `components/ovn.md`,
   `components/chrony.md`, `components/iscsi.md`, `components/memcached.md` (X9, X14).
6. **Lot 6 — Stateful services:** `components/rabbitmq.md`, `components/mariadb.md`,
   `operations/database-operations.md`, `operations/change-control-plane-membership.md`, `components/keystone.md`,
   fact sheet B (X3, X4, X7).
7. **Lot 7 — Nova and Neutron:** `components/nova-deep-dive.md`, `components/nova.md`, `operations/reconfigure-nova.md`,
   `components/neutron.md`, `operations/reconfigure-neutron.md`, `operations/add-a-compute-node.md` (X2, X9, X12).
8. **Lot 8 — Other services:** the other component pages, fact sheets C and D, `reference/factsheets/index.md`,
   `components/dependencies.md` (X6, X14).
9. **Lot 9 — Host and ops playbooks:** fact sheet E, `operations/update-container-images.md`,
   `operations/stop-and-destroy.md`, `operations/predict-a-run.md`, `operations/reconfigure-a-service.md`,
   `operations/pre-execution-checklist.md`, `operations/command-quick-lookup.md` (X2, X5, X8, X13, X15).
10. **Lot 10 — Synthesis pages (last):** `risk/risk-register.md`, `risk/small-change-large-workload.md`, the
    troubleshooting pages, the `start/` pages, the section indexes and `index.md`, with the release steps
    (`docs/day2/zed.toml`, `academy.toml`, README). The default release of the site stays as it is.

## 4. To be confirmed by the community

No lab run is planned: these points stay [NOT AVAILABLE] in the pages, to be confirmed by the community through an
[issue on the repository](https://github.com/OzarLand/ozarland-academy/issues).

| Test | Change | What the code does not settle |
|---|---|---|
| Host reboot with Zed containers | X2 | that every `unless-stopped` container comes back with the Docker daemon, and in which order |
| `docker stop` of a service behind a shell wrapper | X2 | whether SIGTERM reaches the service before the 60 s timeout |
| MariaDB restart of a three-node cluster under load | X3 | client errors while each node leaves and rejoins, through HAProxy or ProxySQL |
| RabbitMQ `upgrade` with a new image | X4 | duration of the full stop, and what clients see while every node is down |
| RabbitMQ restart without drain | X4 | message loss or client errors on the restarted node |
| L3 agent restart with `enable_neutron_agent_ha: yes` | X9 | router failover when every agent of the batch restarts at once |
| Upgrade from Yoga with Elasticsearch data | X14 | duration of the data move, and whether old indices need a reindex |
| `kolla-ansible upgrade` of Keystone | X7 | that the admin endpoint is recreated and nothing uses it |

## 5. Found during the lots

The lots read more of the Zed tree than the change map did. What they added, with the page that now holds the
evidence; the pages are the reference, this list is the working record.

| Item | Change | Where it is now |
|---|---|---|
| X17 | MariaDB handler waves: a failed host does not stop the later waves (each included file runs in turn for the hosts still active); Q6's answer flips | Q6, R9, fact sheet B §1.5, `troubleshooting/index.md` |
| X18 | `openvswitch` post-config sets `system-id` and `hw-offload` but notifies no handler: a `hw-offload` change waits for the next `ovs-vswitchd` restart | `components/openvswitch.md`, `troubleshooting/known-bugs-and-limitations.md` |
| X19 | `kolla_set_configs` keeps no record of earlier entries: a dropped `config.json` entry is never removed by a restart | F14, `concepts/kolla-images.md` §3 and §6 |
| X20 | The MariaDB bootstrap runs its root-password commands under `xtrace` (no `set +o xtrace` guard) | `concepts/kolla-images.md` §2, `troubleshooting/known-bugs-and-limitations.md` |
| X21 | The load balancer precheck reads `ansible_facts[kolla_external_vip_interface]` with the raw name: fails for names with `-` | fact sheet A, `troubleshooting/known-bugs-and-limitations.md` |
| X22 | RabbitMQ: first host, then one at a time; `upgrade` is a full stop when the image differs, with no drain, version check (downgrade guard) or feature flags; `ha-all` is `ha-mode: all` with no tuning by default | R10 (severity High), fact sheet B §2, `components/rabbitmq.md` |
| X23 | Keystone `upgrade` re-registers the admin endpoint on port 5000; `deploy` leaves an existing admin endpoint in place | `components/keystone.md`, fact sheet B §3 |
| X24 | `/etc/hosts` is written by the `baremetal` role (`customize_etc_hosts`); the Ussuri `-`/`_` template bug is still there | fact sheet E §3, `troubleshooting/known-bugs-and-limitations.md` |
| X25 | Nova: no `list_cells`/`update_cell` for cell0 (a changed cell0 DB connection is not re-applied); `nova-status upgrade check` skipped silently without the image label; no nova-cell post-config | `components/nova-deep-dive.md`, `troubleshooting/known-bugs-and-limitations.md` |
| X26 | Neutron: a single L3 agent handler restarts every agent of the batch at once (no `neutron_l3_agent_failover_delay`) | R6, `components/neutron.md` |
| X27 | No `kolla_container_worker.py`: every container operation is in `kolla_docker_worker.py`, the restart policy is not compared and applies only on recreate | `troubleshooting/known-bugs-and-limitations.md` (row `kolla_docker`), F3 |

The "New in 2023.1" and "Changed in 2023.1" labels of the base pages meant "since Ussuri"; they became "New since
Ussuri" and "Changed since Ussuri" after each feature was checked in Zed, and the claims about `validate-config` and
the L3 failover delay were removed.

No new finding, risk or open question was numbered: every item above changes the statement or status of an existing
one (F3, F14, Q6, R6, R9, R10, R14, R16, R24) or is a row of the known bugs and limitations. The numbering of the
2023.1 study (F1 to F15, R1 to R25, Q1 to Q14) is kept.
