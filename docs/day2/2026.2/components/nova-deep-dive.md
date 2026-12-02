---
title: Nova deep dive
description: "Nova in 2026.1 in depth: two roles, ten plays, the cell-mapping bug F32, per-cell database users, what restarts what, nova_libvirt, upgrade from 2025.1."
tags: [nova, libvirt, dependencies, one-shot, upgrade, quorum-queues, uwsgi, unknowns]
remember:
  - "Loop-notify is gone: a change of nova-compute's own files restarts <code>nova_compute</code> only; <code>nova_libvirt</code> and <code>nova_ssh</code> restart only when their own files, image or unit change. <span class=\"ev ev-code\">CODE</span>"
  - "In 2026.2 the cell mappings are never updated: <code>nova_cell_settings | bool</code> is always false, so <code>create_cell</code> runs on every deploy and <code>update_cell</code> never runs (F32). <span class=\"ev ev-code\">CODE</span>"
  - "The first 2026.2 run recreates the nova containers on every compute: new images, no <code>/etc/localtime</code> mount and a new <code>TZ</code> variable, on every OS family (F35). <span class=\"ev ev-code\">CODE</span>"
  - "Whether running VMs survive a <code>nova_libvirt</code> restart is not established by these sources. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
  - "<code>reconfigure</code> and <code>upgrade</code> cannot be batched in 2026.2; a batched Nova change is <code>deploy -e kolla_serial=N</code>, and a batched upgrade is not possible through the CLI. <span class=\"ev ev-code\">CODE</span>"
scenarios:
  - title: "Upgrading Nova on 40 computes"
    situation: "You are about to run <code>kolla-ansible upgrade</code> from 2025.1 to 2026.1 on a cloud with 40 computes. A colleague wants to pass <code>-e kolla_serial=5</code> so that the computes restart five at a time, and to skip <code>kolla-ansible pull</code> to save time."
    ask: "What would you do?"
    choices:
      - text: "Run <code>kolla-ansible pull</code> first, and plan the upgrade as one batch with a maintenance window."
        verdict: "best"
        why: "<code>upgrade</code> passes <code>kolla_serial=0</code> after your own <code>-e</code>, so the plays run on all hosts at once whatever you pass (F19). Every nova container gets a new image, so pulling first keeps the image download out of the restart window."
      - text: "Run <code>kolla-ansible pull</code> first, then <code>upgrade -e kolla_serial=5</code>."
        verdict: "risky"
        why: "Pulling first is right, but the extra variable is overridden: the 40 computes are still handled in one batch, which is not what the change plan says."
      - text: "Skip <code>pull</code> and run <code>upgrade -e kolla_serial=5</code>, as suggested."
        verdict: "avoid"
        why: "The batches do not happen, and each host downloads its images during the handler phase, which lengthens every restart window."
    see: "7-upgrade-path-specifics"
  - title: "An override for nova-compute only"
    situation: "You add a setting to <code>/etc/kolla/config/nova/nova-compute.conf</code> and plan <code>kolla-ansible reconfigure -t nova</code> during the day. A colleague worries that the run will also restart libvirt on every compute, as it did before 2025.1."
    ask: "What would you do?"
    choices:
      - text: "Check with <code>genconfig</code> that only nova-compute's <code>nova.conf</code> changes, then run it, knowing that <code>nova_compute</code> restarts on every compute at once."
        verdict: "best"
        why: "Since 2025.1 only the containers whose own files changed are restarted, so <code>nova_libvirt</code> and <code>nova_ssh</code> stay up. <code>reconfigure</code> cannot be batched, so every compute restarts <code>nova_compute</code> in the same run."
      - text: "Run <code>reconfigure -t nova -e kolla_serial=5</code> to restart five computes at a time."
        verdict: "risky"
        why: "<code>reconfigure</code> overrides <code>kolla_serial</code> with 0 (F19). Use <code>deploy -t nova -e kolla_serial=5</code>, which runs the same tasks, if you need batches."
      - text: "Stop every guest first, since libvirt will restart."
        verdict: "avoid"
        why: "A <code>nova-compute.conf</code> override changes no file of <code>nova_libvirt</code>; loop-notify is gone since 2025.1, so libvirt is not restarted by this change."
    see: "24-operational-dependencies-what-restarts-what"
quiz:
  - q: "A change of nova-compute's <code>nova.conf</code> is applied in 2026.1. Which containers restart on the compute?"
    options: ["Only <code>nova_compute</code>", "<code>nova_compute</code>, <code>nova_libvirt</code> and <code>nova_ssh</code>"]
    answer: 0
    explain: "The shared check step notifies only the containers it reports changed, and only <code>nova_compute</code>'s files changed <span class=\"ev ev-code\">CODE</span>."
    see: "24-operational-dependencies-what-restarts-what"
  - q: "Which container serves the Nova metadata API in 2026.1?"
    options: ["<code>nova_api</code>, as before", "A new <code>nova_metadata</code> container, on the hosts of the <code>nova-metadata</code> group", "<code>neutron_metadata_agent</code>"]
    answer: 1
    explain: "The role defines a <code>nova-metadata</code> service in its own container and group; <code>nova_api</code> serves only the compute API under uWSGI <span class=\"ev ev-code\">CODE</span>."
    see: "1-components-roles-containers-and-placement"
  - q: "Does rotating <code>nova_keystone_password</code> restart nova containers on the computes?"
    options: ["Yes: <code>nova_compute</code>, whose <code>nova.conf</code> has it in <code>[service_user]</code>", "No: it appears only in the API-level template"]
    answer: 0
    explain: "Still holds in 2026.2: the nova-cell template renders it in <code>[service_user]</code>, so <code>nova_compute</code> restarts on every compute; <code>nova_libvirt</code> and <code>nova_ssh</code> no longer follow."
    see: "23-configuration-dependencies-inputs-that-change-novas-files"
  - q: "What does the new <code>nova_libvirt</code> start command run?"
    options: ["<code>libvirtd --listen</code> only", "<code>virtlogd</code> in the background, then <code>libvirtd --listen</code>", "<code>virtqemud</code>"]
    answer: 1
    explain: "<code>kolla_nova_libvirt_start</code> starts virtlogd with <code>&amp;</code> and then execs libvirtd; <code>qemu.conf</code> now sets <code>stdio_handler = \"logd\"</code> <span class=\"ev ev-code\">CODE</span>."
    see: "5-nova-libvirt-why-its-restart-is-special"
---

# Nova deep dive

Nova is split into two roles and ten plays. It is the component with the most hosts (every compute), the most coupling
(Glance, Neutron, Placement, Cinder, Keystone, RabbitMQ, MariaDB) and the highest VM-impact risk. This page is the
2026.2 study, read in the `23.0.0` sources; where it compares, it compares with 2026.1 or 2025.1. `nova.yml` has the same plays
as in 2025.1, only its formatting changed (`ansible.builtin.` prefixes, quotes), so the play line numbers below are the
same.

> [!NOTE]
> **Key answers**
>
> - **What restarts what:** loop-notify is gone. A change of nova-compute's `nova.conf`, `config.json`, `hostnqn` or
>   `compute_id` file or image restarts `nova_compute` only; `nova_libvirt` and `nova_ssh` restart only when their own
>   files, image or unit change [CODE] ([§2.4](#24-operational-dependencies-what-restarts-what)).
> - **Since 2026.1, cell mappings ([F32](../reference/findings.md#f32)):** `create_cells.yml` and `map_cell0.yml`
>   test `nova_cell_settings | bool`, which ansible-core 2.21 always evaluates to false for a cell dict or `None`. So
>   `create_cell` runs on every deploy and reconfigure, and `update_cell` never runs, even when a cell's transport or
>   database URL changed [CODE] ([§4](#4-the-nova-plays-step-by-step-ansiblenovayml)).
> - **Since 2026.2, on every compute:** new images, no `/etc/localtime` mount and a new `TZ` variable
>   ([F35](../reference/findings.md#f35)), so the first 2026.2 run recreates `nova_compute`, `nova_libvirt` and
>   `nova_ssh` on every compute; in 2026.1 the causes were the `/etc/timezone` volume and the RabbitMQ prefetch [CODE] ([§2.4](#24-operational-dependencies-what-restarts-what)).
> - **Since 2026.1, named cells** get their own database user `nova_<cell name>` [CODE]
>   ([§2.1](#21-installation-deploy-time-dependencies)).
> - **Since 2025.1, on every compute:** a `compute_id` file built from a Nova API answer
>   ([F20](../reference/findings.md#f20)); virtlogd in `nova_libvirt` with `stdio_handler = "logd"`, and the
>   `libvirtd.conf` limits [CODE].
> - **Since 2025.1, on the controllers:** the metadata API runs in its own `nova_metadata` container in the
>   `nova-metadata` inventory group, and `nova_api` runs under uWSGI; **in 2026.1** uWSGI is the only choice [CODE]
>   ([§1](#1-components-roles-containers-and-placement), [§7](#7-upgrade-path-specifics)).
> - **Do running VMs survive a `nova_libvirt` restart?** [NOT AVAILABLE]. What the code shows about the container is
>   [CODE]: `pid_mode: host`, `cgroupns_mode: host`, state on named volumes, a start path that is passive towards
>   running guests, virtlogd now inside the container, the 60 s stop timeout of its systemd unit, the restart handler's
>   retries ([§5](#5-nova-libvirt-why-its-restart-is-special)).
> - **Which inputs change `nova.conf` on every compute** and which do not reach the nova containers on compute hosts:
>   [§2.3](#23-configuration-dependencies-inputs-that-change-novas-files).
> - **The ten nova plays:** which play runs on which action (plays 6–10 run on upgrade only), what the bootstrap
>   one-shots run, how compute discovery works, the new libvirt version checks
>   ([§4](#4-the-nova-plays-step-by-step-ansiblenovayml)).
> - **Batches:** `reconfigure` and `upgrade` always run with `kolla_serial=0`
>   ([F19](../reference/findings.md#f19)); a batched Nova change is `deploy -e kolla_serial=N`.
> - **Upgrade:** the image pull is not part of `upgrade`; run `kolla-ansible pull` first ([§7](#7-upgrade-path-specifics)).

---

## 1. Components, roles, containers and placement

| Component | Container | Role | Inventory group (default) | Placement variable | Notable container flags | Evidence |
|---|---|---|---|---|---|---|
| nova-api | `nova_api` | `nova` | `nova-api` → `nova` → `control` | `group: nova-api` | **privileged**, `/lib/modules`; runs `uwsgi /etc/nova/nova-api-uwsgi.ini` (WSGI module `nova.wsgi.osapi_compute:application`) and no longer serves the metadata API (since 2025.1); **since 2026.1:** `nova_wsgi_provider` and the Apache option are gone | `roles/nova/defaults/main.yml:3-34`, volumes `roles/nova/defaults/main.yml:199-204`; `roles/nova/templates/nova-api.json.j2:2`; `roles/nova/tasks/config.yml:98-117` |
| nova-metadata (**since 2025.1**) | `nova_metadata` | `nova` | `nova-metadata` → `nova` (`inventory/multinode:213-214`) | `group: nova-metadata` | nova-api image, not privileged, no `/dev/shm`; WSGI module `nova.wsgi.metadata:application` on `nova_metadata_listen_port` (8775). The external metadata frontend is off by default (`nova_enable_external_metadata: "no"`) | `roles/nova/defaults/main.yml:35-65`, `:251`, volumes `:205-208`; `group_vars/all/nova.yml:55-56` |
| nova-scheduler | `nova_scheduler` | `nova` | `nova-scheduler` | `group` | – | `roles/nova/defaults/main.yml:66-73` |
| nova-super-conductor | `nova_super_conductor` | `nova` | `nova-super-conductor` | `enabled: enable_cells` (default `no`, `group_vars/all/nova.yml:2`) | – | `group_vars/all/common.yml:203-210` |
| nova-conductor (cell) | `nova_conductor` | `nova-cell` | `nova-conductor` | `group: nova_cell_conductor_group` | – | `roles/nova-cell/defaults/main.yml:47-54` |
| nova-novncproxy | `nova_novncproxy` | `nova-cell` | `nova-novncproxy` | `enabled: nova_console == 'novnc'` | – | `:24-31` |
| nova-spicehtml5proxy | `nova_spicehtml5proxy` | `nova-cell` | `nova-spicehtml5proxy` | `nova_console == 'spice'` | – | `:32-39` |
| nova-serialproxy | `nova_serialproxy` | `nova-cell` | `nova-serialproxy` | `enable_nova_serialconsole_proxy` | – | `:40-46` |
| nova-compute | `nova_compute` | `nova-cell` | `compute` | `group: nova_cell_compute_group`; `enabled: not enable_nova_fake` | **privileged**, **`ipc_mode: host`**, `LIBGUESTFS_BACKEND=direct`, `/dev`, `/run` (`:shared` with Docker only), `/lib/modules`, `iscsi_info` (if iscsid), `nova_instance_datadir_volume` on `/var/lib/nova` (the `nova_compute` volume while the libvirt container is enabled, `group_vars/all/nova.yml:15`), `nova_libvirt_volume` on `/var/lib/libvirt` (`roles/nova-cell/defaults/main.yml:523`); with Podman, the `run_default_volumes_podman` sub-mounts (`group_vars/all/common.yml:81-88`) | `roles/nova-cell/defaults/main.yml:55-66`, volumes `roles/nova-cell/defaults/main.yml:487-497` |
| nova-libvirt | `nova_libvirt` | `nova-cell` | `compute` | `enabled: enable_nova_libvirt_container` (default `nova_compute_virt_type in ['kvm', 'qemu']`, `group_vars/all/nova.yml:4`) | **privileged**, **`pid_mode: host`**, **`cgroupns_mode: host`**, `/dev`, `/run` (`:shared` with Docker only; Podman adds `devpts` on `/dev/pts`), **`/sys/fs/cgroup` (rw)**, `libvirtd:/var/lib/libvirt`, `nova_libvirt_qemu:/etc/libvirt/qemu`, instance datadir; healthcheck `virsh version --daemon`; **since 2025.1:** command `kolla_nova_libvirt_start` (virtlogd + libvirtd) | `roles/nova-cell/defaults/main.yml:5-15`, volumes `roles/nova-cell/defaults/main.yml:448-460`, healthcheck `roles/nova-cell/defaults/main.yml:357`; `roles/nova-cell/templates/nova-libvirt.json.j2:2` |
| nova-ssh | `nova_ssh` | `nova-cell` | `compute` | `enable_nova_ssh` (default yes, `group_vars/all/nova.yml:6`) | sshd on port 8022 (`nova_ssh_port`, `roles/nova-cell/defaults/main.yml:554`), listening on `api_interface_address` and, when it differs, `migration_interface_address` | `roles/nova-cell/defaults/main.yml:16-23`; `roles/nova-cell/templates/sshd_config.j2:1-5` |
| nova-compute-ironic | `nova_compute_ironic` | `nova-cell` | `nova-compute-ironic` | `enable_ironic` and cell match | **Since 2026.1:** with `nova_multi_compute_ironic_config`, one container `nova_compute_ironic_<N>` per entry, on the single host of each group `nova-compute-ironic-<N>` (the precheck asserts one host per group) | `roles/nova-cell/defaults/main.yml:67-76`, `roles/nova-cell/defaults/main.yml:704`; `roles/nova-cell/tasks/precheck.yml:33-46` |

Cells: `nova_cell_name` is empty by default (a single cell named `''`, the pre-Train layout). For multi-cell, every
`nova_cell_*_group` variable points at a per-cell group (`roles/nova-cell/defaults/main.yml:119-154`). `enable_cells`
then deploys `nova_super_conductor` at the API level.

**The `nova-metadata` group and the plays** [CODE]. The "Apply role nova" play targets `nova-api`, `nova-scheduler` and
`nova-super-conductor` (`nova.yml:103-122`), not `nova-metadata`. A container is deployed on a host only if that host
is in its service's group (`kolla_ansible/filters.py:95-97`), so `nova_metadata` runs only on hosts that are in both
`nova-metadata` and one of the play's groups. In the example inventory both `nova-api` and `nova-metadata` are children
of `nova` (`inventory/multinode:207-214`), so they coincide. A 2024.1 inventory has no `nova-metadata` group (no match in
2024.1 `inventory/multinode`); see [§7](#7-upgrade-path-specifics).

---

## 2. Dependency classification

### 2.1 Installation (deploy-time) dependencies

What must work **while Kolla runs** the nova plays:

| Dependency | Used by | Evidence | Failure mode |
|---|---|---|---|
| MariaDB (through the VIP, ProxySQL by default) + `kolla_toolbox` on the first `nova-api` host (`run_once`) and the first `nova-conductor` host | `mysql_db` / `mysql_user` through `kolla_toolbox`, logged in as the shard root user (`root_shard_<id>` with ProxySQL, the default, `database_user` otherwise) | `roles/nova/tasks/bootstrap.yml:2-49`; `roles/nova-cell/tasks/bootstrap.yml:2-37`; `roles/nova-cell/defaults/main.yml:192-193`; `group_vars/all/proxysql.yml:2` | play aborts; cell play has `any_errors_fatal: true` (`nova.yml:79`) |
| RabbitMQ (first host of `nova_cell_rpc_group_name`) | vhost/user creation via `service-rabbitmq`, delegated | `roles/nova-cell/tasks/rabbitmq.yml:2-12` | cell bootstrap fails, all hosts fail |
| **Per-cell database user (since 2026.1)** | the cell bootstrap creates the cell schema and user `nova_cell_database_user`, which is `nova_<cell name>` for a named cell (2025.1: `nova` for every cell); with ProxySQL each named cell with a shard id adds a user and routing rules | `roles/nova-cell/tasks/bootstrap.yml:2-37`; `roles/nova-cell/defaults/main.yml:163-165,195-241` | as for MariaDB above. [NOT AVAILABLE] Whether an existing named cell keeps working while its mapping still names the `nova` user ([F32](../reference/findings.md#f32)) |
| Keystone, through `keystone_internal_url` (**since 2026.1:** the toolbox cloud `kolla-admin-internal`, `roles/kolla_toolbox/templates/clouds.yaml.j2:23-34`; `group_vars/all/keystone.yml:11`, `group_vars/all/common.yml:300-304`) | `service-ks-register`: service `nova` (`nova_legacy` only with `nova_enable_nova_legacy_service`, default `false`), user `nova` with role `admin` in project `service`, and role `service` granted to `nova` in project `service` | `roles/nova/tasks/register.yml:2-9`; `roles/nova/defaults/main.yml:263-287` | retries 5 × 10 s, then fail (`roles/service-ks-register/defaults/main.yml:37-40`) |
| **Nova API, through `kolla_toolbox` on the first conductor (since 2025.1)** | the `compute_id` task lists every hypervisor for each compute, during `config.yml` (so also in `genconfig`) | `roles/nova-cell/tasks/config.yml:57-115` ([F20](../reference/findings.md#f20)) | the task has no `failed_when`: the host fails |
| Container registry (only if the image is absent) | bootstrap and service containers; the libvirt version checks start one-shots from the new `nova_libvirt` image on the first compute | `start_container` pulls if the image is absent (`module_utils/kolla_docker_worker.py:382-384`); `roles/nova-cell/tasks/version-check.yml:9-27` | fail |
| **Running `nova_conductor` on `groups[nova_cell_conductor_group][0]`** | `discover_hosts` uses `<engine> exec -t nova_conductor` | `roles/nova-cell/tasks/discover_computes.yml:4-24` | discovery fails (`any_errors_fatal`) |
| **Running `kolla_toolbox` on that conductor** + Keystone + nova-api | `openstack compute service list` to wait for compute registration | `roles/nova-cell/tasks/wait_discover_computes.yml:26-61` | 20 retries × 10 s, then fail only the hosts that did not register (`:65-84`) |
| Facts of all RabbitMQ, memcached and loadbalancer hosts | transport URLs, memcache lists, haproxy backends | `group_vars/all/common.yml:274-277,287-290`; `roles/nova-cell/defaults/main.yml:249-266` | templating error. This is why `gather-facts.yml` gathers facts for all hosts even with `--limit` (`gather-facts.yml:34-57`) |

`service-ks-register` still creates only the roles of its users (`admin` here) plus `service_ks_register_roles`, empty
by default (`roles/service-ks-register/tasks/main.yml:95-115`, `roles/service-ks-register/defaults/main.yml:29`); the
nova role passes none and grants `service` to `nova` (`roles/nova/defaults/main.yml:284-287`). [NOT AVAILABLE] Which
step creates the `service` role: no Kolla-Ansible task found passes it.

### 2.2 Runtime dependencies (what Nova needs to *operate*)

```mermaid
flowchart LR
  subgraph Ctl["Controllers"]
    API["nova_api (uWSGI)"] ; MD["nova_metadata"] ; SCH["nova_scheduler"] ; CON["nova_conductor"] ; VNC["nova_novncproxy"]
  end
  subgraph Cmp["Each compute"]
    CMP["nova_compute"] -->|"qemu+tcp/tls :16509/16514<br/>(SASL)"| LV["nova_libvirt (virtlogd + libvirtd + qemu)"]
    SSH["nova_ssh :8022"]
  end
  API -->|"SQL nova_api + cell0 (VIP)"| DB[("MariaDB")]
  CON -->|"SQL nova (cell) + nova_api (VIP)"| DB
  SCH -->|"SQL nova_api"| DB
  API & SCH & CON & CMP -->|"RPC (quorum queues)"| MQ[["RabbitMQ (all nodes)"]]
  API & SCH & CON -.notifications.-> MQ
  API -->|token validation| KS["Keystone (VIP)"]
  API --- MC[("memcached")]
  SCH -->|allocation candidates| PL["Placement (VIP)"]
  CMP -->|resource providers, inventories| PL
  API & CMP -->|"images (VIP)"| GL["Glance"]
  API & CMP -->|ports, vif plugging| NE["Neutron server"]
  NE -->|"network-vif-plugged events"| API
  MDA["Neutron metadata agents"] -->|"metadata requests (VIP :8775)"| MD
  API & CMP -->|volume attach| CI["Cinder"]
  CMP -->|vif plug| OVS[("Open vSwitch on the host")]
  VNC -->|console tunnel| LV
  LV <-->|"live migration (migration_interface)"| LV2["other computes' libvirt"]
  SSH <-->|"resize / cold migrate (8022)"| SSH2["other computes' nova_ssh"]
```

| Nova component | Requires at runtime | Evidence (template) |
|---|---|---|
| nova-api, nova-metadata | MariaDB (`nova_api` and `nova_cell0`), RabbitMQ, Keystone (authtoken + memcached), Placement, Glance, Neutron, Cinder. Both render the same `nova.conf` template; only the log file differs | `roles/nova/templates/nova.conf.j2:5-10,26,58-127,180-190` |
| nova-scheduler | MariaDB (`nova_api`), RabbitMQ, Placement. Filters: Kolla leaves `[filter_scheduler] enabled_filters` unset by default, so Nova's upstream default applies; [NOT AVAILABLE] that default list | `nova.conf.j2:28-36` overrides `enabled_filters` only when `enable_blazar` or `enable_nova_fake` is set; both default to `no` (`group_vars/all/blazar.yml:2`, `group_vars/all/nova.yml:37`). `discover_hosts_in_cells_interval = -1` (`roles/nova/templates/nova.conf.j2:177`): **the scheduler never discovers hosts by itself** |
| nova-conductor (cell) | MariaDB (cell DB, and the API DB because `nova_cell_conductor_has_api_database: yes`), RabbitMQ | `roles/nova-cell/templates/nova.conf.j2:175-189` |
| nova-compute | RabbitMQ (**no DB access**: the `[database]` section is excluded for `nova-compute*`), Keystone, Placement, Glance, Neutron, Cinder, local libvirt, local OVS | `roles/nova-cell/templates/nova.conf.j2:53,141-173,175,245-255,294-305`; libvirt `connection_uri` in `roles/nova-cell/templates/nova.conf.d/libvirt.conf.j2:1-9` |
| nova-libvirt | `/dev/kvm` (udev rule `99-kolla-kvm.rules`), the `br_netfilter` module, Ceph (if `nova_backend: rbd`: `<cluster>.conf`, secret XML/base64 in `nova-libvirt/secrets`) | `roles/nova-cell/tasks/config-host.yml:2-53`, `roles/nova-cell/tasks/external_ceph.yml:82-150` |
| nova-novncproxy | Reaches libvirt VNC on each compute (`server_listen`/`server_proxyclient_address = api_interface_address`) | `roles/nova-cell/templates/nova.conf.j2:64-75` |

### 2.3 Configuration dependencies (inputs that change Nova's files)

These change `nova.conf` (or another file of nova-compute's `config.json`) on **every compute**. The result is a
restart of `nova_compute` on every compute during the next run that executes the nova-cell play; **since 2025.1:** `nova_libvirt` and `nova_ssh` no longer restart with it ([§2.4](#24-operational-dependencies-what-restarts-what)):

| Input | Template line | Why it is "global" |
|---|---|---|
| RabbitMQ group membership, user, password, port | `transport_url` (`roles/nova-cell/templates/nova.conf.j2:53,204`) | `nova_cell_rpc_transport_url` / `nova_cell_notify_transport_url` list every host of `nova_cell_rpc_group_name`, default `om_rpc_group` = `rabbitmq` (`roles/nova-cell/defaults/main.yml:249-266`, `group_vars/all/common.yml:271`). Within Nova, the global `rpc_transport_url` (`group_vars/all/common.yml:274-277`) is used only by the API-level nova role (`roles/nova/templates/nova.conf.j2:26`) |
| **Queue settings (since 2025.1):** the 2024.1 switches are gone; `use_queue_manager`, `rabbit_quorum_queue` and `rabbit_transient_quorum_queue` are always `true`, and `rabbit_stream_fanout` plus `rabbit_qos_prefetch_count` follow `om_enable_rabbitmq_stream_fanout` (default `true`) | `[oslo_messaging_rabbit]` (`roles/nova-cell/templates/nova.conf.j2:212-227`; API level `roles/nova/templates/nova.conf.j2:141-157`) | global (`group_vars/all/common.yml:296,298`). **Since 2026.1:** `om_rabbitmq_qos_prefetch_count` goes from 1 to 50, so the first 2026.1 run changes every nova `nova.conf` that has stream fanout ([F17](../reference/findings.md#f17) covers the 2025.1 switch). `/dev/shm` is now always mounted in `nova_conductor`, the console proxies, `nova_compute_ironic`, `nova_api`, `nova_scheduler` and `nova_super_conductor` (`roles/nova-cell/defaults/main.yml:470,475,480,485,501`; `roles/nova/defaults/main.yml:203,212,217`), not in `nova_compute`, `nova_libvirt`, `nova_ssh` or `nova_metadata` |
| `[cinder] catalog_info` (**since 2025.1**) | `block-storage::internalURL` instead of `volumev3:cinderv3:internalURL` (`roles/nova-cell/templates/nova.conf.j2:149`, `roles/nova/templates/nova.conf.j2:67`) | not an input, but a template change that every nova `nova.conf` saw on the first 2025.1 run. [NOT AVAILABLE] Whether the Keystone catalogue of an upgraded cloud has a `block-storage` service type entry that Nova then finds; to be confirmed by the community |
| `enable_ceilometer`, `designate_enable_notifications_sink`, `enable_designate` | `[oslo_messaging_notifications]` driver/topics and `[notifications]` (`roles/nova-cell/templates/nova.conf.j2:203-210,257-259`; `enable_neutron_infoblox_ipam_agent` is gone in 2026.2); topics from `nova_notification_topics` (`roles/nova-cell/defaults/main.yml:606-612`) | global flags (`group_vars/all/ceilometer.yml:2`, `group_vars/all/neutron.yml:11`, `group_vars/all/designate.yml:18,2`) |
| `enable_watcher` (only with `enable_ceilometer`), `enable_cinder`, `enable_osprofiler`, `enable_barbican`, `enable_cells` | `roles/nova-cell/templates/nova.conf.j2:46-50,148,263-279` | global flags. The `common` side is four plays tagged `common` plus their own tag (`site.yml:84-140`) and the nova roles still have no `meta/` (no role dependency), so a nova run does not touch `cron`, `fluentd` or `kolla_toolbox` [CODE] |
| Glance, Neutron, Placement, Keystone endpoints and service passwords (`placement_keystone_password`, `neutron_keystone_password`, `cinder_keystone_password`, `nova_keystone_password`, `metadata_secret`) | `[glance]`, `[cinder]`, `[neutron]`, `[placement]`, `[service_user]` (`roles/nova-cell/templates/nova.conf.j2:141-173,245-255,294-305`) | `passwords.yml` and VIP/FQDN settings |
| `nova_console`, `enable_nova_serialconsole_proxy`, `kolla_external_fqdn`, `public_protocol`, `haproxy_single_external_frontend` | `[vnc]`/`[spice]`/`[serial_console]` (`roles/nova-cell/templates/nova.conf.j2:64-110`) | console URLs embed the external FQDN, built with the `kolla_url` filter from `<proxy>_public_port` (`roles/nova-cell/templates/nova.conf.j2:73,92,106`; `group_vars/all/nova.yml:57-64`, `group_vars/all/haproxy.yml:20`) |
| `libvirt_tls`, `libvirt_enable_sasl`, `migration_interface`, `nova_backend`, Ceph settings (**since 2025.1:** `nova_cell_ceph_backend` with `cluster`, `vms.user/pool` and `volumes.user/pool`, from `ceph_cluster`, `ceph_nova_user`, `ceph_cinder_user`; `roles/nova-cell/defaults/main.yml:92-99`) | `nova.conf.d/libvirt.conf.j2`, `libvirtd.conf.j2`, `qemu.conf.j2`, `external_ceph.yml` | change the libvirt **and** compute containers |
| The host name (`ansible_facts.hostname`) | `hostnqn` file, `nqn.2014-08.org.nvmexpress:uuid:<hostname | to_uuid>`, written to `/etc/kolla/nova-compute/hostnqn` and copied to `/etc/nvme/hostnqn` (`roles/nova-cell/tasks/config.yml:253-262`, `templates/nova-compute.json.j2:58-63`) | per host. `to_uuid` is a name-based UUID (ansible-core 2.21.7 `lib/ansible/plugins/filter/core.py:346-354`). What Nova does with the file is [NOT AVAILABLE] |
| **Since 2025.1: the hypervisor list** (`ansible_facts.nodename`) | `compute_id` file, copied to `/var/lib/nova/compute_id` (`roles/nova-cell/tasks/config.yml:57-115`, `templates/nova-compute.json.j2:9-14`) | the id of the hypervisor whose name equals the node name, or `nodename | to_uuid` when none matches; the run fails when several match ([F20](../reference/findings.md#f20)). [NOT AVAILABLE] What Nova does when the file differs from the id it already uses |
| Operator overrides | `/etc/kolla/config/global.conf`, `nova.conf`, `nova/nova-compute.conf`, `nova/<host>/nova.conf`, `nova/<host>/nova-compute.conf`; **since 2025.1:** `qemu.conf.j2` and `libvirtd.conf.j2` can be replaced per host or globally under `/etc/kolla/config/nova/` | merge order in `roles/nova-cell/tasks/config.yml:127-144`; `:167-197` |

Inputs that do **not** reach the nova containers on compute hosts: the memcached membership (no memcache settings in
the nova-cell template; it does reach computes through `neutron.conf` of the Neutron agents and `ceilometer.conf`,
`roles/neutron/templates/neutron.conf.j2:95-98`, `roles/ceilometer/templates/ceilometer.conf.j2:45`) and MariaDB
settings (no `[database]` on computes, `roles/nova-cell/templates/nova.conf.j2:175`). **Still holds in 2026.2:**
`nova_keystone_password` reaches every compute through `[service_user]` (`roles/nova-cell/templates/nova.conf.j2:294-305`),
as it reaches the API-level services (`roles/nova/templates/nova.conf.j2:112-127,212-223`), so rotating it restarts
`nova_compute` on every compute. It also reaches computes through the `[nova]` section of `neutron.conf`
(`roles/neutron/templates/neutron.conf.j2:55-64`), rendered for `neutron-openvswitch-agent` among others
(`roles/neutron/tasks/config.yml:62-95`).

> [!NOTE]
> **Since 2025.1: the Ceph file names line up for any cluster name** [CODE]. `external_ceph.yml` looks up
> `<cluster>.conf` and `<cluster>.client.<user>.keyring` (`roles/nova-cell/tasks/external_ceph.yml:2-30,82-103`), and
> nova-compute's and nova-libvirt's `config.json` and `images_rbd_ceph_conf` use the same names
> (`templates/nova-compute.json.j2:23-30`, `templates/nova-libvirt.json.j2:54-55`,
> `templates/nova.conf.d/libvirt.conf.j2:12-14`), which removes the 2024.1 mismatch for a non-default cluster. With the
> defaults (`ceph_cluster: ceph`, `ceph_nova_user` = `ceph_cinder_user` = `cinder`, `group_vars/all/ceph.yml:8,18,21`)
> the file names are those of 2024.1. The libvirt secrets get a new usage name (`ceph-ephemeral-nova`,
> `ceph-persistent-cinder`) and a description (`external_ceph.yml:169-189`; `templates/secret.xml.j2:3-5`), so their
> XML changed on the first 2025.1 run; a 2025.1 cloud already has them. [NOT AVAILABLE: libvirt semantics] How libvirtd handles a secret whose UUID is
> unchanged but whose usage name differs.

### 2.4 Operational dependencies (what restarts what)

**Since 2025.1: loop-notify is gone** [CODE]. The config tasks no longer notify; `check-containers.yml` imports
the shared `service-check-containers` role, which notifies `Restart <service> container` only for the containers its
compare reports changed (`roles/nova-cell/tasks/check-containers.yml:2-4`, `roles/nova/tasks/check-containers.yml:2-4`;
[Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code)).

| Trigger | Restarted on computes | Restarted on controllers | Evidence |
|---|---|---|---|
| Change of `nova-compute`'s `nova.conf` / `config.json` / `hostnqn` / `compute_id` / image | **`nova_compute` only**, then nothing else (the SASL handlers follow only a libvirt restart) | – | [CODE] `roles/nova-cell/tasks/config.yml:117-144`; `roles/service-check-containers/tasks/main.yml:4-42`; `roles/nova-cell/handlers/main.yml:144-159` |
| **First 2026.1 run on a compute deployed by 2025.1** | **all three:** the image changes, and on Debian and Ubuntu the volume list loses `/etc/timezone`; `nova_compute` also gets `rabbit_qos_prefetch_count = 50` in `nova.conf` | every nova container, for the same reasons | [CODE] `roles/nova-cell/defaults/main.yml:301-330` (images), `roles/nova-cell/defaults/main.yml:448-459` (volumes); `group_vars/all/common.yml:296`. In an upgrade the new images recreate the containers anyway ([§7](#7-upgrade-path-specifics)). A compute deployed by 2024.1 and upgraded to 2025.1 already went through the 2025.1 changes (virtlogd, `compute_id`, unit text, [F16](../reference/findings.md#f16)) |
| Change of `/etc/kolla/config/nova.conf` or a global flag | `nova_compute` on every compute | every nova container that reads `nova.conf` | [CODE] only the nova and nova-cell roles merge `/etc/kolla/config/nova.conf` (`roles/nova/tasks/config.yml:57-70`, `roles/nova-cell/tasks/config.yml:127-144`) |
| Change of `qemu.conf`, `libvirtd.conf`, libvirt TLS or SASL files | `nova_libvirt` (and `nova_compute` for the files it also gets), then "Checking libvirt container is ready" and "Create libvirt SASL user" | – | `roles/nova-cell/tasks/config.yml:167-222`; `roles/nova-cell/tasks/config-libvirt-tls.yml:2-27`; `roles/nova-cell/handlers/main.yml:80-134` |
| Host name change | `nova_compute` on that compute (new `hostnqn`; new `compute_id` if no hypervisor matches the new name) | – | [CODE] `roles/nova-cell/tasks/config.yml:51-115,253-262` |
| Scheduler-only override | – | **`nova_scheduler` only** (before 2025.1, loop-notify also restarted `nova_api`) | [CODE] `roles/nova/tasks/config.yml:57-70`; [Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code) |
| New image for nova-compute (after `pull`) | `nova_compute` recreated | – | [CODE] `compare_image` makes the compare report changed (`module_utils/kolla_docker_worker.py:108-122`, `module_utils/kolla_container_worker.py:63-87`); `recreate_or_restart_container` recreates it, pulling first if needed (`module_utils/kolla_docker_worker.py:358-380`) |
| Any `deploy`/`reconfigure` with `nova` or `nova-api` tag, even with no change | – | `nova_scheduler` receives `SIGHUP` (cell-cache refresh) | `roles/nova/tasks/refresh_scheduler_cell_cache.yml:4-13`; `nova.yml:152-173` |
| Ceph keyring / `<cluster>.conf` / secret change | `nova_compute` and/or `nova_libvirt`, each only if a file of its own `config.json` changed. Without the libvirt container (`enable_nova_libvirt_container` false), `<cluster>.conf` goes to the host's `/etc/ceph` and the secrets to `/etc/libvirt/secrets`, which notify "Reload libvirtd" | – | `roles/nova-cell/tasks/external_ceph.yml:50-155`; `templates/nova-compute.json.j2:21-28`; `templates/nova-libvirt.json.j2:45-58`; `roles/nova-cell/handlers/main.yml:136-142` |

How many computes restart at once is the batch size: every nova play has `serial: kolla_serial`, default `0` (all
hosts) (`nova.yml:140`). **Since 2025.1:** `reconfigure` and `upgrade` always pass `kolla_serial=0`, so only
`deploy -e kolla_serial=N` (and the other actions that leave it unset) restarts the computes in batches
([F19](../reference/findings.md#f19), [Controlled batches](../operations/controlled-batches.md)).

---

## 3. What must be available before Nova can operate

Ordered by necessity. What Kolla configures is [CODE] (templates cited in
[§2.2](#22-runtime-dependencies-what-nova-needs-to-operate)); upstream Nova behaviour is not in these sources and is
marked [NOT AVAILABLE]:

1. **MariaDB (through ProxySQL on the VIP by default in 2026.2, `enable_proxysql: "yes"`, `group_vars/all/proxysql.yml:2`)**
   with the `nova_api`, `nova_cell0` and `nova` (cell) schemas migrated. [NOT AVAILABLE] Whether API, scheduler and
   conductor fail without it, and whether computes keep running VMs and whether their state reporting through the
   conductor fails.
2. **RabbitMQ** with the cell vhost and user, and quorum, transient quorum and stream queues. All RPC between API,
   scheduler, conductor and compute uses it. [NOT AVAILABLE] Whether computes also report liveness over it.
3. **Keystone + memcached.** The API-side `nova.conf` has `[keystone_authtoken]` with memcached as token cache
   (`roles/nova/templates/nova.conf.j2:112-127`); nova-compute's `[cinder]`, `[neutron]`, `[placement]` and
   `[service_user]` sections carry Keystone credentials (`roles/nova-cell/templates/nova.conf.j2:144-173,245-255,294-305`).
   [NOT AVAILABLE] Whether API requests, and nova-compute's calls to those services, fail without Keystone.
4. **Placement.** The scheduler's allocation candidates and nova-compute's resource-provider updates.
   [NOT AVAILABLE] Whether scheduling stops and computes log errors without it.
5. **Cell mapping and host mapping.** `map_cell0`, `create_cell` and **`discover_hosts`**. The scheduler does not
   discover hosts by itself (`discover_hosts_in_cells_interval = -1`). [NOT AVAILABLE] Whether a compute that was not
   discovered gets no instances.
6. **Neutron server + an L2 agent on the compute** (neutron-openvswitch-agent + OVS, or ovn-controller), and the
   **`nova_metadata`** container for the metadata agents (`roles/neutron/templates/metadata_agent.ini.j2:4-5`,
   `roles/neutron/templates/neutron_ovn_metadata_agent.ini.j2:5-6`). [NOT AVAILABLE] Whether instance boot waits for
   the `network-vif-plugged` event: Kolla sets `vif_plugging_is_fatal` nowhere (no match under `ansible/`).
7. **Glance** for image-backed boots. **Cinder** for volume-backed boots.
8. **libvirt (+ KVM, `br_netfilter`, udev rule)** on the compute. [NOT AVAILABLE] Whether nova-compute fails to start
   its driver without libvirt.

---

## 4. The nova plays step by step (`ansible/nova.yml`)

| # | Play (lines) | Hosts | Runs on | Key tasks (evidence) |
|---|---|---|---|---|
| 1 | Bootstrap nova API databases (`29-65`) | `nova-api` | deploy, reconfigure; upgrade → `bootstrap_upgrade` | `mysql_db` nova_api/cell0 (`run_once`); grants; `nova-api-bootstrap` config; `nova_api_bootstrap` one-shot container (`run_once`, `roles/nova/tasks/bootstrap_service.yml:2-21`); `map_cell0`, a cell0 `list_cells` and, only if the cell0 DB connection changed, `update_cell` for cell0; `nova_api_bootstrap` runs again only if `map_cell0` reported changed (`roles/nova/tasks/map_cell0.yml:2-85`) |
| 2 | Bootstrap nova cell databases (`67-100`) | `nova-conductor` | deploy, reconfigure; upgrade | cell DB/user on the first conductor; RabbitMQ vhost/user; `nova_cell_bootstrap` one-shot (cell DB sync); `list_cells` → `create_cell` or `update_cell` (`roles/nova-cell/tasks/bootstrap.yml:2-49`, `roles/nova-cell/tasks/create_cells.yml:1-63`). **In 2026.2** `create_cell` runs every time and `update_cell` never ([F32](../reference/findings.md#f32), below) |
| 3 | Apply role nova (`103-122`) | `nova-api`, `nova-scheduler`, `nova-super-conductor` | every action | register, config, check-containers, flush (`roles/nova/tasks/deploy.yml:1-12`) |
| 4 | Apply role nova-cell (`125-147`) | `compute`, `nova-compute-ironic`, `nova-conductor`, consoles | every action | libvirt version checks (since 2025.1); **since 2026.1:** `cleanup.yml`, which stops and removes the `nova_compute_ironic_<N>` containers and config of a host that is no longer in `nova-compute-ironic-<N>` (`roles/nova-cell/tasks/cleanup.yml:2-26`); config-host, config (with the per-compute hypervisor list), check-containers, flush, **wait for compute registration + discover_hosts** (`roles/nova-cell/tasks/deploy.yml:1-50`, `roles/nova-cell/tasks/deploy.yml:9-11`); **since 2026.2:** then host aggregates and AZs from the inventory, with `purge_hosts: true` (`roles/nova-cell/tasks/deploy.yml:52-53`, `roles/nova-cell/tasks/aggregate.yml:2-95`; [F37](../reference/findings.md#f37)) |
| 5 | Refresh scheduler cell cache (`152-172`) | `nova-scheduler` | deploy, reconfigure | ``kill -HUP `<engine> inspect … nova_scheduler` `` |
| 6 | Reload global Nova super conductor services (`180-201`) | `nova-super-conductor` | upgrade | `recreate_or_restart` to drop the RPC pin |
| 7 | Reload Nova cell services (`203-229`) | computes, conductors, consoles | upgrade | same (`roles/nova-cell/tasks/reload.yml:21-41`) |
| 8 | Reload global Nova API services (`231-253`) | api, scheduler | upgrade | same, for `nova-scheduler` and `nova-api` only (`roles/nova/tasks/reload_api.yml:5-23`); `nova_metadata` is not in the list [CODE] |
| 9 | Run Nova API online data migrations (`258-277`) | `nova-api` (task `run_once`, delegated to the first) | upgrade | `nova_api_online_data_migrations` one-shot; `any_errors_fatal: true` (`nova.yml:274`) |
| 10 | Run Nova cell online data migrations (`283-302`) | `nova-conductor` (first of each cell) | upgrade | `any_errors_fatal` (`nova.yml:300`) |

**Failure settings** (unchanged since 2024.1) [CODE]. Plays 1 and 3–8 set
`max_fail_percentage: {{ nova_max_fail_percentage | default(kolla_max_fail_percentage) | default(100) }}`, with
`nova_cell_max_fail_percentage` for plays 4 and 7 (`nova.yml:40-43,116-119,141-144,162-165,192-195,221-224,246-249`).
Plays 2, 9 and 10 set `any_errors_fatal: true` (`:79,274,300`). With the default 100 the setting changes nothing. A
lower value is compared with the failures of the current batch only: ansible-core 2.21.7 runs each batch as a separate
`TaskQueueManager.run()` (`lib/ansible/executor/playbook_executor.py:174-179`,
`lib/ansible/executor/task_queue_manager.py:380-392`), and the linear strategy breaks the play when
`failed / batch_size` exceeds the ratio (`lib/ansible/plugins/strategy/linear.py:364-378`)
([Controlled batches §1.3](../operations/controlled-batches.md#13-stop-a-rolling-run-on-failures-max_fail_percentage)).

**Since 2025.1: libvirt version checks** [CODE]. `deploy.yml` and `upgrade.yml` first import `version-check.yml`
(`roles/nova-cell/tasks/deploy.yml:6-7`, `roles/nova-cell/tasks/upgrade.yml:2-3`). With the libvirt container enabled it
starts a one-shot container from the configured `nova_libvirt` image, `run_once` on the first compute, that reads
`libvirtd --version` (`version-check.yml:9-27`). The run fails on every host (`any_errors_fatal`) when a compute whose
`nova_libvirt` runs another image has a newer libvirt than the new image (`:51-77`). The block carries the tag
`nova-libvirt-version-check`, which the failure message tells the operator to skip (`:7,73-74`). **Since 2026.2** the
second one-shot of 2026.1, which looked for `/usr/local/bin/kolla_nova_libvirt_start` in the image (tag
`nova-libvirt-script-check`), is gone. The one-shots run on the first compute even under `--limit`, because `run_once` with
`delegate_to` targets that host ([Tags §2.5](../risk/tags.md#25-run_once-with-serial-code)).

**Bootstrap one-shots** (unchanged). `nova_api_bootstrap` and `nova_cell_bootstrap` run with `KOLLA_UPGRADE` set on
deploy, reconfigure and upgrade alike (`roles/nova/tasks/bootstrap_service.yml:11`,
`roles/nova-cell/tasks/bootstrap_service.yml:11`). The nova-api image then runs `nova-manage api_db sync` and
`nova-manage db sync --local_cell`, whose `[database]` is cell0 (kolla `kolla/docker/nova/nova-api/extend_start.sh:16-20`;
`roles/nova/templates/nova.conf.j2:93-94`). The nova-conductor image runs `nova-manage db sync --local_cell` (kolla
`kolla/docker/nova/nova-conductor/extend_start.sh:9-12`). Only plays 9 and 10 run online data migrations, on upgrade, by
setting `KOLLA_OSM` (`roles/nova/tasks/online_data_migrations.yml:11`,
`roles/nova-cell/tasks/online_data_migrations.yml:11`). See
[Kolla images §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run).

**Discovery mechanics** (`roles/nova-cell/tasks/deploy.yml:31-50`, `wait_discover_computes.yml`,
`discover_computes.yml`, all unchanged):

- It runs once per **batch** on the first compute of the batch (`all_computes_in_batch[0]`), delegated to the first
  conductor of the cell.
- It waits until `openstack compute service list --service nova-compute` contains every compute of the batch, keyed
  by `ansible_facts.nodename`. It tries 20 times at 10 s intervals (`wait_discover_computes.yml:26-61`).
- Then it runs `nova-manage cell_v2 discover_hosts --by-service --cell_uuid …` once, through
  `<engine> exec -t nova_conductor` (`discover_computes.yml:20-23`).
- A compute that did not register **fails only that host**, unless `nova_compute_registration_fatal: true`
  (`wait_discover_computes.yml:65-84`; `roles/nova-cell/defaults/main.yml:595`).
- Discovery is part of `deploy.yml` only: the upgrade path (`roles/nova-cell/tasks/rolling_upgrade.yml:1-19`) does not
  wait for registration nor run `discover_hosts` [CODE].

---

## 5. nova-libvirt: why its restart is special

Facts [CODE]:

- **`pid_mode: host`, `cgroupns_mode: host`, privileged, `/sys/fs/cgroup` mounted read-write**
  (`roles/nova-cell/defaults/main.yml:5-15,454`). The restart handler passes both modes (`handlers/main.yml:97-98`).
  QEMU processes are started by libvirtd *inside* this container. The container exists only while
  `enable_nova_libvirt_container` is true (`group_vars/all/nova.yml:4`); otherwise Kolla expects a host libvirt and
  nothing below applies.
- **Persistent state lives on named volumes.** The `libvirtd` volume holds `/var/lib/libvirt` and the
  `nova_libvirt_qemu` volume holds domain XML in `/etc/libvirt/qemu`. Instance disks sit in
  `nova_instance_datadir_volume` (`/var/lib/nova`; the `nova_compute` named volume by default,
  `group_vars/all/nova.yml:15`). All of them survive a container recreate (`roles/nova-cell/defaults/main.yml:456-459`). With Docker, the
  host's `/run` is bind-mounted `:shared` (`roles/nova-cell/defaults/main.yml:451`), so whatever libvirtd writes under `/run` is on the
  host; the readiness handler checks `/run/libvirtd.pid` (`roles/nova-cell/handlers/main.yml:111-121`). With Podman, `/run` is mounted
  without `:shared` (`roles/nova-cell/defaults/main.yml:451`); what that means for libvirtd's state is [NOT AVAILABLE]. The SASL DB
  stays in the container layer (see below).
- **The image start path is passive towards running guests.** `kolla_start` runs `kolla_set_configs`,
  `kolla_copy_cacerts`, `kolla_install_projects` and the nova-libvirt `extend_start.sh`, then `exec`s the command
  (kolla `kolla/docker/base/start.sh:11-27`). **Since 2025.1:** the command is `kolla_nova_libvirt_start`
  (`roles/nova-cell/templates/nova-libvirt.json.j2:2`), which starts `/usr/sbin/virtlogd &` and then `exec /usr/sbin/libvirtd --listen`
  (kolla `kolla/docker/nova/nova-libvirt/kolla_nova_libvirt_start.sh:9,12`), and `qemu.conf` sets `stdio_handler = "logd"`
  (`roles/nova-cell/templates/qemu.conf.j2:1`): QEMU console output now goes through virtlogd, which lives in the container. None of
  the start steps touches cgroups, QEMU processes, `/var/run/libvirt`, `/var/lib/libvirt` or `/etc/libvirt/qemu`
  ([Kolla images §5.1](../concepts/kolla-images.md#51-nova-libvirt-the-start-path-is-passive)).
- **New libvirtd limits.** `libvirtd.conf` sets `max_workers = 50` and `max_client_requests = 20`
  (`roles/nova-cell/templates/libvirtd.conf.j2:36-37`; `roles/nova-cell/defaults/main.yml:655-656`). The comment gives the reason:
  libvirt's default of 5 requests per client starves keepalive replies under concurrent builds, and libvirtd then
  drops nova-compute's connection (`defaults/main.yml:645-654`).
- **The restart handler retries 5 times.** "Restart nova-libvirt container" uses `retries: 5 / until: success`, with
  the in-code note *"retry 5 to remove nova_libvirt container because when guests running, nova_libvirt will raise
  error even though it is removed"* (`roles/nova-cell/handlers/main.yml:86-108`).
- **After every libvirt restart or recreate, two handlers run** when `libvirt_enable_sasl` is true (the default):
  "Checking libvirt container is ready" (`<engine> exec -i nova_libvirt ls /run/libvirtd.pid`, up to 10 retries) and
  `Create libvirt SASL user` (`saslpasswd2` inside the container) (`handlers/main.yml:90,108,111-134`). The SASL DB is
  `/etc/libvirt/passwd.db` (`templates/sasl.conf.j2:2`). It is on no volume and is lost on every recreate: changed
  image or parameters, or `config_strategy: COPY_ONCE` (`module_utils/kolla_docker_worker.py:358-380`). The in-code
  note says the SASL user must exist for nova-compute to start (`roles/nova-cell/handlers/main.yml:123`).
- **Effective stop timeout is 60 s** ([R24](../risk/risk-register.md#r24)), and both signals go to dumb-init. The
  container's main process is `dumb-init --single-child -- kolla_start` (kolla `kolla/docker/base/Dockerfile.j2:312,347`;
  `use-dumb-init` defaults to True, kolla `kolla/common/config.py:149`). libvirtd is dumb-init's direct child;
  virtlogd is a background child of the start script and is not. The unit's `ExecStop` is
  `/usr/bin/<engine> stop nova_libvirt -t <graceful_timeout>` (`module_utils/kolla_systemd_worker.py:33`), with
  `docker_graceful_timeout` 60 s (`group_vars/all/common.yml:55,67`). A restart goes through systemd `RestartUnit`, a
  recreate through `StopUnit` (`module_utils/kolla_systemd_worker.py:107-125`). [NOT AVAILABLE] Whether libvirtd and
  virtlogd are SIGKILLed if still running when the timeout ends, and systemd's own stop timeout for the unit.
- **Libvirt is restarted before nova-compute.** In the handler order `nova-libvirt` comes before `nova-compute`
  (`roles/nova-cell/handlers/main.yml:86,144`).
- **Kolla ships, but does not install by default, a guest shutdown helper** (unchanged).
  `tools/kolla-libvirt-guests-docker.service` (and a podman variant, with `virt-guest-shutdown.target`) is for host
  shutdown: on stop it stops `nova_compute`, then runs `libvirt-guests.sh shutdown` inside `nova_libvirt`
  (`tools/kolla-libvirt-guests-docker.service:15-19`). Only the standalone playbook `tools/setup-compute-libvirt.yml`
  installs it (`tools/setup-compute-libvirt.yml:5-25`), and `setup.cfg` `data_files` leaves these files out of a pip install (`setup.cfg:4-17`).
- **`kolla-ansible nova-libvirt-cleanup`** is now a CLI command (`pyproject.toml:54`, `kolla_ansible/cli/commands.py:512-521`)
  that runs `ansible/nova-libvirt-cleanup.yml`, the `nova-cell` tasks `libvirt-cleanup.yml`, meant for removing a
  *disabled* `nova_libvirt` container; by default it fails if VMs are running and keeps the volumes
  (`roles/nova-cell/defaults/main.yml:688,690`).

What happens to running VMs is **not established by these sources** [NOT AVAILABLE]:

- [NOT AVAILABLE: dumb-init and container runtime behaviour] Whether dumb-init forwards SIGTERM to libvirtd only, and
  whether the runtime kills whatever is still in the container's cgroup when its init exits, which would make VM
  survival depend on QEMU's cgroup membership at stop time.
- [NOT AVAILABLE: libvirt and systemd behaviour] Where libvirtd puts QEMU processes (host `machine.slice` through
  systemd-machined, or cgroups written directly), and so whether QEMU survives the stop of the container. [CODE] Four
  settings give the container the host's view: the host `/run` bind mount (`defaults/main.yml:451`), `pid_mode: host`
  (`:10`), `cgroupns_mode: host` (`:11`) and `/sys/fs/cgroup` mounted rw (`:454`).
- **Since 2025.1** [NOT AVAILABLE: libvirt and QEMU semantics]: what happens to the console output of guests started
  before a `nova_libvirt` restart, now that it goes through the virtlogd of the old container, and whether a restarted
  libvirtd reconnects them to the new virtlogd ([Q22](../troubleshooting/open-questions.md#q22)). On the first 2025.1
  run, guests started by 2024.1 used `stdio_handler = "file"`.
- [NOT AVAILABLE] Whether surviving QEMU processes keep the old container's mount namespace, so that after a recreate
  with a new image they keep running the old QEMU binary until the guest is stopped and started, hard-rebooted or
  migrated.
- [NOT AVAILABLE] Possible risk windows: live migrations in flight; attach/detach and snapshot operations in progress;
  `virsh` and nova-compute calls until libvirtd is back; QEMU processes on cgroup v2 hosts; a libvirtd that does not
  exit within 60 s.

nova-compute start [CODE]: with the default `config_strategy: COPY_ALWAYS` (`group_vars/all/common.yml:177`), every start of
`nova_compute`, a plain restart included, runs `kolla_set_configs`, whose `permissions` block chowns `/var/lib/nova`
recursively, one `chown` per file of the instance datadir (`roles/nova-cell/templates/nova-compute.json.j2:108-123`;
[Kolla images §6](../concepts/kolla-images.md#6-day-2-consequences) item 10). It also copies the `compute_id` file to
`/var/lib/nova/compute_id` on every start (`nova-compute.json.j2:9-14`). [NOT AVAILABLE] Whether start time grows with
the number of files, in particular on NFS-backed trees. **Since 2026.2** the cinder shares mount under `/var/lib/nova-mnt`, outside
`/var/lib/nova` (`roles/nova-cell/templates/nova.conf.d/libvirt.conf.j2:37`), but `nova-compute.json.j2` chowns that
directory recursively too when the shared mount is enabled (`roles/nova-cell/templates/nova-compute.json.j2:118-123`).

nova-compute restart [NOT AVAILABLE: upstream Nova behaviour]: whether running VMs are affected; whether the service is
marked down only if the restart exceeds `service_down_time`; whether in-flight operations owned by that compute fail
or are left in a transitional task_state; whether `init_host` reconciles instance and power state on start.

---

## 6. Live migration, resize and consoles

| Function | Mechanism in 2026.1 Kolla | Dependency |
|---|---|---|
| Live migration | libvirt `qemu+tcp://<migration_interface_address>/system` (or `qemu+tls://<migration_hostname>` with `libvirt_tls`), SASL auth by default (`libvirt_enable_sasl: true`; mechanism `DIGEST-MD5`, or `SCRAM-SHA-256` with TLS) (`roles/nova-cell/templates/nova.conf.d/libvirt.conf.j2:1-9`, `roles/nova-cell/defaults/main.yml:622,639-644`) | `nova_libvirt` on **both** source and destination computes, the `migration_interface` network (default `api_interface`, `group_vars/all/nova.yml:40`), matching SASL credentials, and with TLS, hostnames resolvable on every compute (`/etc/hosts` from `bootstrap-servers`, ansible-collection-kolla `roles/etc_hosts/tasks/etc-hosts.yml:25-50`, [fact sheet E §3](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#3-etchosts-generation)) |
| Cold migration / resize | `nova_ssh` sshd on port 8022, with keys from `passwords.yml` (`nova_ssh_key`; `roles/nova-cell/templates/id_rsa:1`, `sshd_config.j2:1-5`) | `nova_ssh` on both hosts and a shared instance datadir layout |
| VNC console | `nova_novncproxy` (controllers) → compute `server_proxyclient_address` (`roles/nova-cell/templates/nova.conf.j2:64-75`) | `api_interface` reachable from the proxy hosts. Public URL built from `kolla_external_fqdn` (`nova_novncproxy_fqdn`, `group_vars/all/nova.yml:57`) and `nova_novncproxy_public_port` |
| Metadata | Neutron metadata agents → `nova_internal_fqdn`, port `nova_metadata_port` 8775 (the internal VIP) → `nova_metadata` (since 2025.1) (`roles/neutron/templates/metadata_agent.ini.j2:4-5`) | `nova_metadata` on the hosts of `nova-metadata`; the HAProxy `nova_metadata` backend lists them (`roles/nova/defaults/main.yml:44-59`) |
| Scheduling | `nova_scheduler` + Placement + host mappings | discovery must have run for new computes |

Impact of a Kolla run on these:

- A run that restarts `nova_libvirt` does so on every affected compute at once, since `reconfigure` and `upgrade` run
  with `kolla_serial=0` ([F19](../reference/findings.md#f19)). The first 2026.1 run on a 2025.1 cloud is such a run
  ([§2.4](#24-operational-dependencies-what-restarts-what)). [NOT AVAILABLE] Whether this **interrupts every live
  migration in progress** there ([§5](#5-nova-libvirt-why-its-restart-is-special)). A change that concerns
  `nova_compute` only no longer restarts `nova_libvirt` [CODE].
- [NOT AVAILABLE] Whether a `nova_ssh` restart interrupts resizes or cold migrations that are copying disks.
- Every `deploy`/`reconfigure` with `-t nova` or no tag SIGHUPs the schedulers and runs `discover_hosts`
  (`-t nova-api` only SIGHUPs, `-t nova-cell` only discovers) (`nova.yml:125-173`). [NOT AVAILABLE] Whether either
  affects existing instances.

---

## 7. Upgrade path specifics

| Item | Behaviour | Evidence |
|---|---|---|
| **Inventory: the `nova-metadata` group (since 2025.1)** | The `nova_metadata` container is deployed only on hosts of `nova-metadata` (`kolla_ansible/filters.py:95-97`), and the HAProxy template loops over `groups[<service group>]` for each backend (`roles/haproxy-config/templates/haproxy_single_service_split.cfg.j2:105`). A 2024.1 inventory has no such group; a 2025.1 inventory already needed it, so an upgrade from 2025.1 needs no inventory change for it. [NOT AVAILABLE] The exact failure with an inventory that lacks it (a template error in the loadbalancer play, or a run without any metadata API); to be confirmed by the community | `inventory/multinode:213-214`; `roles/nova/defaults/main.yml:35-65` |
| **Metadata split and uWSGI** | `nova_api` gets a uWSGI command and no longer serves port 8775; `nova_metadata` serves it. The `Restart nova-api container` handler runs before `Restart nova-metadata container` (`roles/nova/handlers/main.yml:36,53`). The external metadata frontend is removed by default (`nova_enable_external_metadata: "no"`). [NOT AVAILABLE] How long the metadata API is unavailable between the two restarts | `roles/nova/templates/nova-api.json.j2:2`; `roles/nova/defaults/main.yml:56,251` |
| `nova-status upgrade check` | One-shot `nova_upgrade_checks` (nova-api image, `KOLLA_UPGRADE_CHECK`) on `nova-api[0]`; the play fails if rc ∉ {0,1} | `roles/nova/tasks/upgrade.yml:6-36`; kolla `kolla/docker/nova/nova-api/extend_start.sh:27-30` |
| `nova_safety_upgrade: yes` | Stops the top-level services (now `nova_metadata` too) and, on the cell hosts, the services that read `nova.conf` except nova-compute, before the upgrade. Their handlers skip restarts during upgrade (`kolla_action != "upgrade" or not nova_safety_upgrade`); the reload plays start them again, except `nova_metadata`, which is not in `reload_api.yml` [CODE]. [NOT AVAILABLE] Whether `nova_metadata` then stays stopped until the next deploy; to be confirmed by the community | `roles/nova/tasks/upgrade.yml:38-46`; `roles/nova-cell/tasks/upgrade.yml:5-15`; `roles/nova/handlers/main.yml:17,34,51,68`; `roles/nova-cell/handlers/main.yml:17,34,51,68`; `roles/nova/tasks/reload_api.yml:21-23`; `group_vars/all/nova.yml:16` |
| Rolling upgrade | **Since 2025.1:** the nova role's `rolling_upgrade.yml` is gone; `upgrade.yml` renders config, runs the upgrade check, stops services if `nova_safety_upgrade`, then check-containers and flush (`roles/nova/tasks/upgrade.yml:1-57`). The cell role runs the version checks, then config-host, config, check-containers and flush (`roles/nova-cell/tasks/upgrade.yml:1-18`, `rolling_upgrade.yml:1-19`). The plays cannot be batched: `upgrade` passes `kolla_serial=0` ([F19](../reference/findings.md#f19)). The TODO about serialising the handler flush is still there (`roles/nova/tasks/upgrade.yml:51-54`) | as listed |
| What changes on the computes in the 2025.1 → 2026.1 upgrade | New images recreate `nova_compute`, `nova_libvirt` and `nova_ssh`, each through its own compare; the SASL handler re-creates the libvirt user dropped with the old container ([§5](#5-nova-libvirt-why-its-restart-is-special)). `nova.conf` gets the prefetch of 50 | [CODE] [§2.4](#24-operational-dependencies-what-restarts-what) |
| **Cell mappings ([F32](../reference/findings.md#f32), since 2026.1)** | Play 2 runs `create_cell` instead of `update_cell` for an existing cell, so a changed transport or database URL is not written to the mapping, and for a named cell the mapping keeps the `nova` user. [NOT AVAILABLE] Whether `nova-manage cell_v2 create_cell` then adds a second cell with the same name, which would make the next run fail in `extract_cell` ("has duplicates. Manual cleanup required.", `kolla_ansible/nova_filters.py:55-58`); to be confirmed by the community | `roles/nova-cell/tasks/create_cells.yml:7-63`; `roles/nova/tasks/map_cell0.yml:44-81` |
| Queues | As in 2025.1, every nova service renders quorum and transient quorum queues and, by default, stream fanout ([F17](../reference/findings.md#f17), [RabbitMQ](rabbitmq.md)); **in 2026.1** the prefetch is 50 and RabbitMQ goes to 4.2. [NOT AVAILABLE] The effect of the larger prefetch on the nova services | `roles/nova-cell/templates/nova.conf.j2:212-227`; `group_vars/all/common.yml:296` |
| RPC version pin removal | After upgrade, the reload plays restart the super conductor → cell services → API and scheduler (`recreate_or_restart`). On upgrade, the nova-compute restart handlers are followed by a pause of `nova_compute_startup_delay` (30 s) | `nova.yml:175-257`; `roles/nova-cell/tasks/reload.yml:21-41`; `roles/nova-cell/handlers/main.yml:212-221`; `roles/nova-cell/defaults/main.yml:581` |
| Online data migrations | After all cells are upgraded; the API play stops all hosts on a failure (`any_errors_fatal`) | `nova.yml:259-308` |
| Image pull | Not part of `upgrade`. `start_container` pulls only if the image is absent, and `recreate_or_restart_container` pulls a missing image just before stopping the old container. **Run `kolla-ansible pull` first.** The libvirt version check also starts a one-shot from the new image on the first compute | `module_utils/kolla_docker_worker.py:358-384`; `roles/nova-cell/tasks/version-check.yml:9-27` |

## Related

- [Reconfigure Nova](../operations/reconfigure-nova.md) (reconfigure Nova, step by step)
- [Controlled batches](../operations/controlled-batches.md) (`kolla_serial`, `max_fail_percentage`)
- [Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code) (loop-notify is gone)
- [Technical findings](../reference/findings.md) ([F16](../reference/findings.md#f16) unit text,
  [F17](../reference/findings.md#f17) queues, [F19](../reference/findings.md#f19) batches,
  [F20](../reference/findings.md#f20) hypervisor list, [F32](../reference/findings.md#f32) cell mappings)
- [Risk register](../risk/risk-register.md) ([R1](../risk/risk-register.md#r1))
- [Kolla images §5.1](../concepts/kolla-images.md#51-nova-libvirt-the-start-path-is-passive) (nova-libvirt start path)
- [RabbitMQ](rabbitmq.md) (queue types and prechecks)
- [Nova](nova.md#nova-api-level--role-nova) (service cards)
- [Conventions and evidence labels](../start/conventions.md#evidence-labels) (evidence labels)
