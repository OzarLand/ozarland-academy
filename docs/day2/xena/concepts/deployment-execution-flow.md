---
title: Deployment execution flow
description: "How Kolla-Ansible Xena decides what runs when: play order, steps inside a role, handler flush points, batching, and how the actions differ."
tags: [deploy, reconfigure, upgrade, deploy-containers, genconfig, pull, stop, handlers, serial, one-shot, nova]
remember:
  - "There is no dependency resolution: order comes from play order, task order inside a role, handler flush points, <code>serial</code> and the include waves of the MariaDB and RabbitMQ handlers. <span class=\"ev ev-code\">CODE</span>"
  - "<code>genconfig</code>, then <code>deploy-containers --limit &lt;batch&gt;</code>, is the only built-in way to separate \"write the config\" from \"apply it\"."
  - "A batch runs the complete play, handler restarts included, before the next batch starts, but each play is traversed batch by batch for the whole fleet first."
  - "<code>reconfigure</code> on a running cloud still runs the DB sync containers of keystone, glance, cinder, placement, nova, neutron, heat and others. <span class=\"ev ev-code\">CODE</span>"
  - "Restart order is handler definition order, not notification order. <span class=\"ev ev-code\">CODE</span>"
quiz:
  - q: "In which order do the restart handlers of a play run?"
    options: ["In the order the tasks notified them", "In the order the handlers are defined", "In alphabetical order of the containers"]
    answer: 1
    explain: "Restart order is handler definition order, not notification order <span class=\"ev ev-code\">CODE</span>, and the handlers of a play run on all notified hosts in parallel."
    see: "7-dependencies-introduced-by-handlers"
  - q: "Which built-in sequence separates \"write the config\" from \"apply it\"?"
    options: ["<code>pull</code>, then <code>deploy</code>", "<code>genconfig</code>, then <code>deploy-containers --limit &lt;batch&gt;</code>", "<code>precheck</code>, then <code>reconfigure</code>"]
    answer: 1
    explain: "It is the only built-in way to separate the two steps; the action matrix says what each action does."
    see: "4-action-matrix-what-each-kolla_action-does"
  - q: "Does <code>reconfigure</code> on a running cloud run the DB sync containers?"
    options: ["No, only <code>deploy</code> runs them", "Yes, of keystone, glance, cinder, placement, nova, neutron, heat and others", "Only for Neutron"]
    answer: 1
    explain: "<code>reconfigure</code> still runs the DB sync containers <span class=\"ev ev-code\">CODE</span>. In Xena Neutron's DB sync is not skipped."
    see: "6-initial-deployment-vs-reconfiguration-what-actually-differs"
---

# Deployment execution flow

How Kolla-Ansible Xena decides *what runs when*: play order, the steps inside each role, handler flush points,
batching, and how `deploy`, `reconfigure`, `upgrade`, `deploy-containers`, `genconfig`, `pull` and `stop` differ.

> [!NOTE]
> **Key answers**
>
> - **There is no dependency resolution.** Order comes from play order (`common` is now a play of its own, not a role
>   dependency), task order inside a role, handler flush points, `serial`, and the waves in which the MariaDB and
>   RabbitMQ handlers include their restart tasks [CODE] ([§1](#1-how-the-order-is-decided)).
> - **What each action does** (`deploy`, `reconfigure`, `upgrade`, `deploy-containers`, `genconfig`, `pull`, `stop`,
>   `precheck`; the wrapper no longer offers `check`): the action matrix
>   ([§4](#4-action-matrix-what-each-kolla_action-does)). `genconfig`, then `deploy-containers --limit <batch>`, is the
>   only built-in way to separate "write the config" from "apply it"
> ([§4](#4-action-matrix-what-each-kolla_action-does)).
> - **Batching:** a batch runs the complete play, handler restarts included, before the next batch starts, but each play
>   is still traversed batch by batch for the whole fleet before the next play starts. MariaDB and RabbitMQ apply their
>   role to all hosts in one batch (no `serial`), and their handlers restart the notified hosts in waves: MariaDB by
>   member index modulo 4, RabbitMQ the first node then one node at a time
>   ([§5](#5-batching-serial-and-its-interaction-with-order)).
> - **`reconfigure` on a running cloud still runs the DB sync containers** of keystone, glance, cinder, placement, nova,
>   neutron, heat and others [CODE]. In Xena Neutron's DB sync is not skipped
>   ([§6](#6-initial-deployment-vs-reconfiguration-what-actually-differs)).
> - **What one compute host goes through in a full `deploy`**, in order
>   ([§2.4](#24-compute-node-deployment-what-one-compute-host-experiences)). On a fresh compute, `nova_compute` is
>   started before `openvswitch` and `neutron_openvswitch_agent` exist on that host.
> - **Restart order is handler definition order**, not notification order [CODE], and the handlers of a play run on all
>   notified hosts in parallel ([§7](#7-dependencies-introduced-by-handlers)).

> Deployment order (this page) ≠ runtime communication (see [Component
> dependencies](../components/dependencies.md)). Arrows in the diagrams below mean "runs before", unless a diagram
> explicitly says it shows runtime calls.

---

## 1. How the order is decided

There is **no dependency resolution** in Kolla-Ansible Xena. Order comes from these mechanisms only [CODE]:

| Mechanism | Effect | Evidence |
|---|---|---|
| Play order in `site.yml` / `nova.yml` | Services are applied strictly in file order. Ansible's default `linear` strategy runs play N on all its hosts (per batch) before play N+1 | `ansible/site.yml`, generated list in [Generated inventory §1](../reference/generated-inventory.md#1-plays-executed-by-siteyml-in-order) |
| Role meta dependency on `common` | **None in Xena.** No role has a `meta/` directory. `common` is the `Apply role common` play, run after the prechecks play and before the loadbalancer play, on the `cron`, `fluentd`, `kolla-logs` and `kolla-toolbox` hosts, tagged `common` | `site.yml:91-102`, `roles/common/tasks/main.yml:1-2` |
| Task order inside a role | Fixed sequence: register → config(-host) → check-containers → bootstrap → flush handlers ([§3](#3-inside-a-role-the-standard-deploy-sequence)) | `roles/*/tasks/deploy.yml` |
| Handler flush points | Restarts happen at `meta: flush_handlers` (end of most `deploy.yml`) or at the end of the play. The loadbalancer role deliberately defers to the end of its play | e.g. `roles/nova/tasks/deploy.yml:8-9`; `roles/loadbalancer/tasks/deploy.yml:8-11` |
| Restart waves inside the handlers | MariaDB and RabbitMQ handlers `include_tasks: restart_services.yml` in a loop whose `when` keeps one item per host: MariaDB members by their index in the `port_alive` group modulo 4 (up to four waves), RabbitMQ the first host of the group, then each other host on its own. ansible-core 2.11.12 runs each distinct included file to completion before the next | `roles/mariadb/handlers/main.yml:51-78`; `roles/rabbitmq/handlers/main.yml:6-26`; ansible-core `lib/ansible/plugins/strategy/__init__.py:1050-1074` |
| `serial` / `kolla_serial` | Splits a play into batches; each batch completes the whole play, handlers included, before the next starts | `serial: '{{ kolla_serial\|default("0") }}'` on the gather-facts plays, the common play and every service play, except the mariadb and rabbitmq plays (no `serial`, `site.yml:409-417,474-513`) and cyborg, which reads `serial: '{{ serial\|default("0") }}'` (`site.yml:940`), so `kolla_serial` never batches it. The group_by and prechecks plays have no `serial` key either |

Conditions only *remove* work, never reorder it:

- `when: enable_<svc>` on the role (still present on most plays in Xena, e.g. `site.yml:409-417`);
- the host-pattern intersection `&enable_<svc>_True`;
- per-task `when:` on `kolla_action`;
- placement filters (`inventory_hostname in groups[...]` / `host_in_groups`).

---

## 2. The five diagrams

### 2.1 Infrastructure services (deployment order)

[CODE `gather-facts.yml`, `site.yml:1-526`]

```mermaid
flowchart TB
  F["gather-facts (all hosts; delegated when --limit)"] --> G["group_by: kolla_action, enable_* flags"]
  G --> P["prechecks (only kolla_action=precheck)"]
  P --> CO["common (own play, tag common: fluentd, kolla_toolbox, cron)"]
  CO --> HA["loadbalancer: haproxy + keepalived<br/>+ 45 per-service loadbalancer includes<br/>(handlers flushed at END of this play)"]
  HA --> MON["collectd → zookeeper → influxdb → telegraf → redis"]
  MON --> DB["mariadb play (no serial): config → check → bootstrap → flush: restart waves by index % 4 → register → check"]
  DB --> MC["memcached"]
  MC --> PR["prometheus → iscsi → multipathd"]
  PR --> MQ["rabbitmq play (no serial): restart first node, then one node at a time; same for outward rabbitmq"]
  MQ --> QD["qdrouterd → etcd"]
  QD --> KS["keystone ⇒ control plane (2.2)"]
  style HA fill:#ffe9b3
  style DB fill:#ffd6d6
  style MQ fill:#ffd6d6
```

Of the Ussuri infrastructure plays only `chrony` is gone from `site.yml`; `zookeeper` and `qdrouterd` are still there
(`site.yml:365-374, :515-524`). The logging plays come after Keystone: Elasticsearch, Kibana, then Kafka and
Storm (`site.yml:548-592`); there is no OpenSearch in Xena.

### 2.2 OpenStack control plane (deployment order)

[CODE `site.yml:537-1140`, `nova.yml`]

```mermaid
flowchart LR
  KS["keystone"] --> OS["elasticsearch → kibana → kafka → storm"] --> SW["swift → ceph-rgw"] --> GL["glance"] --> IR["ironic"] --> CI["cinder"] --> PL["placement"] --> NOVA["nova.yml (2.3)"]
  NOVA --> NET["openvswitch / ovs-dpdk → ovn → neutron → kuryr (2.5)"]
  NET --> HC["hacluster"] --> HE["heat"] --> HO["horizon"] --> MISC["murano → solum → magnum → mistral → sahara"]
  MISC --> MA["manila"] --> TEL["gnocchi → ceilometer → monasca → aodh"] --> BA["barbican"] --> MORE["cyborg → designate → trove → watcher → grafana → cloudkitty → freezer → senlin → tacker"]
  MORE --> OC["octavia"] --> TAIL["zun → skydive → vitrage → blazar → masakari"]
```

Notable order facts [CODE]:

- **Keystone comes after MariaDB, RabbitMQ and memcached, but before any service that registers with it.**
  `service-ks-register` uses `openstack_interface` (`admin` in Xena) for the endpoints it reads and authenticates with
  `openstack_auth`, whose `auth_url` is `keystone_admin_url`, the admin endpoint on port 35357
  (`roles/service-ks-register/defaults/main.yml:5`, `group_vars/all.yml:368,576,870,899-900`).
- **Placement, Glance and Cinder come before Nova.** Neutron comes *after* Nova (see [§2.5](#25-networking-components)).
- **Barbican comes after Nova, Cinder and Glance**, even though they can be configured to use it as a key manager.
  With `enable_barbican`, Nova and Cinder render a `[barbican]` section (`roles/nova/templates/nova.conf.j2:200-203`,
  `roles/nova-cell/templates/nova.conf.j2:238-241`, `roles/cinder/templates/cinder.conf.j2:213-216`), and their
  plays run before the barbican play (`site.yml:646,673,920`). On a first deploy they therefore start configured
  with a `[barbican]` section before Barbican exists. [NOT AVAILABLE] Whether this has any effect before encrypted
  volumes are used.
- **Octavia is near the end.** With `octavia_auto_configure` (default: `yes`, whatever the provider drivers,
  `group_vars/all.yml:1217`), its play creates the amphora flavor, the keypair, the security groups and the
  management network (`roles/octavia/tasks/deploy.yml:4-5`, `prepare.yml`). No task of the role uploads the amphora
  image, and the certificates come from the separate `octavia-certificates` command (`tools/kolla-ansible:490`) ([fact
  sheet D](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md)).

### 2.3 Nova deployment (`ansible/nova.yml`)

```mermaid
flowchart TB
  subgraph P1["Play 1: Bootstrap nova API databases — hosts nova-api (tags nova, nova-bootstrap, nova-api, nova-api-bootstrap)"]
    A1["mysql_db nova_api + nova_cell0 (run_once, kolla_toolbox)"] --> A2["mysql_user grants (run_once)"] --> A3["config_bootstrap: /etc/kolla/nova-api-bootstrap (run_once)"]
    A3 --> A4["nova_api_bootstrap container: api_db sync + db sync (run_once)"] --> A5["nova_api_map_cell0 (run_once, delegate groups['nova-api'][0])"]
    A5 -->|"map_cell0 changed"| A6["nova_api_bootstrap again"]
  end
  subgraph P2["Play 2: Bootstrap nova cell databases — hosts nova-conductor, any_errors_fatal"]
    B1["cell DB + user (on groups[nova_cell_conductor_group][0])"] --> B2["RabbitMQ vhost/user (service-rabbitmq, delegated to the cell RPC group's first host)"] --> B3["nova-cell-bootstrap config"] --> B4["nova_cell_bootstrap container (cell db sync)"] --> B5["list_cells → create_cell or update_cell"]
  end
  subgraph P3["Play 3: Apply role nova — nova-api, nova-scheduler, nova-super-conductor"]
    C1["service-ks-register (run_once)"] --> C2["config.yml"] --> C3["check-containers"] --> C4["flush: super-conductor → scheduler → api"]
  end
  subgraph P4["Play 4: Apply role nova-cell — compute, nova-compute-ironic, nova-conductor, consoles"]
    D1["config-host (br_netfilter, sysctl, udev, qemu-kvm mask)"] --> D2["config.yml (nova.conf, libvirt, ssh, ceph)"] --> D3["check-containers"] --> D4["flush: conductor → consoles → ssh → libvirt → libvirt ready check + SASL user → compute"] --> D5["wait for nova-compute registration (first compute of batch, delegated to conductor[0], 20×10s)"] --> D6["list_cells + discover_hosts --by-service (delegated to conductor[0])"]
  end
  subgraph P5["Play 5: Refresh scheduler cell cache — kill -HUP nova_scheduler (deploy/reconfigure)"]
  end
  subgraph P6["Plays 6-10: reloads + online data migrations — upgrade only"]
  end
  P1 --> P2 --> P3 --> P4 --> P5 --> P6
```

[CODE `nova.yml:29-156`; `roles/nova/tasks/bootstrap.yml:47-54`, `map_cell0.yml:2-26`;
`roles/nova-cell/tasks/bootstrap.yml:35-41`,
`rabbitmq.yml:2-24`, `create_cells.yml:2-55`; `roles/nova-cell/tasks/deploy.yml:5-38`,
`wait_discover_computes.yml:26-27,41-42,86-89`,
`discover_computes.yml:5,16-21`; handler order `roles/nova/handlers/main.yml:2,20,38`,
`roles/nova-cell/handlers/main.yml:2-143`; `roles/nova/tasks/refresh_scheduler_cell_cache.yml:10`]

Details and Nova runtime dependencies: [Nova deep dive](../components/nova-deep-dive.md).

### 2.4 Compute node deployment (what one compute host experiences)

Sequence on one compute host during a full `deploy`, with the default enable flags and the `multinode` inventory
groups (`iscsi` only with `enable_iscsid`) [CODE: facts and `group_by` first (`site.yml:2,7-82`); play order
`site.yml:91-102,451-461`, `nova.yml:116-138` (imported at `site.yml:673`), `site.yml:675-684,711-730`; task and
handler order in each role's `tasks/deploy.yml` and `handlers/main.yml`; `common` in its own play
(`site.yml:91-102`, `roles/common/tasks/deploy.yml:2-9`); discovery on the first compute of the batch only, delegated
to the first conductor, `roles/nova-cell/tasks/wait_discover_computes.yml:41-42,86-89` and
`discover_computes.yml:21`]:

```mermaid
sequenceDiagram
  autonumber
  participant D as Deploy host
  participant C as compute001
  D->>C: setup (facts), group_by (always)
  Note over D,C: Play "common" (compute is in the common group)
  D->>C: common: config dirs, config.json ×3, td-agent.conf, cron logrotate config, toolbox Erlang cookie, rabbitmq-env.conf, erl_inetrc
  D->>C: common: check containers (fluentd, kolla_toolbox, cron), create kolla_logs volume, link /var/log/kolla
  D->>C: handlers: Restart fluentd → kolla_toolbox (+ toolbox init) → cron
  Note over D,C: Play "iscsi" (only if enable_iscsid)
  D->>C: iscsid config/check → Restart iscsid
  Note over D,C: Play "nova-cell" (after controllers' nova plays have bootstrapped DBs/cell)
  D->>C: br_netfilter, sysctl, udev kvm rule, config dirs, config.json, nova.conf, qemu.conf, libvirtd.conf, SASL, ssh keys
  D->>C: check nova-cell containers
  D->>C: handlers: Restart nova-ssh → nova-libvirt → libvirt ready check → Create libvirt SASL user → nova-compute
  D->>C: (first compute of batch only) wait for nova-compute services, discover_hosts — delegated to conductor[0]
  Note over D,C: Play "openvswitch"
  D->>C: load openvswitch module, config, check → Restart openvswitch_db → wait ovsdb → Restart vswitchd
  D->>C: post-config: ovs-vsctl set system-id (reported changed on every run, no handler notified), bridge ensure only if computes need external bridge
  Note over D,C: Play "neutron"
  D->>C: ip6_tables module, sysctl (only on l3 hosts), config (neutron.conf, openvswitch_agent.ini), check
  D->>C: handler: Restart neutron-openvswitch-agent
```

The common steps are `roles/common/tasks/config.yml`, `check-containers.yml` and `bootstrap.yml:2-16`. The
openvswitch `post-config.yml:3-5` runs `docker exec openvswitch_vswitchd ovs-vsctl set` for the system-id after the
role's flush and notifies no handler; Xena has no hardware-offload setting. The neutron module and sysctl steps are `roles/neutron/tasks/config-host.yml:1-41`; on the L3 agent hosts the sysctl
task also handles `net.ipv4.ip_forward` (unset from Kolla's sysctl file by default) and `rp_filter` (left alone by
default).

[NOT AVAILABLE] How many task results, skips and handlers a compute host or a controller produces in a full
`deploy`: that depends on the inventory, the enable flags and the `when:` conditions met at run time. The first
controller also runs the `run_once` and delegated bootstrap tasks (e.g. `roles/nova/tasks/map_cell0.yml:22-23`).

**Ordering consequence:** on a fresh compute, `nova_compute` is started (and its registration awaited) *before*
`openvswitch` and `neutron_openvswitch_agent` exist on that host. [NOT AVAILABLE] Whether instances can be scheduled
there successfully before the later plays finish ([Nova deep dive
§3](../components/nova-deep-dive.md#3-what-must-be-available-before-nova-can-operate) item 6). On a running cloud this
ordering matters when you add computes with `--limit` (see [Add a compute node
§2](../operations/add-a-compute-node.md#2-add-a-compute-node)).

### 2.5 Networking components

```mermaid
flowchart TB
  subgraph Order["Deployment order"]
    direction TB
    O1["loadbalancer play: neutron-server frontend"] --> O2["openvswitch play: openvswitch_db → vswitchd (network, compute, manila-share)"]
    O2 --> O2b["post-config: system-id; br-ex + external interface on network nodes"]
    O2b --> O3["ovs-dpdk play (instead of openvswitch when enable_ovs_dpdk)"]
    O3 --> O4["ovn play (if neutron_plugin_agent=ovn): config, containers (controller, NB/SB DBs, northd), then br-int and OVN settings in OVSDB on the controller hosts"]
    O4 --> O5["neutron play: register → config-host → config → check → bootstrap (DB/user and DB-sync container) → flush"]
    O5 --> O6["kuryr (if enabled)"]
  end
  subgraph Within["Inside the neutron play (all hosts in parallel)"]
    N1["neutron-server (controllers)"]
    N2["l3 / dhcp / metadata / ovs agents (network nodes)"]
    N3["ovs agent (+ l3/metadata if DVR) or ovn-metadata agent (computes)"]
  end
  O5 --> Within
```

[CODE `site.yml:675-742`; `roles/openvswitch/tasks/deploy.yml`, `post-config.yml:3-17`;
`roles/ovn/tasks/deploy.yml:2-11`, `bootstrap.yml`;
`roles/neutron/tasks/deploy.yml:2-21`, `bootstrap.yml:36`, `bootstrap_service.yml:2-21`]

In Xena OVN is one play and one role: the controller, the NB/SB databases and northd are configured and started
together, and the OVSDB settings of the controller hosts follow in the same play. The neutron play deploys the server and *all*
agents in a single play and a single handler flush. Agents are not deployed after the server has been verified.
[NOT AVAILABLE] Whether the RPC layer tolerates the agents starting first.

---

## 3. Inside a role: the standard `deploy` sequence

Typical `deploy.yml` (Nova shown; Neutron adds `config-host` and runs its bootstrap before the flush):

| Step | Typical task file | Scope | Runs on `reconfigure`? |
|---|---|---|---|
| 1. Keystone registration | `register.yml` → `service-ks-register` | `run_once` (per batch) via `kolla_toolbox` on the first host of the play | **yes** |
| 2. Host configuration | `config-host.yml` (sysctl, modules, udev) | per host | yes |
| 3. Config generation | `config.yml` (dirs, `config.json`, INI merges, policy, certs) | per host × per service × per file | yes |
| 4. Container check | `check-containers.yml` (`compare_container`: container parameters, `kolla_set_configs --check`) | per host × per container | yes |
| 5. Bootstrap | `bootstrap.yml` (DB, user, grants) + `bootstrap_service.yml` (one-shot container, `restart_policy: no`: DB sync) | `run_once` / first host of the group | **yes** for most roles, Neutron included: its `bootstrap_neutron` DB-sync container has no `kolla_action` or `neutron_enable_rolling_upgrade` condition in Xena (`roles/neutron/tasks/bootstrap.yml:36`, `bootstrap_service.yml:2-21`) |
| 6. Flush handlers | `meta: flush_handlers` | notified hosts, in handler definition order | yes |
| 7. Post steps | e.g. openvswitch `post-config.yml`, nova-cell discovery | varies | yes |

[CODE `roles/nova/tasks/deploy.yml:2-9`; `roles/neutron/tasks/deploy.yml:2-21`;
`ansible/library/kolla_docker.py:354-360`]

Order caveats:

- **Some roles bootstrap *before* containers start, some after.** Nova bootstraps in separate plays before the service
  plays (`nova.yml:29-96`). Neutron runs its bootstrap *after* check-containers but *before* the flush
  (`roles/neutron/tasks/deploy.yml:11-21`). Keystone bootstraps before its flush and registers after Fernet
  key distribution, then runs its `check.yml` (a no-op unless `kolla_enable_sanity_keystone`)
  (`roles/keystone/tasks/deploy.yml:2-25`). Glance and Cinder vary (fact sheets
  [B](../reference/factsheets/b-mariadb-rabbitmq-keystone.md),
  [C](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md)).
- **The loadbalancer role does not flush in `deploy.yml`.** The NOTE in `roles/loadbalancer/tasks/deploy.yml:8-11`
  explains that site.yml handles all haproxy changes in that play, so the restart happens once, after all
  per-service frontends are rendered.

---

## 4. Action matrix: what each `kolla_action` does

| Action (CLI) | Config written | Containers compared | Handlers (restarts) | Bootstrap / DB sync | Keystone registration | Images pulled | Notes |
|---|---|---|---|---|---|---|---|
| `deploy` | yes | yes | yes | yes | yes | only if absent | Full flow |
| `reconfigure` | yes | yes | yes | yes (most roles) | yes | only if absent | Identical to deploy in 63 of the 65 roles that have a `reconfigure.yml` (swift and bifrost are the exceptions) ([Repository architecture §4.2](repository-architecture.md#42-reconfigure-is-deploy)). `kolla_serial` passed from `ANSIBLE_SERIAL` (`tools/kolla-ansible:471`) |
| `upgrade` | yes | yes | yes | yes: most roles re-run the deploy `KOLLA_BOOTSTRAP` one-shot with the new image (cinder, heat, barbican, octavia, manila, horizon, placement, legacy glance/neutron). Upgrade-only one-shots: keystone `KOLLA_UPGRADE` then `KOLLA_FINISH_UPGRADE`, run as handlers (`roles/keystone/tasks/upgrade.yml:22-32`); neutron rolling (default) `NEUTRON_DB_EXPAND`/`NEUTRON_DB_CONTRACT`; glance rolling (opt-in, `glance_enable_rolling_upgrade: "no"`, `group_vars/all.yml:915`) `GLANCE_DB_EXPAND`/`MIGRATE`/`CONTRACT`; mariadb `upgrade_mariadb`, run in the role's `upgrade.yml` right after `deploy.yml` (`roles/mariadb/tasks/upgrade.yml:4-26`); `KOLLA_OSM` online migrations (nova, placement, cinder, rolling ironic). Nova `bootstrap_upgrade` re-runs its deploy db-sync container, minus DB creation and cell0 mapping ([Kolla images §4](kolla-images.md#4-one-shot-containers-what-the-environment-variables-run)) | yes (some roles) | only if absent → run `pull` first | Nova reload plays and the separate `KOLLA_OSM` online-migration containers are active only here. `kolla_serial` passed from `ANSIBLE_SERIAL` (`tools/kolla-ansible:462`). Placement's bootstrap container also runs `placement-manage db online_data_migrations` on every deploy/reconfigure (kolla `docker/placement/placement-api/extend_start.sh:5-9`); so does Ironic's with `ironic_enable_rolling_upgrade: no` (`roles/ironic/tasks/bootstrap_service.yml:16`, kolla `docker/ironic/ironic-api/extend_start.sh:5-9`) |
| `deploy-containers` | **no** | yes (incl. drift of the files listed in `config_files`; not `command`/`permissions` changes inside `config.json`, see below) | yes | no | no | only if absent | `tasks/deploy-containers.yml` = `check-containers.yml` (e.g. `roles/nova-cell/tasks/deploy-containers.yml:2`). Loadbalancer includes skipped (`site.yml:350-352`) |
| `genconfig` (`config`) | yes | no | **all container restarts skipped** (`when: kolla_action != "config"`; the unguarded handlers are waits, checks and bootstrap steps chained from guarded handlers, plus swift's no-op `debug` handler; the Ussuri exception, the nova-hyperv role, no longer exists, [Pre-execution checklist](../operations/pre-execution-checklist.md)) | no | no | no | `tools/kolla-ansible:494-496`. The Ussuri fluentd label check, which pulled the fluentd image, is gone from `roles/common/tasks/config.yml`. With `octavia_auto_configure`, octavia's config tasks query the cloud through `kolla_toolbox` (`roles/octavia/tasks/config.yml:2-3`) |
| `pull` | no | no | no | no | no | **yes**, every enabled container mapped to the host, plus `common` (in its own play) | `service-images-pull` (`roles/service-images-pull/tasks/main.yml:2-16`) |
| `stop` | no | no | no | no | no | no | `stop_container` for every enabled container on the host, honouring `skip_stop_containers` (`roles/service-stop/tasks/main.yml:2-12`) |
| `precheck` | no | no | no | no | no | no | `prechecks` role + each role's `precheck.yml` (port checks, group validation) |
| `check` | no | no | no | no | no | no | `kolla-ansible check` (`tools/kolla-ansible:387-390`) runs `site.yml` with `kolla_action=check`: each role's `check.yml`, empty for most roles; Barbican, Cinder, Glance and Keystone run a smoke test through `kolla_toolbox` only when `kolla_enable_sanity_<service>` is true (default `no`, `group_vars/all.yml:56-61`) |

The combination **`genconfig` → (review the diff) → `deploy-containers --limit <batch>`** is the only built-in way to
separate "write the config" from "apply it", and to apply in controlled batches. It works because `compare_container`
detects drift in the files listed in each `config.json`'s `config_files` (content, mode, owner) through
`kolla_set_configs --check` [CODE `ansible/library/kolla_docker.py:354-360`,
`ansible/library/kolla_docker.py:627-662`, kolla `docker/base/set_configs.py:162-193,215-237,403-406`].

Changes confined to `config.json` itself (`command`, `permissions`; e.g. every memcached setting,
`roles/memcached/templates/memcached.json.j2:2-3`) are NOT detected. `deploy-containers` therefore does not apply them
after `genconfig`, and a later `deploy`/`reconfigure` does not either: the config tasks that notify the restart, the
`config.json` template task included (memcached's only one, `roles/memcached/tasks/config.yml:13-26`), are then
unchanged. Such changes take effect only at the next restart for another reason.

An `optional` file that newly appears, and whose destination does not exist in the container yet, makes the check exit 2
and the task fail, as in Ussuri, unless an entry listed before it already differs (then exit 1 and a restart that
copies the file): `_cmp_file` exempts optional entries from the missing-destination test and then opens the missing
file [CODE kolla `docker/base/set_configs.py:162-169,215-237,426-428`, `ansible/library/kolla_docker.py:650-662`].
See
[Write config first, apply in controlled batches
§2](../operations/controlled-batches.md#2-separate-write-config-from-apply-recommended-pattern) and [Kolla images
§3](kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes).

---

## 5. Batching (`serial`) and its interaction with order

```mermaid
gantt
  dateFormat X
  axisFormat %s
  title Play execution with kolla_serial=2 (illustrative, 4 computes)
  section nova-cell play
  batch 1 (compute001-002) config→check→flush→discover :a1, 0, 30s
  batch 2 (compute003-004) config→check→flush→discover :a2, after a1, 30s
  section openvswitch play
  batch 1 :b1, after a2, 15s
  batch 2 :b2, after b1, 15s
```

The bar lengths are illustrative only; no duration is known from the code.

- **A batch runs the complete play before the next batch starts.** That includes handler restarts and the compute
  discovery. Batches therefore bound the number of simultaneous restarts *per play*, but **each play is still
  traversed batch by batch for the whole fleet before the next play starts**. The neutron agents on compute001 are
  restarted only after *all* computes have finished the nova-cell and openvswitch plays.
- **`run_once` tasks run once per batch** ([Tags §2.5](../risk/tags.md#25-run_once-with-serial-code)). Examples: DB
  sync, Keystone registration, compute discovery (`wait_discover_computes.yml` runs for `all_computes_in_batch[0]`).
- **MariaDB and RabbitMQ are not batched by `kolla_serial`.** Their plays have no `serial` key and run all hosts in
  one batch (`site.yml:409-417,474-513`). Their handlers restart in waves instead: MariaDB members by index modulo 4,
  so with three nodes one node per wave (`roles/mariadb/handlers/main.yml:51-78`); RabbitMQ the first node, then the
  others one at a time (`roles/rabbitmq/handlers/main.yml:6-26`). No RabbitMQ node is drained or put into
  maintenance mode before its restart: `restart_services.yml` only recreates or restarts the container and waits
  (`roles/rabbitmq/tasks/restart_services.yml:2-22`)
  ([fact sheet B](../reference/factsheets/b-mariadb-rabbitmq-keystone.md)).
  cyborg is not batched by `kolla_serial` either: its play reads `serial` instead.
- **How `kolla_serial` is set depends on the action.** For `reconfigure` and `upgrade` the wrapper sets it from
  `ANSIBLE_SERIAL` (`tools/kolla-ansible:248,462,471`), after your own `-e` (`tools/kolla-ansible:318-320`), so use
  the environment variable. For `deploy` the wrapper does not set it (`tools/kolla-ansible:430-432`): pass
  `-e kolla_serial=N` yourself.

---

## 6. Initial deployment vs reconfiguration: what actually differs

| Aspect | Initial `deploy` (empty hosts) | `reconfigure` on a running cloud |
|---|---|---|
| Containers | All `create+start`: the container check finds no container, and the restart handler then creates and starts it through the Docker API, with the restart policy `unless-stopped` from `docker_common_options` [CODE `ansible/library/kolla_docker.py:354-360,826-836,889-898,913-929`, `group_vars/all.yml:122,148-156`]. Exception: on the bootstrap host (`groups[mariadb_shard_group][0]`), mariadb runs first as the one-shot `bootstrap_mariadb`, then a handler starts it with `--wsrep-new-cluster` and waits for its port and WSREP sync, and the handler "Ensure MariaDB is running normally on bootstrap host" includes `restart_services.yml`, which runs `recreate_or_restart_container` on it (`roles/mariadb/tasks/bootstrap.yml:4-7`, `bootstrap_cluster.yml:2-27`, `roles/mariadb/handlers/main.yml:2-50,80-82`, `tasks/restart_services.yml:2-13`). [NOT AVAILABLE] Container counts, which depend on the inventory and the enable flags | Restart (config) or recreate (image or params) **only if** drift is detected; otherwise none [CODE `ansible/library/kolla_docker.py:354-360,889-911`] |
| One-shot containers | DB bootstrap for every service, MariaDB and RabbitMQ bootstrap, fernet key generation, cell creation | DB sync containers **still run** for keystone, glance, cinder, placement, nova (API and cell DB sync, plus map_cell0 and list_cells ×2), neutron, heat, plus barbican, octavia and others [CODE: in these roles `reconfigure.yml` imports `deploy.yml` and the bootstrap containers have no `kolla_action` guard, e.g. `roles/keystone/tasks/bootstrap_service.yml:32-49`; nova: `nova.yml:45-51,81-87`, `roles/nova/tasks/map_cell0.yml:2-23`, `list_cells` from `roles/nova-cell/tasks/create_cells.yml:2` and `discover_computes.yml:5`; neutron: `roles/neutron/tasks/bootstrap_service.yml:2-21`]. MariaDB/RabbitMQ bootstrap and the keystone Fernet bootstrap (`when: groups['keystone_fernet_running'] is not defined`, `roles/keystone/tasks/bootstrap_service.yml:51-75`) are not re-run |
| Handler order effects | Every handler fires | Only notified handlers fire, but loop-notify widens them to all containers of the role on that host ([Tags §2.4](../risk/tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code)) |
| Neutron DB sync (`bootstrap_neutron`) | runs | **runs too** in Xena (no condition on `kolla_action` or `neutron_enable_rolling_upgrade`, `roles/neutron/tasks/bootstrap_service.yml:2-21`). The DB/user/grant tasks run as well |
| Nova cell | `create_cell` | `update_cell` only if the transport URL or DB URL changed (`roles/nova-cell/tasks/create_cells.yml:31-55`) |
| Fernet keys | generated | **re-distributed** from the first running keystone_fernet node to the others ([fact sheet B §3.6](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#36-fernet-key-lifecycle-fact-unless-marked), task flow in [§3.3](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#33-task-flow-per-kolla_action)) |
| MariaDB | Galera bootstrap on the first host of the shard | cluster lookup; if config changed, restart waves by member index modulo 4 (`roles/mariadb/handlers/main.yml:51-64`) |
| Duration drivers | image pulls, first container starts | per-task SSH overhead across all hosts, `compare_container` exec per container (see [Compute scaling](compute-scaling-and-performance.md)). [NOT AVAILABLE] Any duration |

---

## 7. Dependencies introduced by handlers

Handlers create ordering that is not visible in task files:

1. **Within a role, restart order = handler definition order, not notification order.**
   - nova-cell restarts `nova_ssh` → `nova_libvirt` (→ libvirt ready check, SASL user) → `nova_compute`
     (`roles/nova-cell/handlers/main.yml:74-143`).
   - openvswitch restarts `openvswitch_db` → waits → `openvswitch_vswitchd`
     (`roles/openvswitch/handlers/main.yml:2-29`).
   - [CODE] ansible-core 2.11.12 walks the play's handler blocks in definition order and runs each handler that has
     notified hosts (`lib/ansible/plugins/strategy/__init__.py:978-994`).
2. **Handlers of a play run on all notified hosts in parallel** (ansible-core 2.11.12 queues one handler on every
   notified host, then waits for all results, `lib/ansible/plugins/strategy/__init__.py:1025-1041`). With `serial: 0`, every
   compute restarts `nova_compute` (and, through loop-notify, `nova_libvirt` and `nova_ssh`) in the same step.
3. **Handler chains:**
   - Restart nova-libvirt → Checking libvirt container is ready → Create libvirt SASL user (with `libvirt_enable_sasl`,
     `roles/nova-cell/handlers/main.yml:96,116`).
   - Restart openvswitch-db → Waiting for openvswitch_db.
   - Restart kolla-toolbox → Initializing toolbox (`roles/common/handlers/main.yml:34-37`).
   - Restart haproxy / keepalived container → handlers that `listen` to these names: check the API interface
     addresses, group the hosts by whether they hold the VIP, restart the backup hosts' HAProxy (and stop then start
     their keepalived), then the master's, then wait for the VIP (`roles/loadbalancer/handlers/main.yml:9-182`).
   - MariaDB and RabbitMQ: restart handlers include `restart_services.yml` in waves (item 5).
4. **Handlers can cross roles.** `haproxy-config` (imported by every service's
   `loadbalancer.yml`) notifies the loadbalancer role's `Restart haproxy container`
   (`roles/haproxy-config/tasks/main.yml:22-23`). This is why the loadbalancer play includes the loadbalancer role
   even for `-t <svc>`.
5. **The MariaDB restart is a sequence of handler waves, not of plays.** The handlers "Restart MariaDB on existing
   cluster members" and "Start MariaDB on new nodes" loop over 0..3 and include `restart_services.yml` (restart, port
   wait, WSREP sync wait) for the hosts whose index in the `port_alive_True` or `port_alive_False` group modulo 4
   equals the item (`roles/mariadb/handlers/main.yml:51-78`, `roles/mariadb/tasks/restart_services.yml:2-46`). Each
   distinct include (one per item) runs to completion before the next (ansible-core 2.11.12
   `lib/ansible/plugins/strategy/__init__.py:1050-1074`); the waves follow the order in which the hosts' loop results
   are collected. The `mariadb.yml` restart plays with `serial: "33%"` arrive only in 2023.1
   ([fact sheet B §1.5][sheet-b-15]).

## Related

- [Component dependencies](../components/dependencies.md) (runtime dependencies)
- [Tags §2.5](../risk/tags.md#25-run_once-with-serial-code) (`run_once` with `serial`)
- [Nova deep dive](../components/nova-deep-dive.md) (the nova plays)
- [Write config first, apply in controlled batches
  §2](../operations/controlled-batches.md#2-separate-write-config-from-apply-recommended-pattern) (`genconfig` then
  `deploy-containers`)
- [Glossary](../reference/glossary.md) (glossary)

[sheet-b-15]: ../reference/factsheets/b-mariadb-rabbitmq-keystone.md#15-handlers-ansiblerolesmariadbhandlersmainyml-in-definition-order
