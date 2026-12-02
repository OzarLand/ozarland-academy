# Change map Zed → Yoga (working notes for the Yoga re-study)

Working document, not a site page. It lists what is different between the two studied trees in the parts of the code
that decide what Day-2 commands do, and which pages each difference touches. Every item below was checked by reading
or diffing the two source trees; it is a map for the re-study, not a substitute for it: each Yoga page must still
re-read its own statements in the Yoga sources (CONTRIBUTING.md, "Adding a release").

**The base study is one release later than the studied one.** The Yoga pages are re-studied *backwards* from the Zed
pages: this map lists what is different in Yoga, that is what Zed added (to be removed or reworded for Yoga) and what
Zed removed (to be put back). "Yoga `x:n`" is a Yoga line, "Zed `x:n`" the line of the base study. Release notes were
read as pointers only; every item was checked in the code unless it says otherwise.

## 0. Sources and conventions

Yoga is end of life. Two closing tags exist on kolla-ansible: `yoga-eom` (end of maintenance, commit `2e552b2`) and
`yoga-eol` (end of life). The study is pinned to `yoga-eol`, the last state of the branch, as the Zed study was pinned
to `zed-eol`.

| Source | Yoga (studied) | Zed (compared against) |
|---|---|---|
| kolla-ansible | tag `yoga-eol`, commit `4349d96` (2024-10-03), 14.x series, `openstack_release: "yoga"` (`ansible/group_vars/all.yml:571`) | tag `zed-eol`, commit `b1527cd` (2024-10-09), `openstack_release: "zed"` |
| kolla (images) | tag `yoga-eol`, commit `d230b33` (2024-09-18) | tag `zed-eol`, commit `ea0bfb6` |
| ansible-collection-kolla | tag `yoga-eol`, commit `88bb722` (2024-09-01); kolla-ansible `requirements.yml:5` pins `unmaintained/yoga` | tag `zed-eol`, commit `7802f5f` |
| ansible-core | 2.12.10, the last 2.12 release: `tools/kolla-ansible:71-72` accepts 2.11 to 2.12 | 2.13.13 |

Conventions of this file:

- kolla-ansible paths are repository-relative (`ansible/site.yml:105`); kolla paths start with `docker/` or `kolla/`;
  collection paths start with `roles/` and are marked "collection".
- Labels: [CODE] = read in the code; [NOT AVAILABLE] = the sources do not establish it. Items marked "re-read" are
  pointers for the re-study, not conclusions.
- `diff -r` of the two trees (excluding `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`): kolla-ansible 596 entries
  (most of them the service roles of X2, X3 and X6), kolla 283 (nearly every `Dockerfile.j2`, X2), ansible-collection-kolla
  15.

## 1. Cross-cutting differences (what Yoga has or lacks compared with Zed)

Short IDs (X1…X17) are used in the impact table (§2). The lots add their own items from X18 on.

### X1 — Ansible 2.11 to 2.12; ansible-core 2.12.10 is read [CODE]

- `tools/kolla-ansible:71-72`: `ANSIBLE_VERSION_MIN=2.11`, `ANSIBLE_VERSION_MAX=2.12`, declared `local` inside the
  version check function (Zed: 2.12 to 2.13, global). The script has no `set -o errexit` (Zed `tools/kolla-ansible:5`).
  The prechecks enforce the same range (`ansible/roles/prechecks/vars/main.yml:4-5`). The study reads ansible-core
  2.12.10.
- The kolla-toolbox image installs `ansible-core==2.11.*` (kolla `docker/kolla-toolbox/Dockerfile.j2:80`).
- Every `lib/ansible` citation of the Zed pages (ansible-core 2.13.13) needs a re-read in 2.12.10: strategy, play
  iterator, `playbook/block.py`, `taggable.py`. The behaviour behind F1, F2, F7, F9 and F10 must be re-read, not
  assumed.

### X2 — Image names and tags: install type, distro prefix, tag without distro [CODE]

- `kolla_install_type: "source"` (`ansible/group_vars/all.yml:48`, valid `binary` or `source`); each role has a
  `<service>_install_type` and builds its image as `<namespace>/<distro>-<install type>-<name>`
  (e.g. `ansible/roles/mariadb/defaults/main.yml:64-65`). Zed images are `<namespace>/<name>`.
- `kolla_base_distro: "centos"` (`group_vars/all.yml:46`; Zed: `rocky`), `openstack_tag: "{{ openstack_release ~
  openstack_tag_suffix }}"`, that is `yoga` (`:573-574`; Zed: `zed-rocky-9`), `kolla_base_distro_version` read from the
  host facts (`:1214`; Zed: a fixed map).
- Re-read: `concepts/kolla-images.md`, `operations/update-container-images.md`, fact sheets (image lines), R2.

### X3 — No ProxySQL, `haproxy-config` instead of `loadbalancer-config` [CODE]

- No `proxysql` service, image, role (`proxysql-config`) or `loadbalancer-config` role; each service role includes
  `haproxy-config` from its `loadbalancer.yml` (e.g. `ansible/roles/mariadb/tasks/loadbalancer.yml:1-7`).
  `enable_loadbalancer` is `enable_haproxy or enable_keepalived` (`group_vars/all.yml:617`).
- `mariadb_monitor_user: "haproxy"`, `mariadb_loadbalancer: "haproxy"` (`group_vars/all.yml:400,406`); the
  `<service>_database_shard_root_user` variables do not exist: database tasks log in as `database_user`.
- Keepalived: no `checks/` directory; `check_alive.sh` only asks HAProxy for `show info` on its socket (kolla
  `docker/keepalived/check_alive.sh:6`); no `keepalived_track_script_enabled`.
- Loadbalancer handlers: no ProxySQL steps; "Restart backup haproxy container" recreates the backup HAProxy in place
  (no stop-then-start) (`ansible/roles/loadbalancer/handlers/main.yml:49-73`).

### X4 — MariaDB and RabbitMQ details [CODE]

- MariaDB: no container healthcheck (`mariadb_healthcheck` absent from `ansible/roles/mariadb/defaults/main.yml`);
  on hosts whose distribution version is not EL9, the `mariadb-clustercheck` service gets an xinetd file
  (`ansible/roles/mariadb/tasks/config.yml:85-99`). The restart handlers and their four waves are the same as in Zed
  (`ansible/roles/mariadb/handlers/main.yml`), apart from `docker exec` (X5).
- RabbitMQ: `restart_services.yml:22` runs `rabbitmqctl wait` without `--timeout 60`; RabbitMQ 3.9 in the image (kolla
  `docker/rabbitmq/Dockerfile.j2:24`, Zed 3.10). The rest of the role (first host then one at a time, full-stop
  upgrade, no drain) is the same as in Zed.

### X5 — No `kolla_container_engine` [CODE]

- `kolla_container_engine` does not exist; tasks run `docker exec` directly, and `kolla_toolbox`,
  `kolla_container_facts`, `kolla_container_volume_facts` take no `container_engine` argument
  (`ansible/library/kolla_container_facts.py`). `kolla_docker.py` and `module_utils/kolla_docker_worker.py` are the
  same as Zed's but for a two-line shebang header (every citation moves by two lines).

### X6 — `site.yml`: roles still carry `when: enable_<x>`; more roles [CODE]

- Most plays apply their role as `{ role: x, tags: x, when: enable_x | bool }` (e.g. `ansible/site.yml:415-423`); the
  condition is added to every task of the role (skipped, not absent, when false). Zed dropped it and relies on the
  `&enable_x_True` host pattern only. The load balancer play has `when: enable_loadbalancer | bool`
  (`site.yml:105-117`).
- Plays that Zed lacks: zookeeper, qdrouterd, elasticsearch, kibana, kafka, storm, monasca
  (`site.yml:371,521,554,576,587,598,911`); no venus play. 78 roles in both trees.

### X7 — Central logging: Elasticsearch and Kibana by default; OpenSearch only on Rocky [CODE]

- `enable_opensearch` is true only for `kolla_base_distro == 'rocky'` with central logging (`group_vars/all.yml:823`);
  otherwise `enable_elasticsearch` and `enable_kibana` (`:810,816`). `kolla-ansible opensearch-migration`
  (`tools/kolla-ansible:566-570`, `ansible/opensearch-migration.yml`) moves from Elasticsearch to OpenSearch.
- Monasca (and its Kafka, Storm, Zookeeper) still exist (`enable_monasca: "no"`, `:706`).

### X8 — Keystone admin endpoint on port 35357 [CODE]

- `keystone_admin_port: "35357"` (`group_vars/all.yml:383`), `keystone_admin_url` on that port (`:904`) and
  `openstack_auth.auth_url: "{{ keystone_admin_url }}"` (`:934`), with `system_scope: "all"` as in Zed.
- The Keystone endpoints always include `admin` (`ansible/roles/keystone/defaults/main.yml:187-190`); the
  `keystone_create_admin_endpoint` switch does not exist. The admin listener is a separate WSGI site.
- `keystone_token_provider` (only `fernet`); no `update_keystone_service_user_passwords`.

### X9 — `kolla-ansible check` [CODE]

- `kolla-ansible check` (`kolla_action=check`, `tools/kolla-ansible:439-442`) runs each role's `check.yml`; some run
  sanity checks when `kolla_enable_sanity_<service>` is true (default `no`, `group_vars/all.yml:56-61`).

### X10 — Fact gathering [CODE]

- No `kolla_ansible_setup_any_errors_fatal`: the two plays of `ansible/gather-facts.yml` have no `any_errors_fatal`.
  Re-read F9 and R23.

### X11 — ansible-collection-kolla: Docker set up by `baremetal`, restarted by a task [CODE]

- No `docker`, `packages` or `apparmor_libvirt` roles (collection): the Docker repository, package, `daemon.json` and
  unit file are handled in `roles/baremetal/tasks/pre-install.yml`, `install.yml` and `post-install.yml`.
- "Restart docker" is a task (`roles/baremetal/tasks/post-install.yml:188-194`, collection) that runs only when
  `daemon.json` or the unit drop-in changed; Zed's handler always restarted. A Docker package upgrade starts again the
  containers that were running (`roles/baremetal/tasks/install.yml:40-155`).
- `create_kolla_user: True` (`roles/baremetal/defaults/main.yml:42`); `customize_etc_hosts` as in Zed.

### X12 — Nova [CODE]

- `nova-status upgrade check` runs with `docker exec` in the running `nova_api` container of the first host
  (`ansible/roles/nova/tasks/upgrade.yml:9-23`), not in a one-shot container with the image label test of Zed.
- No vendordata or provider config files in `nova-cell`; the compute sysctl task can also set `rp_filter`
  (`nova_compute_host_rp_filter_mode: KOLLA_SKIP`).
- No per-service `*_workers` variables: templates use `openstack_service_workers`.

### X13 — Neutron [CODE]

- The L3 agent hosts' sysctl task also handles `net.ipv4.ip_forward` (`neutron_l3_agent_host_ipv4_ip_forward:
  KOLLA_UNSET`) and `rp_filter` (`KOLLA_SKIP`). The L3 agent handler is the same as in Zed (all agents of the batch at
  once).
- Service `auth_url` values point at `keystone_admin_url` (X8).

### X14 — `haproxy-config` [CODE]

- No firewalld rule and no "Reload firewalld" handler (Zed `enable_external_api_firewalld`); no `active_passive`
  backend option: Memcached builds its backup members with `custom_member_list`
  (`ansible/roles/memcached/defaults/main.yml`).

### X15 — Kolla images [CODE]

- Base distributions: CentOS Stream 8, Debian bullseye, Rocky 9, Ubuntu 20.04 (kolla `kolla/common/config.py:24-29`);
  `binary` and `source` install types (`:45`). `set_configs.py` is the same as Zed's.
- HAProxy is one image (no `haproxy-ssh`); Elasticsearch, Kibana, Logstash, Monasca, Kafka, Storm, Zookeeper,
  qdrouterd images exist; no Venus.

### X16 — Prechecks [CODE]

- Host OS accepted: CentOS 8 and 9, Debian bullseye, openEuler 20.03, RHEL 8 and 9, Rocky 8 and 9, Ubuntu focal and
  jammy (`ansible/roles/prechecks/vars/main.yml:11-27`). Ansible range 2.11–2.12 (X1).

### X17 — `group_vars` [CODE]

- `openstack_previous_release_name: "xena"` (`:580`); `storage_interface` (deprecated) feeds
  `swift_storage_interface`; `octavia_auto_configure: yes`; Prometheus defaults differ (`60s` intervals, compute API
  `2.1`). Re-point `group_vars/all.yml` citations; most lines move by a few lines.

## 2. Impact on the Zed pages

69 pages. "Cited" counts the `path:line` citations of the page; "carried" those that `remap.py` rewrote mechanically
because every cited line is unchanged in the same file of the Yoga tree; "changed", "gone" and "other" (ambiguous short
paths, documentation paths not indexed by the tool, out of range) are the entries of the remap report, all re-read in
the lots. "Changes" lists the X items whose keywords appear at least twice in the page: a pointer, not a judgement.

| Page | Changes (keywords) | Cited / carried / changed / gone / other | Rework |
|---|---|---|---|
| `components/barbican.md` |  | 13 / 12 / 1 / 0 / 0 | light |
| `components/chrony.md` | X11 | 16 / 12 / 3 / 1 / 0 | medium |
| `components/cinder.md` | X9 | 27 / 25 / 2 / 0 / 0 | light |
| `components/common.md` | X1, X15 | 12 / 11 / 1 / 0 / 0 | light |
| `components/dependencies.md` | X3, X7, X11, X13, X15, X17 | 65 / 37 / 26 / 1 / 1 | heavy |
| `components/glance.md` | X9 | 11 / 8 / 3 / 0 / 0 | medium |
| `components/haproxy-keepalived.md` | X3, X6, X14 | 20 / 15 / 4 / 1 / 0 | medium |
| `components/heat.md` |  | 11 / 7 / 4 / 0 / 0 | medium |
| `components/horizon.md` |  | 8 / 7 / 1 / 0 / 0 | light |
| `components/index.md` | X3, X11 | 5 / 2 / 3 / 0 / 0 | medium |
| `components/iscsi.md` | X11 | 10 / 7 / 2 / 1 / 0 | medium |
| `components/keystone.md` | X8 | 13 / 9 / 4 / 0 / 0 | medium |
| `components/manila.md` |  | 13 / 12 / 1 / 0 / 0 | light |
| `components/mariadb.md` | X1, X3, X4, X10 | 24 / 16 / 8 / 0 / 0 | medium |
| `components/memcached.md` |  | 8 / 6 / 2 / 0 / 0 | light |
| `components/neutron.md` | X13 | 12 / 8 / 4 / 0 / 0 | medium |
| `components/nova-deep-dive.md` | X3, X4, X6, X10, X11, X12 | 142 / 108 / 26 / 0 / 8 | heavy |
| `components/nova.md` | X11 | 2 / 2 / 0 / 0 / 0 | light |
| `components/octavia.md` | X17 | 29 / 24 / 5 / 0 / 0 | medium |
| `components/openvswitch.md` |  | 10 / 5 / 4 / 1 / 0 | medium |
| `components/ovn.md` |  | 10 / 7 / 3 / 0 / 0 | medium |
| `components/placement.md` |  | 11 / 11 / 0 / 0 / 0 | light |
| `components/rabbitmq.md` | X1, X15 | 17 / 11 / 5 / 1 / 0 | medium |
| `components/swift.md` |  | 18 / 15 / 3 / 0 / 0 | medium |
| `concepts/compute-scaling-and-performance.md` | X1, X10, X11 | 77 / 51 / 23 / 2 / 1 | heavy |
| `concepts/deployment-execution-flow.md` | X1, X3, X6, X7, X10, X15, X17 | 117 / 85 / 32 / 0 / 0 | heavy |
| `concepts/index.md` |  | 0 / 0 / 0 / 0 / 0 | light |
| `concepts/kolla-images.md` | X1, X3, X4, X12, X13, X14, X15, X17 | 297 / 250 / 44 / 3 / 0 | heavy |
| `concepts/repository-architecture.md` | X1, X3, X4, X5, X6, X10, X11, X15, X17 | 122 / 85 / 30 / 3 / 4 | heavy |
| `index.md` | X1 | 2 / 0 / 2 / 0 / 0 | light |
| `operations/add-a-compute-node.md` | X1, X10, X11 | 16 / 10 / 6 / 0 / 0 | medium |
| `operations/apply-common-changes.md` | X1, X6, X7, X15 | 27 / 24 / 3 / 0 / 0 | medium |
| `operations/change-control-plane-membership.md` |  | 11 / 11 / 0 / 0 / 0 | light |
| `operations/command-quick-lookup.md` |  | 12 / 10 / 2 / 0 / 0 | light |
| `operations/controlled-batches.md` | X1, X10 | 19 / 18 / 1 / 0 / 0 | light |
| `operations/database-operations.md` | X3 | 9 / 7 / 2 / 0 / 0 | light |
| `operations/index.md` | X1, X11 | 4 / 3 / 1 / 0 / 0 | light |
| `operations/pre-execution-checklist.md` | X15 | 9 / 9 / 0 / 0 / 0 | light |
| `operations/predict-a-run.md` | X1, X3 | 13 / 11 / 1 / 1 / 0 | light |
| `operations/reconfigure-a-service.md` | X3, X9, X10, X11 | 29 / 18 / 10 / 1 / 0 | medium |
| `operations/reconfigure-neutron.md` | X13 | 14 / 9 / 5 / 0 / 0 | medium |
| `operations/reconfigure-nova.md` | X1 | 27 / 22 / 5 / 0 / 0 | medium |
| `operations/stop-and-destroy.md` |  | 7 / 7 / 0 / 0 / 0 | light |
| `operations/update-container-images.md` | X2, X4, X12 | 36 / 28 / 7 / 0 / 1 | medium |
| `reference/factsheets/a-infra-lb-ovn.md` | X1, X3, X4, X6, X10, X14 | 232 / 183 / 35 / 11 / 3 | heavy |
| `reference/factsheets/b-mariadb-rabbitmq-keystone.md` | X1, X2, X3, X4, X6, X8, X9, X10, X15, X17 | 299 / 196 / 81 / 1 / 21 | heavy |
| `reference/factsheets/c-glance-placement-cinder-horizon-heat.md` | X1, X3, X6, X9, X15 | 257 / 185 / 40 / 0 / 32 | heavy |
| `reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md` | X1, X3, X5, X6, X7, X9, X11, X17 | 362 / 275 / 57 / 10 / 20 | heavy |
| `reference/factsheets/e-host-bootstrap-ops-playbooks.md` | X1, X2, X3, X6, X7, X8, X10, X11, X13, X14, X15, X16 | 333 / 206 / 42 / 66 / 19 | heavy |
| `reference/factsheets/index.md` | X1, X3, X11, X14, X15 | 36 / 26 / 6 / 4 / 0 | medium |
| `reference/findings.md` | X1, X6, X13 | 73 / 64 / 9 / 0 / 0 | medium |
| `reference/generated-inventory.md` | X3, X4, X6, X7, X10, X13, X15, X17 | 0 / 0 / 0 / 0 / 0 | light |
| `reference/glossary.md` | X1 | 2 / 2 / 0 / 0 / 0 | light |
| `reference/index.md` | X1, X3 | 0 / 0 / 0 / 0 / 0 | light |
| `reference/listings/index.md` | X1, X6 | 2 / 2 / 0 / 0 / 0 | light |
| `reference/method-and-limits.md` | X1, X5, X15 | 8 / 2 / 6 / 0 / 0 | medium |
| `risk/index.md` |  | 0 / 0 / 0 / 0 / 0 | light |
| `risk/risk-register.md` | X1, X2, X3, X6, X11, X12, X13, X14, X15, X17 | 116 / 80 / 31 / 4 / 1 | heavy |
| `risk/small-change-large-workload.md` |  | 11 / 11 / 0 / 0 / 0 | light |
| `risk/tag-index.md` | X11 | 2 / 2 / 0 / 0 / 0 | light |
| `risk/tags.md` | X1, X3, X4, X10, X11, X13, X14, X15, X17 | 149 / 112 / 32 / 5 / 0 | heavy |
| `start/conventions.md` | X1 | 2 / 2 / 0 / 0 / 0 | light |
| `start/find-it-fast.md` | X13, X17 | 0 / 0 / 0 / 0 / 0 | light |
| `start/learning-journey.md` | X1 | 1 / 0 / 1 / 0 / 0 | light |
| `start/ten-things-to-know.md` |  | 0 / 0 / 0 / 0 / 0 | light |
| `troubleshooting/index.md` | X1, X2, X3, X4, X7, X10, X11, X12, X13, X14, X15, X17 | 195 / 151 / 34 / 9 / 1 | heavy |
| `troubleshooting/known-bugs-and-limitations.md` | X1, X4, X11, X12, X15, X17 | 95 / 70 / 20 / 5 / 0 | heavy |
| `troubleshooting/open-questions.md` | X1, X11, X12, X13 | 13 / 10 / 3 / 0 / 0 | medium |
| `troubleshooting/what-is-not-known.md` | X4, X11, X13 | 1 / 1 / 0 / 0 / 0 | light |

Totals: 3544 cited, 2615 carried mechanically by `remap.py`, 929 in its report (686 changed, 131 gone, 112 other).
The helper passes of the Zed study, run before any hand edit, then re-pointed what they could settle and kept a review
list: short paths resolved to the file the page names, or blocks found verbatim elsewhere in the same file (102), and
blocks whose new text differs only slightly (543, each with its text diff, re-read in the lots). The rest, with the
multi-line `path:a, :b` forms the remap tool does not parse, was left for the lots.

## 3. Lots for the re-study

Same lots and order as the 2026.1 re-study (research/2026.1/change-map.md §3), adapted to the Zed pages.

1. **Lot 1 — Method and foundations:** `reference/method-and-limits.md`, `concepts/repository-architecture.md`
   (X1, X2, X3, X5, X6, X7, X11), `reference/glossary.md`, `start/conventions.md`. Ansible: ansible-core 2.12.10.
2. **Lot 2 — Regenerated material:** `reference/listings/` (ansible-core 2.12.10), `reference/generated-inventory.md`,
   the component service cards, `risk/tag-index.md` (X6, X7, X9).
3. **Lot 3 — Execution model:** `concepts/deployment-execution-flow.md`, `risk/tags.md`,
   `operations/controlled-batches.md`, `concepts/compute-scaling-and-performance.md`, `reference/findings.md`
   (X1, X6, X10).
4. **Lot 4 — Images and start path:** `concepts/kolla-images.md`, `troubleshooting/open-questions.md` (X2, X15).
5. **Lot 5 — Shared infrastructure:** `components/common.md`, `operations/apply-common-changes.md`,
   `components/haproxy-keepalived.md`, fact sheet A, `components/openvswitch.md`, `components/ovn.md`,
   `components/chrony.md`, `components/iscsi.md`, `components/memcached.md` (X3, X14).
6. **Lot 6 — Stateful services:** `components/rabbitmq.md`, `components/mariadb.md`,
   `operations/database-operations.md`, `operations/change-control-plane-membership.md`, `components/keystone.md`,
   fact sheet B (X3, X4, X8).
7. **Lot 7 — Nova and Neutron:** `components/nova-deep-dive.md`, `components/nova.md`, `operations/reconfigure-nova.md`,
   `components/neutron.md`, `operations/reconfigure-neutron.md`, `operations/add-a-compute-node.md` (X12, X13).
8. **Lot 8 — Other services:** the other component pages, fact sheets C and D, `reference/factsheets/index.md`,
   `components/dependencies.md` (X6, X7).
9. **Lot 9 — Host and ops playbooks:** fact sheet E, `operations/update-container-images.md`,
   `operations/stop-and-destroy.md`, `operations/predict-a-run.md`, `operations/reconfigure-a-service.md`,
   `operations/pre-execution-checklist.md`, `operations/command-quick-lookup.md` (X2, X9, X11, X16).
10. **Lot 10 — Synthesis pages (last):** `risk/risk-register.md`, `risk/small-change-large-workload.md`, the
    troubleshooting pages, the `start/` pages, the section indexes and `index.md`, with the release steps
    (`docs/day2/yoga.toml`, `academy.toml`, README). The default release of the site stays as it is.

## 4. To be confirmed by the community

No lab run is planned: these points stay [NOT AVAILABLE] in the pages, to be confirmed by the community through an
[issue on the repository](https://github.com/OzarLand/ozarland-academy/issues).

| Test | Change | What the code does not settle |
|---|---|---|
| Host reboot with Yoga containers | X5 | that every `unless-stopped` container comes back with the Docker daemon, and in which order |
| `rabbitmqctl wait` without `--timeout` | X4 | how long a restart handler waits for a node that does not start |
| Backup HAProxy recreated in place | X3 | whether the VIP moves while the backup HAProxy is recreated |
| MariaDB with no container healthcheck | X4 | what an operator sees when a Galera node is up but not synced |
| `opensearch-migration` on a Rocky host | X7 | duration of the data move from Elasticsearch, and what clients see |
| Docker restart only when its configuration changed | X11 | whether a Docker package upgrade without configuration change leaves containers stopped |
| `kolla-ansible upgrade` from Xena | X8 | that the admin endpoint on 35357 keeps working for every service that uses it |

## 5. Found during the lots

New items found while re-reading the pages. Each one is [CODE] and was written into the pages of its lot.

### X18 — The Docker unit drop-in alone does not restart Docker (lot 3) [CODE]

- "Restart docker" runs when `docker_configured.changed` (`daemon.json`) or `docker_reloaded.changed`
  (`roles/baremetal/tasks/post-install.yml:104-110,149-154,188-194`, collection). `docker_reloaded` is a
  `systemd: daemon_reload` task, and ansible-core 2.12.10 never reports it changed (`modules/systemd.py:383-395`), so a
  change to the drop-in alone leaves the running daemon on its old options until something else restarts it.

### X19 — `kolla-ansible pull` still skips the ovs-dpdk images (lot 5) [CODE]

- `roles/ovs-dpdk/vars/main.yml:2` sets only `project_name: "ovs"`, so `service-images-pull` looks up `ovs_services`,
  which does not exist; the role's dict is `ovsdpdk_services` (`roles/ovs-dpdk/defaults/main.yml:6`). The Zed bug holds.

### X20 — ovs-dpdk handler names match: a 300 s sleep after every database restart (lot 5) [CODE]

- The Zed finding about a case mismatch between notified and defined handler names does not apply: in Yoga the names
  match ("wait for dpdk tunnel ip", "ovs-dpdk gather facts", `roles/ovs-dpdk/handlers/main.yml:21-22,88,94`), so the
  wait and its sleep run after each `ovsdpdk-db` restart.

### X21 — No vendordata file in `nova-cell`: 28 config tasks on a compute node (lot 3) [CODE]

- The compute001 task count of the scaling page drops to 28; the pages that quote it were updated.

### X22 — The Keystone bootstrap wrapper is consistent in Yoga (lot 6) [CODE]

- kolla-ansible passes the admin URL, and kolla `docker/keystone/keystone/keystone_bootstrap.sh:43-56` counts nine
  patterns (admin endpoint included) against a threshold of nine. Zed's wrapper counted eight against nine.

### X23 — Services authenticate on the admin port (lot 6) [CODE]

- 63 template lines in Yoga set `auth_url = {{ keystone_admin_url }}` (plus 3 with `/v3`), and `openstack_auth`, used
  by `service-ks-register` in 37 roles, also points at 35357. The HAProxy `keystone_admin` frontend is a hard
  dependency of every deploy and reconfigure. Extends X8.

### X24 — Sanity checks exist (lots 6, 8 and 9) [CODE]

- `check.yml` sanity tasks exist for barbican, keystone, glance and cinder, gated on `kolla_enable_sanity_<service>`
  (`group_vars/all.yml:56-61`, default `no`). Keystone's runs at the end of every deploy (`roles/keystone/tasks/deploy.yml:21`).
  The Zed statements "no sanity check" in the component pages and fact sheets C and D are rewritten. Extends X9.

### X25 — Horizon HAProxy always uses `balance source` (lot 8) [CODE]

- `roles/horizon/defaults/main.yml:45,62` set `balance source` unconditionally; Zed's `roundrobin` variant (with
  memcached or the DB backend) does not exist. Fact sheet C §4.2 and §4.8 are rewritten.

### X26 — iscsid, tgtd and multipathd still mount the `cinder` volume (lot 8) [CODE]

- `roles/iscsi/defaults/main.yml:40-61` and `roles/multipathd/defaults/main.yml:21-31` mount `cinder:/var/lib/cinder`
  and `iscsi_info:/etc/iscsi`. The Zed statements "no longer mounts" in fact sheet D §5.2 and §5.3 are reversed.

### X27 — `enable_hacluster` is not derived from Masakari (lot 8) [CODE]

- `group_vars/all.yml:661` sets `enable_hacluster: "no"`, while `enable_masakari_hostmonitor` follows
  `enable_masakari` (`:704`). Enabling Masakari alone deploys the hostmonitor but no `hacluster_pacemaker_remote` on the
  computes. Fact sheet D §5.0, §5.6, §5.15 and §7 are rewritten.

### X28 — Skydive is a full role and puts the cloud admin password on every agent (lot 8) [CODE]

- `roles/skydive/templates/skydive-agent.conf.j2:3-5,50-53` writes `openstack_auth` user and password into the agent
  config on `compute` and `network` hosts when `enable_skydive` is set (default `no`, `group_vars/all.yml:739`). Fact
  sheet D §5.10 and §6 are rewritten; §5.11 now describes the Monasca agents.

### X29 — The Barbican sanity check passes the admin password on the command line (lot 8) [CODE]

- `roles/barbican/tasks/check.yml:6-10,19-23,33-37` runs `docker exec -t barbican_api openstack --os-password=...`,
  only under `kolla-ansible check` with `kolla_enable_sanity_barbican`. Extends X24.

### X30 — `docker_custom_option` still exists, deprecated, and lands in the drop-in (lot 9) [CODE]

- `roles/baremetal/defaults/main.yml:55` (collection) defines `docker_custom_option: ""`; `post-install.yml:31-35` only
  warns that it is deprecated, and `post-install.yml:124-147` writes it into `docker.service.d/kolla.conf`. As with
  the proxy settings (X18), no Kolla task restarts Docker for it. Zed had removed the variable. Fact sheet E §0, §2.2
  and §13, the troubleshooting index and the known-bugs row `baremetal` are rewritten.

### X31 — Mis-pointed citations found in lots 9 and 10 [CODE]

- Some carried or hand-fixed citations pointed at the wrong lines although the lines exist (so the citation checker
  accepted them): `kolla_docker_worker.py` image lookup and compare (`:86-94`, `:208-223`, `:135`, `:113-119`), the
  mariadb and rabbitmq plays (`site.yml:415-423,480-519`), the loadbalancer handlers (`:9-32`, `:49-76`, `:128-155`
  for HAProxy; `:34-47`, `:78-100`, `:115-126`, `:157-177` for keepalived). They are fixed; the method page says
  that others may remain.
