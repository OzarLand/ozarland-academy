---
title: Component dependencies
description: What depends on what in Kolla-Ansible 2026.2, in four kinds of dependency, from the shared substrate and infrastructure to compute hosts and deployment order.
tags: [dependencies, haproxy, keepalived, proxysql, mariadb, rabbitmq, memcached, etcd, valkey, keystone, nova, neutron, openvswitch, ovn, chrony, iscsi, fluentd, kolla-toolbox]
remember:
  - "The database and etcd are reached through the internal VIP, the database through ProxySQL, the only internal database load balancer in 2026.2; RabbitMQ and memcached hosts are listed one by one in the configs of the services that use them (24 roles loop over <code>groups['memcached']</code>). <span class=\"ev ev-code\">CODE</span>"
  - "Adding or removing a RabbitMQ node changes the config of every messaging service, including <code>nova-compute</code> and the neutron agents on every compute; in 2026.1 the same configs always carry the quorum-queue settings. <span class=\"ev ev-code\">CODE</span>"
  - "A compute host's configuration depends on global state, not only on the host itself: that is why changes that look small trigger fleet-wide restarts. <span class=\"ev ev-code\">CODE</span>"
  - "HAProxy and ProxySQL are restarted, never reloaded: on the backup hosts first, then on the host that holds the VIP. <span class=\"ev ev-code\">CODE</span>"
  - "Nova is deployed after Open vSwitch and OVN but before Neutron, and nothing enforces a dependency when you use tags. <span class=\"ev ev-code\">CODE</span>"
quiz:
  - q: "How do OpenStack services reach RabbitMQ in 2026.1?"
    options: ["Through the internal VIP and HAProxy, like the database", "Every host of <code>groups['rabbitmq']</code> is listed directly in their configs"]
    answer: 1
    explain: "<code>rpc_transport_url</code> / <code>notify_transport_url</code> loop over every host of <code>groups['rabbitmq']</code>; clients use their own failover, not the VIP. Adding or removing a RabbitMQ node changes the config of every messaging service, including <code>nova-compute</code> and the neutron agents on every compute."
    see: "1-the-shared-substrate-what-every-openstack-service-uses"
  - q: "Which coordination backend does Cinder use in 2026.1 when Valkey and etcd are both enabled?"
    options: ["etcd, through the internal VIP", "Valkey, with every Valkey host listed"]
    answer: 1
    explain: "<code>cinder_coordination_backend</code> picks Valkey first, then etcd; Redis is gone in 2026.1. Valkey lists every host of its group in the connection string; etcd is reached through <code>kolla_internal_fqdn</code>."
    see: "1-the-shared-substrate-what-every-openstack-service-uses"
  - q: "How are HAProxy and ProxySQL restarted when their configuration changes?"
    options: ["Restarted, never reloaded: on the backup hosts first, then on the host that holds the VIP", "Reloaded in place on all loadbalancer hosts at once"]
    answer: 0
    explain: "The loadbalancer handlers stop and start HAProxy and ProxySQL on the backup hosts first, then on the host that holds the VIP; they are never reloaded."
    see: "1-the-shared-substrate-what-every-openstack-service-uses"
  - q: "Which statement about the deployment order in <code>site.yml</code> is true?"
    options: ["Neutron is deployed before Nova, so the OVS agent exists when nova-compute starts", "Placement is deployed after Nova", "Nova is deployed after Open vSwitch and OVN but before Neutron"]
    answer: 2
    explain: "Open vSwitch and OVN come before <code>nova.yml</code>, Neutron after it <span class=\"ev ev-code\">CODE</span>: on a first deploy nova-compute starts before the OVS agent exists. Glance, Cinder and Placement are deployed before Nova."
    see: "6-deployment-order-vs-runtime-dependency"
---

# Component dependencies

This page maps **what depends on what**, and keeps four kinds of dependency apart:

| Kind | Question it answers | Where it lives in the code |
|---|---|---|
| **Installation (deploy-time) dependency** | What must already run for the *role* to succeed? | `kolla_toolbox` calls to MariaDB, Keystone and RabbitMQ in `bootstrap.yml`/`register.yml`, bootstrap containers, `delegate_to` targets |
| **Configuration dependency** | Whose hosts, addresses, flags or passwords end up in *my* config files? | `templates/*.j2`, `group_vars/all/*.yml` (e.g. `rpc_transport_url`) |
| **Runtime dependency** | What must be reachable for the *service* to work? | The same templates (URLs, connections); upstream OpenStack behaviour |
| **Operational dependency** | Which Kolla action on X changes or restarts Y? | Handlers, the container check, global `enable_*` flags, the `logs`, `kolla_toolbox`, `cron` and `fluentd` plays, the loadbalancer play (see [Operations](../operations/index.md)) |

Kolla-Ansible **never declares inter-service dependencies** explicitly. As before, no role under `ansible/roles/` has a
`meta` directory, and the four plays that replace the 2025.1 `common` role (`logs`, `kolla_toolbox`, `cron`,
`fluentd`) come first (`site.yml:84-140`) [CODE]. Every dependency below is implicit: play
order in `site.yml`, a variable, a template, or a `delegate_to`.

> [!NOTE]
> **Key answers**
>
> - **The database and etcd are reached through the internal VIP; RabbitMQ and memcached hosts are listed one by one in
>   the configs of the services that use them.** Adding or removing a RabbitMQ node therefore changes the config of
>   every messaging service, including `nova-compute` and the neutron agents on every compute; 24 roles loop over the
>   memcached group (26 in 2025.1, not counting Telegraf; Venus and Zun are gone) [CODE] ([§1](#1-the-shared-substrate-what-every-openstack-service-uses)).
> - **Since 2026.1:** ProxySQL is the only internal database load balancer: the HAProxy path for MariaDB is gone
>   ([MariaDB](mariadb.md)); Redis is gone, so Valkey is the only Octavia jobboard backend and Valkey or etcd the
>   coordination backends; Cinder volume and backup move to the controllers in the example inventory
>   ([Cinder](cinder.md)); the neutron agent wrappers are on by default ([Neutron](neutron.md)); Open vSwitch and OVN
>   are deployed before Nova [CODE].
> - **Since 2025.1:** ProxySQL became the default database load balancer; the queue settings
>   (quorum and transient quorum queues, `use_queue_manager`) are always rendered ([F17](../reference/findings.md#f17));
>   Valkey became an optional backend; Swift is removed ([Swift](swift.md)); `ovn-controller` and the metadata agents talk to SB relays by
>   default [CODE] ([§1](#1-the-shared-substrate-what-every-openstack-service-uses), [§2](#2-infrastructure-components),
>   [§3](#3-control-plane-services)).
> - **A compute host's configuration depends on global state** (enabled services, the membership of the RabbitMQ and
>   memcached groups, the internal VIP, service passwords), not only on the compute host itself. That is why changes
>   that look small trigger fleet-wide restarts [CODE] ([§5](#5-compute-node-dependency-summary)).
> - **What lands on a compute host**, container by container, with the global config source of each
>   ([§5](#5-compute-node-dependency-summary)).
> - **Per-service dependencies:** control-plane services with their use of the DB, RabbitMQ, memcached and Keystone and
>   their deploy-time actions ([§3](#3-control-plane-services)); infrastructure components
>   ([§2](#2-infrastructure-components)); networking containers and their placement
>   ([§4](#4-networking-components-ml2ovs-default-ml2ovn-optional)).
> - **L3 agent:** with `enable_neutron_agent_ha: yes` and `neutron_agents_wrappers: "no"` (the default is `"yes"` in
>   2026.1), the L3 agent wrapper runs `neutron-netns-cleanup --force --agent-type l3` before the agent starts, on every restart or recreate of
>   `neutron_l3_agent` on that host [CODE]; what that command deletes, and the DHCP and router outage per agent
>   restart, are [NOT AVAILABLE] ([§4](#4-networking-components-ml2ovs-default-ml2ovn-optional)).
> - **Deployment order mostly respects runtime dependencies, with caveats:** Nova is deployed after Open vSwitch and
>   OVN but before Neutron, and nothing enforces a dependency when you use tags [CODE]
>   ([§6](#6-deployment-order-vs-runtime-dependency)).

A compact card per service (role, play, tags, task flow, templates, handlers, key variables, node types) is in
[Components](index.md). Per-role detail with line references is in the fact sheets
([A](../reference/factsheets/a-infra-lb-ovn.md), [B](../reference/factsheets/b-mariadb-rabbitmq-keystone.md),
[C](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md),
[D](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md),
[E](../reference/factsheets/e-host-bootstrap-ops-playbooks.md)). Nova is covered in depth in [Nova deep
dive](nova-deep-dive.md).

---

## 1. The shared substrate: what every OpenStack service uses

| Shared component | How services reach it | Evidence | Consequence |
|---|---|---|---|
| **MariaDB / Galera** | `database_address: "{{ kolla_internal_fqdn }}"`, i.e. through the **internal VIP**. **Since 2026.1:** the load balancer behind the VIP is **ProxySQL only** (`enable_proxysql: "{{ enable_mariadb }}"`, `group_vars/all/proxysql.yml:2`; `mariadb_loadbalancer: proxysql`, `group_vars/all/mariadb.yml:41`); the MariaDB role defines no HAProxy frontend for its own Galera cluster any more, only `mariadb_external_lb`, for a database that Kolla-Ansible does not deploy (`enable_external_mariadb_load_balancer`, `roles/mariadb/defaults/main.yml:11-23`) | `ansible/group_vars/all/common.yml:183,361` | Every DB connection depends on keepalived and ProxySQL as well as on Galera. With `enable_proxysql: "no"`, nothing in Kolla-Ansible serves the database port of `database_address` on the VIP [CODE reasoning]. A cloud that ran the HAProxy path in 2025.1 must move to ProxySQL with its upgrade ([MariaDB](mariadb.md), [fact sheet B §1](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#1-mariadb-ansiblerolesmariadb)) |
| **RabbitMQ** | `rpc_transport_url` / `notify_transport_url` loop over **every host** of `groups['rabbitmq']` (`om_rpc_group`, `om_notify_group`). Clients use their own failover, **not** the VIP | `ansible/group_vars/all/common.yml:270,274-277,283,287-290`; nova-cell builds its own URLs from the same group by default (`roles/nova-cell/defaults/main.yml:252,261,267-282`) | Adding or removing a RabbitMQ node changes the config of every messaging service, including `nova-compute` and the neutron agents on **every compute** ([Change control-plane membership §2](../operations/change-control-plane-membership.md#2-change-control-plane-membership-add-or-remove-a-controller)). **Since 2025.1:** `use_queue_manager`, `rabbit_quorum_queue = true` and `rabbit_transient_quorum_queue = true` are always rendered, with no variable to turn them off, and stream fanout follows `om_enable_rabbitmq_stream_fanout` (default `true`, `group_vars/all/common.yml:298`) (e.g. `roles/nova-cell/templates/nova.conf.j2:212-227`) ([F17](../reference/findings.md#f17)) |
| **Memcached** | Templates loop `{% for host in groups['memcached'] %}` for `keystone_authtoken` / `[cache]` | e.g. `roles/ceilometer/templates/ceilometer.conf.j2:45`; the templates of **24 roles** contain this loop (26 in 2025.1, plus Telegraf, which only tested whether the host itself was in the group; Telegraf, Venus and Zun are gone in 2026.1) | Membership change = config change in 24 services ([Memcached](memcached.md)). [NOT AVAILABLE] Whether a memcached restart empties the token caches and the Horizon sessions kept there ([fact sheet A §3.8](../reference/factsheets/a-infra-lb-ovn.md#38-operationally-notable), [Kolla images §6](../concepts/kolla-images.md#6-day-2-consequences)) |
| **Keystone** | `auth_url` → internal VIP endpoint (`keystone_internal_url`, `group_vars/all/keystone.yml:11`); `www_authenticate_uri` is now the **public** URL in most services ([Keystone](keystone.md)); `service-ks-register` at deploy time | `roles/service-ks-register/tasks/main.yml` (27 roles use it; 30 in 2025.1) | Hard deploy-time dependency: registration runs `run_once` (`roles/service-ks-register/tasks/main.yml:4-10`). **Since 2026.1:** it authenticates with `cloud: "{{ openstack_auth_cloud }}"` (`roles/service-ks-register/tasks/main.yml:16`), the `kolla-admin-internal` entry of the toolbox `clouds.yaml`, whose `auth_url` is `keystone_internal_url` (`group_vars/all/common.yml:303`, `roles/kolla_toolbox/templates/clouds.yaml.j2:23-29`); `openstack_auth` now holds only the password (`group_vars/all/common.yml:300-301`). Runtime: the services' `[keystone_authtoken]` sections point keystonemiddleware at Keystone, with memcached as token cache (e.g. `roles/nova/templates/nova.conf.j2:112-127`); [NOT AVAILABLE] whether API requests fail while Keystone is down |
| **etcd** (optional, `enable_etcd: "no"`, `group_vars/all/etcd.yml:2`) | Through the **internal VIP**: `backend_url = etcd3+…://{{ kolla_internal_fqdn }}:{{ etcd_client_port }}`; the etcd role defines an internal HAProxy frontend | `roles/cinder/templates/cinder.conf.j2:277-286`, `roles/masakari/templates/masakari.conf.j2:86-92`; frontend `roles/etcd/defaults/main.yml:12-21`. **Since 2026.1:** the coordination backend is Valkey first, then etcd; Redis is gone (`cinder_coordination_backend`, `group_vars/all/cinder.yml:84`; masakari `group_vars/all/masakari.yml:13`). `ironic_coordination_backend` is still defined (`group_vars/all/ironic.yml:12`), but no template reads it, since ironic-inspector is gone | etcd membership is **not** embedded in service configs: outside the etcd role, only Prometheus's config loops over `groups["etcd"]` (`roles/prometheus/templates/prometheus.yml.j2:236`). Valkey, when chosen, lists **every host** of its group in the connection string (`group_vars/all/valkey.yml:4-10`). The etcd play has no `serial` (`site.yml:524-534`), and its handlers restart non-leaders in `% 4` waves, then the leader (`roles/etcd/handlers/main.yml:38-62`); on upgrade the order across hosts is [NOT AVAILABLE] (`roles/etcd/handlers/main.yml:26-34`) ([Change control-plane membership](../operations/change-control-plane-membership.md)) |
| **HAProxy, ProxySQL + keepalived** | Every internal/admin/public endpoint and the DB address resolve to the VIPs | `roles/*/defaults/main.yml` `haproxy:` dicts → each role's `tasks/loadbalancer.yml` → `roles/loadbalancer-config` → `roles/haproxy-config`, and `roles/proxysql-config` with `enable_proxysql` (`roles/loadbalancer-config/tasks/main.yml:1-10`) | A single point of *path* failure for APIs, DB and etcd. HAProxy and ProxySQL are **restarted, never reloaded**: the handlers stop and start them on the backup hosts first, then on the host that holds the VIP (`roles/loadbalancer/handlers/main.yml:36-180,181-332`) ([fact sheet A §1.8](../reference/factsheets/a-infra-lb-ovn.md#18-operationally-notable-behaviour)). **Since 2025.1:** `-t <service>` renders the service's HAProxy file but no longer restarts HAProxy ([F18](../reference/findings.md#f18)). A `Restart haproxy-ssh container` handler (`:333-347`) serves the `haproxy_ssh` container, enabled only with `enable_letsencrypt` (`roles/loadbalancer/defaults/main.yml:29-36`) ([HAProxy and keepalived](haproxy-keepalived.md)) |
| **fluentd / cron / kolla_toolbox** (the 2025.1 `common` role) | **Since 2026.1:** four roles and plays (`logs`, `kolla_toolbox`, `cron`, `fluentd`) on the hosts of the groups `kolla_logs`, `kolla_toolbox`, `cron` and `fluentd` (children of `common`: control, network, compute, storage, monitoring) | `roles/fluentd/defaults/main.yml:5`, `roles/kolla_toolbox/defaults/main.yml:5`, `roles/cron/defaults/main.yml:5`; `site.yml:84-140`; `inventory/multinode:49-54`, `:183-193` | `kolla_toolbox` is a **deploy-time** dependency of every role that touches MySQL, Keystone, RabbitMQ or the OVS database (`kolla_toolbox` module needs it running). fluentd is runtime-optional (logging only) ([Common](common.md)) |

```mermaid
flowchart LR
  subgraph Substrate["Shared substrate (runtime)"]
    VIP["keepalived VIP"] --> LB["ProxySQL<br/>for the database"]
    VIP --> HAP["HAProxy (APIs)"]
    LB --> DB[("MariaDB/Galera")]
    HAP -.optional.-> ETCD[("etcd<br/>(if enable_etcd)")]
    MQ[["RabbitMQ cluster<br/>(direct, all nodes listed)"]]
    MC[("Memcached<br/>(direct, all nodes listed)")]
  end
  KS["Keystone API"] -->|SQL via VIP| LB
  KS -->|token cache| MC
  SVC["Any OpenStack API / agent"] -->|SQL via VIP| LB
  SVC -->|RPC + notifications| MQ
  SVC -->|keystonemiddleware cache| MC
  SVC -->|token validation, via VIP| HAP
  HAP -->|"/v3"| KS
```

---

## 2. Infrastructure components

| Component | Role / play | Hosts (example inventory) | Deploy-time needs | Runtime needs | Who depends on it |
|---|---|---|---|---|---|
| **Keepalived** | `loadbalancer` role, `site.yml:147-163` | `loadbalancer` → `network` (`inventory/multinode:74-75`) | `ip_vs` module, sysctl `ip_nonlocal_bind`, set through the `sysctl` role (`roles/loadbalancer/tasks/config-host.yml:8-16`) | VRRP between loadbalancer hosts (multicast default, `roles/loadbalancer/defaults/main.yml:62`; router id 51, `group_vars/all/keepalived.yml:8`) | Everything addressed by VIP |
| **HAProxy** | `loadbalancer` role + 35 `loadbalancer.yml` includes (`site.yml:147-391`; 38 in 2025.1); **since 2025.1**, the play ends with a loadbalancer check-containers step (`site.yml:385-391`) | `loadbalancer` | facts of **all backend hosts** (backend lists use `hostvars[host].ansible_facts.hostname`, `roles/haproxy-config/templates/haproxy_single_service_split.cfg.j2:106`) | backends | All APIs and etcd; a database only with `enable_external_mariadb_load_balancer` |
| **ProxySQL** (the only internal database load balancer in 2026.2) | `loadbalancer` role, through `proxysql-config` (`roles/loadbalancer-config/tasks/main.yml:7-10`) | `loadbalancer` | `enable_proxysql` (default `enable_mariadb`, `group_vars/all/proxysql.yml:2`) | the MariaDB shards | Every service with a DB ([MariaDB](mariadb.md)) |
| **Let's Encrypt** | `letsencrypt` play, right after the loadbalancer play (`site.yml:406-417`) | `letsencrypt` → `loadbalancer` (`inventory/multinode:172-173`) | only if `enable_letsencrypt` (default `no`, `group_vars/all/letsencrypt.yml:2`) | – | HAProxy certificates (`haproxy_ssh`) |
| **MariaDB/Galera** | `mariadb` role, `mariadb.yml:3-17` (no `serial`; restarts in separate plays with `serial: "33%"`, `mariadb.yml:19-56`) | `mariadb` → `control` | `kolla_toolbox`; Galera bootstrap logic ([fact sheet B §1](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#1-mariadb-ansiblerolesmariadb)) | ProxySQL (**since 2026.1:** the HAProxy path and its clustercheck container are gone) | Every service with a DB |
| **RabbitMQ** | `rabbitmq` role, `ansible/rabbitmq.yml:3-29` (no `serial`; restarts with `serial: "33%"`, `ansible/rabbitmq.yml:31-51`; then a post-configuration play, `ansible/rabbitmq.yml:53-72`) | `rabbitmq` → `control` | erlang cookie, `/etc/hosts` (from `bootstrap-servers`, ansible-collection-kolla `roles/baremetal/tasks/main.yml:4`, role `etc_hosts`) | – | Every service with RPC/notifications ([RabbitMQ](rabbitmq.md)) |
| **Memcached** | `memcached` role, `site.yml:445-456` | `memcached` → `control` | – | – | Keystone, all keystonemiddleware users, Horizon sessions |
| **etcd** | `etcd` role, `site.yml:524-534` (no `serial`) | `etcd` → `control` (`inventory/multinode:62-63`) | only if `enable_etcd` | – | Cinder, Masakari, ironic-inspector coordination when chosen ([§1](#1-the-shared-substrate-what-every-openstack-service-uses)) |
| **Redis** | **removed in 2026.1**: no `redis` role, play or `enable_redis` (no `Apply role redis` in `site.yml`) | – | – | – | Coordination and the Octavia jobboard move to Valkey ([§3](#3-control-plane-services)); a deployed Redis is not stopped by any task found |
| **Valkey** (since 2025.1) | `valkey` role, `site.yml:432-444` | `valkey` → `control` (`inventory/multinode:166-167`) | only if `enable_valkey` (default `no`, `group_vars/all/valkey.yml:2`) | – | Preferred coordination backend and the only **Octavia jobboard** backend ([§3](#3-control-plane-services)) |
| **Fluentd** | `fluentd` play, `site.yml:127-140` (tag `fluentd` only) | `fluentd` → `common` (all node types) | **since 2025.1:** no image pull or label read in the config step any more ([Common](common.md)) | (optional) Elasticsearch or OpenSearch outputs (`roles/fluentd/tasks/config.yml:70-131`) | Logging only. HAProxy syslogs to fluentd UDP (`roles/loadbalancer/templates/haproxy/haproxy_main.cfg.j2:7`, `group_vars/all/fluentd.yml:6`) |
| **Open vSwitch** | `openvswitch` role, `site.yml:626-637` | `openvswitch` → `network`, `compute`, `manila-share` (`inventory/multinode:95-98`) | kernel module `openvswitch` (`roles/openvswitch/tasks/config-host.yml:2-7`); `neutron_bridge_name`/`neutron_external_interface` on network nodes (and computes if `computes_need_external_bridge`) | – | neutron-openvswitch-agent, OVN controller, DHCP/L3 agents |
| **OVN** (if `neutron_plugin_agent: ovn`) | `ovn-controller` role, `site.yml:652`, and `ovn-db` role, `site.yml:665` | `ovn-database` → `control`, with the NB, SB and, **since 2025.1**, SB relay groups under it; `ovn-controller` → `compute`, `network` (`inventory/multinode:577-601`) | OVS running (ovn-controller's setup creates `br-int` and writes OVS `external_ids` through the `openvswitch_bridge` and `openvswitch_db` modules in `kolla_toolbox`, `roles/ovn-controller/tasks/setup-ovs.yml:2-53`) | NB/SB DB cluster (Raft); **since 2025.1**, `ovn-remote` points at the SB relays by default (`enable_ovn_sb_db_relay`, `group_vars/all/ovn.yml:17,3`) | neutron-server (ML2/OVN), neutron-ovn-metadata-agent ([OVN](ovn.md)) |
| **Chrony** | **none**: no `roles/chrony`, no chrony play in `site.yml`, no `chrony` group in `inventory/multinode` ([Chrony](chrony.md)) | – (host NTP daemon, outside Kolla-Ansible) | `kolla-ansible prechecks` checks that a host NTP daemon is active and the clock synchronised (`roles/prechecks/tasks/timesync_checks.yml:1-9`) | the host's NTP daemon | [NOT AVAILABLE] in the code: which services need synchronised clocks |
| **iscsid / tgtd** | `iscsi` role, `site.yml:494-506` | `iscsid` → `compute`, `storage`, `ironic`; `tgtd` → `storage` (`inventory/multinode:311-317`) | only if `enable_iscsid` (cinder with the iSCSI backend, `group_vars/all/iscsi.yml:2`) | – | nova-compute (volume attach), cinder-volume (LVM) ([iSCSI](iscsi.md)) |

### 2.1 Infrastructure dependency graph (runtime)

```mermaid
flowchart TB
  KA["keepalived"] -->|VIP| HAP["HAProxy"]
  KA -->|VIP| PSQL["ProxySQL"]
  PSQL -->|"tcp 3306"| DB[("MariaDB/Galera")]
  HAP -->|HTTP| KS["Keystone"]
  HAP -.->|"2379 (if enabled)"| ETCD[("etcd")]
  KS --> MC[("Memcached")]
  KS -->|"SQL via VIP"| PSQL
  OVS["openvswitch_db + vswitchd"] --> OVSAG["neutron-openvswitch-agent"]
  OVS --> OVNC["ovn-controller"]
  OVNC --> RELAY[("OVN SB relays")]
  RELAY --> SB[("OVN SB DB")]
  NORTHD["ovn-northd"] --> NB[("OVN NB DB")] & SB
  FL["fluentd (all hosts)"] -.optional.-> ES[("Elasticsearch / OpenSearch")]
  TB["kolla_toolbox (all hosts)"] -.deploy-time only.-> PSQL & KS & MQ[["RabbitMQ"]]
```

---

## 3. Control-plane services

Legend: **DB** = MariaDB through the VIP (ProxySQL), **MQ** = RabbitMQ (all nodes listed), **MC** =
memcached, **KS** = Keystone. A ✔ means the role's config templates (`roles/<role>/templates/*.j2`) reference it
[CODE]. Every role below runs its deploy steps on `reconfigure` too: its `reconfigure.yml` imports `deploy.yml` (e.g.
`roles/keystone/tasks/reconfigure.yml:2-3`) [CODE]. What each bootstrap container runs inside the image is listed in
[Kolla images §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run).

| Service | DB | MQ | MC | KS | Other services referenced in config | Deploy-time actions | Notes (fact sheet) |
|---|---|---|---|---|---|---|---|
| **Keystone** | ✔ | ✔ (`roles/keystone/templates/keystone.conf.j2:4,53`) | ✔ | – | – | bootstrap container (db sync) **every deploy/reconfigure**, no condition (`roles/keystone/tasks/bootstrap_service.yml:34-52`); fernet keys pushed from the first host where `keystone_fernet` runs (`roles/keystone/tasks/distribute_fernet.yml:12-17`); admin bootstrap through `kolla_keystone_bootstrap` (`roles/keystone/tasks/register.yml:2-14`) | [B §3.6–3.10](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#36-fernet-key-lifecycle-fact-unless-marked), [Keystone](keystone.md) |
| **Glance** | ✔ | ✔ | ✔ | ✔ | Cinder (store, with a `[cinder]` section in 2026.1), Ceph, S3 (`glance_backend_s3`, default `no`, `group_vars/all/glance.yml:11`), Barbican; **the Swift store is removed in 2025.1, the VMware store in 2026.1** | db sync + `db_load_metadefs` on every deploy/reconfigure (kolla `kolla/docker/glance/glance-api/extend_start.sh:5-9`); toggles **global** MariaDB `log_bin_trust_function_creators` (`roles/glance/tasks/bootstrap_service.yml:2-13,40-51`) | [C §1](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#1-glance). With the file backend only `groups['glance-api'][0]` runs glance (`group_vars/all/glance.yml:17`) |
| **Placement** | ✔ | – | ✔ | ✔ | (Nova credentials in the migration helper, `roles/placement/templates/migrate-db.rc.j2:1-3`) | db sync **and online data migrations** on every deploy/reconfigure (one `KOLLA_BOOTSTRAP` container, kolla `kolla/docker/placement/placement-api/extend_start.sh:5-9`) | [C §2](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#2-placement). The placement templates have no `transport_url` |
| **Nova** | ✔ | ✔ | ✔ (API side only; nova-cell's `nova.conf` has no memcached list) | ✔ | Glance, Neutron, Placement, Cinder (now looked up as `block-storage`), Barbican, Ceph | API/cell0/cell DB sync on every deploy/reconfigure; cell create/update; host discovery | [Nova deep dive](nova-deep-dive.md) |
| **Neutron** | ✔ (server) | ✔ | ✔ | ✔ | Nova (notifications to Nova), Placement, OVN | DB, user and grants, and the `bootstrap_neutron` db sync container, on every deploy/reconfigure (`roles/neutron/tasks/bootstrap.yml:40-41`, `roles/neutron/tasks/bootstrap_service.yml:2-21`, no condition; the expand/contract path is only in `upgrade`, `roles/neutron/tasks/upgrade.yml:1-6`) | [§4](#4-networking-components-ml2ovs-default-ml2ovn-optional) below |
| **Cinder** | ✔ | ✔ | ✔ | ✔ | Glance, Nova (uses **nova** credentials), Barbican, Ceph; **the Swift backup driver is removed in 2025.1**; coordination through Valkey (all hosts listed) or etcd (internal VIP), in that order (`roles/cinder/templates/cinder.conf.j2:277-286`, `group_vars/all/cinder.yml:84`) | db sync on every deploy/reconfigure (`roles/cinder/tasks/deploy.yml:15-16`); **since 2025.1**, prechecks that can block a run; **in 2026.1**, `upgrade` deletes the `cinderv3` catalog entries ([Cinder](cinder.md)) | [C §3](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#3-cinder) |
| **Horizon** | only if `horizon_backend_database` (default `false`, `group_vars/all/horizon.yml:22`) | – | ✔ (sessions, or Valkey when `enable_valkey` in 2026.1, `roles/horizon/templates/_9998-kolla-settings.py.j2:18-54`) | ✔ | every enabled API (internal endpoint type, `_9998-kolla-settings.py.j2:160`) | no Keystone registration | [C §4](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#4-horizon); the Swift settings are gone in 2026.1 |
| **Heat** | ✔ | ✔ | ✔ | ✔ | every API used by templates (internal); instances need the **external** CFN endpoint | db sync on every deploy/reconfigure; heat domain admin setup only when `heat_user_domain` does not exist yet (kolla `kolla/docker/heat/heat-api/extend_start.sh:8-14`): a changed `heat_domain_admin_password` reaches `heat.conf` (`roles/heat/templates/heat.conf.j2:12`) but is never applied in Keystone | [C §5](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#5-heat) |
| **Barbican** | ✔ | ✔ | ✔ | ✔ | – | db sync on every deploy/reconfigure (`roles/barbican/tasks/deploy.yml:15-16`); `barbican_crypto_key` from `passwords.yml` | [D §1](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#1-barbican) |
| **Octavia** | ✔ (two databases: main and persistence, `roles/octavia/tasks/bootstrap.yml:2-76`; **since 2025.1**, `upgrade` no longer creates the persistence database) | ✔ | ✔ | ✔ | Nova, Neutron, Glance (amphora image, flavor, network, secgroup); **Valkey** for the jobboard (every host of `groups['valkey']`, `roles/octavia/templates/octavia.conf.j2:175-187`; Redis is gone in 2026.1) | db sync; with `octavia_auto_configure` (true when the `amphora` provider is listed, the default; `group_vars/all/octavia.yml:12`, `roles/octavia/defaults/main.yml:389`) `prepare.yml` creates the amphora flavor, keypair, security groups and management network, subnet and router (`roles/octavia/tasks/deploy.yml:5-7`, `roles/octavia/tasks/prepare.yml:2-169`); the amphora image stays manual. `enable_octavia_jobboard` is on whenever Octavia uses the amphora provider (`group_vars/all/octavia.yml:4`) and the precheck fails unless Valkey is enabled (`roles/octavia/tasks/precheck.yml:69-75`; default `no`, `group_vars/all/valkey.yml:2`) | [D §2](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#2-octavia) |
| **Swift** | **removed in 2025.1**: no role, play or image; a deployed Swift is not stopped or cleaned up | – | – | – | – | – | [Swift](swift.md), [D §3](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#3-swift) |
| **Manila** | ✔ | ✔ | ✔ | ✔ | Glance, Neutron, Nova, Cinder, Ceph (CephFS) | db sync; manila-share hosts also get the Open vSwitch agent with the generic backend (`roles/neutron/defaults/main.yml:70`) | [D §4](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#4-manila) |

### 3.1 Control-plane runtime graph

```mermaid
flowchart LR
  USER(("API clients<br/>Horizon")) --> HAP["HAProxy VIP"]
  HAP --> KS["Keystone"] & GL["Glance API"] & PL["Placement API"] & NA["Nova API"] & NS["Neutron server"] & CA["Cinder API"] & HA["Heat API/CFN"] & BA["Barbican API"] & OA["Octavia API"] & MA["Manila API"]
  NA -->|RPC| NSC["nova-scheduler"] --> PL
  NA --> NCOND["nova-conductor"]
  NS -->|"port events (os-server-external-events)"| NA
  NA -->|ports| NS
  NA -->|images| GL
  NA -->|volumes| CA
  CA -->|images| GL
  CA -.->|"nova creds: volume events"| NA
  GL -.->|store| CA
  HA -->|"orchestrates (internal endpoints)"| NA & NS & CA & GL
  OA -->|amphorae| NA & NS & GL
  OA -.->|"jobboard"| VK[("Valkey")]
  MA -->|share servers| NA & NS & CA
  NA & NS & CA & GL & PL & HA & BA & OA & MA -->|tokens| KS
```

The dotted edges are configuration couplings that are easy to overlook:

- **Cinder → Nova** with Nova's own credentials (`roles/cinder/templates/cinder.conf.j2:98-108`).
- **Glance → Cinder** as an image store. **Since 2025.1:** the Swift store is gone, with no check; **in 2026.1** the
  VMware store too, and `glance_default_backend` is the first Ceph entry, else `s3`, else `file`
  (`roles/glance/defaults/main.yml:221`): a cloud whose only store was VMware gets `file` on its first 2026.1 run
  ([Glance](glance.md), [fact sheet C §1](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#1-glance)).
- **Nova and Neutron → Placement** with the placement user (`roles/nova-cell/templates/nova.conf.j2:245-255`).
- **Octavia → Valkey**: the jobboard lists every host of the `valkey` group, and it is on by default with the
  amphora provider (`roles/octavia/templates/octavia.conf.j2:175-187`, `group_vars/all/octavia.yml:4`).

---

## 4. Networking components (ML2/OVS default, ML2/OVN optional)

**Since 2025.1:** the Linux Bridge agent is gone. **Since 2026.1:** the agent wrappers are on by default, and
`neutron-server` is split into new containers (`neutron_rpc_server`, `neutron_periodic_worker`, and with OVN
`neutron_ovn_maintenance_worker`), each with its own inventory group ([Neutron](neutron.md)).

| Container | Placement rule (`host_in_groups`) | Needs | Data-plane role |
|---|---|---|---|
| `openvswitch_db`, `openvswitch_vswitchd` | compute, manila-share (generic backend), dhcp/l3/metadata agent hosts (`roles/openvswitch/defaults/main.yml:2-35`) | kernel module, `/run/openvswitch` | **Forwards all VM traffic** |
| `neutron_openvswitch_agent` | compute, manila-share (generic), dhcp/l3/metadata hosts (`roles/neutron/defaults/main.yml:62-80`; with `enable_nova_fake` only the dhcp/l3/metadata hosts) | OVS, RabbitMQ, (neutron-server via RPC) | Programs OVS flows; [NOT AVAILABLE] whether and how it resyncs them after a restart ([Kolla images §5](../concepts/kolla-images.md#5-per-image-start-behaviour)) |
| `neutron_l3_agent` | `neutron-l3-agent`; **plus every compute** when `enable_neutron_dvr` (`roles/neutron/defaults/main.yml:100-124`) | OVS, `/run/netns` | Routers (namespaces, keepalived for HA routers) |
| `neutron_dhcp_agent` | `neutron-dhcp-agent` | OVS | dnsmasq per network |
| `neutron_metadata_agent` | `neutron-metadata-agent`; plus computes with DVR and ML2/OVS (`roles/neutron/defaults/main.yml:143-152`) | nova-api metadata via VIP (`nova_metadata`) | metadata proxy |
| `neutron_server` | `neutron-server` | DB, MQ, KS, Nova, Placement | control plane only |
| `ovn_controller` (OVN) | `ovn-controller` (compute + network; role `ovn-controller`) | OVS, SB DB through the SB relays by default | Programs OVS from SB DB |
| `neutron_ovn_metadata_agent` (OVN) | `neutron-ovn-metadata-agent` → compute, network (`inventory/multinode:269-271`; `roles/neutron/defaults/main.yml:162`) | OVS, SB DB | metadata per chassis |

```mermaid
flowchart TB
  subgraph Compute["Compute host (ML2/OVS)"]
    NC["nova_compute"] -->|"vif plug (os-vif → ovsdb)"| OVSDB[("openvswitch_db")]
    NL["nova_libvirt / qemu"] -->|tap devices| VS["openvswitch_vswitchd"]
    OA["neutron_openvswitch_agent"] -->|flows| VS
    OA --> OVSDB
    VS --- OVSDB
  end
  subgraph Network["Network host"]
    L3["neutron_l3_agent<br/>(router namespaces, keepalived)"] --> VS2["openvswitch_vswitchd"]
    DHCP["neutron_dhcp_agent (dnsmasq)"] --> VS2
    MD["neutron_metadata_agent"]
    OA2["neutron_openvswitch_agent"] --> VS2
  end
  subgraph Control["Controller"]
    NS["neutron_server"]
  end
  OA & OA2 & L3 & DHCP & MD -->|RPC| MQ[["RabbitMQ"]]
  NS --> MQ
  NS -->|"port bound/unbound events"| NAPI["nova-api"]
  NC -->|"port create/update"| NS
  MD -->|"proxy to nova metadata (VIP)"| NAPI
```

Runtime facts [CODE]:

- **The L3 agent wrapper runs a namespace cleanup on start.** With `enable_neutron_agent_ha: yes` (default `no`,
  `group_vars/all/neutron.yml:10`), its start wrapper runs `neutron-netns-cleanup --force --agent-type l3` *before* starting
  the agent, on every restart or recreate of `neutron_l3_agent` on such a host (the wrapper's comment: "Remove all l3
  related netns"). **Since 2025.1:** it does so only when `neutron_agents_wrappers` is off, which was the 2025.1
  default; **in 2026.1 the default is `"yes"`**, so the cleanup no longer runs unless the operator sets it to `"no"`
  (`roles/neutron/templates/neutron-l3-agent-wrapper.sh.j2:5-16`; `roles/neutron/defaults/main.yml:723`). [NOT
  AVAILABLE] What the command deletes: it is neutron code, which is not in these sources
  ([F12](../reference/findings.md#f12)); whether and when `neutron-l3-agent` rebuilds the namespaces ([Risk register
  R6](../risk/risk-register.md#r6)).
- **Agent containers share the host PID namespace by default in 2026.2.** With `neutron_agents_wrappers: "no"`, the
  2025.1 default, they have no `pid_mode`; with `"yes"`, the 2026.1 default, the DHCP, L3 and OVN metadata agents get
  `pid_mode: host` (`roles/neutron/defaults/main.yml:84-118`, `:156-170`, `:723`). Without wrappers, the processes they spawn (dnsmasq, keepalived, haproxy
  for metadata) live in the container's PID namespace. With `neutron_agents_wrappers: "yes"` the DHCP
  and L3 agents run those processes in child containers, with `pid_mode: host` and `cgroupns_mode: host`
  ([Neutron](neutron.md)). [NOT AVAILABLE] Whether, without wrappers, the spawned processes die with the container and
  are respawned by the agent on start. For the L3 agent, its wrapper starts `neutron-l3-agent` without `exec`, and
  dumb-init runs with `--single-child` (kolla `kolla/docker/base/Dockerfile.j2:312`;
  `roles/neutron/templates/neutron-l3-agent-wrapper.sh.j2:18-22`) [CODE]. [NOT AVAILABLE] Whether the SIGTERM of the
  stop then reaches only bash and not the agent, and so whether the agent gets a graceful shutdown: that depends on how
  dumb-init forwards signals, which these sources do not show ([Kolla images
  §2.6](../concepts/kolla-images.md#26-signals-and-pid-1),
  [§5.3](../concepts/kolla-images.md#53-neutron-l3-agent-the-wrapper)). [NOT AVAILABLE] The DHCP and router outage per
  agent restart.
- **The OVS bridge layout is set in a post-config step through `kolla_toolbox` modules.** On every deploy/reconfigure
  (`roles/openvswitch/tasks/deploy.yml:14-15`; `reconfigure.yml` imports `deploy.yml`), on network hosts (and computes
  with `computes_need_external_bridge`), the bridges are ensured by the `openvswitch_bridge` module
  (`fail_mode: standalone`) and their ports by `openvswitch_port`
  (`roles/openvswitch/tasks/post-config.yml:25-53`). The same file first sets `external_ids:system-id`,
  `external_ids:hostname` (the host's FQDN, `roles/openvswitch/defaults/main.yml:103`) and `other_config:hw-offload`;
  a change there notifies `Restart openvswitch-vswitchd container` (`roles/openvswitch/tasks/post-config.yml:3-23`)
  [CODE] ([Open vSwitch](openvswitch.md)).

---

## 5. Compute-node dependency summary

Everything that lands on a compute host in a default 2026.1 deployment (`enable_*` defaults in the per-service files
under `ansible/group_vars/all/`, placement from each role's `<role>_services`):

| Container | Role | Config source that is *global* (changes fleet-wide) |
|---|---|---|
| `fluentd`, `cron`, `kolla_toolbox` | fluentd, cron, kolla_toolbox (`common` in 2025.1) | `fluentd.conf` and the logrotate config built from **all** `enable_*` flags (`roles/fluentd/tasks/config.yml:70-131`, `roles/cron/tasks/config.yml:28`) |
| `chrony` | none | no chrony container or `chrony.conf`: there is no `roles/chrony` and no chrony play ([Chrony](chrony.md)); time sync is the host's NTP daemon |
| `iscsid` | iscsi (if cinder with the iSCSI backend, `group_vars/all/iscsi.yml:2`; on computes only with LVM in 22.2.0, [F28](../reference/findings.md#f28)) | – |
| `nova_libvirt`, `nova_ssh`, `nova_compute` | nova-cell | `nova.conf`: `transport_url` (all RabbitMQ hosts, `roles/nova-cell/templates/nova.conf.j2:53,204`), the queue settings (`roles/nova-cell/templates/nova.conf.j2:212-227`), `enable_ceilometer/watcher/cinder/osprofiler/barbican…` sections, Glance, Neutron and Placement endpoints, service passwords |
| `openvswitch_db`, `openvswitch_vswitchd` | openvswitch | – (bridge mappings only if `computes_need_external_bridge`) |
| `neutron_openvswitch_agent` | neutron | `neutron.conf` (all RabbitMQ hosts, memcached list, `roles/neutron/templates/neutron.conf.j2:98`) **and** `openvswitch_agent.ini` (merged from the role template, the operator's `openvswitch_agent.ini` and the per-host `<inventory_hostname>/openvswitch_agent.ini`; no `ml2_conf.ini` override, `roles/neutron/tasks/config.yml:149-161`) |

With OVN instead of ML2/OVS, `ovn_controller` and `neutron_ovn_metadata_agent` replace the OVS agent; their SB
connection points at the SB relays by default in 2026.2 ([fact sheet D
§5.14](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#514-cross-reference-ovn-controller-on-compute)).

Optional compute-side containers come from ceilometer, collectd, prometheus exporters, masakari and cyborg (telegraf,
zun and kuryr are gone in 2026.1; skydive and monasca have no role) ([fact sheet D
§5](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#50-summary-table-compute-side)). Several of
them embed host lists from other groups in their config: memcached (ceilometer, masakari, cyborg) and RabbitMQ
through the transport URLs (`grep` of `groups[...]` in `roles/<role>/templates`) [CODE]. No compute-side template lists the etcd hosts (see
[§1](#1-the-shared-substrate-what-every-openstack-service-uses)). The full list of templates that loop over groups is
in [Generated inventory §4](../reference/generated-inventory.md#4-templates-that-reference-inventory-groups).

**Rule of thumb [CODE]:** a compute host's configuration depends on *global* state (enabled services, the membership of
the RabbitMQ and memcached groups, the internal VIP, service passwords), not only on the compute host itself. That is
why changes that look small trigger fleet-wide restarts ([Compute
scaling](../concepts/compute-scaling-and-performance.md), [F6](../reference/findings.md#f6),
[Operations](../operations/index.md)). A container whose systemd unit 2024.1 code wrote and that no 2025.1 run replaced is still flagged at the first 2026.1
check ([F16](../reference/findings.md#f16)).

---

## 6. Deployment order vs runtime dependency

Deployment order is the play order in `site.yml` ([Execution flow](../concepts/deployment-execution-flow.md)). It mostly
respects runtime dependencies, with these caveats [CODE]:

| Observation | Evidence | Effect |
|---|---|---|
| HAProxy and ProxySQL are configured for **all** services before any of them exists | `site.yml:147-391` (the loadbalancer play, right after the `logs`, `kolla_toolbox`, `cron` and `fluentd` plays), then Let's Encrypt (`site.yml:406-417`) | The first deploy puts frontends in place for backends not yet started. Each backend server is health-checked (`check inter 2000 rise 2 fall 5`, `roles/haproxy-config/defaults/main.yml:14`); how HAProxy treats a backend that is not up yet is [NOT AVAILABLE] |
| MariaDB, Valkey, memcached, RabbitMQ and etcd come before Keystone. **Since 2026.2** MariaDB runs before the loadbalancer play, so the first deploy configures ProxySQL and HAProxy for a running cluster | `site.yml:144-145` (`mariadb.yml`), `:432` (valkey), `:445` (memcached), `:521-522` (`rabbitmq.yml`), `:524` (etcd), `:536` (keystone) | The substrate exists when the first service registers and syncs its DB |
| **Placement is deployed before Nova; Glance and Cinder too** | `site.yml:564-624` (glance `:564`, cinder `:593`, placement `:613`; `nova.yml` at `:682-683`) | Nova bootstrap can use Placement and Glance at once |
| **Nova is deployed after Open vSwitch and OVN but *before* Neutron** (since 2025.1; this page said "before Open vSwitch, OVN and Neutron" in the 2025.1 study, which the 2025.1 `site.yml` does not support) | `site.yml:682-683` (`nova.yml`) vs `site.yml:626-705` (openvswitch `:626`, ovn-controller `:652`, ovn-db `:665`, neutron `:685`); 2025.1 `site.yml:605-669` | On a first deploy `openvswitch_db` and `openvswitch_vswitchd` exist when nova-compute starts, but the OVS agent does not, and Kolla waits for the compute's registration in the nova-cell play, before the Neutron play runs (`roles/nova-cell/tasks/deploy.yml:31-50`, `roles/nova-cell/tasks/wait_discover_computes.yml:7-61`) ([F13](../reference/findings.md#f13)). [NOT AVAILABLE] Whether instances can be scheduled there before those plays finish ([Execution flow §2.4](../concepts/deployment-execution-flow.md#24-compute-node-deployment-what-one-compute-host-experiences)) |
| Heat, Horizon and Octavia come after Nova and Neutron | `site.yml:721-976` (heat `:721`, horizon `:736`, octavia `:962`) | – |
| Nothing enforces a dependency when you **use tags** | `--tags` filters plays | `-t nova` on a fresh cloud reaches Keystone registration (`service-ks-register`, against `keystone_internal_url`) with no Keystone deployed. On an existing cloud it assumes MariaDB, RabbitMQ and Keystone are healthy. With `-t octavia` and the 2026.1 defaults, the Octavia config lists the Valkey hosts whether or not Valkey was deployed |
| Bootstrap and registration tasks target `groups[...][0]` | e.g. `roles/nova-cell/tasks/bootstrap.yml:16,36`; `roles/keystone/tasks/bootstrap.yml:15,36` | The first host of a group is a hidden dependency: it must be reachable and have `kolla_toolbox` running |

## Related

- [Nova deep dive](nova-deep-dive.md) (Nova in depth)
- [Operations](../operations/index.md) (what these dependencies do to a Day-2 run)
- [Execution flow](../concepts/deployment-execution-flow.md) (deployment order)
- [Components](index.md) (service index)
- [2026.1 component dependencies](../../2026.1/components/dependencies/) (the previous release)
