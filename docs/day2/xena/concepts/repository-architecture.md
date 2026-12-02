---
title: Repository architecture
description: "How Kolla-Ansible Yoga is built: entry points, from CLI command to ansible-playbook, site.yml, role anatomy, custom modules, the collection."
tags: [deploy, reconfigure, genconfig, handlers, kolla-set-configs, serial, images, inventory, docker]
remember:
  - "<code>reconfigure</code> is <code>deploy</code>: it re-runs Keystone registration, DB creation and the bootstrap (DB sync) container of most services. <span class=\"ev ev-code\">CODE</span>"
  - "A config change is applied by a full stop/start, never a reload: the restart handler recreates or restarts the container. <span class=\"ev ev-code\">CODE</span>"
  - "The stop timeout is the 60 s of <code>docker_graceful_timeout</code>, which <code>kolla_docker</code> passes to Docker's stop call (<code>docker stop -t 60</code>). <span class=\"ev ev-code\">CODE</span>"
  - "<code>deploy</code> and <code>reconfigure</code> pull an image only if it is absent locally; a rebuilt image pushed under the same tag takes an explicit <code>pull</code>. <span class=\"ev ev-code\">CODE</span>"
  - "Batching is off by default: <code>ANSIBLE_SERIAL</code> defaults to 0, which means all hosts of a play in one batch. <span class=\"ev ev-code\">CODE</span>"
quiz:
  - q: "How is a configuration change applied to a running container?"
    options: ["The service reloads its configuration inside the container", "By a full stop and start: the container is recreated or restarted", "At the next reboot of the host"]
    answer: 1
    explain: "A config change is applied by a full stop/start, never a reload: the restart handler recreates the container when the image or parameters differ and otherwise restarts it <span class=\"ev ev-code\">CODE</span>."
    see: "43-the-config--check--handler-pattern"
  - q: "A rebuilt image is pushed under the same tag. Does <code>reconfigure</code> use it?"
    options: ["Yes, <code>reconfigure</code> always pulls the images", "No: <code>deploy</code> and <code>reconfigure</code> pull an image only if it is absent locally"]
    answer: 1
    explain: "Using the rebuilt image takes an explicit <code>pull</code> <span class=\"ev ev-code\">CODE</span>."
    see: "6-custom-modules--container-lifecycle-via-kolla_docker"
  - q: "How long does Kolla-Ansible wait when it stops a container?"
    options: ["10 s", "60 s, the value of <code>docker_graceful_timeout</code>", "It does not wait"]
    answer: 1
    explain: "The 60 s of <code>docker_graceful_timeout</code> reaches the module, which calls Docker's stop with that timeout (<code>docker stop -t 60</code>) <span class=\"ev ev-code\">CODE</span>. The Ussuri bug that forced 10 s is fixed."
    see: "6-custom-modules--container-lifecycle-via-kolla_docker"
---

# Repository architecture

This page explains *how the machine is built*: which entry points exist, how a CLI command becomes an
`ansible-playbook` run, how `site.yml` is laid out, what every service role has in common, and which custom modules
actually touch the hosts. The other pages build on the vocabulary defined here.

> [!NOTE]
> **Key answers**
>
> - **`reconfigure` is `deploy`.** Of the 65 roles that have a `reconfigure.yml`, 63 only do `import_tasks: deploy.yml`,
>   so `reconfigure` re-runs Keystone registration, DB creation and the bootstrap (DB sync) container of most services
>   [CODE] ([§4.2](#42-reconfigure-is-deploy)).
> - **A config change is applied by a full stop/start, never a reload.** A changed file, a changed container definition
>   or drift reported by `kolla_set_configs --check` notifies the restart handler, which recreates the container when
>   the image or parameters differ and otherwise stops and starts it through the Docker API [CODE]
>   ([§4.3](#43-the-config--check--handler-pattern)).
> - **The stop timeout is the 60 s of `docker_graceful_timeout`.** The Ussuri bug that forced 10 s is fixed: the value
>   from `docker_common_options` now reaches the module, which passes it to Docker's stop call (`docker stop -t 60`).
>   There are no systemd units in Yoga: Docker's own `unless-stopped` restart policy keeps the containers running
>   [CODE] ([§6](#6-custom-modules--container-lifecycle-via-kolla_docker)).
> - **`deploy` and `reconfigure` pull an image only if it is absent locally** (`start_container`). A rebuilt image
>   pushed under the same tag is not fetched by `deploy` or `reconfigure`; it takes an explicit `pull` [CODE]
>   ([§6](#6-custom-modules--container-lifecycle-via-kolla_docker)).
> - **Batching is off by default.** `ANSIBLE_SERIAL` defaults to 0, which means all hosts of a play in one batch, and
>   the wrapper passes `kolla_serial` only for `reconfigure` and `upgrade` [CODE]
>   ([§2](#2-from-cli-to-ansible-playbook)).
> - **`common` is a play of its own, tagged `common`.** No role has a meta dependency on it any more and the
>   `common_run` guard is gone: `-t common reconfigure` now renders and restarts the common containers, and `-t nova`
>   no longer runs `common` [CODE] ([§5.1](#51-the-common-role-and-the-common_run-guard)).
> - **Host bootstrap moved out of the repository.** `bootstrap-servers` runs `openstack.kolla.baremetal` from
>   ansible-collection-kolla, which `kolla-ansible install-deps` installs from `requirements.yml` [CODE]
>   ([§1](#1-top-level-layout)).
> - **Most plays still guard their role with `when: enable_<service>`.** On top of the `&enable_<service>_True` host
>   pattern, the role entry carries the same condition, which Ansible adds to every task of the role [CODE]
>   ([§3](#3-anatomy-of-siteyml)).

> Scope: the `yoga-eol` tag of `openstack/kolla-ansible` (commit `4349d96`), with ansible-collection-kolla at the
> `unmaintained/yoga` branch that `requirements.yml` pins (studied at its `yoga-eol` tag). Every path below is
> relative to the root of the kolla-ansible checkout; paths prefixed `ansible-collection-kolla`, `kolla` or
> `ansible-core 2.12.10` point into the collection, the kolla image repository or the Ansible source. The evidence
> labels **[CODE]** and **[NOT AVAILABLE]** are defined once, in [Evidence
> labels](../start/conventions.md#evidence-labels).

---

## 1. Top-level layout

| Path | What it is | Why it matters for Day 2 |
|---|---|---|
| `tools/kolla-ansible` | Bash wrapper. Maps sub-commands to a playbook plus `-e kolla_action=<action>`; checks that Ansible is between 2.11 and 2.12 (`tools/kolla-ansible:58-59`) | Decides which playbook runs and whether `kolla_serial` is passed ([§2](#2-from-cli-to-ansible-playbook)) |
| `requirements.yml` | Ansible Galaxy requirements: one collection, `https://opendev.org/openstack/ansible-collection-kolla`, `type: git`, `version: unmaintained/yoga` (`requirements.yml:2-5`) | Installed by `kolla-ansible install-deps` (`ansible-galaxy collection install -r requirements.yml --force`, `tools/kolla-ansible:127-134, :431-434`). Without it `bootstrap-servers` cannot find its role. A branch, not a tag: what is installed is whatever the branch holds at install time |
| ansible-collection-kolla (`openstack.kolla`, `galaxy.yml:2-3`) | Separate repository, roles only (no modules or plugins): `baremetal`, `docker_sdk`, `kolla_user` | Holds the host-bootstrap code that was `roles/baremetal` in Ussuri. kolla-ansible references it in one place: `kolla-host.yml:9` (`role: openstack.kolla.baremetal`); `baremetal` itself manages `/etc/hosts`, the Docker repository, package, `daemon.json` and service, and the AppArmor libvirt profile, and imports `kolla_user` and `docker_sdk` (ansible-collection-kolla `roles/baremetal/tasks/main.yml:2-6`, `pre-install.yml:2-45`, `post-install.yml:1-7`). There are no `docker`, `packages` or `apparmor_libvirt` roles in Yoga |
| `ansible/site.yml` | The main playbook (77 plays once `gather-facts.yml` and `nova.yml` are expanded) | Every `deploy`, `reconfigure`, `upgrade`, `pull`, `stop`, `prechecks`, `genconfig`, `deploy-containers` run goes through it |
| `ansible/gather-facts.yml` | Imported first by `site.yml` (and by `kolla-host.yml`) | Fact gathering, including the special `--limit` path (see [Compute scaling](compute-scaling-and-performance.md)) |
| MariaDB and RabbitMQ plays | Plain plays of `site.yml` (`site.yml:409-417`, `:474-513`), with no `serial` key | MariaDB, RabbitMQ and outward RabbitMQ are one play each; the restart order is set by the roles' handlers, not by the plays (`roles/mariadb/handlers/main.yml:51-82`, `roles/rabbitmq/handlers/main.yml:5-26`) |
| `ansible/nova.yml` | Imported by `site.yml:673` | Nova is split into 10 plays (see [Nova deep dive](../components/nova-deep-dive.md)) |
| `ansible/kolla-host.yml` | `bootstrap-servers`: `gather-facts.yml`, then one play on `baremetal` with `serial: kolla_serial` applying `openstack.kolla.baremetal` (`kolla-host.yml:1-10`) | Installs Docker and changes the host OS. Can restart the Docker daemon (ansible-collection-kolla `roles/baremetal/tasks/post-install.yml:235-240`) |
| `ansible/destroy.yml`, `prune-images.yml`, `mariadb_backup.yml`, `mariadb_recovery.yml`, `post-deploy.yml`, `certificates.yml`, `octavia-certificates.yml`, `bifrost.yml`, `monasca_cleanup.yml`, `nova-libvirt-cleanup.yml`, `opensearch-migration.yml`, `rabbitmq-reset-state.yml` | Single-purpose playbooks | See [Operations](../operations/index.md) |
| `ansible/roles/` | 78 roles, none with a `meta/` directory. 65 are applied by the plays of `site.yml` and `nova.yml` (62 service roles plus `prechecks`, `common` and `loadbalancer`; `kafka`, `storm`, `zookeeper` and `monasca` among them, also used by `monasca_cleanup.yml`); 5 by their own playbooks (`bifrost`, `certificates`, `octavia-certificates`, `destroy`, `prune-images`); 8 are helper roles imported by the others | [§4](#4-anatomy-of-a-service-role) and [§5](#5-shared-helper-roles) |
| `ansible/group_vars/all.yml` | 1,312 lines of defaults (every `enable_*`, ports, transport URLs, Docker options; there is no `kolla_container_engine`) | Lowest-priority defaults. `globals.yml` overrides them |
| `ansible/inventory/{all-in-one,multinode}` | Example inventories that define 222 groups each | Group membership drives where every container runs |
| `ansible/library/` | Custom modules: `kolla_docker`, `kolla_toolbox`, `kolla_container_facts`, `kolla_container_volume_facts` | Main container interface: the service roles' container lifecycle goes through `kolla_docker`. Many role tasks also run `docker exec`/`inspect` directly ([§6](#6-custom-modules--container-lifecycle-via-kolla_docker)) |
| `ansible/module_utils/` | `kolla_docker_worker.py` only: comparison logic and Docker SDK calls in one class. There is no systemd worker: containers are not wrapped in systemd units | Where `kolla_docker` actually decides and acts ([§6](#6-custom-modules--container-lifecycle-via-kolla_docker)) |
| `ansible/action_plugins/` | `merge_configs` (INI merge) and `merge_yaml` | How `/etc/kolla/config` overrides are merged ([§7](#7-configuration-generation-and-overrides)) |
| `ansible/filter_plugins/`, `kolla_ansible/*.py` | Jinja filters: `service_enabled_and_mapped_to_host`, `select_services_enabled_and_mapped_to_host`, `kolla_address`, `extract_cell`, `customise_fluentd`, … | Decide placement of a service on a host ([§4.4](#44-containers-and-placement)) |
| `etc/kolla/globals.yml`, `etc/kolla/passwords.yml` | Templates copied to `/etc/kolla/` by the operator | `globals.yml` (and every `*.yml` in `/etc/kolla/globals.d/`) is passed as **extra-vars** ([§2.1](#21-variable-precedence-that-matters)) |
| `tools/cleanup-*`, `tools/kolla-libvirt-guests.service`, `tools/virt-guest-shutdown.target` | Host utilities | `cleanup-host` deletes network namespaces and links (`tools/cleanup-host:5-22`; see [Risk register](../risk/risk-register.md)) |
| `doc/source/` | Documentation (`user/ansible-tuning.rst`, `reference/deployment-and-bootstrapping/bootstrap-servers.rst`, …) | Used only to cross-check, never as the source of truth |

No `ansible.cfg` is shipped for operators [CODE: no `ansible.cfg` in the kolla-ansible tree; [fact sheet E
§12](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#12-ansible-configuration-and-documented-tuning)]. Forks,
pipelining, fact caching and SSH settings come from whatever `ansible.cfg` or environment the operator provides.

---

## 2. From CLI to `ansible-playbook`

`tools/kolla-ansible` builds a single command line (`tools/kolla-ansible:523-530`):

```bash
GLOBALS_DIR="${CONFIG_DIR}/globals.d"
EXTRA_GLOBALS=$([ -d "${GLOBALS_DIR}" ] && find ${GLOBALS_DIR} -maxdepth 1 -type f -name '*.yml' -printf ' -e @%p' 2>/dev/null)
CONFIG_OPTS="-e @${CONFIG_DIR}/globals.yml ${EXTRA_GLOBALS} -e @${PASSWORDS_FILE} -e CONFIG_DIR=${CONFIG_DIR}"
CMD="ansible-playbook $CONFIG_OPTS $EXTRA_OPTS $PLAYBOOK $VERBOSITY"
for INVENTORY in ${INVENTORIES[@]}; do
    CMD="${CMD} --inventory $INVENTORY"
done
```

| Command | Playbook | Extra vars added | `kolla_serial` passed? | Evidence |
|---|---|---|---|---|
| `prechecks` | `site.yml` | `kolla_action=precheck` | no | `tools/kolla-ansible:383-386` |
| `check` | `site.yml` | `kolla_action=check` (post-deployment smoke tests: each role's `check.yml`) | no | `:439-442` |
| `bootstrap-servers` | `kolla-host.yml` | `kolla_action=bootstrap-servers` | no (the playbook has its own `serial: kolla_serial`) | `:477-481` |
| `deploy` | `site.yml` | `kolla_action=deploy` | **no** | `:476-479` |
| `deploy-containers` | `site.yml` | `kolla_action=deploy-containers` | no | `:485-488` |
| `pull` | `site.yml` | `kolla_action=pull` | no | `:502-505` |
| `upgrade` | `site.yml` | `kolla_action=upgrade -e kolla_serial=${ANSIBLE_SERIAL}` | **yes** | `:506-509` |
| `reconfigure` | `site.yml` | `kolla_action=reconfigure -e kolla_serial=${ANSIBLE_SERIAL}` | **yes** | `:515-518` |
| `genconfig` | `site.yml` | `kolla_action=config` | no | `:540-543` |
| `stop` | `site.yml` | `kolla_action=stop` (needs `--yes-i-really-really-mean-it`) | no | `:519-531` |
| `destroy` | `destroy.yml` | (needs `--yes-i-really-really-mean-it`) | no | `:458-476` |
| `mariadb_recovery` | `mariadb_recovery.yml` | `kolla_action=deploy` | no | `:443-447` |
| `mariadb_backup` | `mariadb_backup.yml` | `kolla_action=backup -e mariadb_backup_type=<full\|incremental>` | no | `:448-452` |
| `post-deploy` | `post-deploy.yml` | – | no | `:504-507` |
| `prune-images` | `prune-images.yml` | (needs `--yes-i-really-really-mean-it`) | no | `:550-561` |
| `install-deps` | – | runs `ansible-galaxy collection install -r requirements.yml --force` and exits | – | `:127-134, :431-434` |

The Yoga wrapper also has `deploy-bifrost`, `deploy-servers`, `upgrade-bifrost`, `gather-facts`, `certificates`,
`octavia-certificates`, `monasca_cleanup`, `nova-libvirt-cleanup`, `opensearch-migration` and `rabbitmq-reset-state`
(`:453-457, :486-503, :516-520, :538-545, :562-574`), none of which passes `kolla_serial`.

Consequences [CODE]:

- **`ANSIBLE_SERIAL` defaults to 0** (`tools/kolla-ansible:246-248`), which means *all hosts of a play in one batch*.
  The comment there reads "Serial is not recommended and disabled by default".
- **`kolla_serial` is overridden for `reconfigure` and `upgrade`.** The wrapper appends
  `-e kolla_serial=${ANSIBLE_SERIAL}` *after* the user's `-e` options. For those two commands a user-supplied
  `-e kolla_serial=N` is therefore silently replaced by `ANSIBLE_SERIAL`. Use the environment variable instead ([fact
  sheet E §11](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#11-toolskolla-ansible-cli)).
- **Other commands default to 0.** For `deploy` and the rest, `kolla_serial` is not passed, and the plays fall back
  to `kolla_serial|default("0")`.
- **`--tags`, `--skip-tags`, `--limit`, `--forks`, `--check` and `--diff` pass straight through** (`:264-282`,
  `:328-336`). `EXTRA_OPTS` from the environment is passed through as well (`:240`), which is the only way to reach
  `--list-tasks`, `--list-tags` or `--list-hosts` through the wrapper.
- **`-i` can be given several times, and without it no inventory is passed.** Each `-i` adds a `--inventory`
  (`:254-257, :528-530`). The `INVENTORY` default to `ansible/inventory/all-in-one` (`:237`) is never used: the loop
  variable overwrites it, so a command without `-i` runs on whatever inventory the Ansible configuration names.
- **`/etc/kolla/globals.d/*.yml` are extra-vars too**, loaded after `globals.yml` and before `passwords.yml`
  (`:584-586`).
- **Bug: `--ask-vault-pass`.** The branch sets `VERBOSITY="$EXTRA_OPTS --ask-vault-pass"` (`:382-385`), which
  duplicates all options seen so far and drops earlier `-v` flags.

### 2.1 Variable precedence that matters

`globals.yml` and `passwords.yml` are passed with `-e @file`. That is **extra-vars, the highest precedence in Ansible**:
Ansible merges role defaults first, group vars and host vars later, and extra-vars last (ansible-core 2.12.10
`lib/ansible/vars/manager.py:202-225, :294-306, :422`). Consequences [CODE]:

- A value in `globals.yml` cannot be overridden per host or per group in the inventory. Per-host variation
  must come from variables that are *not* set in `globals.yml`. Inventory `host_vars` override role defaults and
  `group_vars/all.yml`, but not extra-vars.
- Anything placed in `globals.yml` (or `globals.d/`) applies to **every play and every host**. This is why "global"
  switches such as `enable_barbican`, `openstack_tag` or `nova_compute_virt_type` have fleet-wide effects (see
  [Operations](../operations/index.md)).
- The same holds for the collection: `openstack.kolla.baremetal` and the roles it imports read the variables of the
  run, so a Docker or host setting placed in `globals.yml` overrides the collection's role defaults.

---

## 3. Anatomy of `site.yml`

```mermaid
flowchart TB
  subgraph pre["Always-run plays (tag: always)"]
    GF1["gather-facts.yml play 1<br/>setup on all hosts<br/>(skipped if facts cached)"] --> GF2["gather-facts.yml play 2<br/>delegated setup when --limit is used"]
    GF2 --> GB["Group hosts based on configuration<br/>group_by: kolla_action_*,<br/>enable_&lt;svc&gt;_True/False"]
  end
  GB --> PRE["Apply role prechecks<br/>(hosts: kolla_action_precheck)"]
  PRE --> COM["common (cron, fluentd, kolla-logs, kolla-toolbox hosts; tag: common)"]
  COM --> INFRA["loadbalancer (+46 loadbalancer includes) → collectd → zookeeper → influxdb → telegraf → redis<br/>→ mariadb → memcached → prometheus → iscsi → multipathd<br/>→ rabbitmq → rabbitmq (outward) → qdrouterd → etcd"]
  INFRA --> CP1["keystone → elasticsearch → opensearch → kibana → kafka → storm<br/>→ swift → ceph-rgw → glance → ironic → cinder → placement"]
  CP1 --> NOVA["nova.yml (10 plays)"]
  NOVA --> NET["openvswitch | ovs-dpdk → ovn-controller → ovn-db → neutron → kuryr → hacluster"]
  NET --> CP2["heat → horizon → murano → solum → magnum → mistral → sahara → manila → gnocchi → ceilometer<br/>→ monasca → aodh → barbican → cyborg → designate → trove → watcher → grafana → cloudkitty → freezer<br/>→ senlin → tacker → octavia → zun → skydive → vitrage → blazar → masakari"]
```

Facts about the structure [CODE, `ansible/site.yml`]:

1. **One play per service, in a fixed order.** There is no dependency resolver. The deployment order *is* the order of
   plays in `site.yml` (see [Execution flow](deployment-execution-flow.md)). The only exception is the loadbalancer
   play, the "haproxy play" of Ussuri (`site.yml:104-352`): it runs *before* the services it fronts, and configures all
   of their frontends in one place through 46 `include_role … tasks_from: loadbalancer`, run only for `deploy`,
   `reconfigure`, `upgrade` and `config` (`site.yml:350-352`).
2. **The "group by configuration" optimisation.** The play at `site.yml:7-82` puts every host into groups such as
   `enable_nova_True`. Every service play then intersects its host list with `&enable_<svc>_True`, for example
   `hosts: [compute, …, '&enable_nova_True']`. If a service is disabled, the play matches no host and Ansible skips
   it entirely, which avoids evaluating hundreds of `when:` clauses per host. The NOTE at `site.yml:4-6` says this
   exists because "in large environments, even tasks that are skipped can take a significant amount of time".
   In Yoga most plays also keep the older guard on the role entry, e.g. `{ role: mariadb, tags: mariadb, when:
   enable_mariadb | bool }` (`site.yml:409-417`): Ansible adds that condition to every task of the role, so it is
   evaluated (and true) for every task on every matched host. The load balancer role is applied with `when:
   enable_loadbalancer | bool` (`site.yml:115-116`).
3. **Serial and tags differ between plays.** Almost every play has `serial: '{{ kolla_serial|default("0") }}'`.
   - **Exceptions:** the setup plays `Group hosts based on configuration` and `Apply role prechecks`
     (`site.yml:7-89`) have no `serial` key, and neither have the MariaDB and RabbitMQ plays (`site.yml:409-417`,
     `:474-513`): all members are in one batch, whatever `ANSIBLE_SERIAL` says. Their handlers set the restart order
     instead: MariaDB restarts in waves of the hosts whose index modulo 4 is 0, 1, 2, 3
     (`roles/mariadb/handlers/main.yml:51-82`), RabbitMQ restarts the first host of the group, then the others one at a
     time (`roles/rabbitmq/handlers/main.yml:5-26`)
     ([fact sheet B §1–2](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#1-mariadb-ansiblerolesmariadb);
     [Tags](../risk/tags.md)). The Ussuri `Check CentOS variant` play no longer exists.
   - **Bug: `cyborg` (`site.yml:940`)** uses `serial|default("0")`, not `kolla_serial`, so `ANSIBLE_SERIAL` has no
     effect on cyborg.
   - **Tag placement varies:**
     - Most plays tag the *role*, e.g. `roles: - { role: kuryr, tags: kuryr }`.
     - The `common` and loadbalancer plays and all `nova.yml` plays put tags at *play* level (`site.yml:99-100, :110-113`).
     - `memcached` has two tags, `[memcache, memcached]` (`site.yml:426-427`); `ovn-controller` and `ovn-db` share
       `ovn` (`site.yml:721-722, :733-734`).
     - The `prechecks` play has no tag at all.
4. **`common` is a play, not a dependency.** No role has a `meta/` directory, so nothing pulls `common` in. It runs in
   its own play, `Apply role common`, on the hosts of `cron`, `fluentd`, `kolla-logs` and `kolla-toolbox`
   (`site.yml:91-102`), which in the example inventories are children of `common` = control, network, compute,
   storage, monitoring (`ansible/inventory/multinode:48-53, :248-258`)
   ([§5.1](#51-the-common-role-and-the-common_run-guard)).

The complete table of 77 plays (hosts, tags, serial) is generated from the source in [Generated inventory
§1](../reference/generated-inventory.md#1-plays-executed-by-siteyml-in-order).

---

## 4. Anatomy of a service role

Every service role follows the same skeleton. `glance` is a typical example (in Yoga `nova` keeps its bootstrap in
separate `nova.yml` plays, so its `deploy.yml` has no bootstrap step):

```text
roles/<svc>/
  defaults/main.yml      <svc>_services dict (containers), images, volumes, healthchecks, ks users/endpoints, ports
  vars/main.yml          project_name (and, for nova-cell, kolla_role_name)
  handlers/main.yml      "Restart <service-key> container" handlers (kolla_docker recreate_or_restart_container)
  tasks/main.yml         - include_tasks: "{{ kolla_action }}.yml"          <-- dynamic dispatch
  tasks/deploy.yml       register.yml → config.yml → check-containers.yml → bootstrap.yml → flush_handlers
  tasks/reconfigure.yml  - import_tasks: deploy.yml                          <-- reconfigure == deploy
  tasks/upgrade.yml      service-specific (stop/rolling, DB migrations, check-containers, flush)
  tasks/deploy-containers.yml  - import_tasks: check-containers.yml
  tasks/pull.yml         import_role: service-images-pull
  tasks/stop.yml         import_role: service-stop
  tasks/precheck.yml     import_role: service-precheck + port checks
  tasks/check.yml        `kolla-ansible check`: usually empty; sanity checks for a few services
  tasks/config.yml       (also run alone for kolla_action=config, i.e. `genconfig`)
  tasks/copy-certs.yml   import_role: service-cert-copy (from config.yml, when CA copy or backend TLS is enabled)
  tasks/loadbalancer.yml import_role: haproxy-config (tags: always)  <-- called from the loadbalancer play
  templates/             <service>.json.j2 (kolla_set_configs manifest), <svc>.conf.j2, …
```

There is no `meta/main.yml` any more: no role in `ansible/roles/` has a `meta/` directory [CODE]. Evidence for glance:
`roles/glance/tasks/main.yml`, `deploy.yml:2-15`, `reconfigure.yml:2`, `pull.yml`, `precheck.yml:2-6`,
`config.yml:38-40`, `loadbalancer.yml`; for nova: `roles/nova/tasks/deploy.yml`, `vars/main.yml`. There is no
`validate-config` command in Yoga; `check.yml` serves `kolla-ansible check`, and for Barbican, Cinder, Glance and
Keystone runs a smoke test only when `kolla_enable_sanity_<service>` is true (default `no`,
`group_vars/all.yml:56-61`; e.g. `roles/keystone/tasks/check.yml:12`).

### 4.1 `kolla_action` dispatch

`tasks/main.yml` is a **dynamic** `include_tasks: "{{ kolla_action }}.yml"`. Two consequences follow [CODE]:

- **`--list-tasks` is blind to role internals.** It shows only the `include_tasks` placeholder of every role: the
  listing walks the statically compiled play and does not load dynamically included files (ansible-core 2.12.10
  `lib/ansible/cli/playbook.py:195-200`; dynamic includes are loaded at run time,
  `lib/ansible/plugins/strategy/linear.py:364`).
  You cannot use `--list-tasks` to see what a tag will do in Kolla-Ansible. The linked
  [list-tasks-nova.txt](../reference/listings/list-tasks-nova.txt) is the ansible-core 2.12.10 parse; it shows these placeholders.
- **Tags reach the role's tasks only through inheritance.** The included tasks inherit the *role and play* tags (e.g.
  `nova`), not tags written on the `include_tasks` statement itself (see [Tags
  §2](../risk/tags.md#2-ansible-29-semantics-that-kolla-relies-on)). An include is not statically loaded, so the block
  of included tasks skips the include's tags and inherits those of the role, its dependency chain and the play
  (ansible-core 2.12.10 `lib/ansible/playbook/task_include.py:56`, `lib/ansible/playbook/block.py:297-345`).

### 4.2 `reconfigure` is `deploy`

Of the 65 roles that have a `reconfigure.yml`, 63 only do `import_tasks: deploy.yml`. `swift` and `bifrost` have their own reconfigure logic: swift fails if a container is down, runs
`kolla_set_configs --check` and restarts only drifted containers (`roles/swift/tasks/reconfigure.yml:32-50` and
following).

The bifrost copy cannot work and no `kolla-ansible` command runs it: it uses a group and a container named
`bifrost-deploy` (`roles/bifrost/tasks/reconfigure.yml:2-23`), but the container is `bifrost_deploy`
(`roles/bifrost/tasks/start.yml:8`), the example inventory has no `bifrost-deploy` group, `roles/bifrost/templates/`
holds no `config.json` template, and the wrapper sends `reconfigure` to `site.yml`, which has no bifrost play
(`tools/kolla-ansible:469-472`).

See the generated column "reconf→deploy" in [Generated inventory
§3](../reference/generated-inventory.md#3-role-task-structure-handlers-and-helper-role-usage). So `reconfigure` re-runs
Keystone registration, DB creation and the **bootstrap (DB sync) container** of most services, exactly like `deploy`
[CODE] (e.g. `roles/glance/tasks/reconfigure.yml:2`, `roles/glance/tasks/deploy.yml:2-15`). The only built-in
differences between `deploy` and `reconfigure` are:

- **`kolla_serial`** is passed from `ANSIBLE_SERIAL` ([§2](#2-from-cli-to-ansible-playbook)).
- **No `when: kolla_action == ...` condition separates them any more.** Every condition in `ansible/` that names
  `deploy` or `reconfigure` names both (`nova.yml:51, :87, :156`; `site.yml:352`). The Ussuri example is gone: Neutron's DB-sync container (`bootstrap_neutron`) is imported without
  any condition (`roles/neutron/tasks/bootstrap.yml:36`, `roles/neutron/tasks/bootstrap_service.yml:2-21`), so it runs
  on every `deploy` and `reconfigure`; `neutron_enable_rolling_upgrade` (`roles/neutron/defaults/main.yml:618`) is
  now read only by `roles/neutron/tasks/upgrade.yml:3, :6`. Nova's bootstrap plays run on both `deploy` and
  `reconfigure` (`ansible/nova.yml:47-51, :83-87`).

### 4.3 The config → check → handler pattern

This is the heart of Day-2 behaviour:

```mermaid
sequenceDiagram
  autonumber
  participant DH as Deploy host (ansible-playbook)
  participant H as Target host
  participant C as Container
  DH->>DH: render template / merge_configs locally (Jinja + INI merge)
  DH->>H: copy module: compare checksum of /etc/kolla/<svc>/<file>
  alt content differs
    DH->>H: write file (changed) → notify "Restart <svc> container"
  end
  DH->>H: kolla_docker compare_container (check-containers.yml)
  H->>C: docker inspect (image id/tag, volumes, env, privileged, pid/ipc/cgroupns, caps, dimensions, labels, command, healthcheck, state)
  H->>C: docker exec kolla_set_configs --check (config drift between /var/lib/kolla/config_files and live files)
  alt differs or drift
    DH-->>DH: notify "Restart <svc> container"
  end
  Note over DH,H: meta: flush_handlers (end of deploy.yml) or end of play
  DH->>H: handler: kolla_docker recreate_or_restart_container
  alt image or container params differ
    H->>C: pull image if absent → docker stop -t 60 → rm → create → docker start  (RECREATE)
  else only config changed (COPY_ALWAYS)
    H->>C: docker stop -t 60 → docker start  (RESTART)
  end
```

- **Files are rendered on the deploy host and copied.** The `template` and `merge_configs` steps render on the deploy
  host, then the `copy` logic compares checksums on the target. So *every* config task costs one SSH round trip per host
  per item, even when nothing changes (see [Compute scaling](compute-scaling-and-performance.md)).
- **Two independent triggers lead to the same handler.** A changed file notifies directly. The `compare_container`
  task (`ansible/library/kolla_docker.py:354-360`) also notifies when:
  - the container's definition differs (`check_container_differs`, `ansible/library/kolla_docker.py:362-380`: capabilities,
    security options, image ID or tag, ipc/pid/cgroupns mode, labels, privileged, tmpfs, volumes, volumes_from,
    environment, state, dimensions, command, healthcheck); or
  - **`kolla_set_configs --check`** inside the running container reports drift
    (`ansible/library/kolla_docker.py:627-662`; a container that cannot be exec'd into counts as drifted,
    `:636-643`).

  A change of `docker_restart_policy` or `docker_restart_policy_retry` is not among the comparisons: the module
  carries the FIXME "restart_policy is *not* checked in the container" (`ansible/library/kolla_docker.py:21`), so a running
  container keeps its old policy until it is recreated for another reason. `docker_graceful_timeout` is not a property
  of the container at all; it is read at each stop ([§6](#6-custom-modules--container-lifecycle-via-kolla_docker)).

  The `--check` path means a config file changed by an earlier `genconfig`, or by hand, will still restart the
  container on the next `deploy`/`reconfigure`/`deploy-containers` [CODE].
- **Restart and recreate are both full stop/start cycles.** A config change is applied only by stopping and starting
  the container; `kolla_docker` has no reload action (`library/kolla_docker.py:1129-1145`). The only signal
  Kolla-Ansible sends to a running containerised service is SIGHUP to `nova_scheduler` (cell-cache refresh), through
  `kill -HUP` on the PID read with `docker inspect`. It is sent only on a `deploy`/`reconfigure`
  that runs the `nova`, `nova-api` or `nova-refresh-scheduler-cell-cache` tag (or no tag) and whose `--limit`, if any,
  includes the `nova-scheduler` hosts (`roles/nova/tasks/refresh_scheduler_cell_cache.yml:10-12`,
  `ansible/nova.yml:140-156`). It loads no new config files. (Outside containers, the `Reload libvirtd` handler
  reloads a *host* libvirtd when the external-Ceph tasks change its secrets and `enable_nova_libvirt_container` is
  false, `roles/nova-cell/handlers/main.yml:142-148`, `roles/nova-cell/tasks/external_ceph.yml:191-194`.) The handler
  calls `recreate_or_restart_container` (`ansible/library/kolla_docker.py:889-911`):
  - **recreate** when the image or parameters differ (or `COPY_ONCE`): pull the image if absent, stop, remove, start;
  - otherwise **restart**: Docker `stop` with the graceful timeout, then `start` (`restart_container`, `:1065-1077`).

  The stop timeout is **`docker_graceful_timeout`, 60 s by default**
  ([§6](#6-custom-modules--container-lifecycle-via-kolla_docker)).
- **Handlers run in definition order, on every notified host of the batch at once.** Unless `kolla_serial` is set,
  "Restart nova-compute container" restarts nova_compute on all notified computes in the same step [CODE: ansible-core
  2.12.10 runs the handlers at a `flush_handlers` or at the end of the play: `run_handlers` walks the play's handler
  blocks in definition order and, for each notified handler, queues it on every notified host before it waits for the
  results (`lib/ansible/plugins/strategy/__init__.py:978-994, :1025-1041`); a handler that includes tasks runs each
  included file in turn, for all the hosts that included it (`:1050-1074`)].

### 4.4 Containers and placement

Each role's `defaults/main.yml` defines a `<role>_services` dict with an entry per container. The fields are
`container_name`, `group` *or* `host_in_groups`, `enabled`, `image`, `volumes`, `dimensions`, `privileged`,
`pid_mode`/`ipc_mode`/`cgroupns_mode`, `healthcheck` and `haproxy`. The filter `service_enabled_and_mapped_to_host`
(`kolla_ansible/filters.py:37-74`) decides placement:

- `host_in_groups` (a per-host boolean expression) wins over `group` (`filters.py:53-55`).
- `group: all` means every host (`filters.py:57-59`).

`select_services_enabled_and_mapped_to_host` (`filters.py:77-87`) applies the same test to a whole dict; the helper
roles `service-images-pull` and others loop over its result.

All 187 container definitions are listed in [Generated inventory
§2](../reference/generated-inventory.md#2-containers-defined-by-each-role-role_services-in-defaultsmainyml).

---

## 5. Shared helper roles

| Role | Used by | What it does | Scope |
|---|---|---|---|
| `common` | its own play (`site.yml:91-102`); no role depends on it | Deploys `fluentd`, `kolla_toolbox`, `cron` on the hosts of their groups (children of `common`: every host of the example inventory). Renders `td-agent.conf` and `logrotate.conf` | Once per host per run that executes the `common` play ([§5.1](#51-the-common-role-and-the-common_run-guard)) |
| `service-ks-register` | 37 roles | Creates the Keystone service, endpoints, project, user, role and grants through `kolla_toolbox` | `run_once`: once per play, or once per batch when `kolla_serial` is set (`roles/service-ks-register/tasks/main.yml:126`) |
| `service-rabbitmq` | nova-cell only (`roles/nova-cell/tasks/rabbitmq.yml`, imported from `bootstrap.yml:35`) | Creates RabbitMQ vhost and user through `kolla_toolbox`, delegated to the first host of the cell's RPC (or notify) RabbitMQ group | once per cell, on the cell's first nova-conductor host (the notify pass only when its group or users differ from RPC) |
| `service-images-pull` | the `pull.yml` of 62 roles | `kolla_docker pull_image` for every enabled container mapped to the host, with retries (`roles/service-images-pull/tasks/main.yml`) | per host × per container |
| `service-stop` | the `stop.yml` of 62 roles | `kolla_docker stop_container`, honouring `skip_stop_containers` | per host × per container |
| `service-precheck` | the `precheck.yml` of 60 roles | Validates that the inventory groups exist | per host |
| `service-cert-copy` | `copy-certs.yml` of 45 roles | Copies the CA (and backend certs) into each service config dir when `kolla_copy_ca_into_containers` or the service's backend TLS is set (e.g. `roles/glance/tasks/config.yml:38-40`) | per host × per service |
| `haproxy-config` | every role's `loadbalancer.yml` (45 roles; there is no `loadbalancer-config` or `proxysql-config` role and no ProxySQL in Yoga) | Renders `/etc/kolla/haproxy/services.d/<svc>.cfg` (custom templates under `/etc/kolla/config/haproxy-config/` win) (`roles/haproxy-config/tasks/main.yml:2-23`); no firewalld rule | per loadbalancer host |
| `module-load` | nova-cell (`br_netfilter`), neutron, openvswitch, loadbalancer, ironic, iscsi (`configfs`), multipathd, from each role's `config-host.yml` | `modprobe` and persistence in `/etc/modules-load.d` | per host |

### 5.1 The `common` role and the `common_run` guard

The guard no longer exists. `roles/common/tasks/main.yml:1-2` is now only:

```yaml
- include_tasks: "{{ kolla_action }}.yml"
```

No file in `ansible/` or `tools/` mentions `common_run`, and `roles/common/defaults/main.yml` starts directly with
`common_services` [CODE]. What replaced it:

- **`common` runs in one play of its own** (`site.yml:91-102`: hosts `cron`, `fluentd`, `kolla-logs`,
  `kolla-toolbox`; `serial: kolla_serial`; play tag `common`). It runs before the loadbalancer play and before any
  service play, on every host of those groups, once per run.
- **`-t common` selects that play and nothing else.** The included tasks inherit the play tag `common` (ansible-core
  2.12.10 `lib/ansible/playbook/block.py:297-345`, `lib/ansible/plugins/strategy/linear.py:375`), so
  `-t common reconfigure` renders the common configs and restarts what changed [CODE]. The Ussuri behaviour, where it
  rendered and restarted nothing, is gone.
- **Service tags no longer drag `common` in.** No role has a `meta/` directory, so `-t nova` (or any service tag)
  skips the common play, which carries only `common`
  [CODE; [Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code)]. The Ussuri behaviour, where
  `-t nova` ran the whole `common` role on every nova host, computes included, is gone.
- **`fluentd` and `cron` configs are global.** `td-agent.conf` and `logrotate.conf` are rendered from the **global**
  `enable_*` flags (`roles/common/tasks/config.yml:76-224`). Enabling a service listed in
  `fluentd_input_openstack_services` (`roles/common/defaults/main.yml:127-197`) and/or `cron_logrotate_services`
  (`roles/common/tasks/config.yml:175-251`), such as nova, neutron or barbican, changes `td-agent.conf` and/or
  `logrotate.conf` on *every* host. Services only in the logrotate list (e.g. mariadb, rabbitmq, zun, vitrage,
  placement, prometheus) change only `logrotate.conf`, and some flags change neither file (e.g. `enable_redis`,
  `enable_memcached`, `enable_ovn`).

  Since `common` no longer runs with a service tag, enabling a service with `-t <svc> deploy` does **not** update
  these files; they change on the next run that executes the common play (a full run or `-t common`). That run
  restarts the container whose file changed (`fluentd` and/or `cron`). Through loop-notify on the looped
  `Check common containers` task (`roles/common/tasks/check-containers.yml:2-17`) it also restarts the other common
  containers (`kolla_toolbox`, plus `fluentd` or `cron` when only one of the two files changed), although their config
  did not change [CODE: when any item of a looped task changes, Ansible notifies the handlers of every item that was not
  skipped, ansible-core 2.12.10 `lib/ansible/executor/task_executor.py:124-128, :730-731`,
  `lib/ansible/plugins/strategy/__init__.py:604-618`; see [Tags
  §2.4](../risk/tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code)].

---

## 6. Custom modules — container lifecycle via `kolla_docker`

| Module | Purpose | Key behaviour (evidence) |
|---|---|---|
| `kolla_docker` (`ansible/library/kolla_docker.py`, 414 lines, plus `module_utils/kolla_docker_worker.py`, 880) | Every container lifecycle operation of the service roles (404 `kolla_docker:` tasks under `ansible/roles/`) | Actions: `compare_container`, `compare_image`, `create_volume`, `ensure_image`, `get_container_env`, `get_container_state`, `pull_image`, `recreate_or_restart_container`, `remove_container`, `remove_image`, `remove_volume`, `restart_container`, `start_container`, `stop_container`, `stop_and_remove_container` (`kolla_docker.py:1129-1145`). Uses host networking (`ansible/library/kolla_docker.py:808-810`). Docker only: the module imports only `DockerWorker` (`kolla_docker.py:24`), which calls the Docker API directly. There are no systemd units: Docker's own restart policy keeps the containers running ([below](#how-kolla_docker-decides)) |
| `kolla_toolbox` (`library/kolla_toolbox.py`) | Runs an Ansible module *inside* the `kolla_toolbox` container (`exec_create` of `ansible localhost -m <module>`, `kolla_toolbox.py:109-110, :175, :210`) | Used for MySQL, Keystone (`os_*`) and RabbitMQ (`rabbitmq_user/vhost`) operations. Docker only (no `container_engine` parameter). Needs a running `kolla_toolbox` on the target |
| `kolla_container_facts` | Returns the running containers by name, through the Docker API | Used by prechecks and upgrade logic (e.g. `roles/glance/tasks/precheck.yml:8-11`) |
| `kolla_container_volume_facts` | Returns container volume facts | New since Ussuri; used by `roles/neutron/tasks/neutron_plugin_agent_check.yml` and `roles/ovn-db/tasks/lookup_cluster.yml` |

The Ussuri `bslurp` module is gone from `ansible/library/`. Swift rings are copied with `copy` from
`{{ node_custom_config }}/swift` (`roles/swift/tasks/config.yml`), and Fernet keys are distributed by `fernet-push.sh`,
run with `docker exec` in the keystone_fernet container
(`roles/keystone/tasks/distribute_fernet.yml:14`).

These modules are not the only container interface. Many role tasks call the container CLI directly through
`command`/`shell` as `docker exec|inspect` (22 roles, among them keystone, mariadb, rabbitmq,
openvswitch, ovn-db, nova-cell, swift and bifrost): `fernet-push.sh`, `ovs-vsctl`, `kolla_set_configs --check`
(swift, bifrost), the `mysql`/`rabbitmqctl` calls of the MariaDB and RabbitMQ roles (e.g.
`roles/mariadb/tasks/restart_services.yml:31`), and `inspect` plus `kill -HUP` for `nova_scheduler`. Outside the
service roles, `destroy` stops and removes containers with the `tools/cleanup-containers` script
(`roles/destroy/tasks/cleanup_containers.yml:3`), which calls `docker` only (`tools/cleanup-containers:3`); `prune-images` uses the `docker_prune` module
(`roles/prune-images/tasks/prune_images.yml:2-8`), which is not part of ansible-core 2.12.10 (`lib/ansible/modules/`
has no docker module) and is not in `requirements.yml`, so it must come from the operator's Ansible installation
[CODE]; and `bootstrap-servers` runs `docker start` on the previously running containers after a Docker package
upgrade (ansible-collection-kolla `roles/baremetal/tasks/install.yml:115-144`) [CODE].

<a id="how-kolla_docker-decides"></a>How `kolla_docker` decides [CODE]:

- **`start_container`** pulls the image **only if it is absent locally**
  (`ansible/library/kolla_docker.py:913-915`).
  A rebuilt image pushed under the same tag is therefore *not* fetched by `deploy` or `reconfigure`. It takes an
  explicit `pull` (`kolla-ansible pull`) to download it, after which `compare_image` sees a new image ID and recreates
  the container (`ansible/library/kolla_docker.py:449-464, :683-717`). It then removes a container whose definition differs,
  creates the container if needed and starts it through the Docker API when it is not `Up`; with `detach: false` (the
  one-shot bootstrap containers) it waits for the container to exit and returns its exit code and logs
  (`:917-943`).
- **`compare_image` compares image ID and tag**, using the local image for that reference
  (`ansible/library/kolla_docker.py:449-464`).
- **`pull_image` reports changed only if the local image ID changed** (`ansible/library/kolla_docker.py:683-717`).
- **`docker_graceful_timeout` and `docker_client_timeout` take effect.**
  - `generate_module()` starts from `common_options` (= `docker_common_options`, which carries
    `graceful_timeout: "{{ docker_graceful_timeout }}"` and `client_timeout: "{{ docker_client_timeout }}"`,
    `group_vars/all.yml:148-158`). It overwrites a key only when the task sets that parameter; a parameter the task
    leaves unset keeps the `common_options` value, and only when that is absent too does the module default (10 s and
    120 s) apply (`kolla_docker.py:1214-1245`).
  - `graceful_timeout` and `client_timeout` have no default in the argument spec (`kolla_docker.py:1167, :1188`).
    Handlers pass `common_options` (e.g. `roles/nova-cell/handlers/main.yml:74-160`), so the effective stop timeout
    is `docker_graceful_timeout`, **60 s** by default (`group_vars/all.yml:145`).
  - The value is passed to Docker's stop call: `stop_container` and `restart_container` call `dc.stop(name,
    timeout=graceful_timeout)` (`ansible/library/kolla_docker.py:1044-1057, :1065-1077`).
  - Practical effect: a container still running 60 s after SIGTERM is killed. This holds for handler restarts,
    recreates and `stop` [CODE; the SIGTERM-then-SIGKILL meaning of the timeout is kolla-ansible's own comment,
    `ansible/group_vars/all.yml:144`: "Timeout after Docker sends SIGTERM before sending SIGKILL."].
- **The restart policy is Docker's.** `build_host_config` passes the policy to Docker when the container is created
  (`ansible/library/kolla_docker.py:826-836`): `docker_restart_policy: "unless-stopped"` (`group_vars/all.yml:122`), so the
  Docker daemon restarts a container that exits and starts the containers again when it starts, except those stopped
  on purpose; `docker_restart_policy_retry` (`:125`) applies only to the `on-failure` policy. The one-shot bootstrap
  containers are created with `restart_policy: no` (e.g. `roles/neutron/tasks/bootstrap_service.yml:18`). The FIXME
  "restart_policy is *not* checked in the container" (`ansible/library/kolla_docker.py:21`) holds: a changed policy reaches only
  containers created afterwards ([§4.3](#43-the-config--check--handler-pattern)). What the daemon actually restarts
  after a host reboot, and in which order, is [NOT AVAILABLE].
- **Docker is the only container engine.** There is no `kolla_container_engine` variable: CLI calls are written as
  `docker exec`/`docker inspect`, the modules take no engine parameter, and no file under `ansible/` mentions `podman`
  [CODE].

---

## 7. Configuration generation and overrides

1. **INI files go through `merge_configs`.** `merge_configs` (`ansible/action_plugins/merge_configs.py`) renders each
   listed source as a Jinja template *on the deploy host*, merges them as INI (later sources win), then calls the
   `copy` action. For nova-compute the sources are (`roles/nova-cell/tasks/config.yml:56-76`):
   `templates/nova.conf.j2` → `/etc/kolla/config/global.conf` → `/etc/kolla/config/nova.conf` →
   `/etc/kolla/config/nova/nova-compute.conf` → `/etc/kolla/config/nova/<inventory_hostname>/nova.conf`.
2. **Overrides are scoped by file location.** Putting a value into `/etc/kolla/config/nova.conf` affects **every nova
   container that has a `nova.conf` on every host** (nova-api, scheduler, super-conductor, conductor, novncproxy and
   every nova-compute). The content of `/etc/kolla/config/nova/nova-compute.conf` is merged only into nova-compute's
   `nova.conf`, so the control-plane nova services are untouched [CODE: the `nova` and `nova-cell` roles each merge
   `nova/<service>.conf` only into that service's own `nova.conf`, `roles/nova/tasks/config.yml:51-69`,
   `roles/nova-cell/tasks/config.yml:56-76`, `roles/nova/defaults/main.yml:2-57`,
   `roles/nova-cell/defaults/main.yml:459-465`]. Operationally, `-t nova reconfigure` after changing it still restarts
   `nova_compute`, `nova_libvirt` and `nova_ssh` on every compute host [CODE]. The changed file makes
   `kolla_set_configs --check` report drift in `nova_compute` (`ansible/library/kolla_docker.py:627-662`).
   libvirt and ssh restart through loop-notify in the looped "Check nova-cell containers" task
   (`roles/nova-cell/tasks/check-containers.yml:2-22`, handlers `roles/nova-cell/handlers/main.yml:74-160`; Ansible
   lines in [§5.1](#51-the-common-role-and-the-common_run-guard)), not because their config changed.
3. **Some overrides leak to other services.** In Ussuri, Neutron's `openvswitch_agent.ini` merged
   `/etc/kolla/config/neutron/ml2_conf.ini`. In Yoga it no longer does: `ml2_conf.ini` (template plus
   `neutron/ml2_conf.ini` overrides) is rendered only for `neutron-server` and `neutron-infoblox-ipam-agent`
   (`roles/neutron/tasks/config.yml:145-165`), and `openvswitch_agent.ini` merges only its own template and
   `neutron/openvswitch_agent.ini` overrides (`:196-205`). A change meant for `neutron-server` therefore no longer
   restarts `neutron_openvswitch_agent` [CODE; [Reconfigure Neutron](../operations/reconfigure-neutron.md)]. The
   file-location scoping of point 2 is still the rule: `/etc/kolla/config/neutron.conf` or `global.conf` reach every
   container whose template merges them.
4. **The container receives its config through a manifest.** The `config.json` (rendered from `<service>.json.j2`) tells
   `kolla_set_configs`, inside the image, which files to copy from `/var/lib/kolla/config_files` (bind-mounted from
   `/etc/kolla/<service>/`) to their final location. It also names the command to start. With `config_strategy:
   COPY_ALWAYS` (`group_vars/all.yml:43`) the copy happens at every container start. That is why a restart is enough to
   apply a changed or added config file, and why Kolla-Ansible never applies config by reloading a service.

   A restart does **not** apply a removal [CODE]. `kolla_set_configs` (kolla yoga-eol) copies only the entries of the
   current `config.json`, deleting each destination before it copies the new source (`docker/base/set_configs.py:133-160`,
   `:384-400`); it keeps no record of files it wrote at earlier starts. So a file whose entry was dropped from
   `config.json` (e.g. a removed Keystone policy file, `roles/keystone/templates/keystone.json.j2:31-37`), or whose
   optional source is gone (the copy then skips it, `set_configs.py:140-142`), stays in the container's filesystem as
   it was. Limits:
   - Only a **recreate** removes it: the new container starts from the image, with the image's own file or none. A
     stale file on a **named volume** (e.g. nova-compute's SASL `auth.conf` under `/var/lib/nova`,
     `roles/nova-cell/templates/nova-compute.json.j2:58-61`) survives even a recreate.
   - `kolla_set_configs --check` compares only the entries of the current `config.json`
     (`set_configs.py:403-406, :215-238`), so a dropped entry alone does not report drift; the restart comes from the
     changed `config.json` file itself.
   - Deleting a custom file such as `/etc/kolla/config/keystone/keystone-paste.ini` leaves its rendered copy in
     `/etc/kolla/keystone/` (`roles/keystone/tasks/config.yml:169-193`), and the optional manifest entry
     (`keystone.json.j2:18-24`) keeps copying it in, even after a recreate.

   The image-side start path and `--check` are described in [Kolla images
   §2-§3](kolla-images.md#2-start-path-common-to-every-image).

---

## 8. Inventory model

- **Groups are mostly aliases of a few physical groups.** The physical groups are `control`, `network`, `compute`,
  `storage`, `monitoring` and `deployment` (`ansible/inventory/multinode:3-33`). Service groups are defined as
  children. Examples:
  - `[nova-api:children] nova`, `[nova:children] control` (`multinode:269-270, :126-127`).
  - `[loadbalancer:children] network` (`multinode:92-93`). In the Yoga example inventory, HAProxy and keepalived
    sit on the **network** nodes; there is no `haproxy` group any more.
  - `[openvswitch:children] network, compute, manila-share` (`multinode:132-135`).
  - `[common:children]` = control, network, compute, storage, monitoring, and `cron`, `fluentd`, `kolla-logs`,
    `kolla-toolbox` are children of `common` (`multinode:48-53, :248-258`).
- **Groups that include `compute` in the example inventory** (33 in total, counted from `ansible/inventory/multinode`):
  - `compute` itself and the groups that list it directly as a child: `baremetal`, `common`, `collectd`, `telegraf`,
    `hacluster-remote`, `monasca-agent`, `openvswitch`, `cyborg`, `neutron-ovn-metadata-agent`,
    `iscsid`, `ceilometer-compute`, `ceilometer-ipmi`, `cyborg-agent`, `multipathd`, `zun-compute`, `zun-cni-daemon`,
    `skydive-agent`,
    `prometheus-node-exporter`, `prometheus-cadvisor`, `prometheus-libvirt-exporter`, `masakari-instancemonitor`,
    `ovn-controller-compute`.
  - Through nesting: `cron`, `fluentd`, `kolla-logs` and `kolla-toolbox` (via `common`), `cyborg-api` and
    `cyborg-conductor` (children of `cyborg`, which is control + compute, so they also land on compute hosts),
    `monasca-agent-collector`, `monasca-agent-forwarder` and `monasca-agent-statsd` (via `monasca-agent`), and
    `ovn-controller` (via `ovn-controller-compute`).
- **The neutron play also targets every compute host.** It lists `compute` and `manila-share` explicitly
  (`site.yml:711-730`); the agents' `host_in_groups` decides what lands there.
- **Inventory order is semantically significant** [CODE]. `groups['<grp>'][0]` is the target of almost every
  `run_once`/`delegate_to` bootstrap step. Examples: `groups[nova_cell_conductor_group][0]` for cell creation and
  compute discovery (`roles/nova-cell/tasks/bootstrap.yml:14, :32`); the first `glance-api` host as the only glance
  host with the default file backend (`group_vars/all.yml:918`; [fact sheet
  C](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md)). Other index-sensitive logic:
  - keepalived priority is the index in `groups['loadbalancer']` plus 1
    (`roles/loadbalancer/templates/keepalived/keepalived.conf.j2:13`; [fact sheet A
    §1.8](../reference/factsheets/a-infra-lb-ovn.md#18-operationally-notable-behaviour) C);
  - HAProxy's single active MariaDB backend is the first host of the default shard, the others being `backup`
    (`roles/mariadb/defaults/main.yml:58`). MariaDB restarts in waves set by the index of the host in the
    `<shard>_port_alive_True` group modulo 4: the hosts at index 0, 4, 8… first, then 1, 5, 9…
    (`roles/mariadb/handlers/main.yml:51-63`), so in a three-node cluster the first host, which is HAProxy's active
    backend, restarts first; what clients see while it restarts is [NOT AVAILABLE] ([R9](../risk/risk-register.md#r9); [fact sheet B §1.5][sheet-b-15]).

## Related

- [Tags](../risk/tags.md) (how tags select this work)
- [Execution flow](deployment-execution-flow.md) (execution order and the action matrix)
- [Generated inventory](../reference/generated-inventory.md) (every play, container, role and handler)
- [Tag index](../risk/tag-index.md), [Components](../components/index.md) and [Glossary](../reference/glossary.md) (tag
  index, service index, glossary)

[sheet-b-15]: ../reference/factsheets/b-mariadb-rabbitmq-keystone.md#15-handlers-ansiblerolesmariadbhandlersmainyml-in-definition-order
