# Change map Ussuri → Victoria (working notes for the Victoria re-study)

Working document, not a site page. It lists what changed between the two studied trees in the parts of the code that
decide what Day-2 commands do, and which Ussuri pages each change touches. Every item below was checked by reading or
diffing the two source trees; it is a map for the re-study, not a substitute for it: each Victoria page must still
re-read its own statements in the Victoria sources (CONTRIBUTING.md, "Adding a release").

The study goes forward by one release, from Ussuri (Kolla-Ansible 10.x) to Victoria (Kolla-Ansible 11.x). The 66
release notes added between the two tags were read as pointers only; every item below was checked in the code unless it
says otherwise.

## 0. Sources and conventions

| Source | Victoria (studied) | Ussuri (compared against) |
|---|---|---|
| kolla-ansible | tag `victoria-eol`, commit `0ea4146` (2022-12-07), `openstack_release: "victoria"` (`ansible/group_vars/all.yml:541`) | tag `ussuri-eol`, commit `8a94fe9` (2022-12-07), `openstack_release: "ussuri"` (`group_vars/all.yml:530`) |
| kolla (images) | tag `victoria-eol`, commit `346ac3e` (2022-11-17) | tag `ussuri-eol`, commit `9107c5f` (2022-09-19) |
| ansible-collection-kolla | does not exist for this release | does not exist for this release |
| Ansible | 2.9.27, the last 2.9: `tools/kolla-ansible:58-59` sets `ANSIBLE_VERSION_MIN=2.9` and `ANSIBLE_VERSION_MAX=2.9` | 2.9.27 (Ussuri accepted 2.8 to 2.9) |

Victoria is end of life, so the study is pinned to the `-eol` tags, which are the last state of `stable/victoria`.

Conventions of this file:

- kolla-ansible paths are repository-relative (`ansible/site.yml:111`, `tools/kolla-ansible:490`); kolla paths start
  with `docker/` or `kolla/`. "Victoria `x:n`" is a Victoria line, "Ussuri `x:n`" the old behaviour.
- Labels: [CODE] = read in the code; [NOT AVAILABLE] = the sources do not establish it. Items marked "re-read" are
  pointers for the re-study, not conclusions.
- `diff -r` of the two kolla-ansible trees (excluding `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`): 381 files
  differ or exist on one side only, 107 of them on one side only (mostly the `meta/` directories of X1).

## 1. Cross-cutting changes Ussuri → Victoria

Short IDs (X1…X15) are used in the impact table (§2). The lots add their own items from X16 on.

### X1 — `common` is a play of its own; the role dependencies are gone [CODE]

- Ussuri: 68 roles had `meta/main.yml` with `dependencies: - { role: common }`, and `roles/common/tasks/main.yml:1-10`
  guarded the include with `common_run` and `tags: common`. Victoria: no role has a `meta/` directory, and
  `ansible/site.yml:111-122` is an `Apply role common` play on the `cron`, `fluentd`, `kolla-logs` and `kolla-toolbox`
  groups, tagged `common`. `roles/common/tasks/main.yml:1-2` is a bare `include_tasks`.
- The `common_run` default and the `-e common_run=true` of `mariadb_recovery` and `mariadb_backup` are gone
  (`tools/kolla-ansible`).
- The common containers now have their own groups: `fluentd`, `kolla-toolbox` and `cron`
  (`roles/common/defaults/main.yml`), and the inventories add `[common:children]` and the four child groups
  (`ansible/inventory/multinode:48-53,271-282`). An Ussuri inventory without these groups gets no common containers on
  any host (re-read: what the play does then).
- Consequences: F2 (`-t common` is a no-op) no longer holds; a service tag (`-t nova`) no longer runs the common role;
  `apply-common-changes.md`, `tags.md` and `repository-architecture.md` must be rewritten on this point.

### X2 — Ansible 2.9 only [CODE]

`tools/kolla-ansible:58-59` raises `ANSIBLE_VERSION_MIN` from 2.8 to 2.9; `roles/prechecks/vars/main.yml:4` says
`ansible_version_min: '2.9'`. The studied version stays 2.9.27, so every `lib/ansible` citation carries over unchanged,
and the Ussuri remarks on Ansible 2.8.20 lose their purpose (Victoria refuses 2.8).

### X3 — CLI: `octavia-certificates` and `globals.d` [CODE]

- New command `octavia-certificates` (`tools/kolla-ansible:460-463`, playbook `ansible/octavia-certificates.yml`).
- Every `*.yml` file of `/etc/kolla/globals.d` is passed as `-e @file` after `globals.yml` and before `passwords.yml`
  (`tools/kolla-ansible:489-492`): a new place where an extra var can come from.

### X4 — Container healthchecks [CODE]

- `kolla_docker` takes a `healthcheck` parameter, and `compare_container` adds `compare_healthcheck`
  (`ansible/library/kolla_docker.py:210-215,356,550-572`). `enable_container_healthchecks: "yes"` by default
  (`group_vars/all.yml:175-181`).
- Healthchecks are defined for the services of glance, heat, horizon, keystone, neutron, nova, nova-cell and placement
  (`roles/*/defaults/main.yml`), and their `check-containers.yml` and handlers pass them on.
- The scripts (`healthcheck_curl`, `healthcheck_port`, …) come from the kolla base image (`docker/base/Dockerfile.j2`).
- Re-read: a container created by Ussuri has no healthcheck, so `compare_healthcheck` returns true for it and the first
  Victoria `deploy` recreates it even with the same image.

### X5 — Removed services and options [CODE]

Roles `congress`, `mongodb` and `nova-hyperv` removed, with their plays, groups and `enable_*` flags; the XenAPI
virt type, the RDP console, Neutron FWaaS (`enable_neutron_fwaas`, horizon panel), the `panko` MongoDB backend and
`cluster_interface`/`storage_interface_address` removed. Kolla drops the `congress`, `mongodb`, `opendaylight`,
`tripleoclient`, `glance-registry`, `neutron-server-ovn`, `neutron-metadata-agent-ovn` and
`neutron-server-opendaylight` images. Removing a role leaves its containers in place on a cloud that had it
([NOT AVAILABLE] cleanup).

### X6 — Neutron [CODE]

- `ml2_conf.ini` overrides are no longer merged into `openvswitch_agent.ini` and `linuxbridge_agent.ini`
  (`roles/neutron/tasks/config.yml`; the "Remove in V" sources are gone): F11 no longer holds, and an override that
  relied on it stops reaching the agents.
- `bootstrap_neutron` has no `when:` any more (`roles/neutron/tasks/bootstrap_service.yml:1-21`): it runs on every
  `deploy` and `reconfigure`, and passes the enabled subprojects in `NEUTRON_BOOTSTRAP_SERVICES`
  (`roles/neutron/defaults/main.yml:610`, kolla `docker/neutron/neutron-server/extend_start.sh:5-13`). The separate
  `bootstrap_neutron_sfc` container is gone. F5's Neutron exception no longer holds.
- New: `neutron-tls-proxy` (TLS backend), `neutron-mlnx-agent` and `neutron-eswitchd`, `enable_neutron_trunk`.

### X7 — HAProxy and keepalived [CODE]

- `haproxy_service_template` defaults to `haproxy_single_service_split.cfg.j2` (`roles/haproxy-config/defaults/main.yml:3`):
  every service file becomes a `frontend` + `backend` pair, so the first Victoria run re-renders all of them and
  restarts HAProxy.
- The handlers restart the backups first and the VIP holder last: `roles/haproxy/handlers/main.yml:9-180` (check the
  VIP, stop backup keepalived, restart backup HAProxy, wait, then stop master HAProxy and keepalived, start them, wait
  for the VIP).
- `haproxy_http_keep_alive_timeout`, ACME back end (`acme_client_servers`), `with_frontend`/`with_backend`.

### X8 — RabbitMQ [CODE]

- TLS for RabbitMQ (`rabbitmq_enable_tls`, `group_vars/all.yml:802`; port 5671 when on) and for oslo.messaging clients.
- `rabbitmq_remove_ha_all_policy: false` (`roles/rabbitmq/defaults/main.yml:78`): when set, `definitions.json` has no
  policy and `remove-ha-all-policy.yml` clears `ha-all` on the first host. By default the Ussuri mirroring is kept.
- `enabled_plugins` is now a rendered file, with `rabbitmq_prometheus` when `enable_prometheus`
  (`roles/rabbitmq/defaults/main.yml:80-90`, `tasks/config.yml`); the RabbitMQ exporter uses the plugin port.
- `cluster_partition_handling` is a variable, same default `pause_minority`.

### X9 — MariaDB images [CODE]

`mariadb_image` and `mariabackup_image` are now the `mariadb-server` image (`roles/mariadb/defaults/main.yml:65,105`):
an upgrade changes the image name, not only the tag. The CentOS/IPv6 Galera workaround is removed from `galera.cnf.j2`.

### X10 — Images [CODE]

Ubuntu base 20.04 instead of 18.04 (kolla `kolla/common/config.py:28,34`; `distro_python_version` for Ubuntu 3.8),
`start.sh` adds `set -o pipefail` and `set -o nounset`, `set_configs.py` adds the execute bit on directories, the
nova-libvirt start script no longer changes `/dev/kvm`, the neutron-server bootstrap is reshaped (X6).

### X11 — Prechecks [CODE]

`timesync_checks.yml` runs when `enable_chrony` is false (`roles/prechecks/tasks/main.yml:5-8`); Ansible 2.9 minimum;
Ubuntu `focal` accepted. Nova SSH free-port check is split per interface.

### X12 — Octavia [CODE]

`octavia_auto_configure: yes` (`roles/octavia/defaults/main.yml:195-197`, with a note that an upgrade from Ussuri must
set it to `no`): `deploy` creates the amphora flavor, network, security groups and keypair (`tasks/prepare.yml`); new
`octavia-driver-agent` container (OVN), `octavia-certificates` (X3), `octavia-openrc.sh` from `post-deploy`.

### X13 — Cinder upgrade [CODE]

After an `upgrade`, a handler waits `cinder_rpc_version_startup_delay` (30 s) once the Cinder services have restarted
(`roles/cinder/handlers/main.yml:73-83`, `defaults/main.yml:152`), then `tasks/reload.yml:1-10` restarts every Cinder
container of the host a second time to lift the RPC pin (`tasks/upgrade.yml:16`).

### X14 — Variables and Apache [CODE]

`node_custom_config` defaults to `{{ node_config }}/config` (`group_vars/all.yml:13`); endpoints are moved into
`group_vars/all.yml` for several services; `kolla_httpd_keep_alive: "60"` is rendered as `KeepAliveTimeout` in the
Apache configs (keystone, placement, horizon, …): their config changes on the first Victoria run; etcd TLS.

### X15 — Nova [CODE, re-read]

Healthchecks (X4) on every Nova container; XenAPI and Hyper-V gone; RDP console gone; the nova-cell handlers no longer
use `default(omit)` for `environment` and `ipc_mode`; SR-IOV `nova_pci_passthrough_whitelist`; new logrotate entries
for `nova-libvirt`, `openvswitch`, `placement` and `prometheus` in the common cron.

## 2. Impact on the Ussuri pages

69 pages. "Citations" counts the `path:line` citations of the Ussuri page. "Flagged" counts the citations that
`remap.py` could not carry over mechanically (cited lines changed, file gone, ambiguous, unresolved), after a second
pass that matched unchanged blocks and resolved relative paths from the page context. "Changes" lists the X items whose
keywords appear at least twice in the page: a pointer for the writer, not a judgement. "Rework": heavy = 15 flagged or
more, or 9 X items or more; medium = 5 flagged or more, or 5 X items or more; light = the rest.

| Page | Citations | Flagged | Changes | Rework |
|---|---|---|---|---|
| `components/barbican.md` | 0 | 0 | X1, X12 | light |
| `components/chrony.md` | 0 | 0 | X1, X7, X11 | light |
| `components/cinder.md` | 0 | 0 | X7, X10, X13, X14 | light |
| `components/common.md` | 0 | 0 | X1, X8, X10, X11 | light |
| `components/dependencies.md` | 38 | 9 | X1, X6, X7, X8, X9, X10, X11, X12, X13, X14, X15 | heavy |
| `components/glance.md` | 0 | 0 | X7, X10, X13 | light |
| `components/haproxy-keepalived.md` | 0 | 0 | X1, X7, X9, X11 | light |
| `components/heat.md` | 0 | 0 | X7, X13 | light |
| `components/horizon.md` | 0 | 0 | X1, X7, X13 | light |
| `components/index.md` | 0 | 0 | X1, X5, X7, X8, X9, X11, X12, X13, X15 | heavy |
| `components/iscsi.md` | 0 | 0 | X12, X13 | light |
| `components/keystone.md` | 0 | 0 | X7, X8, X9 | light |
| `components/manila.md` | 0 | 0 | X12 | light |
| `components/mariadb.md` | 0 | 0 | X7, X8, X9 | light |
| `components/memcached.md` | 0 | 0 | X1, X7, X10 | light |
| `components/neutron.md` | 0 | 0 | X5, X6 | light |
| `components/nova-deep-dive.md` | 92 | 19 | X1, X4, X5, X7, X8, X10, X13, X15 | heavy |
| `components/nova.md` | 0 | 0 | X1, X5, X8, X15 | light |
| `components/octavia.md` | 0 | 0 | X12 | light |
| `components/openvswitch.md` | 0 | 0 |  | light |
| `components/ovn.md` | 0 | 0 |  | light |
| `components/placement.md` | 0 | 0 | X2, X7, X13 | light |
| `components/rabbitmq.md` | 0 | 0 | X1, X8, X9 | light |
| `components/swift.md` | 0 | 0 | X10, X12 | light |
| `concepts/compute-scaling-and-performance.md` | 76 | 10 | X1, X4, X6, X7, X10, X11, X15 | medium |
| `concepts/deployment-execution-flow.md` | 42 | 5 | X1, X4, X5, X6, X7, X8, X9, X10, X11, X12, X13, X15 | heavy |
| `concepts/index.md` | 0 | 0 |  | light |
| `concepts/kolla-images.md` | 238 | 15 | X1, X4, X6, X7, X8, X9, X10, X11, X12, X13, X15 | heavy |
| `concepts/repository-architecture.md` | 73 | 19 | X1, X4, X5, X6, X7, X8, X9, X10, X11, X13, X14, X15 | heavy |
| `index.md` | 1 | 1 |  | light |
| `operations/add-a-compute-node.md` | 9 | 1 | X4, X15 | light |
| `operations/apply-common-changes.md` | 8 | 5 | X1, X4, X7, X11 | medium |
| `operations/change-control-plane-membership.md` | 3 | 0 | X7, X8, X9, X15 | light |
| `operations/command-quick-lookup.md` | 0 | 0 | X1, X7, X8, X9, X11, X15 | medium |
| `operations/controlled-batches.md` | 11 | 0 | X1, X4, X7, X8, X9, X10, X11, X15 | medium |
| `operations/database-operations.md` | 0 | 0 | X8, X9 | light |
| `operations/index.md` | 1 | 0 | X1, X4, X7, X9, X10, X11, X15 | medium |
| `operations/pre-execution-checklist.md` | 3 | 1 | X1, X5, X8, X9, X10 | medium |
| `operations/predict-a-run.md` | 6 | 0 | X4, X7, X10, X11 | light |
| `operations/reconfigure-a-service.md` | 12 | 4 | X1, X7, X8, X9, X10, X13, X15 | medium |
| `operations/reconfigure-neutron.md` | 12 | 5 | X6, X7 | medium |
| `operations/reconfigure-nova.md` | 24 | 2 | X1, X4, X7, X10, X15 | medium |
| `operations/stop-and-destroy.md` | 0 | 0 | X9 | light |
| `operations/update-container-images.md` | 28 | 4 | X1, X4, X7, X8, X9, X10, X11, X15 | medium |
| `reference/factsheets/a-infra-lb-ovn.md` | 205 | 23 | X1, X4, X7, X9, X10, X11, X14, X15 | heavy |
| `reference/factsheets/b-mariadb-rabbitmq-keystone.md` | 204 | 26 | X1, X2, X4, X7, X8, X9, X10, X15 | heavy |
| `reference/factsheets/c-glance-placement-cinder-horizon-heat.md` | 213 | 34 | X1, X2, X4, X7, X10, X13, X14, X15 | heavy |
| `reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md` | 337 | 40 | X1, X4, X5, X7, X8, X10, X11, X12, X13, X14, X15 | heavy |
| `reference/factsheets/e-host-bootstrap-ops-playbooks.md` | 216 | 31 | X1, X2, X4, X7, X8, X9, X10, X11, X14, X15 | heavy |
| `reference/factsheets/index.md` | 24 | 1 | X1, X4, X7, X8, X9, X10, X11, X12, X13, X15 | heavy |
| `reference/findings.md` | 60 | 11 | X1, X4, X5, X6, X10, X15 | medium |
| `reference/generated-inventory.md` | 0 | 0 | X1, X5, X7, X8, X9, X11, X12, X13, X14, X15 | heavy |
| `reference/glossary.md` | 0 | 0 | X1, X4, X7, X10 | light |
| `reference/index.md` | 0 | 0 | X7, X11 | light |
| `reference/listings/index.md` | 0 | 0 |  | light |
| `reference/method-and-limits.md` | 0 | 0 | X1, X4, X10 | light |
| `risk/index.md` | 0 | 0 |  | light |
| `risk/risk-register.md` | 49 | 14 | X1, X4, X6, X7, X8, X9, X10, X11, X13, X15 | heavy |
| `risk/small-change-large-workload.md` | 7 | 2 | X1, X4, X7 | light |
| `risk/tag-index.md` | 0 | 0 | X1, X7, X8, X9, X11, X13, X15 | medium |
| `risk/tags.md` | 104 | 14 | X1, X2, X4, X6, X7, X8, X9, X10, X11, X12, X13, X15 | heavy |
| `start/conventions.md` | 1 | 0 | X9, X11 | light |
| `start/find-it-fast.md` | 0 | 0 | X1, X4, X7, X10, X15 | medium |
| `start/learning-journey.md` | 0 | 0 | X1, X5, X6, X10, X15 | medium |
| `start/ten-things-to-know.md` | 0 | 0 | X1, X10, X11 | light |
| `troubleshooting/index.md` | 0 | 0 | X1, X2, X4, X5, X6, X7, X8, X9, X10, X11, X12, X13, X14, X15 | heavy |
| `troubleshooting/known-bugs-and-limitations.md` | 32 | 5 | X1, X4, X7, X8, X9, X10, X12, X13, X14, X15 | heavy |
| `troubleshooting/open-questions.md` | 11 | 0 | X2, X7, X9, X10, X15 | medium |
| `troubleshooting/what-is-not-known.md` | 0 | 0 | X1, X2, X7, X8, X9, X10, X12, X13, X15 | heavy |

## 3. Suggested lots for the re-study

Same order and same pages as research/2026.1/change-map.md section 3, so each lot can be compared with its Ussuri
version.

1. **Lot 1 — Method and foundations:** `reference/method-and-limits.md`, `concepts/repository-architecture.md`
   (X1, X2, X3, X4), `reference/glossary.md`, `start/conventions.md`.
2. **Lot 2 — Regenerated material:** `reference/listings/index.md` and the listings, `reference/generated-inventory.md`,
   component service cards / `components/index.md`, `risk/tag-index.md` (X1, X5).
3. **Lot 3 — Execution model:** `concepts/deployment-execution-flow.md`, `risk/tags.md`,
   `operations/controlled-batches.md`, `concepts/compute-scaling-and-performance.md`, `reference/findings.md`
   (X1, X4, X6).
4. **Lot 4 — Images and start path:** `concepts/kolla-images.md`, `troubleshooting/open-questions.md` (X4, X9, X10).
5. **Lot 5 — Shared infrastructure:** `components/common.md`, `operations/apply-common-changes.md`,
   `components/haproxy-keepalived.md`, `reference/factsheets/a-infra-lb-ovn.md`, `components/openvswitch.md`,
   `components/ovn.md`, `components/chrony.md`, `components/iscsi.md`, `components/memcached.md` (X1, X7, X11).
6. **Lot 6 — Stateful services:** `components/rabbitmq.md`, `components/mariadb.md`, `operations/database-operations.md`,
   `operations/change-control-plane-membership.md`, `components/keystone.md`,
   `reference/factsheets/b-mariadb-rabbitmq-keystone.md` (X8, X9, X14).
7. **Lot 7 — Nova and Neutron:** `components/nova-deep-dive.md`, `components/nova.md`, `operations/reconfigure-nova.md`,
   `components/neutron.md`, `operations/reconfigure-neutron.md`, `operations/add-a-compute-node.md` (X4, X6, X15).
8. **Lot 8 — Other services:** `components/cinder.md`, `glance.md`, `manila.md`, `horizon.md`, `octavia.md`,
   `placement.md`, `heat.md`, `barbican.md`, `swift.md`, `reference/factsheets/c-…md`, `reference/factsheets/d-…md`,
   `reference/factsheets/index.md`, `components/dependencies.md` (X5, X12, X13, X14).
9. **Lot 9 — Host and ops playbooks:** `reference/factsheets/e-host-bootstrap-ops-playbooks.md`,
   `operations/update-container-images.md`, `operations/stop-and-destroy.md`, `operations/predict-a-run.md`,
   `operations/reconfigure-a-service.md`, `operations/pre-execution-checklist.md`, `operations/command-quick-lookup.md`
   (X1, X3, X4, X11).
10. **Lot 10 — Synthesis pages (last):** `risk/risk-register.md`, `risk/small-change-large-workload.md`,
    `troubleshooting/index.md`, `troubleshooting/known-bugs-and-limitations.md`, `troubleshooting/what-is-not-known.md`,
    `start/*.md`, `operations/index.md`, `concepts/index.md`, `components/index.md` (text), `reference/index.md`,
    `risk/index.md`, `index.md`, with the release steps (`docs/day2/victoria.toml`, `academy.toml`, README).

## 4. To be confirmed by the community

No lab run is planned: these points stay [NOT AVAILABLE] in the pages, to be confirmed by the community. Most need a
cloud installed in Ussuri and upgraded to Victoria. Feedback goes through an
[issue on the repository](https://github.com/OzarLand/ozarland-academy/issues).

| Test | Change | What the code does not settle |
|---|---|---|
| Upgrade Ussuri → Victoria with the Ussuri inventory (no `common`, `cron`, `fluentd`, `kolla-logs`, `kolla-toolbox` groups) | X1 | whether the common play is skipped, and which later task fails without `kolla_toolbox` |
| First Victoria `deploy` with the same image tag | X4 | that every container with a healthcheck is recreated, and how long the APIs are away |
| First Victoria run behind HAProxy | X7 | the downtime of the backup-first restart, and whether the VIP moves |
| `rabbitmq_remove_ha_all_policy: yes` on a running cluster | X8 | what clients see while mirrored queues are de-mirrored |
| MariaDB upgrade from the `mariadb` image to `mariadb-server` | X9 | duration and client errors |
| `reconfigure -t neutron` on a running cloud | X6 | that `bootstrap_neutron` runs and is a no-op when the schema is current |
| Agents that relied on an `ml2_conf.ini` override | X6 | which agent settings change on the first Victoria run |
| Octavia upgrade with `octavia_auto_configure` left at `yes` | X12 | what `prepare.yml` does with the existing amphora resources |
| Cinder upgrade | X13 | the volume operations that fail during the second restart |
| Ubuntu hosts still on 18.04 with Victoria (Focal) images | X10 | whether the containers run during the host move |

## 5. Found during the lots

The lots read more of the Victoria tree than the change map did. What they added, with the page that now holds the
evidence; the pages are the reference, this list is the working record.

| Item | Change | Where it is now |
|---|---|---|
| F16 (lot 4) | Healthcheck settings are part of the `kolla_docker` container comparison: changing them, or the first Victoria run on containers created without one, recreates the containers of the eight roles concerned (X4) | `reference/findings.md` F16; `concepts/kolla-images.md` §2.7 |
| X16 (lot 7) | `nova-api` (and the metadata API) runs under Apache `mod_wsgi` in Victoria (`roles/nova/templates/nova-api.json.j2:4`, `nova-api-wsgi.conf.j2`), with `KeepAliveTimeout` from `kolla_httpd_keep_alive` (X14) | `components/nova-deep-dive.md`; `operations/reconfigure-nova.md` |
| R5, F11 (lot 7) | No longer hold: `ml2_conf.ini` is rendered only for neutron-server, no longer merged into the agents (X6) | `risk/risk-register.md` R5; `reference/findings.md` F11 |
| F2, R25 (lot 3, lot 5) | No longer hold: `-t common` runs the common play (X1) | `reference/findings.md` F2; `risk/risk-register.md` R25 |
| F17 (lot 8) | `octavia_auto_configure` (default `yes`) creates the amphora flavor, keypair, security groups and network by name and overrides the operator's `octavia_amp_*` ids; the defaults ask an upgrade from Ussuri to set it to `no`. The Ussuri upgrade task that removed the octavia admin role is gone (X12) | `reference/findings.md` F17; fact sheet D §2.3, §2.5, §7 item 5; `troubleshooting/known-bugs-and-limitations.md` |
| X17 (lot 8) | nova-hyperv, congress and mongodb are gone from fact sheet D's host-list and bug lists (§6, §7 item 13 no longer holds); the Ussuri `site.yml` NOTE on bug 1546789 left with the nova-hyperv play (X5) | fact sheet D §5.13, §6, §7; `components/dependencies.md` §5 |
| Known bug (lot 10) | Neutron rolling upgrade: `has_offline_migrations` loops over the enabled subprojects only (`neutron_rolling_upgrade_services`), not over `neutron` itself, so with no subproject enabled no neutron-server is stopped before the contract container; the Ussuri gap (`neutron-dynamic-routing` never migrated by `upgrade`) no longer holds (X6) | `troubleshooting/known-bugs-and-limitations.md` row `neutron`; `troubleshooting/index.md`; `troubleshooting/what-is-not-known.md` |
| Lot 9 | `globals.d/*.yml` and `octavia-certificates` in the CLI (X3); the prechecks' new `timesync_checks.yml` and Ubuntu focal (X11); `common_run=true` gone from `mariadb_backup`/`mariadb_recovery`; the Ansible 2.8.20 comparisons dropped (X2) | fact sheet E §1, §2.2, §5, §9, §11, §13 (H1) |
| Lot 9, lot 10 | Every page that said a service tag (or `-t haproxy`, `-t chrony`) runs `common`, or that `-t common` is a no-op, rewritten to the Victoria behaviour (X1), quizzes included | `operations/*`, `troubleshooting/index.md`, `start/learning-journey.md`, `risk/small-change-large-workload.md` |

No new risk (R) or open question (Q) was needed: R5, R25 and Q10 are kept for the numbering and say that they no longer
hold or apply in Victoria.
