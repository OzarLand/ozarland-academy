# Change map Yoga → Xena (working notes for the Xena re-study)

Working document, not a site page. It lists what is different between the two studied trees in the parts of the code
that decide what Day-2 commands do, and which pages each difference touches. Every item below was checked by reading
or diffing the two source trees; it is a map for the re-study, not a substitute for it: each Xena page must still
re-read its own statements in the Xena sources (CONTRIBUTING.md, "Adding a release").

**The base study is one release later than the studied one.** The Xena pages are re-studied *backwards* from the Yoga
pages: this map lists what is different in Xena, that is what Yoga added (to be removed or reworded for Xena) and what
Yoga removed (to be put back). "Xena `x:n`" is a Xena line, "Yoga `x:n`" the line of the base study. The 83 release
notes present in the Yoga tree and absent from the Xena tree were read as pointers only; every item was checked in the
code unless it says otherwise.

## 0. Sources and conventions

Xena is end of life; the study is pinned to the `xena-eol` tags, the last state of `stable/xena`.

| Source | Xena (studied) | Yoga (compared against) |
|---|---|---|
| kolla-ansible | tag `xena-eol`, commit `1eb757f` (2023-09-08), 13.x series, `openstack_release: "xena"` (`ansible/group_vars/all.yml:545`) | tag `yoga-eol`, commit `4349d96` (2024-10-03), `openstack_release: "yoga"` |
| kolla (images) | tag `xena-eol`, commit `1a4981f` (2023-09-08) | tag `yoga-eol`, commit `d230b33` |
| ansible-collection-kolla | does not exist for this release: kolla-ansible has no `requirements.yml` and bootstraps hosts with its own `baremetal` role (X2) | tag `yoga-eol`, commit `88bb722` |
| ansible-core | 2.11.12, the last 2.11 release: `tools/kolla-ansible:58-59` accepts 2.10 to 2.11 | 2.12.10 |

Conventions of this file:

- kolla-ansible paths are repository-relative (`ansible/site.yml:697`); kolla paths start with `docker/` or `kolla/`;
  Ansible paths start with `lib/ansible/`.
- Labels: [CODE] = read in the code; [NOT AVAILABLE] = the sources do not establish it. Items marked "re-read" are
  pointers for the re-study, not conclusions.
- `diff -r` of the two trees (excluding `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`): kolla-ansible 252 entries,
  39 of them on one side only (mostly the roles of X4, X7 and X9 and the `baremetal` role of X2), kolla 86.

## 1. Cross-cutting differences (what Xena has or lacks compared with Yoga)

Short IDs (X1…X18) are used in the impact table (§2). The lots add their own items from X19 on.

### X1 — Ansible 2.10 to 2.11; ansible-core 2.11.12 is read [CODE]

- `tools/kolla-ansible:58-59`: `ANSIBLE_VERSION_MIN=2.10`, `ANSIBLE_VERSION_MAX=2.11` (Yoga: 2.11 to 2.12). The
  prechecks enforce the same range (`ansible/roles/prechecks/vars/main.yml:4-5`). The kolla-toolbox image installs
  `ansible-core==2.11.*` (kolla `docker/kolla-toolbox/Dockerfile.j2:79`). The study reads ansible-core 2.11.12.
- The CLI has no `--version` option and no `install-deps` action (Yoga `tools/kolla-ansible:127-135`): nothing to
  install from Ansible Galaxy (X2).
- Every `lib/ansible` citation of the Yoga pages (ansible-core 2.12.10) needs a re-read in 2.11.12; most cited lines
  are unchanged, the callback and fact collector citations moved.

### X2 — No ansible-collection-kolla: `bootstrap-servers` uses kolla-ansible's own `baremetal` role [CODE]

- `ansible/kolla-host.yml:9` applies `role: baremetal`, the role in `ansible/roles/baremetal` (Yoga:
  `openstack.kolla.baremetal` from the collection pinned by `requirements.yml`). Its `tasks/main.yml:2` includes
  `{{ kolla_action }}.yml`: `bootstrap-servers.yml` imports `pre-install.yml`, `install.yml`, `post-install.yml`, and
  `check.yml` exists for `kolla-ansible check`.
- No separate `docker_sdk` and `kolla_user` roles: the kolla user, its key, sudoers and `/etc/kolla` ownership are
  tasks at the top of `post-install.yml:2-48`; the Docker SDK is installed with pip, `docker>=2.4.2,<5.0.0`, by
  `install.yml:158-171`, optionally in a `virtualenv`.
- "Restart docker" is the same task as in Yoga, run only when `daemon.json` or the unit drop-in changed
  (`post-install.yml:235-241`). No openEuler support, no EL9 `nofile` ulimit for Docker; the host libvirt packages are
  always in the removal lists (`defaults/main.yml:86-95`), since libvirt always runs in a container (X7).
- Citations of the collection roles are carried as `roles/baremetal/...` paths, which resolve to
  `ansible/roles/baremetal/...` in kolla-ansible; the wording "(collection)" is removed.

### X3 — Images: no Rocky, no Opensearch or letsencrypt images [CODE]

- Same naming as Yoga: `kolla_install_type: "source"` (`group_vars/all.yml:48`), `<namespace>/<distro>-<type>-<name>`
  images, `openstack_tag` = `xena` (`:547-548`).
- Base distributions: CentOS Stream 8, Debian bullseye, Ubuntu focal (kolla `kolla/common/config.py:22-35`); no Rocky
  Linux. `kolla_base_distro_version` does not exist in `group_vars`.
- `set_configs.py` `_cmp_file` treats an optional source differently (kolla `docker/base/set_configs.py:163-167`);
  the rest of the start path is the same as in Yoga.

### X4 — No OpenSearch [CODE]

- No `opensearch` role, play, image or `opensearch-migration` command; central logging always uses Elasticsearch and
  Kibana (`group_vars/all.yml:785,791`). Fluentd has no OpenSearch output.

### X5 — Admin endpoints everywhere and `openstack_interface: "admin"` [CODE]

- `openstack_interface: "admin"` (`group_vars/all.yml:576`; Yoga `internal`): the Ansible OpenStack modules and
  `service-ks-register` talk to the admin endpoints.
- Every service registers an `admin` endpoint (33 roles have an `'interface': 'admin'` entry, e.g.
  `ansible/roles/glance/defaults/main.yml:82`), with `<service>_admin_endpoint` variables in `group_vars` (Yoga
  registered `admin` endpoints for Keystone only). Keystone's admin port is 35357, as in Yoga.
- `keystone_default_user_role: "_member_"` (`:895`); the `service` role is not granted to the nova and cinder users
  (no `nova_ks_user_roles`, `cinder_ks_user_roles`, `keystone_ks_roles`).

### X6 — `kolla_docker` is one file; no `module_utils` [CODE]

- `ansible/library/kolla_docker.py` holds the `DockerWorker` class (`:274`) and the module (`:1124-1279`); Yoga split it
  into `ansible/module_utils/kolla_docker_worker.py`. The worker code is the same: each Yoga citation of
  `kolla_docker_worker.py:n` becomes `kolla_docker.py:n+241`.
- No `kolla_container_volume_facts` module. `kolla_toolbox` does not log the inner module's stderr
  (`ansible/library/kolla_toolbox.py:177`).

### X7 — Nova: libvirt always in a container [CODE]

- No `enable_nova_libvirt_container`: `nova-libvirt` is enabled when `nova_compute_virt_type` is `kvm` or `qemu`
  (`ansible/roles/nova-cell/defaults/main.yml:6`); no host-libvirt branch, no `nova-libvirt-cleanup` command, no
  "Reload libvirtd" handler. `nova_instance_datadir_volume: "nova_compute"` (`group_vars/all.yml:1030`).
- Libvirt secrets are written to `/etc/kolla/nova-libvirt/secrets` and notify "Restart nova-libvirt container"
  (`roles/nova-cell/tasks/external_ceph.yml:79-151`).
- No vendordata file for `nova-api`; noVNC uses `vnc_auto.html`; no `skip_cpu_compare_on_dest` workaround.

### X8 — Neutron [CODE]

- No `neutron_plugin_agent_check.yml` at the start of deploy; no IPv6 check before the sysctl task; only
  `ip6_tables` is loaded (`roles/neutron/tasks/config-host.yml:2-7`); no healthcheck for `neutron-bgp-dragent`; no
  ssh key for `neutron-server`; no `vmware_nsxp`.

### X9 — OVN is one role [CODE]

- `site.yml:697-709`: one play "Apply role ovn" on `ovn-controller`, `ovn-nb-db`, `ovn-northd`, `ovn-sb-db`, tag `ovn`,
  `when: enable_ovn | bool` (Yoga: `ovn-controller` and `ovn-db` roles and tags).

### X10 — Chrony: a cleanup command and a precheck [CODE]

- As in Yoga there is no chrony role, but `kolla-ansible chrony-cleanup` (`tools/kolla-ansible:510-512`,
  `ansible/chrony-cleanup.yml`) removes the old container, and the prechecks fail while a `chrony` container runs
  (`roles/prechecks/tasks/timesync_checks.yml:2-21`).

### X11 — RabbitMQ: classic mirrored queues by default [CODE]

- With `om_enable_rabbitmq_high_availability: false` and `rabbitmq_remove_ha_all_policy: false` (the defaults,
  `group_vars/all.yml:226`, `roles/rabbitmq/defaults/main.yml:92`), `definitions.json` still carries an `ha-all` policy
  mirroring every queue on every node (`roles/rabbitmq/templates/definitions.json.j2:27-32`); Yoga had no policy.
- No `rabbitmq-reset-state` command, no `rabbitmq_extra_config`.

### X12 — MariaDB details [CODE]

- `restart_services.yml:30-34` asks the local socket (`mysql -uroot` without host and port); no EL9 `socat`
  clustercheck variant; `recover_cluster.yml:51` parses the recovered position differently.

### X13 — Load balancer [CODE]

- No `haproxy_socket_level_admin` (the stats socket is never `level admin`), no IPv6 check in `config-host.yml`, no
  OpenSearch prechecks.

### X14 — Common: fluentd version detection, logrotate [CODE]

- `roles/common/tasks/config.yml:26-56` pulls the fluentd image and reads its labels to pick the fluentd version and
  binary; logrotate has no schedule or size variables and has files for iscsid and keepalived.

### X15 — Prechecks: host OS [CODE]

- Accepted: CentOS 8, Debian bullseye, RHEL 8, Rocky 8, Ubuntu focal (`roles/prechecks/vars/main.yml:10-21`). No EL9,
  no jammy, no openEuler.

### X16 — `group_vars` [CODE]

- `openstack_previous_release_name: "wallaby"` (`:554`); `default_container_dimensions: {}` (`:164`, no EL9 ulimit);
  no Prometheus MSTeams or etcd integration; `enable_vmtp` and the vmtp role exist; most lines move by 10 to 35 lines.

### X17 — Open vSwitch [CODE]

- The `openvswitch_db` healthcheck is `healthcheck_socket ovsdb-server /run/openvswitch/db.sock`
  (`roles/openvswitch/defaults/main.yml:58`); no `ovs-vsctl` wrapper, no hardware offload switch.

### X18 — Smaller role differences [CODE]

- External Ceph keyrings are copied (`copy`) rather than templated in glance, cinder, manila and nova-cell; Horizon has
  no custom themes; the Swift account and container servers do not mount the recon cache volume (its
  auditors, replicators, updaters and expirer do, `roles/swift/tasks/start.yml:77,112,155`); Glance runs privileged only with the iSCSI backend.

## 2. Impact on the Yoga pages

69 pages. "Cited" counts the `path:line` citations of the page; "carried" those that `remap.py` rewrote or kept
mechanically because every cited line is unchanged in the same file of the Xena tree; "changed", "gone" and "other"
(ambiguous short paths, documentation paths not indexed by the tool, out of range) are the entries of the remap report,
all re-read in the lots. "Changes" lists the X items whose keywords appear at least twice in the page: a pointer, not a
judgement.

| Page | Changes (keywords) | Cited / carried / changed / gone / other | Rework |
|---|---|---|---|
| `components/barbican.md` | X14, X18 | 13 / 13 / 0 / 0 / 0 | light |
| `components/chrony.md` | X2, X10, X14, X18 | 16 / 12 / 4 / 0 / 0 | medium |
| `components/cinder.md` | X6, X18 | 29 / 24 / 2 / 3 / 0 | medium |
| `components/common.md` | X1, X10, X14, X18 | 12 / 10 / 2 / 0 / 0 | light |
| `components/dependencies.md` | X2, X4, X7, X9, X10, X14, X17, X18 | 63 / 52 / 10 / 1 / 0 | medium |
| `components/glance.md` | X6, X18 | 14 / 10 / 1 / 3 / 0 | medium |
| `components/haproxy-keepalived.md` | X10, X13, X18 | 22 / 20 / 2 / 0 / 0 | light |
| `components/heat.md` | X6, X18 | 10 / 8 / 0 / 2 / 0 | light |
| `components/horizon.md` | X18 | 8 / 8 / 0 / 0 / 0 | light |
| `components/index.md` | X2, X7, X9, X10, X14 | 6 / 6 / 0 / 0 / 0 | light |
| `components/iscsi.md` | X2, X18 | 10 / 9 / 1 / 0 / 0 | light |
| `components/keystone.md` | X5, X18 | 16 / 15 / 1 / 0 / 0 | light |
| `components/manila.md` | X18 | 13 / 12 / 1 / 0 / 0 | light |
| `components/mariadb.md` | X1, X12, X18 | 25 / 20 / 5 / 0 / 0 | medium |
| `components/memcached.md` | X18 | 8 / 8 / 0 / 0 / 0 | light |
| `components/neutron.md` | X8, X18 | 12 / 11 / 1 / 0 / 0 | light |
| `components/nova-deep-dive.md` | X2, X6, X7, X13, X14, X18 | 140 / 102 / 23 / 7 / 8 | heavy |
| `components/nova.md` | X6, X7, X14, X18 | 2 / 1 / 0 / 1 / 0 | light |
| `components/octavia.md` | X13, X18 | 28 / 28 / 0 / 0 / 0 | light |
| `components/openvswitch.md` | X9, X17, X18 | 11 / 9 / 2 / 0 / 0 | light |
| `components/ovn.md` | X9, X18 | 10 / 2 / 2 / 6 / 0 | medium |
| `components/placement.md` | X18 | 11 / 11 / 0 / 0 / 0 | light |
| `components/rabbitmq.md` | X1, X11, X12, X18 | 17 / 16 / 1 / 0 / 0 | light |
| `components/swift.md` | X18 | 18 / 18 / 0 / 0 / 0 | light |
| `concepts/compute-scaling-and-performance.md` | X1, X2, X6, X7, X13, X14, X18 | 80 / 66 / 12 / 1 / 1 | medium |
| `concepts/deployment-execution-flow.md` | X1, X4, X5, X6, X7, X9, X12, X13, X14, X17, X18 | 119 / 97 / 15 / 7 / 0 | heavy |
| `concepts/index.md` | X18 | 0 / 0 / 0 / 0 / 0 | light |
| `concepts/kolla-images.md` | X1, X3, X6, X7, X9, X10, X12, X14, X18 | 296 / 259 / 10 / 27 / 0 | heavy |
| `concepts/repository-architecture.md` | X1, X2, X4, X5, X6, X7, X9, X11, X14, X18 | 124 / 89 / 17 / 12 / 6 | heavy |
| `index.md` | X1, X2, X18 | 2 / 0 / 2 / 0 / 0 | light |
| `operations/add-a-compute-node.md` | X1, X2, X7 | 16 / 14 / 2 / 0 / 0 | light |
| `operations/apply-common-changes.md` | X1, X4, X6, X10, X14, X18 | 27 / 21 / 4 / 2 / 0 | medium |
| `operations/change-control-plane-membership.md` | X18 | 11 / 11 / 0 / 0 / 0 | light |
| `operations/command-quick-lookup.md` | X7, X10, X12, X18 | 12 / 10 / 1 / 0 / 1 | light |
| `operations/controlled-batches.md` | X1, X10, X18 | 19 / 18 / 1 / 0 / 0 | light |
| `operations/database-operations.md` |  | 9 / 8 / 1 / 0 / 0 | light |
| `operations/index.md` | X1, X6, X7, X10, X14, X18 | 4 / 1 / 1 / 2 / 0 | medium |
| `operations/pre-execution-checklist.md` | X14, X18 | 9 / 9 / 0 / 0 / 0 | light |
| `operations/predict-a-run.md` | X1, X6, X18 | 12 / 10 / 0 / 2 / 0 | light |
| `operations/reconfigure-a-service.md` | X2, X6, X9, X14, X18 | 30 / 26 / 3 / 0 / 1 | medium |
| `operations/reconfigure-neutron.md` | X8, X9, X18 | 14 / 11 / 1 / 2 / 0 | medium |
| `operations/reconfigure-nova.md` | X1, X6, X7, X14, X18 | 27 / 25 / 1 / 1 / 0 | light |
| `operations/stop-and-destroy.md` |  | 7 / 7 / 0 / 0 / 0 | light |
| `operations/update-container-images.md` | X6, X7, X12, X14, X18 | 34 / 26 / 1 / 6 / 1 | medium |
| `reference/factsheets/a-infra-lb-ovn.md` | X1, X5, X6, X7, X9, X10, X13, X14, X17, X18 | 222 / 171 / 23 / 24 / 4 | heavy |
| `reference/factsheets/b-mariadb-rabbitmq-keystone.md` | X1, X3, X5, X6, X11, X12, X18 | 315 / 258 / 22 / 11 / 24 | heavy |
| `reference/factsheets/c-glance-placement-cinder-horizon-heat.md` | X1, X2, X6, X7, X18 | 261 / 199 / 20 / 11 / 31 | heavy |
| `reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md` | X1, X2, X4, X6, X7, X9, X10, X13, X18 | 399 / 351 / 18 / 13 / 17 | heavy |
| `reference/factsheets/e-host-bootstrap-ops-playbooks.md` | X1, X2, X3, X6, X7, X10, X13, X14, X15, X18 | 318 / 230 / 52 / 15 / 21 | heavy |
| `reference/factsheets/index.md` | X1, X2, X6, X9, X10, X18 | 36 / 33 / 1 / 2 / 0 | medium |
| `reference/findings.md` | X1, X6, X7, X14, X18 | 73 / 65 / 5 / 3 / 0 | medium |
| `reference/generated-inventory.md` | X4, X7, X8, X9, X12, X14, X16, X18 | 0 / 0 / 0 / 0 / 0 | light |
| `reference/glossary.md` | X1, X18 | 2 / 2 / 0 / 0 / 0 | light |
| `reference/index.md` | X1, X2, X9 | 0 / 0 / 0 / 0 / 0 | light |
| `reference/listings/index.md` | X1, X2 | 2 / 2 / 0 / 0 / 0 | light |
| `reference/method-and-limits.md` | X1, X2, X6 | 8 / 4 / 3 / 1 / 0 | medium |
| `risk/index.md` |  | 0 / 0 / 0 / 0 / 0 | light |
| `risk/risk-register.md` | X1, X2, X6, X7, X10, X12, X14, X18 | 111 / 86 / 15 / 9 / 1 | heavy |
| `risk/small-change-large-workload.md` | X6, X7, X14, X18 | 11 / 10 / 0 / 1 / 0 | light |
| `risk/tag-index.md` | X2, X9, X10, X14 | 2 / 2 / 0 / 0 / 0 | light |
| `risk/tags.md` | X1, X2, X6, X7, X9, X10, X12, X14, X17, X18 | 145 / 127 / 14 / 4 / 0 | medium |
| `start/conventions.md` | X1, X2 | 2 / 1 / 1 / 0 / 0 | light |
| `start/find-it-fast.md` | X7, X14, X18 | 0 / 0 / 0 / 0 / 0 | light |
| `start/learning-journey.md` | X1, X14, X18 | 1 / 0 / 1 / 0 / 0 | light |
| `start/ten-things-to-know.md` | X10, X14, X18 | 0 / 0 / 0 / 0 / 0 | light |
| `troubleshooting/index.md` | X1, X2, X6, X7, X9, X10, X12, X13, X14, X18 | 195 / 172 / 16 / 7 / 0 | heavy |
| `troubleshooting/known-bugs-and-limitations.md` | X1, X2, X6, X7, X12, X17, X18 | 95 / 86 / 7 / 2 / 0 | medium |
| `troubleshooting/open-questions.md` | X1, X7, X12 | 13 / 10 / 3 / 0 / 0 | medium |
| `troubleshooting/what-is-not-known.md` | X2, X7, X9, X14, X18 | 3 / 3 / 0 / 0 / 0 | light |

Totals: 3580 cited, 2945 carried mechanically by `remap.py`, 635 in its report (331 changed, 188 gone, 116 other).
Helper passes run before any hand edit then re-pointed what they could settle: the multi-line `path:a, :b` and bare
`:a` forms the remap tool does not parse (195), short paths resolved to the file the page names (109), blocks found
verbatim and only once in the Xena file they moved to, mostly `kolla_docker_worker.py` → `kolla_docker.py` (157), and
blocks whose new text differs only slightly (237, each with its text diff, re-read in the lots). The rest was left for
the lots.

## 3. Lots for the re-study

Same lots and order as the 2026.1 re-study (research/2026.1/change-map.md §3), adapted to the Yoga pages.

1. **Lot 1 — Method and foundations:** `reference/method-and-limits.md`, `concepts/repository-architecture.md`
   (X1, X2, X4, X6, X9), `reference/glossary.md`, `start/conventions.md`. Ansible: ansible-core 2.11.12.
2. **Lot 2 — Regenerated material:** `reference/listings/` (ansible-core 2.11.12), `reference/generated-inventory.md`,
   the component service cards, `risk/tag-index.md` (X4, X9).
3. **Lot 3 — Execution model:** `concepts/deployment-execution-flow.md`, `risk/tags.md`,
   `operations/controlled-batches.md`, `concepts/compute-scaling-and-performance.md`, `reference/findings.md`
   (X1, X2, X7).
4. **Lot 4 — Images and start path:** `concepts/kolla-images.md`, `troubleshooting/open-questions.md` (X3, X6).
5. **Lot 5 — Shared infrastructure:** `components/common.md`, `operations/apply-common-changes.md`,
   `components/haproxy-keepalived.md`, fact sheet A, `components/openvswitch.md`, `components/ovn.md`,
   `components/chrony.md`, `components/iscsi.md`, `components/memcached.md` (X9, X10, X13, X14, X17).
6. **Lot 6 — Stateful services:** `components/rabbitmq.md`, `components/mariadb.md`,
   `operations/database-operations.md`, `operations/change-control-plane-membership.md`, `components/keystone.md`,
   fact sheet B (X5, X11, X12).
7. **Lot 7 — Nova and Neutron:** `components/nova-deep-dive.md`, `components/nova.md`, `operations/reconfigure-nova.md`,
   `components/neutron.md`, `operations/reconfigure-neutron.md`, `operations/add-a-compute-node.md` (X7, X8).
8. **Lot 8 — Other services:** the other component pages, fact sheets C and D, `reference/factsheets/index.md`,
   `components/dependencies.md` (X5, X18).
9. **Lot 9 — Host and ops playbooks:** fact sheet E, `operations/update-container-images.md`,
   `operations/stop-and-destroy.md`, `operations/predict-a-run.md`, `operations/reconfigure-a-service.md`,
   `operations/pre-execution-checklist.md`, `operations/command-quick-lookup.md` (X1, X2, X10, X15).
10. **Lot 10 — Synthesis pages (last):** `risk/risk-register.md`, `risk/small-change-large-workload.md`, the
    troubleshooting pages, the `start/` pages, the section indexes and `index.md`, with the release steps
    (`docs/day2/xena.toml`, `academy.toml`, README). The default release of the site stays as it is.

## 4. To be confirmed by the community

No lab run is planned: these points stay [NOT AVAILABLE] in the pages, to be confirmed by the community through an
[issue on the repository](https://github.com/OzarLand/ozarland-academy/issues).

| Test | Change | What the code does not settle |
|---|---|---|
| RabbitMQ rolling restart with the default `ha-all` policy | X11 | how long mirrored queues take to resynchronise, and what clients see meanwhile |
| Docker SDK `<5.0.0` on a current host Python | X2 | whether `pip` still finds a compatible SDK on each supported distribution |
| `chrony-cleanup` then prechecks | X10 | that the host NTP daemon is up before the next deploy |
| `kolla-ansible upgrade` from Wallaby | X5 | that every service keeps reaching Keystone and its peers through the admin endpoints during the upgrade |
| MariaDB restart check on the local socket | X12 | what the restart handler sees when the node is up but not synced |

## 5. Found during the lots

New items found while re-reading the pages. Each one is [CODE] and was written into the pages of its lot.

### X19 — A new optional file fails `kolla_set_configs --check` again (lot 3) [CODE]

- kolla `docker/base/set_configs.py:162-169`: `_cmp_file` exempts `optional` entries from the missing-destination test,
  then opens the missing destination; the exception ends in the generic handler, exit 2 (`:426-428`), and
  `kolla_docker` fails the check task (`ansible/library/kolla_docker.py:659-662`). Yoga made the case drift (exit 1).
  F14, the execution-flow, tags, controlled-batches and kolla-images pages say so.

### X20 — Open vSwitch `system-id` is a plain command (lot 3) [CODE]

- `roles/openvswitch/tasks/post-config.yml:3-5` runs `docker exec openvswitch_vswitchd ovs-vsctl set ...
  external_ids:system-id=...`: reported changed on every run, no handler notified; no `hw-offload` setting (Yoga used
  `openvswitch_db` through `kolla_toolbox`, with `hw-offload`).

### X21 — Compute-side role details (lot 8) [CODE]

- `enable_prometheus_libvirt_exporter: "no"` (`ansible/group_vars/all.yml:1130`): the libvirt exporter is off by
  default, not tied to `enable_prometheus` or the nova virt type.
- `roles/cyborg/templates/cyborg.conf.j2` has no `[nova]` section (`:1-70`), so cyborg carries DB and placement
  credentials on compute, not nova credentials.
- Ceilometer: the compute container always mounts `nova_libvirt:/var/lib/libvirt` (`roles/ceilometer/defaults/main.yml:130-138`),
  `ceilometer_database_type` is a fixed `"gnocchi"` (`:185`), and the precheck requires gnocchi with no pushgateway
  alternative (`roles/ceilometer/tasks/precheck.yml:8-14`).
- The role `multipath.conf.j2` has no `skip_kpartx` (`roles/multipathd/templates/multipath.conf.j2:1-7`); the in-repo
  `baremetal` role removes `open-iscsi` and `iscsi-initiator-utils` unconditionally
  (`roles/baremetal/defaults/main.yml:86-95`, `tasks/install.yml:173-185`).
- Fact sheet D says so in §§ 3, 5.0, 5.1, 5.2, 5.3, 5.5 and 5.9.
