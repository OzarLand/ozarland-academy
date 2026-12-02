---
title: Nova deep dive
description: Nova in depth, with its two roles and ten plays, its dependencies, what restarts what, the nova_libvirt restart, live migration, consoles and the upgrade path.
tags: [nova, libvirt, dependencies, loop-notify, one-shot, upgrade, unknowns]
remember:
  - "Any change of nova-compute's <code>nova.conf</code>, <code>config.json</code> or image restarts <code>nova_compute</code> and, through loop-notify, <code>nova_libvirt</code> and <code>nova_ssh</code>. <span class=\"ev ev-code\">CODE</span>"
  - "Whether running VMs survive a <code>nova_libvirt</code> restart is not established by these sources. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
  - "A run that restarts <code>nova_libvirt</code> does so on every affected compute; with <code>serial: 0</code> (<code>kolla_serial</code> unset), that is every compute at once."
  - "Rotating <code>nova_keystone_password</code> restarts <code>nova_compute</code>, and through loop-notify <code>nova_libvirt</code> and <code>nova_ssh</code>, on every compute."
  - "The image pull is not part of <code>upgrade</code>: run <code>kolla-ansible pull</code> first."
scenarios:
  - title: "Upgrading Nova on 40 computes"
    situation: "You are about to run <code>kolla-ansible upgrade</code> for Nova on a cloud with 40 computes. To save time, a colleague suggests skipping <code>kolla-ansible pull</code>: \"the hosts will fetch the new images during the upgrade anyway\"."
    ask: "What would you do?"
    choices:
      - text: "Run <code>kolla-ansible pull</code> first, then <code>upgrade</code> with <code>ANSIBLE_SERIAL</code> set."
        verdict: "best"
        why: "The image pull is not part of <code>upgrade</code>; the page says: run <code>kolla-ansible pull</code> first. In the rolling upgrade, restarts happen per batch only if <code>ANSIBLE_SERIAL</code> is set."
      - text: "Run <code>kolla-ansible pull</code> first, then <code>upgrade</code> without <code>ANSIBLE_SERIAL</code>."
        verdict: "risky"
        why: "Pulling first is right, but restarts happen per batch only if <code>ANSIBLE_SERIAL</code> is set: the TODO in <code>rolling_upgrade.yml</code> admits they are not serialised."
      - text: "Skip <code>pull</code> and run <code>upgrade</code> directly, as suggested."
        verdict: "avoid"
        why: "The image pull is not part of <code>upgrade</code>: <code>start_container</code> pulls only if the image is absent, and <code>recreate_or_restart_container</code> pulls a missing image just before stopping the old container. Otherwise each host downloads lazily during the handler phase, which lengthens every restart window."
    see: "7-upgrade-path-specifics"
quiz:
  - q: "A change of nova-compute's <code>nova.conf</code> is applied. Which containers restart on the compute?"
    options: ["Only <code>nova_compute</code>", "<code>nova_compute</code>, and through loop-notify <code>nova_libvirt</code> and <code>nova_ssh</code>"]
    answer: 1
    explain: "Any change of nova-compute's <code>nova.conf</code>, <code>config.json</code> or image restarts <code>nova_compute</code> and, through loop-notify, <code>nova_libvirt</code> and <code>nova_ssh</code> <span class=\"ev ev-code\">CODE</span>."
    see: "24-operational-dependencies-what-restarts-what"
  - q: "Does rotating <code>nova_keystone_password</code> restart nova containers on the computes?"
    options: ["Yes: it is rendered in <code>[service_user]</code> of the compute <code>nova.conf</code>", "No: it appears only in the API-level template"]
    answer: 0
    explain: "Unlike Ussuri, <code>nova_keystone_password</code> now reaches every compute through <code>[service_user]</code>. Rotating it restarts <code>nova_compute</code>, and through loop-notify <code>nova_libvirt</code> and <code>nova_ssh</code>, on every compute."
    see: "23-configuration-dependencies-inputs-that-change-novas-files"
  - q: "What is the effective stop timeout of the <code>nova_libvirt</code> container?"
    options: ["10 s", "60 s", "300 s"]
    answer: 1
    explain: "Effective stop timeout is 60 s <span class=\"ev ev-code\">CODE</span>: <code>docker stop</code> sends SIGTERM to dumb-init and, after 60 s, SIGKILL to dumb-init."
    see: "5-nova-libvirt-why-its-restart-is-special"
---

# Nova deep dive

Nova is split into two roles and ten plays. It is the component with the most hosts (every compute), the most coupling
(Glance, Neutron, Placement, Cinder, Keystone, RabbitMQ, MariaDB) and the highest VM-impact risk.

> [!NOTE]
> **Key answers**
>
> - **What restarts what:** any change of nova-compute's `nova.conf`, `config.json` or image restarts `nova_compute`
>   and, through loop-notify, `nova_libvirt` and `nova_ssh` [CODE]
>   ([§2.4](#24-operational-dependencies-what-restarts-what)).
> - **Do running VMs survive a `nova_libvirt` restart?** [NOT AVAILABLE]. What the code shows about the container is
>   [CODE]: `pid_mode: host`, `cgroupns_mode: host`, state on named volumes, a start path that is passive towards
>   running guests, the 60 s Docker stop timeout, the restart handler's retries
>   ([§5](#5-nova-libvirt-why-its-restart-is-special)).
> - **Which inputs change `nova.conf` on every compute** (RabbitMQ group membership, several global `enable_*` flags,
>   endpoints and service passwords, `nova_keystone_password` through `[service_user]`, operator overrides) and which do
>   not reach the nova containers on compute hosts (the memcached membership, MariaDB settings):
>   [§2.3](#23-configuration-dependencies-inputs-that-change-novas-files).
> - **The ten nova plays:** which play runs on which action (plays 6–10 run on upgrade only), what the bootstrap
>   one-shots run, and how compute discovery works, once per batch
>   ([§4](#4-the-nova-plays-step-by-step-ansiblenovayml)).
> - **Live migration, resize and consoles:** the containers each one depends on; whether a `nova_libvirt` or `nova_ssh`
>   restart interrupts operations in progress is [NOT AVAILABLE] ([§6](#6-live-migration-resize-and-consoles)).
> - **Upgrade:** the image pull is not part of `upgrade`; run `kolla-ansible pull` first
>   ([§7](#7-upgrade-path-specifics)).

---

## 1. Components, roles, containers and placement

| Component | Container | Role | Inventory group (default) | Placement variable | Notable container flags | Evidence |
|---|---|---|---|---|---|---|
| nova-api (+ metadata API) | `nova_api` | `nova` | `nova-api` → `nova` → `control` | `group: nova-api` | **privileged**, `/lib/modules`; runs under Apache (`nova-api.json.j2:3`) | `roles/nova/defaults/main.yml:3-40`, volumes `:136-142` |
| nova-scheduler | `nova_scheduler` | `nova` | `nova-scheduler` | `group` | – | `:41-48` |
| nova-super-conductor | `nova_super_conductor` | `nova` | `nova-super-conductor` | `enabled: enable_cells` (default `no`) | – | `:49-56` |
| nova-conductor (cell) | `nova_conductor` | `nova-cell` | `nova-conductor` | `group: nova_cell_conductor_group` | – | `roles/nova-cell/defaults/main.yml:45-52` |
| nova-novncproxy | `nova_novncproxy` | `nova-cell` | `nova-novncproxy` | `enabled: nova_console == 'novnc'` | – | `:22-29` |
| nova-spicehtml5proxy | `nova_spicehtml5proxy` | `nova-cell` | `nova-spicehtml5proxy` | `nova_console == 'spice'` | – | `:30-37` |
| nova-serialproxy | `nova_serialproxy` | `nova-cell` | `nova-serialproxy` | `enable_nova_serialconsole_proxy` | – | `:38-44` |
| nova-compute | `nova_compute` | `nova-cell` | `compute` | `group: nova_cell_compute_group`; `enabled: not enable_nova_fake` | **privileged**, **`ipc_mode: host`**, `LIBGUESTFS_BACKEND=direct`, `/dev`, `/run:shared`, `/lib/modules`, `iscsi_info` (if iscsid), `nova_instance_datadir_volume` on `/var/lib/nova` (the `nova_compute` volume while the libvirt container is enabled, `group_vars/all.yml:1063`), `nova_libvirt_volume` on `/var/lib/libvirt` (the `libvirtd` volume, same condition, `:432`) | `:53-64`, volumes `:393-405` |
| nova-libvirt | `nova_libvirt` | `nova-cell` | `compute` | `enabled: enable_nova_libvirt_container` (default `nova_compute_virt_type in ['kvm', 'qemu']`, `group_vars/all.yml:724`) | **privileged**, **`pid_mode: host`**, **`cgroupns_mode: host`**, `/dev`, `/run:shared`, **`/sys/fs/cgroup` (rw)**, `libvirtd:/var/lib/libvirt`, `nova_libvirt_qemu:/etc/libvirt/qemu`, instance datadir; healthcheck `virsh version --daemon` | `:3-13`, volumes `:346-360`, healthcheck `:259` |
| nova-ssh | `nova_ssh` | `nova-cell` | `compute` | `enable_nova_ssh` (default yes) | sshd on port 8022 (`nova_ssh_port`, `:454`), listening on `api_interface_address` and, when it differs, `migration_interface_address` | `:14-21`; `templates/sshd_config.j2:1-5` |
| nova-compute-ironic | `nova_compute_ironic` | `nova-cell` | `nova-compute-ironic` | `enable_ironic` and cell match | – | `:65-72` |

Cells: `nova_cell_name` is empty by default (a single cell named `''`, the pre-Train layout). For multi-cell, every
`nova_cell_*_group` variable points at a per-cell group (`roles/nova-cell/defaults/main.yml:95-134`). `enable_cells`
then deploys `nova_super_conductor` at the API level.

---

## 2. Dependency classification

### 2.1 Installation (deploy-time) dependencies

What must work **while Kolla runs** the nova plays:

| Dependency | Used by | Evidence | Failure mode |
|---|---|---|---|
| MariaDB (through the VIP) + `kolla_toolbox` on the first `nova-api` host (`run_once`) and the first `nova-conductor` host | `mysql_db` / `mysql_user` through `kolla_toolbox`, logged in as `database_user` (`nova_cell_database_admin_user` = `database_user` for the cell; there is no ProxySQL shard user in Yoga) | `roles/nova/tasks/bootstrap.yml:2-45`; `roles/nova-cell/tasks/bootstrap.yml:2-33`; `roles/nova-cell/defaults/main.yml:139` | play aborts; cell play has `any_errors_fatal: true` (`nova.yml:75`) |
| RabbitMQ (first host of `nova_cell_rpc_group_name`) | vhost/user creation via `service-rabbitmq`, delegated | `roles/nova-cell/tasks/rabbitmq.yml:2-29` | cell bootstrap fails, all hosts fail |
| Keystone, through `keystone_admin_url` on port 35357 (`openstack_auth.auth_url`, `group_vars/all.yml:933-934`) | `service-ks-register` (services `nova` and **`nova_legacy`**, always registered; user `nova` with role `admin` in project `service`, plus role `service` granted to `nova` in project `service`) | `roles/nova/tasks/register.yml`; `defaults/main.yml:195-218` | retries 5 × 10 s, then fail (`roles/service-ks-register/defaults/main.yml:38-40`) |
| Docker registry (only if the image is absent) | bootstrap and service containers | `start_container` pulls if the image is absent (`module_utils/kolla_docker_worker.py:672-674`) | fail |
| **Running `nova_conductor` on `groups[nova_cell_conductor_group][0]`** | `discover_hosts` uses `docker exec nova_conductor` | `roles/nova-cell/tasks/discover_computes.yml:14-21` | discovery fails (`any_errors_fatal`) |
| **Running `kolla_toolbox` on that conductor** + Keystone + nova-api | `openstack compute service list` to wait for compute registration | `roles/nova-cell/tasks/wait_discover_computes.yml:8-42` | 20 retries × 10 s, then fail only the hosts that did not register (`:46-68`) |
| Facts of all RabbitMQ, memcached and loadbalancer hosts | transport URLs, memcache lists, haproxy backends | `group_vars/all.yml:223,233`; `roles/nova-cell/defaults/main.yml:182-183` | templating error. This is why `gather-facts.yml` gathers facts for all hosts even with `--limit` (`gather-facts.yml:23-48`) |

### 2.2 Runtime dependencies (what Nova needs to *operate*)

```mermaid
flowchart LR
  subgraph Ctl["Controllers"]
    API["nova_api<br/>(+metadata)"] ; SCH["nova_scheduler"] ; CON["nova_conductor"] ; VNC["nova_novncproxy"]
  end
  subgraph Cmp["Each compute"]
    CMP["nova_compute"] -->|"qemu+tcp/tls :16509/16514<br/>(SASL)"| LV["nova_libvirt (libvirtd + qemu)"]
    SSH["nova_ssh :8022"]
  end
  API -->|"SQL nova_api + cell0 (VIP)"| DB[("MariaDB")]
  CON -->|"SQL nova (cell) + nova_api (VIP)"| DB
  SCH -->|"SQL nova_api"| DB
  API & SCH & CON & CMP -->|RPC| MQ[["RabbitMQ (all nodes)"]]
  API & SCH & CON -.notifications.-> MQ
  API -->|token validation| KS["Keystone (VIP)"]
  API --- MC[("memcached")]
  SCH -->|allocation candidates| PL["Placement (VIP)"]
  CMP -->|resource providers, inventories| PL
  API & CMP -->|"images (VIP)"| GL["Glance"]
  API & CMP -->|ports, vif plugging| NE["Neutron server"]
  NE -->|"network-vif-plugged events"| API
  API & CMP -->|volume attach| CI["Cinder"]
  CMP -->|vif plug| OVS[("Open vSwitch on the host")]
  VNC -->|console tunnel| LV
  LV <-->|"live migration (migration_interface)"| LV2["other computes' libvirt"]
  SSH <-->|"resize / cold migrate (8022)"| SSH2["other computes' nova_ssh"]
```

| Nova component | Requires at runtime | Evidence (template) |
|---|---|---|
| nova-api | MariaDB (`nova_api` and `nova_cell0`), RabbitMQ, Keystone (authtoken + memcached), Placement, Glance, Neutron, Cinder | `roles/nova/templates/nova.conf.j2:24,58-64,66-77,79-91,93-104,106-127,176-186` |
| nova-scheduler | MariaDB (`nova_api`), RabbitMQ, Placement. Filters: Kolla leaves `[filter_scheduler] enabled_filters` unset by default, so Nova's upstream default applies; [NOT AVAILABLE] that default list (upstream Nova is not in these sources) | `nova.conf.j2:26-34` overrides `enabled_filters` only when `enable_blazar` (adds `BlazarFilter`) or `enable_nova_fake` is set; both default to `no` (`group_vars/all.yml:635,765`). `discover_hosts_in_cells_interval = -1` (`:173`): **the scheduler never discovers hosts by itself** |
| nova-conductor (cell) | MariaDB (cell DB, and the API DB because `nova_cell_conductor_has_api_database: yes`), RabbitMQ | `roles/nova-cell/templates/nova.conf.j2:137-152` |
| nova-compute | RabbitMQ (**no DB access**: the `[database]` section is excluded for `nova-compute*`), Keystone, Placement, Glance, Neutron, Cinder, local libvirt, local OVS | `nova-cell/templates/nova.conf.j2:37,100-135,136-137,213-223,262-273`; libvirt `connection_uri` in `nova.conf.d/libvirt.conf.j2:1-9` |
| nova-libvirt | `/dev/kvm` (udev rule `99-kolla-kvm.rules`), the `br_netfilter` module, Ceph (if `nova_backend: rbd`: `ceph.conf`, secret XML/base64 in `nova-libvirt/secrets`) | `nova-cell/tasks/config-host.yml:2-53`, `external_ceph.yml` |
| nova-novncproxy | Reaches libvirt VNC on each compute (`server_listen`/`server_proxyclient_address = api_interface_address`) | `nova-cell/templates/nova.conf.j2:42-54` |

### 2.3 Configuration dependencies (inputs that change Nova's files)

These change `nova.conf` on **every compute**. The result is a restart of `nova_compute` (and, through loop-notify,
`nova_libvirt` and `nova_ssh`) on every compute during the next run that executes the nova-cell play:

| Input | Template line | Why it is "global" |
|---|---|---|
| RabbitMQ group membership, user, password, port | `transport_url` (`nova-cell/templates/nova.conf.j2:37,179`) | `nova_cell_rpc_transport_url` / `nova_cell_notify_transport_url` list every host of `nova_cell_rpc_group_name`, default `om_rpc_group` = `rabbitmq` (`roles/nova-cell/defaults/main.yml:164-183`, `group_vars/all.yml:220`). Within Nova, the global `rpc_transport_url` (`group_vars/all.yml:223`) is used only by the API-level nova role (`roles/nova/templates/nova.conf.j2:24`), so overriding it does not change the compute `nova.conf` |
| `enable_ceilometer`, `enable_designate` (through `designate_enable_notifications_sink`, `group_vars/all.yml:1020`), `enable_neutron_infoblox_ipam_agent`, `enable_vitrage` | `[oslo_messaging_notifications]` driver/topics and `[notifications]` (`:178-185,225-229`); topics from `nova_notification_topics` (`roles/nova-cell/defaults/main.yml:500-508`) | global flags |
| `enable_watcher` (only with `enable_ceilometer`), `enable_cinder`, `enable_osprofiler`, `enable_barbican`, `enable_cells` | `:32-34,106,230,238,247` | global flags. `enable_barbican` also changes the `common` role's fluentd input list and cron `logrotate.conf` (`roles/common/defaults/main.yml:142-143,205`, `roles/common/tasks/config.yml:159`). In Yoga `common` is its own play tagged `common` (`site.yml:92-103`) and the nova roles have no `meta/` (no role dependency), so a nova run does not touch `cron`, `fluentd` or `kolla_toolbox`; an untagged or `-t common` run restarts them on every host of the `common` play ([R2](../risk/risk-register.md#r2)) [CODE] |
| Glance, Neutron, Placement, Keystone endpoints and service passwords (`placement_keystone_password`, `neutron_keystone_password`, `cinder_keystone_password`, `nova_keystone_password`, `metadata_secret`) | `[glance]`, `[cinder]`, `[neutron]`, `[placement]`, `[service_user]` (`:116,121,133,217,262-273`) | `passwords.yml` and VIP/FQDN settings |
| `nova_console`, `enable_nova_serialconsole_proxy`, `kolla_external_fqdn`, `public_protocol` | `[vnc]`/`[spice]`/`[serial_console]` (`:42-80`) | console URLs embed the external FQDN |
| `libvirt_tls`, `libvirt_enable_sasl`, `migration_interface`, `nova_backend`, Ceph settings | `nova.conf.d/libvirt.conf.j2`, `libvirtd.conf.j2`, `qemu.conf.j2` | change the libvirt **and** compute containers |
| Operator overrides | `/etc/kolla/config/global.conf`, `nova.conf`, `nova/nova-compute.conf`, `nova/<host>/nova.conf` | merge order in `nova-cell/tasks/config.yml:60-67` |

Inputs that do **not** reach the nova containers on compute hosts: the memcached membership (no memcache settings
in the nova-cell template; it does reach computes through `neutron.conf` of the Neutron agents and `ceilometer.conf`,
`roles/neutron/templates/neutron.conf.j2:126`, `roles/ceilometer/templates/ceilometer.conf.j2:56`) and MariaDB
settings (no `[database]` on computes). Unlike Ussuri, `nova_keystone_password` now **does** reach every compute: the
nova-cell template renders it in `[service_user]` for every nova-cell service, `nova_compute` included
(`roles/nova-cell/templates/nova.conf.j2:262-273`), as the API-level template does for `nova_api`, `nova_scheduler`
and `nova_super_conductor` (`roles/nova/templates/nova.conf.j2:112-127,208-219`). Rotating it therefore restarts
`nova_compute`, and through loop-notify `nova_libvirt` and `nova_ssh`, on every compute. It also reaches computes
through the `[nova]` section of the Neutron agents' `neutron.conf` (`roles/neutron/templates/neutron.conf.j2:91`).

### 2.4 Operational dependencies (what restarts what)

| Trigger | Restarted on computes | Restarted on controllers | Evidence |
|---|---|---|---|
| Any change of `nova-compute`'s `nova.conf` / `config.json` / image | `nova_compute` **+ `nova_libvirt` + `nova_ssh`** (loop-notify), then "Checking libvirt container is ready" and "Create libvirt SASL user" | – | [CODE] `roles/nova-cell/tasks/config.yml:43-75`, `check-containers.yml:2-22`, `handlers/main.yml:74-168`; loop-notify, [Tags §2.4](../risk/tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code) |
| Change of `/etc/kolla/config/nova.conf` or a global flag | all three on every compute | nova_api, nova_scheduler, nova_conductor, nova_novncproxy (+ super conductor if `enable_cells`) | [CODE] only the nova and nova-cell roles merge `/etc/kolla/config/nova.conf` (`roles/nova/tasks/config.yml:72`, `roles/nova-cell/tasks/config.yml:64`), so a plain override restarts only nova containers. A flag such as `enable_barbican` also changes `common`'s files, but `common` is no longer a role dependency of nova: its containers (`cron`, `fluentd`, `kolla_toolbox`) restart only when the `common` play runs (`site.yml:92-103`; [§2.3](#23-configuration-dependencies-inputs-that-change-novas-files)) |
| Scheduler-only override | – | `nova_scheduler` **+ `nova_api`** (loop-notify; + `nova_super_conductor` on a host where it runs) | [CODE] `roles/nova/tasks/config.yml:64-82`, `roles/nova/tasks/check-containers.yml:2-21`; loop-notify, [Tags §2.4](../risk/tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code) |
| New image for nova-compute (after `pull`) | `nova_compute` recreated, `nova_libvirt` + `nova_ssh` restarted | – | [CODE] `compare_image` makes the check report changed (`module_utils/kolla_docker_worker.py:208-223`, `module_utils/kolla_docker_worker.py:113-119`); `recreate_or_restart_container` recreates `nova_compute`, whose image differs, and restarts the other two with a Docker API stop and start under `COPY_ALWAYS` (`module_utils/kolla_docker_worker.py:648-670,824-836`, `group_vars/all.yml:43`); loop-notify, [Tags §2.4](../risk/tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code) |
| Any `deploy`/`reconfigure` with `nova` or `nova-api` tag, even with no change | – | `nova_scheduler` receives `SIGHUP` (cell-cache refresh) | `roles/nova/tasks/refresh_scheduler_cell_cache.yml:4-12`; play tags and `kolla_action` condition in `nova.yml:140-156` |
| Libvirt TLS certificate change | `nova_libvirt` + `nova_compute` (+ `nova_ssh` by loop-notify) | – | `nova-cell/tasks/config-libvirt-tls.yml:2-46` |
| Ceph keyring / `ceph.conf` / secret change | `nova_compute` **+ `nova_libvirt` + `nova_ssh`**, then the two libvirt handlers above. The files are listed in the `config.json` of nova-compute or nova-libvirt, so "Check nova-cell containers" finds `kolla_set_configs --check` drift and loop-notifies all three. Exception: the cinder keyring file is not in nova-compute's `config.json`, and its key reaches libvirt only through the cinder secret in `nova-libvirt/secrets`. A key change therefore still restarts all three; an edit that leaves the key unchanged restarts only `nova_compute` (direct notify) | – | `nova-cell/tasks/external_ceph.yml:44-96,121-194`, `check-containers.yml:2-22`, `templates/nova-compute.json.j2:15-27`, `nova-libvirt.json.j2:45-58` (same mechanism as the first row). Without the libvirt container (`enable_nova_libvirt_container` false), the secrets go to the host's `/etc/libvirt/secrets` and notify "Reload libvirtd" instead (`external_ceph.yml:182-194`, `handlers/main.yml:143-149`) |

---

## 3. What must be available before Nova can operate

Ordered by necessity. What Kolla configures is [CODE] (templates cited in
[§2.2](#22-runtime-dependencies-what-nova-needs-to-operate)); upstream Nova behaviour is not in these sources and is
marked [NOT AVAILABLE]:

1. **MariaDB (through HAProxy and the VIP; Yoga has no ProxySQL, `mariadb_loadbalancer: "haproxy"`,
   `group_vars/all.yml:406`)** with the `nova_api`, `nova_cell0` and `nova` (cell) schemas migrated.
   [NOT AVAILABLE] Whether API, scheduler and conductor fail without it, and whether computes keep running VMs and
   whether their state reporting through the conductor fails.
2. **RabbitMQ** with the cell vhost and user. All RPC between API, scheduler, conductor and compute uses it.
   [NOT AVAILABLE] Whether computes also report liveness over it, with the service heartbeat going through the
   conductor.
3. **Keystone + memcached.** The API-side `nova.conf` has `[keystone_authtoken]` with memcached as token cache
   (`roles/nova/templates/nova.conf.j2:106-127`); nova-compute's `[cinder]`, `[neutron]`, `[placement]` and
   `[service_user]` sections carry Keystone credentials (`roles/nova-cell/templates/nova.conf.j2:110,126,215,264`). [NOT
   AVAILABLE] Whether API
   requests, and nova-compute's calls to those services, fail without Keystone.
4. **Placement.** The scheduler's allocation candidates and nova-compute's resource-provider updates.
   [NOT AVAILABLE] Whether scheduling stops and computes log errors without it.
5. **Cell mapping and host mapping.** `map_cell0`, `create_cell` and **`discover_hosts`**. The scheduler does not
   discover hosts by itself (`discover_hosts_in_cells_interval = -1`). [NOT AVAILABLE] Whether a compute that was not
   discovered, and so is not in a host mapping, gets no instances.
6. **Neutron server + an L2 agent on the compute** (neutron-openvswitch-agent + OVS, or ovn-controller).
   [NOT AVAILABLE] Whether instance boot waits for the `network-vif-plugged` event: Kolla sets `vif_plugging_is_fatal`
   nowhere in Yoga (no match under `ansible/`; the Ussuri `nova-hyperv` role, the only one that set it, no longer
   exists under `ansible/roles/`), and Nova's default is not in these sources.
7. **Glance** for image-backed boots. **Cinder** for volume-backed boots.
8. **libvirt (+ KVM, `br_netfilter`, udev rule)** on the compute. [NOT AVAILABLE] Whether nova-compute fails to start
   its driver without libvirt.

---

## 4. The nova plays step by step (`ansible/nova.yml`)

| # | Play (lines) | Hosts | Runs on | Key tasks (evidence) |
|---|---|---|---|---|
| 1 | Bootstrap nova API databases (`29-61`) | `nova-api` | deploy, reconfigure; upgrade → `bootstrap_upgrade` | `mysql_db` nova_api/cell0 (`run_once`); grants; `nova-api-bootstrap` config (`run_once`); `nova_api_bootstrap` one-shot container (`run_once`, `roles/nova/tasks/bootstrap_service.yml:2-21`); `nova-manage cell_v2 map_cell0` in a one-shot `nova_api_map_cell0` container, delegated to `groups['nova-api'][0]`, reported changed unless the output says "Cell0 is already setup"; `nova_api_bootstrap` runs again only if `map_cell0` reported changed (`map_cell0.yml:2-26`). There is no `list_cells`/`update_cell` step for cell0 in Yoga, so a changed cell0 DB connection is not re-applied |
| 2 | Bootstrap nova cell databases (`63-96`) | `nova-conductor` | deploy, reconfigure; upgrade | cell DB/user on the first conductor; RabbitMQ vhost/user; `nova_cell_bootstrap` one-shot (cell DB sync); `list_cells` → `create_cell` or `update_cell` (only if the MQ or DB URL changed) |
| 3 | Apply role nova (`99-114`) | `nova-api`, `nova-scheduler`, `nova-super-conductor` | every action | standard role: register, config, check-containers, flush |
| 4 | Apply role nova-cell (`117-135`) | `compute`, `nova-compute-ironic`, `nova-conductor`, consoles | every action | config-host, config, check, flush, **wait for compute registration + discover_hosts** (`roles/nova-cell/tasks/deploy.yml:1-37`). There is no `post-config.yml` in Yoga |
| 5 | Refresh scheduler cell cache (`140-156`) | `nova-scheduler` | deploy, reconfigure | `kill -HUP $(docker inspect … nova_scheduler)` |
| 6 | Reload super conductor (`164-181`) | `nova-super-conductor` | upgrade | `recreate_or_restart` to drop the RPC pin |
| 7 | Reload cell services (`183-205`) | computes, conductors, consoles | upgrade | same |
| 8 | Reload API services (`207-225`) | api, scheduler | upgrade | same |
| 9 | API online data migrations (`230-247`) | `nova-api[0]` | upgrade | `nova_api_online_data_migrations` one-shot |
| 10 | Cell online data migrations (`253-272`) | `nova-conductor` (first) | upgrade | `any_errors_fatal` |

**Bootstrap one-shots.** `nova_api_bootstrap` and `nova_cell_bootstrap` run with `KOLLA_UPGRADE` set on deploy,
reconfigure and upgrade alike (`roles/nova/tasks/bootstrap_service.yml:11`,
`roles/nova-cell/tasks/bootstrap_service.yml:11`). The nova-api image then runs `nova-manage api_db sync` and
`nova-manage db sync --local_cell`, whose `[database]` is cell0 (kolla `docker/nova/nova-api/extend_start.sh:16-20`;
`roles/nova/templates/nova.conf.j2:93-94`). The nova-conductor image runs `nova-manage db sync --local_cell` (kolla
`docker/nova/nova-conductor/extend_start.sh:9-12`). Neither runs online data migrations. Only plays 9 and 10 do, on
upgrade, by setting `KOLLA_OSM` (`roles/nova/tasks/online_data_migrations.yml:11`,
`roles/nova-cell/tasks/online_data_migrations.yml:11`). No nova task sets
`KOLLA_BOOTSTRAP`, so the images' bootstrap branches, which would add online data migrations, are never used. See [Kolla
images §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run).

**Discovery mechanics** (`roles/nova-cell/tasks/deploy.yml:19-37`, `wait_discover_computes.yml`,
`discover_computes.yml`):

- It runs once per **batch** on the first compute of the batch (`all_computes_in_batch[0]`), delegated to the first
  conductor of the cell.
- It waits until `openstack compute service list --service nova-compute` contains every compute of the batch, keyed
  by `ansible_facts.nodename`. It tries 20 times at 10 s intervals (up to about 200 s).
- Then it runs `nova-manage cell_v2 discover_hosts --by-service --cell_uuid …` once.
- A compute that did not register **fails only that host**, unless `nova_compute_registration_fatal: true`.

---

## 5. nova-libvirt: why its restart is special

Facts [CODE]:

- **`pid_mode: host`, `cgroupns_mode: host`, privileged, `/sys/fs/cgroup` mounted read-write**
  (`roles/nova-cell/defaults/main.yml:3-13,353`). The restart handler passes both modes (`handlers/main.yml:103-104`).
  QEMU processes are started by libvirtd *inside* this container. The container exists only while
  `enable_nova_libvirt_container` is true (default for `nova_compute_virt_type` `kvm`/`qemu`, `group_vars/all.yml:724`);
  otherwise Kolla expects a host libvirt and nothing below applies.
- **Persistent state lives on named volumes.** The `libvirtd` volume holds `/var/lib/libvirt` and the
  `nova_libvirt_qemu` volume holds domain XML in `/etc/libvirt/qemu`. Instance disks sit in
  `nova_instance_datadir_volume` (`/var/lib/nova`; the `nova_compute` named volume by default,
  `group_vars/all.yml:1063`). All of them survive a container recreate (`defaults/main.yml:355-358`). One more location
  matters for a restart and is not a named volume. The host's `/run` is bind-mounted `:shared`
  (`defaults/main.yml:351`), so whatever libvirtd writes under `/run` is on the host and survives a restart or
  recreate; the readiness handler checks `/run/libvirtd.pid` (`handlers/main.yml:119-128`). [NOT AVAILABLE] Whether
  the image's `/var/run` is a symlink to `/run`, which would put the running-domain state in `/var/run/libvirt` on that
  bind mount, lost only on a host reboot. The Dockerfiles do not show this. The SASL DB, by contrast, stays in the
  container layer (see below).
- **The image start path is passive towards running guests.** `kolla_start` runs `kolla_set_configs`,
  `kolla_copy_cacerts` and the nova-libvirt `extend_start.sh`, then `exec`s `/usr/sbin/libvirtd --listen` (kolla
  `docker/base/start.sh:11-24`; `templates/nova-libvirt.json.j2:2`). `kolla_set_configs` deletes and rewrites only the
  `dest` paths of `nova-libvirt.json.j2`, which are all config files, and merges `/etc/libvirt/secrets` (kolla
  `docker/base/set_configs.py:148-153`;
  [Kolla images §5.1](../concepts/kolla-images.md#51-nova-libvirt-the-start-path-is-passive)).
  `extend_start.sh` only mounts xenfs if that module is loaded and creates the log file (kolla
  `docker/nova/nova-libvirt/extend_start.sh:3-16`); the Ussuri `/dev/kvm` ownership fix is gone from the image and
  replaced by a host udev rule (`roles/nova-cell/tasks/config-host.yml:35-58`). None of these steps touches cgroups,
  QEMU processes, `/var/run/libvirt`, `/var/lib/libvirt` or `/etc/libvirt/qemu`, and `qemu.conf.j2`/`libvirtd.conf.j2`
  set no cgroup option. Whether guests survive is therefore decided by the stop path, by where libvirt's defaults
  placed QEMU, and by libvirtd's reconnect on start. Start path in detail: [Kolla images
  §5](../concepts/kolla-images.md#5-per-image-start-behaviour).
- **The restart handler retries 5 times.** "Restart nova-libvirt container" uses `retries: 5 / until: success`. The
  in-code note says: *"retry 5 to remove nova_libvirt container because when guests running, nova_libvirt will raise
  error even though it is removed"* (`roles/nova-cell/handlers/main.yml:92-116`). The authors therefore expect running
  guests during libvirt restarts.
- **After every libvirt restart or recreate, two handlers run** when `libvirt_enable_sasl` is true (the default):
  "Checking libvirt container is ready" (`ls /run/libvirtd.pid` inside the container, up to 10 retries) and
  `Create libvirt SASL user` (`saslpasswd2` inside the container) (`handlers/main.yml:96,116,119-141`). The SASL DB is
  `/etc/libvirt/passwd.db` (`templates/sasl.conf.j2:2`). It is on no volume (under `/etc/libvirt` only `qemu/` and `secrets/` are,
  `defaults/main.yml:358-359`) and no kolla image step creates it. It survives a plain restart (Docker stop and start of the same
  container) and is lost on every recreate: changed image or parameters, or `config_strategy: COPY_ONCE`
  (`module_utils/kolla_docker_worker.py:648-670`). The in-code note says the SASL user must exist for nova-compute to
  start (`handlers/main.yml:130`).
- **Effective stop timeout is 60 s** ([Repository architecture
  §6](../concepts/repository-architecture.md#6-custom-modules--container-lifecycle-via-kolla_docker),
  [R24](../risk/risk-register.md#r24)), and both signals go to dumb-init. The container's main process is
  `dumb-init --single-child -- kolla_start` (kolla `docker/base/Dockerfile.j2:428,456`; `use-dumb-init` defaults to
  True, kolla `kolla/common/config.py:160`). `kolla_start` `exec`s libvirtd (kolla `docker/base/start.sh:24`), so
  libvirtd is dumb-init's direct child. Yoga has no systemd unit per container: a stop, a restart and the stop before a
  recreate all call the Docker API `stop` with `graceful_timeout` (`module_utils/kolla_docker_worker.py:803-816,824-836`),
  which is `docker_graceful_timeout`, 60 s by default (`group_vars/all.yml:145,157`). Between host reboots Docker's
  `unless-stopped` restart policy brings the container back (`group_vars/all.yml:122,155`). [NOT AVAILABLE] Docker's stop
  semantics (signal, then kill after the timeout) and whether libvirtd itself is SIGKILLed if it is still running then
  (the cgroup kill below).
- **Libvirt is restarted before nova-compute.** In the handler order `nova-libvirt` comes before `nova-compute`
  (`handlers/main.yml:92,151`), so during the window nova-compute is still running against a libvirtd that is going
  away.
- **Kolla ships, but does not install by default, a guest shutdown helper.** `tools/kolla-libvirt-guests.service`
  (with `virt-guest-shutdown.target`) is for host shutdown: on stop it stops `nova_compute`, then runs
  `libvirt-guests.sh shutdown` inside `nova_libvirt` (`tools/kolla-libvirt-guests.service:15-19`). The optional
  standalone playbook `tools/setup-compute-libvirt.yml` (hosts: `compute`) copies the unit and the target to
  `/usr/lib/systemd/system` and enables and starts them (`tools/setup-compute-libvirt.yml:5-24`), but no kolla-ansible
  action (deploy, reconfigure, upgrade, ...) runs it, and `setup.cfg` `data_files` leaves these files out of a pip
  install (`setup.cfg:29-40`). The units exist on a compute only if the operator runs that playbook by hand from a
  source checkout.
- **New since Ussuri: `kolla-ansible nova-libvirt-cleanup`.** It runs `ansible/nova-libvirt-cleanup.yml`
  (`tools/kolla-ansible:202,562-564`), the `nova-cell` tasks `libvirt-cleanup.yml`, meant for removing a *disabled*
  `nova_libvirt` container; by default it fails if VMs are running (`nova_libvirt_cleanup_running_vms_fatal: true`) and
  keeps the volumes (`nova_libvirt_cleanup_remove_volumes: false`) (`roles/nova-cell/defaults/main.yml:575,577`).

What happens to running VMs is **not established by these sources** [NOT AVAILABLE]:

- [NOT AVAILABLE: dumb-init and containerd behaviour are not in these sources] Whether dumb-init forwards SIGTERM to
  libvirtd only and exits when libvirtd does, so that the 60 s SIGKILL matters only if libvirtd hangs; whether QEMU
  gets either signal directly; and whether, under `pid_mode: host`, the runtime kills whatever is still in the
  container's cgroup when its init exits, which would make VM survival depend on QEMU's cgroup membership at stop
  time rather than on the 60 s timer.
- [NOT AVAILABLE: libvirt and systemd behaviour are not in these sources] Where libvirtd puts QEMU processes, and so
  whether QEMU survives the stop of the libvirtd container: with libvirt's systemd integration, libvirtd may ask the
  host's systemd-machined over D-Bus to put each QEMU process in its own `machine.slice` scope on the *host* cgroup
  tree, or, without machined, write the cgroups directly. [CODE] Four settings give the container the host's view:
  the host `/run` bind mount (`defaults/main.yml:351`), `pid_mode: host` (`:8`, QEMU PIDs are host PIDs),
  `cgroupns_mode: host` (`:9`, the host cgroup namespace) and `/sys/fs/cgroup` mounted rw (`:353`). [NOT AVAILABLE]
  Whether, on start, libvirtd re-attaches to running domains
  from the status XML under `/var/run/libvirt/qemu` (on the host `/run` only if `/var/run` is that symlink, see above)
  and the monitor sockets under `/var/lib/libvirt/qemu` (the `libvirtd` volume, `:355`) rather than from the
  persistent definitions in `/etc/libvirt/qemu`, and whether it stops a domain whose monitor it cannot reconnect to.
  [CODE] `stdio_handler = "file"` (`qemu.conf.j2:1`), and the container runs only `libvirtd --listen`
  (`templates/nova-libvirt.json.j2:2`), so Kolla starts no virtlogd in it. [NOT AVAILABLE] Whether running QEMU
  therefore does not depend on a virtlogd. [CODE] The handler note above and `tools/cleanup-containers:5-8` both
  expect QEMU processes to still be running when `nova_libvirt` is stopped or removed.
- [NOT AVAILABLE] Whether surviving QEMU processes keep the old container's mount namespace, so that after a recreate
  with a new image they keep running the old QEMU binary until the guest is stopped and started, hard-rebooted or
  migrated, and whether a reboot inside the guest keeps the same QEMU process.
- [NOT AVAILABLE] Possible risk windows, that is, whether:
  - live migrations in flight fail;
  - attach/detach and snapshot operations in progress fail;
  - `virsh` and nova-compute calls fail until libvirtd is back;
  - on cgroup v2 hosts, or wherever QEMU is still in the container's cgroup at stop, QEMU processes are killed;
  - a libvirtd that does not exit within 60 s of SIGTERM is killed with the container (SIGKILL to dumb-init, then
    the cgroup kill described above), possibly while it writes domain state.

nova-compute start [CODE]: with the default `config_strategy: COPY_ALWAYS` (`group_vars/all.yml:43`), every start of
`nova_compute`, a plain restart included, runs `kolla_set_configs`, and its `permissions` block chowns `/var/lib/nova`
to `nova:nova` recursively: one `chown` per directory and file of the instance datadir
(`roles/nova-cell/templates/nova-compute.json.j2:72-76`; kolla `docker/base/set_configs.py:331-383`). Under
`COPY_ONCE` this happens only on the container's first start. A failed chown is only logged (kolla
`docker/base/set_configs.py:348-352`). [NOT AVAILABLE] Whether, with `enable_shared_var_lib_nova_mnt` (cinder NFS or
Quobyte, `roles/nova-cell/defaults/main.yml:404,560`), the walk also enters the cinder shares still mounted under
`/var/lib/nova/mnt`, and whether start time grows with the number of files, in particular on NFS-backed trees such as
those shares ([Kolla images §6](../concepts/kolla-images.md#6-day-2-consequences) item 10).

nova-compute restart [NOT AVAILABLE: upstream Nova behaviour is not in these sources]:

- Whether running VMs are affected.
- Whether the service is marked down only if the restart exceeds `service_down_time` (Kolla does not set it).
- Whether in-flight operations owned by that compute (boot, resize, migration) fail or are left in a transitional
  task_state.
- Whether, on start, `init_host` reconciles instance state and power state.

---

## 6. Live migration, resize and consoles

| Function | Mechanism in Yoga Kolla | Dependency |
|---|---|---|
| Live migration | libvirt `qemu+tcp://<migration_interface_address>/system` (or `qemu+tls://<migration_hostname>` with `libvirt_tls`), SASL auth by default (`libvirt_enable_sasl: true`; mechanism `DIGEST-MD5`, or `SCRAM-SHA-256` with TLS) (`nova.conf.d/libvirt.conf.j2:1-9`, `roles/nova-cell/defaults/main.yml:524,541-546`) | `nova_libvirt` on **both** source and destination computes, the `migration_interface` network (default `api_interface`, `group_vars/all.yml:253`), matching SASL credentials, and with TLS, hostnames resolvable on every compute (`/etc/hosts` from `bootstrap-servers`, ansible-collection-kolla `roles/baremetal/tasks/pre-install.yml:27-45`, [fact sheet E §3](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#3-etchosts-generation)) |
| Cold migration / resize | `nova_ssh` sshd on port 8022, with keys from `passwords.yml` (`nova_ssh_key`; `roles/nova-cell/templates/id_rsa:1`, `sshd_config.j2:1-5`) | `nova_ssh` on both hosts and a shared instance datadir layout |
| VNC console | `nova_novncproxy` (controllers) → compute `server_proxyclient_address` (`nova-cell/templates/nova.conf.j2:42-54`) | `api_interface` reachable from the proxy hosts. Public URL is built from `kolla_external_fqdn` |
| Scheduling | `nova_scheduler` + Placement + host mappings | discovery must have run for new computes |

Impact of a Kolla run on these:

- A run that restarts `nova_libvirt` (any nova-compute change, by loop-notify) does so on every affected compute.
  With `serial: 0` (`kolla_serial` unset, `nova.yml:132`), that is every compute at once. [NOT AVAILABLE] Whether this
  **interrupts every live migration in
  progress** there ([§5](#5-nova-libvirt-why-its-restart-is-special)).
- [NOT AVAILABLE] Whether a `nova_ssh` restart interrupts resizes or cold migrations that are copying disks.
- Every `deploy`/`reconfigure` with `-t nova` or no tag SIGHUPs the schedulers and runs `discover_hosts`
  (`-t nova-api` only SIGHUPs, `-t nova-cell` only discovers). [NOT AVAILABLE] Whether either affects existing
  instances.

---

## 7. Upgrade path specifics

| Item | Behaviour | Evidence |
|---|---|---|
| `nova-status upgrade check` | Runs as `docker exec -t nova_api nova-status upgrade check` in the **running** `nova_api` container of `nova-api[0]`, before `rolling_upgrade.yml` recreates it: the check is the one shipped in the image that is still running, not in the new image. There is no one-shot container, no `KOLLA_UPGRADE_CHECK` and no image label test in Yoga. The task itself never fails (`failed_when: false`); the next task fails the play if rc ∉ {0,1}, which also happens when `nova_api` is not running on that host. Before it, the upgrade re-runs `service-ks-register` for the grant of the `service` role to `nova` (marked for removal in a later cycle). [NOT AVAILABLE] Whether the running release's `nova-status` checks cover what the target release requires | `roles/nova/tasks/upgrade.yml:2-23` |
| `nova_safety_upgrade: yes` | Stops `nova_api`, `nova_scheduler` and `nova_super_conductor`, and on the cell hosts `nova_conductor`, `nova_novncproxy`, `nova_spicehtml5proxy` and `nova_serialproxy`, before the upgrade. `nova_compute`, `nova_compute_ironic`, `nova_libvirt` and `nova_ssh` keep running. Handlers skip restarts of the stopped services during upgrade; the reload plays start them again. Until then the API, the cell conductors and the consoles are all down | `roles/nova/tasks/upgrade.yml:25-35`; `roles/nova-cell/tasks/upgrade.yml:2-14`; handlers `when: kolla_action != "upgrade" or not nova_safety_upgrade` (`nova/handlers/main.yml:18,36,54`; `nova-cell/handlers/main.yml:18,36,54,72`); `group_vars/all.yml:1064` |
| Rolling upgrade | `config` → `check-containers` → `flush_handlers` (the cell role also runs `config-host` first). Restarts happen per batch only if `ANSIBLE_SERIAL` is set (`tools/kolla-ansible:287,514`). The TODO in `rolling_upgrade.yml:7-10` admits they are not serialised | `roles/nova/tasks/rolling_upgrade.yml`; `roles/nova-cell/tasks/rolling_upgrade.yml` |
| RPC version pin removal | After upgrade, the reload plays restart the super conductor → cell services (conductors, computes, consoles) → API and scheduler (`recreate_or_restart`). On upgrade, the nova-compute restart handlers are followed by a pause of `nova_compute_startup_delay` (30 s) for computes to report versions | `nova.yml:158-225`; `nova-cell/tasks/reload.yml`; `nova-cell/handlers/main.yml:207-225`; `roles/nova-cell/defaults/main.yml:481` |
| Online data migrations | After all cells are upgraded | `nova.yml:227-272` |
| Image pull | Not part of `upgrade`. `start_container` pulls only if the image is absent, and `recreate_or_restart_container` pulls a missing image just before stopping the old container. **Run `kolla-ansible pull` first.** Otherwise each host downloads lazily during the handler phase, which lengthens every restart window | `module_utils/kolla_docker_worker.py:660-667,672-674` |

## Related

- [Reconfigure Nova](../operations/reconfigure-nova.md) (reconfigure Nova, step by step)
- [Tags §2.4](../risk/tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code) (loop-notify)
- [Risk register](../risk/risk-register.md) ([R1](../risk/risk-register.md#r1))
- [Kolla images §5.1](../concepts/kolla-images.md#51-nova-libvirt-the-start-path-is-passive) (nova-libvirt start path)
- [Nova](nova.md#nova-api-level--role-nova) (service cards)
- [Conventions and evidence labels](../start/conventions.md#evidence-labels) (evidence labels)
