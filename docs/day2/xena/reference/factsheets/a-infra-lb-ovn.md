---
title: Fact sheet A
description: Fact sheet for the loadbalancer, haproxy-config, memcached, ovn, ovs-dpdk and service-cert-copy roles and the certificates playbook.
tags: [haproxy, keepalived, memcached, chrony, ovn, handlers, tags, serial]
---

# Fact sheet A

Scope: roles `haproxy` (in Xena the `loadbalancer` role: haproxy and keepalived, and the per-service
`loadbalancer.yml` fan-out), `haproxy-config`, `memcached`, `chrony` (gone in Xena), `ovn` (one role in Xena), `ovs-dpdk`, `service-cert-copy`, and the `certificates.yml` playbook/role.

Sources: kolla-ansible tag `xena-eol` (commit `1eb757f`), kolla `xena-eol`. Paths that start with `ansible/`,
`tools/`, `kolla_ansible/`, `releasenotes/` or `doc/` are relative to the kolla-ansible repository root; other
kolla-ansible paths are relative to `ansible/`. Supported Ansible: ansible-base 2.10 to ansible-core 2.11
(`tools/kolla-ansible:58-59`); this sheet cites ansible-core 2.11.12.

How the evidence was gathered:
- **Code reading.** Every claim cites `path:line`.
- **Ansible semantics.** Tag inheritance, handler order and serial batches cite the ansible-core 2.11.12 source as
  ansible-core 2.11.12 `lib/ansible/<path>:N`. Ansible's own parse of `site.yml` is in
  [list-tags-site.txt](../listings/list-tags-site.txt).
- **Labels.** A claim with a `path:line` citation is a FACT read from the sources. `NOT AVAILABLE` marks what the
  sources do not establish, for example timings and runtime outcomes.

Common mechanics that apply to every role below (all verified in code):
- **All containers use host networking.** `kolla_docker` always uses host networking: `build_host_config` sets
  `'network_mode': 'host'` (`ansible/library/kolla_docker.py:808-810`). "net=host" is therefore never a role flag.
- **A config-only change means a full stop+start.** `config_strategy: "COPY_ALWAYS"` (`ansible/group_vars/all.yml:43`)
  is passed as `KOLLA_CONFIG_STRATEGY` in `docker_common_options` (`ansible/group_vars/all.yml:148-159`). With
  COPY_ALWAYS and no parameter drift, `recreate_or_restart_container` calls `restart_container`
  (`ansible/library/kolla_docker.py:889-911`). **Changed since Ussuri:** that is a Docker API `stop` with `graceful_timeout`, then `start`, of the same container
  (`ansible/library/kolla_docker.py:1065-1077`); there are no systemd units. `graceful_timeout` now keeps the `common_options` value, `docker_graceful_timeout: 60`
  (`library/kolla_docker.py:1214-1244`; `ansible/group_vars/all.yml:145,157`). The Ussuri 10 s effective timeout no
  longer applies ([R24](../../risk/risk-register.md#r24)). **There is no "reload" path anywhere in scope.** The haproxy
  image ships a reload helper, `kolla_ensure_haproxy_latest_config` (kolla `docker/haproxy/Dockerfile.j2:22-23`,
  `docker/haproxy/ensure_latest_config.sh:5-14`), but kolla-ansible Xena never calls it (grep finds no
  caller). The helper would not reload haproxy here anyway: it signals `haproxy-systemd-wrapper` (`:11`), which
  `haproxy_run.sh` does not start (`roles/loadbalancer/templates/haproxy/haproxy_run.sh.j2:9`).
- **`kolla_serial` is only set for two actions.** The CLI passes it only for `upgrade` and `reconfigure`
  (`tools/kolla-ansible:462,471`), from `ANSIBLE_SERIAL`, which defaults to `0` = all hosts at once
  (`tools/kolla-ansible:248`).
- **Handlers fire in definition order across all hosts of the batch in lockstep** (linear strategy).
  - With the default serial 0, a handler restarts that container on **every host of the play at the same time**
    (unless the handler itself selects hosts, as the loadbalancer handlers do, section 1.5).
  - At a flush, ansible-core 2.11.12 walks the play's handler list in definition order and queues each handler on
    every host notified for it, then waits for all of them before the next handler
    (`lib/ansible/plugins/strategy/__init__.py:978-994, :1025-1041`). A notify, including one sent by
    a handler or one that matches a `listen` topic, is recorded while results are processed
    (`lib/ansible/plugins/strategy/__init__.py:614-647`), so a handler defined later and notified that way runs in the
    same flush.
- **Handlers are not tag-filtered in ansible-core 2.11.**
  - Tags filter only the play's compiled task blocks and dynamically included blocks (ansible-core 2.11.12
    `lib/ansible/executor/play_iterator.py:183-189`, `lib/ansible/plugins/strategy/linear.py:375`). The handler list is
    walked unfiltered, with no tag check (`lib/ansible/plugins/strategy/__init__.py:985-993`). So
    under `-t <service>` the handlers listening to `Restart haproxy container` still run, although they only carry the
    inherited play tags `haproxy`, `keepalived`, `loadbalancer`.

---

## 0. Plays in `ansible/site.yml` (summary table)

| Role | Play (lines) | Host pattern | Tags | serial |
|---|---|---|---|---|
| chrony | **none in Xena**: no chrony play, role, group or image ([Chrony](../../components/chrony.md)) | n/a | n/a | n/a |
| haproxy (+keepalived) | role `loadbalancer`, `site.yml:104-352` | `loadbalancer`, `&enable_loadbalancer_True` (107-109) | **play-level** `haproxy`, `keepalived`, `loadbalancer` (111-114) | `kolla_serial` (110) |
| haproxy-config | no play of its own. 45× `include_role <svc> tasks_from: loadbalancer` in a `block`, inside the loadbalancer play (`site.yml:118-352`) | loadbalancer hosts | per include: `<svc>`; nova/nova-cell: `[nova, nova-api]` / `[nova, nova-cell]` (`site.yml:268-281`). Plus the inherited play tags | inherited |
| memcached | `site.yml:419-428` | `memcached`, `&enable_memcached_True` (422-423) | role-level `[memcache, memcached]` (427) | `kolla_serial` (424) |
| ovs-dpdk | `site.yml:686-695` | `openvswitch`, `&enable_openvswitch_True_enable_ovs_dpdk_True` (689-690) | role-level `ovs-dpdk` (694) | `kolla_serial` (691) |
| ovn | one play, `site.yml:697-709` | `ovn-controller`, `ovn-nb-db`, `ovn-northd`, `ovn-sb-db`, `&enable_ovn_True` (699-704) | role-level `ovn` (708) | `kolla_serial` (705) |
| service-cert-copy | no play. Imported from `<role>/tasks/copy-certs.yml` (44 roles, including `loadbalancer`) | caller's | caller's | caller's |
| certificates | separate playbook `ansible/certificates.yml:1-10` (`kolla-ansible certificates`, `tools/kolla-ansible:486-489`) | `localhost` | none | none |

- **Pattern groups.** The `enable_*` pattern groups are created by `group_by` in `site.yml:16-82`:
  - loadbalancer line 47 (`enable_loadbalancer` = haproxy or keepalived enabled, `group_vars/all.yml:591`),
    memcached 52, openvswitch/ovs_dpdk 60, ovn 62. There is no chrony entry.
- **Play order matters.** It runs common (91) → loadbalancer (104) → … mariadb (409) → memcached (419) → …
  `nova.yml` (673) → openvswitch (675) → ovs-dpdk (686) → ovn (697) → neutron (711).
- **Common dependency.** **Changed since Ussuri:** no role in scope has a `meta/` directory, so none has a `common`
  dependency (`roles/{loadbalancer,memcached,ovn,ovs-dpdk}` have no `meta/`). `common` is its own
  play, tagged `common` only (`site.yml:91-102`), and `roles/common/tasks/main.yml:2` no longer has the `common_run`
  guard of Ussuri.

---

## 1. `haproxy` role (haproxy + keepalived)

**Changed since Ussuri:** this role is `loadbalancer` (`ansible/roles/loadbalancer/`). It runs `haproxy` and
`keepalived`. Xena has no ProxySQL (no `enable_proxysql`, no `proxysql` service, no `proxysql-config` role).

### 1.1 Play

- **Play:** `site.yml:104-352`. Hosts `loadbalancer` ∩ `enable_loadbalancer_True`, `serial: kolla_serial`, play-level
  `tags: [haproxy, keepalived, loadbalancer]`.
- **Role entry:** `- { role: loadbalancer, when: enable_loadbalancer | bool }` (115-116).
- **The loadbalancer block.** The play then has a `tasks:` block of 45 `include_role` statements (118-349) guarded by
  (350-352):
  ```yaml
  when:
    - enable_haproxy | bool
    - kolla_action in ['deploy', 'reconfigure', 'upgrade', 'config']
  ```
- **Role entry point.** `roles/loadbalancer/tasks/main.yml:2-3` is
  `include_tasks: "{{ kolla_action }}.yml"` with `when: inventory_hostname in groups['loadbalancer']`.
- **Default inventory.** `[loadbalancer:children] network` (`ansible/inventory/multinode:92-93`). There is no
  `haproxy` group any more.

### 1.2 `haproxy_services` (Ussuri; now `loadbalancer_services`)

In Xena the dict is `loadbalancer_services` (`roles/loadbalancer/defaults/main.yml:2-19`).

| key | container | group | enabled | privileged | notable volumes |
|---|---|---|---|---|---|
| haproxy | `haproxy` | loadbalancer | `true` | **True** | `/etc/kolla/haproxy/:/var/lib/kolla/config_files/:ro`, named volume `haproxy_socket:/var/lib/kolla/haproxy/` (64-68) |
| keepalived | `keepalived` | loadbalancer | `enable_keepalived` | **True** | `/lib/modules:/lib/modules:ro`, `haproxy_socket` (69-74) |

- **Keepalived default.** `enable_keepalived: "{{ enable_haproxy | bool }}"` (`ansible/group_vars/all.yml:590`) and
  `enable_haproxy: "yes"` (589).
- **Shared socket volume.** The `haproxy_socket` volume is shared between haproxy and keepalived. The haproxy stats
  socket is `stats socket /var/lib/kolla/haproxy/haproxy.sock`
  (`roles/loadbalancer/templates/haproxy/haproxy_main.cfg.j2:15`).
  - The keepalived health check is in the image: `/check_alive.sh` runs
    `echo "show info" | socat unix-connect:/var/lib/kolla/haproxy/haproxy.sock stdio` (kolla
    `docker/keepalived/check_alive.sh:6`). Kolla-Ansible renders no check script and has no `checks/` directory.
- haproxy has a container healthcheck (`roles/loadbalancer/defaults/main.yml:51-62`: a `healthcheck_curl` of the
  monitor port on `api_interface_address`, 55); keepalived has none.
- No pid_mode or ipc_mode is set.

### 1.3 Task flow per `kolla_action`

| action | task files (in order) | notes |
|---|---|---|
| deploy | `config-host.yml` → `config.yml` → `check-containers.yml` (`roles/loadbalancer/tasks/deploy.yml:2-6`) | **No `flush_handlers`.** Comment `roles/loadbalancer/tasks/deploy.yml:8-11`: "haproxy role handlers should not be flushed early. site.yml handles all haproxy things in a dedicated play… See bug 1875228". The per-service loadbalancer includes then run (site.yml block) and the handlers flush once at the end of the play. |
| reconfigure | `roles/loadbalancer/tasks/reconfigure.yml:2` → `import_tasks: deploy.yml` | identical to deploy |
| upgrade | `roles/loadbalancer/tasks/upgrade.yml:2` → `import_tasks: deploy.yml` | **Changed since Ussuri:** identical to deploy. The Ussuri task "Stopping all slave keepalived containers" no longer exists; the staged handlers (1.5) replace it. See 1.8 (F). |
| deploy-containers | `check-containers.yml` (`roles/loadbalancer/tasks/deploy-containers.yml:2`) | the loadbalancer block is **not** run (`site.yml:352`) |
| pull | `service-images-pull` (`roles/loadbalancer/tasks/pull.yml:2-3`): pulls the images of `loadbalancer_services` (`project_name: "loadbalancer"`, `roles/loadbalancer/vars/main.yml:2`; `lookup('vars', … + '_services')`, `ansible/roles/service-images-pull/tasks/main.yml:14`) | |
| stop | `service-stop` with `loadbalancer_services` (`roles/loadbalancer/tasks/stop.yml:2-6`) | stops **haproxy and keepalived on all loadbalancer hosts**, so no API frontend runs; whether the VIP is then released is NOT AVAILABLE. `skip_stop_containers` can exclude them (`ansible/roles/service-stop/tasks/main.yml:10-11`). |
| precheck | `precheck.yml` (885 lines, 71 named top-level tasks) | `service-precheck` group validation (2-6). Container facts (8-15) and grouping by running container (17-33). Whole-batch detection for the VIP checks (35-43, which skip when `--limit`/serial does not cover all loadbalancer hosts). Cert existence on localhost (45-83). External VIP iface present/active (85-95). VIPs not pingable (97-111, only when keepalived runs nowhere). Free ports for stats and monitor (113-149). VIP in the same subnet as `api_interface` (151-164). `show stat` through the socket (166-176). Then one "free port" check per service on the VIP (from 178), skipped when that frontend already exists in `haproxy_stat`. There is no firewalld check in Xena. |
| check | `check.yml` is empty | |
| config (genconfig) | `config.yml` only (no `config-host.yml`). The loadbalancer block **does** run (`'config'` is in the list, `site.yml:352`). | Every restart handler has `when: kolla_action != "config"` (`roles/loadbalancer/handlers/main.yml:16-17,28-29,42-43`, …), so nothing restarts. The next `deploy-containers` will detect drift through `kolla_set_configs --check` and restart. |

**Key tasks:**
- **`roles/loadbalancer/tasks/config-host.yml:2-26`.** These run on deploy, reconfigure and upgrade:
  - sysctl writes to `kolla_sysctl_conf_path` (`/etc/sysctl.conf`, `group_vars/all.yml:572`), only when
    `set_sysctl` (595): `net.ipv4.ip_nonlocal_bind=1`, `net.ipv6.ip_nonlocal_bind=1` (skipped when IPv6 is disabled,
    3-6, 26), `net.ipv4.tcp_retries2=<haproxy_host_ipv4_tcp_retries2>`, `net.unix.max_dgram_qlen=128` (8-26).
  - The value `KOLLA_UNSET` (the default, `roles/loadbalancer/defaults/main.yml:93`) means `state: absent`
    (`config-host.yml:4-9`); `KOLLA_SKIP` skips the item (25).
  - Then `module-load` with `ip_vs` (28-33). This is loaded even when `enable_keepalived` is false, because it has no
    `when`.
- **`roles/loadbalancer/tasks/check-containers.yml:2-18`.** `compare_container` for each enabled service, notifying
  `"Restart {{ item.key }} container"`.

### 1.4 Config files generated (`ansible/roles/haproxy/tasks/config.yml`)

In Xena: `roles/loadbalancer/tasks/config.yml`.

| dest (host) | source / override order | notifies |
|---|---|---|
| `/etc/kolla/{haproxy,keepalived}/` dirs (2-13), `/etc/kolla/haproxy/services.d/` (15-27) | n/a | none |
| `/etc/kolla/<svc>/config.json` (29-40) | `templates/<svc>/<svc>.json.j2` | `Restart <svc> container` |
| `/etc/kolla/haproxy/haproxy.cfg` (42-58) | first_found: `{{node_custom_config}}/haproxy/<inventory_hostname>/haproxy_main.cfg` → `{{node_custom_config}}/haproxy/haproxy_main.cfg` → `haproxy/haproxy_main.cfg.j2` | Restart haproxy container |
| `/etc/kolla/haproxy/services.d/*.cfg` (60-74) | `with_fileglob: {{node_custom_config}}/haproxy/services.d/*.cfg` (operator custom frontends) | Restart haproxy container |
| `/etc/kolla/keepalived/keepalived.conf` (76-92) | first_found: `…/keepalived/<host>/keepalived.conf` → `…/keepalived/keepalived.conf` → `keepalived/keepalived.conf.j2` | Restart keepalived container |
| `/etc/kolla/haproxy/haproxy.pem` (94-110) | `copy` from `kolla_external_fqdn_cert` (`/etc/kolla/certificates/haproxy.pem`, `group_vars/all.yml:832`), when `kolla_enable_tls_external` and not `kolla_externally_managed_cert` | Restart haproxy container |
| `/etc/kolla/haproxy/haproxy-internal.pem` (112-128) | from `kolla_internal_fqdn_cert` (867), when `kolla_enable_tls_internal` and not `kolla_externally_managed_cert` | Restart haproxy container |
| `/etc/kolla/{haproxy,keepalived}/ca-certificates/` (129-131 → `copy-certs.yml` → `service-cert-copy`) | `{{kolla_certificates_dir}}/ca/`, only when `kolla_copy_ca_into_containers` | `Restart haproxy container` **and** `Restart keepalived container` (see section 7) |
| `/etc/kolla/haproxy/haproxy_run.sh` (134-150) | first_found: `…/haproxy/<host>/haproxy_run.sh` → `…/haproxy/haproxy_run.sh` → template | Restart haproxy container |
| `/etc/kolla/haproxy/services.d/<service-key>.cfg` | written by **haproxy-config** (section 2) from each service role's `loadbalancer.yml` | Restart haproxy container |

Inside the container:
- **haproxy.json.j2.** It copies `haproxy_run.sh`, `haproxy.cfg`, the whole `services.d/` directory and the two pem
  files (marked optional when TLS is off) (`roles/loadbalancer/templates/haproxy/haproxy.json.j2:2-36`).
- **haproxy_run.sh.j2:7-9.** It runs `haproxy -W -db -p /run/haproxy.pid -f /etc/haproxy/haproxy.cfg` plus one `-f`
  per file found by `find /etc/haproxy/services.d/ -mindepth 1`. That is *every* file, not only `*.cfg`.
  - It is started in master-worker mode (`-W`), which could do a SIGUSR2 reload, but Kolla never uses that.
- **haproxy_main.cfg.j2.**
  - `listen stats` is on `api_interface_address:haproxy_stats_port` (1984) (38-45).
  - `frontend status` (monitor-uri) is on `api_interface_address:61313` and, when it differs, on `VIP:61313` (47-53).
  - `haproxy_monitor_port: "61313"` (`group_vars/all.yml:335`).
- **keepalived.conf.j2** (`roles/loadbalancer/templates/keepalived/keepalived.conf.j2`):
  - `vrrp_script check_alive { script "/check_alive.sh" interval 2 fall 2 rise 10 }` (1-6), always rendered:
    Xena has no `keepalived_track_script_enabled` switch.
  - `state BACKUP` + `nopreempt` (9-10).
  - **`priority {{ groups['loadbalancer'].index(inventory_hostname) + 1 }}`** (13).
  - Unicast peers are built from `groups['loadbalancer']` only with `keepalived_traffic_mode == 'unicast'` (15-27). The
    VIP(s) are at 28-33. `track_interface` for the external VIP (34-38). `auth_type PASS` (39-42). `track_script
    check_alive` (43-45).
  - `keepalived_virtual_router_id: "51"` (`group_vars/all.yml:187`). `keepalived_traffic_mode: "multicast"`
    (`roles/loadbalancer/defaults/main.yml:39`).

### 1.5 Handlers (`ansible/roles/haproxy/handlers/main.yml`). Definition order = run order (see common mechanics)

**Changed since Ussuri:** the handlers are in `roles/loadbalancer/handlers/main.yml`, and the names that tasks notify
(`Restart haproxy container`, `Restart keepalived container`) are no longer handlers of their own: they are `listen`
topics of a staged sequence. The comment at 2-6 states the intent: delay restarting the master keepalived and haproxy,
which control the VIP, until the backups work, and let the master close its connections before dropping the VIP by
stopping keepalived. In definition order:

1. **`Check IP addresses on the API interface`** (9-20): `ip -4|-6 -o addr show dev <api_interface>`, on every
   notified host. Listens to both topics.
2. **`Group HA nodes by status`** (22-32): `group_by` into `kolla_ha_is_master_True` (the host's address list contains
   `kolla_internal_vip_address`) or `kolla_ha_is_master_False`. Listens to both topics.
3. **`Stop backup keepalived container`** (34-47): backups only, `ignore_missing`; topic `Restart keepalived container`.
4. **`Restart backup haproxy container`** (49-71): backups, `recreate_or_restart_container` (no separate stop);
   topics haproxy and keepalived; notifies `Wait for backup haproxy to start` (73-76:
   `wait_for api_interface_address:haproxy_monitor_port`).
5. **`Start backup keepalived container`** (78-99): topic keepalived; notifies `Wait for virtual IP to appear`.
6. **`Stop master haproxy container`** (102-113) and **`Stop master keepalived container`** (115-126): VIP holder
   only, topic keepalived only.
7. **`Start master haproxy container`** (128-150): VIP holder, `recreate_or_restart_container`, topics haproxy and
   keepalived → `Wait for master haproxy to start` (152-155).
8. **`Start master keepalived container`** (157-177): topic keepalived → `Wait for virtual IP to appear` (179-182):
   `wait_for kolla_internal_vip_address:haproxy_monitor_port`.

So a haproxy-only change restarts haproxy on the backups, waits for their monitor port, then restarts it on the VIP
holder without stopping keepalived; a keepalived change also stops the master's haproxy and keepalived before starting
them again.

Every stop/start handler has `when: kolla_action != "config"`. The `wait_for` handlers use the module default timeout
(300 s) and only prove that a port listens; they say nothing about the backends.

Other properties:
- There is no `run_once`, `delegate_to` or serial logic inside the handlers. The backup/master split is the only
  ordering: all backups of the batch stop and start in the same handler step, then the master.
- **If no host of the batch holds the VIP** (e.g. `enable_keepalived: no` with an external load balancer, or the VIP
  is on no loadbalancer host), every host is grouped as a backup and all of them stop and start haproxy at once; the
  master handlers are skipped (`groups.kolla_ha_is_master_True is defined`, 110, 144).
- With `kolla_serial=1`, Ansible runs the whole play, handler flushes included, once per one-host batch (ansible-core
  2.11.12 `lib/ansible/executor/playbook_executor.py:181-189`, `:270-296`; flush points
  `lib/ansible/playbook/play.py:280-286`).
- No other role notifies these topics except through `haproxy-config`
  (`ansible/roles/haproxy-config/tasks/main.yml:22-23`), which each service's `loadbalancer.yml` imports directly.

### 1.6 Bootstrap / DB / Keystone / RabbitMQ registration

None.

### 1.7 Dependencies

- **VIP-related variables.** `kolla_internal_vip_address`, `kolla_external_vip_address` (`group_vars/all.yml:50-52`),
  `haproxy_enable_external_vip` (862), `api_interface`, `kolla_external_vip_interface` (247-248).
- **TLS:** `kolla_enable_tls_{internal,external}` and the cert paths (863-867). These are produced by the
  `certificates` playbook (section 8) or supplied by the operator.
- **Everything behind the VIP.** Every service's `loadbalancer.yml` (section 2) builds backend lists from
  `groups[<svc group>]` and `hostvars[host].ansible_facts.hostname`, so facts are needed for all backend hosts (handled
  by `ansible/gather-facts.yml`, including the `--limit` path at 29-50).
  - `database_address: "{{ kolla_internal_fqdn }}"` (`group_vars/all.yml:92`) and `kolla_internal_fqdn` = the VIP
    (51). So **all DB traffic goes through the load balancer** (haproxy).
- **chrony.** No longer a dependency: Xena has no chrony role (section 4).
- **Logging.** `syslog_server: "{{ api_interface_address }}"` (`roles/loadbalancer/defaults/main.yml:35`) and
  `syslog_udp_port` (fluentd) (`group_vars/all.yml:519`). This needs fluentd from the `common` play.

### 1.8 Operationally notable behaviour

- **(A) Any change means a full restart of haproxy on all loadbalancer nodes, never a reload.**
  - Every haproxy-relevant change goes to the `Restart haproxy container` topic. That includes a change in any one
    service's `services.d/<svc>.cfg`, a cert, haproxy.cfg or haproxy_run.sh.
  - **Changed since Ussuri:** the restart is staged (1.5): `haproxy` stops and starts on all backups of the batch at once,
    the play waits for their monitor port, then it stops and starts on the VIP holder. Each stop is a Docker API stop with
    `graceful_timeout` 60 s ([R24](../../risk/risk-register.md#r24)). While the master's haproxy is stopped,
    every API, MariaDB (through the VIP, `group_vars/all.yml:92`), RabbitMQ management, etc. that reaches the VIP holder
    is not served there.
  - NOT AVAILABLE: how long the outage lasts per run, and whether established connections are cut. From the code:
    `haproxy_run.sh` does not `exec` haproxy (`roles/loadbalancer/templates/haproxy/haproxy_run.sh.j2:7-9`), so
    dumb-init's child is bash, not haproxy ([Kolla images §2.6](../../concepts/kolla-images.md#26-signals-and-pid-1)).
    Whether haproxy itself gets the SIGTERM of `docker stop` is NOT AVAILABLE; a container still running after 60 s
    is killed.
- **(B) Whether a haproxy restart causes VIP failover or a VIP outage is NOT AVAILABLE.**
  - keepalived tracks `check_alive` with `interval 2 fall 2 rise 10`
    (`roles/loadbalancer/templates/keepalived/keepalived.conf.j2:1-6`).
  - NOT AVAILABLE: whether keepalived goes to FAULT and drops the VIP while haproxy is stopped on the VIP holder, and
    how long the VIP is then absent. The backups are already restarted at that point (1.5). The "Wait for master
    haproxy" handler checks `api_interface_address`, not the VIP (`roles/loadbalancer/handlers/main.yml:152-155`).
  - `nopreempt` is set (`keepalived.conf.j2:10`). Which node holds the VIP afterwards is NOT AVAILABLE.
  - The check itself is known: `/check_alive.sh` asks the haproxy stats socket for `show info` (section 1.2), so it fails as soon as haproxy stops answering on the socket. The FAULT and `rise`
    timing is upstream keepalived behaviour. NOT AVAILABLE: the timing and keepalived's initial script state.
  - A keepalived change (`Restart keepalived container`) stops and starts keepalived on the backups, then stops
    haproxy and keepalived on the VIP holder, which the handler comment describes as dropping the VIP
    (`handlers/main.yml:2-6, :102-126`). Where the VIP goes and for how long is NOT AVAILABLE.
- **(C) keepalived priority depends on inventory order.**
  - `priority = index in groups['loadbalancer'] + 1` (`roles/loadbalancer/templates/keepalived/keepalived.conf.j2:13`).
  - Inserting, removing or re-ordering a loadbalancer host changes `keepalived.conf` on every host after it in the
    list. In unicast mode it changes on all hosts (peer list, 18-25). Each changed host goes through the staged
    keepalived sequence of 1.5. Whether that moves or flaps the VIP is NOT AVAILABLE.
- **(D) Stale frontends are never removed.**
  - Nothing in the tree deletes files in `services.d` (`roles/loadbalancer/tasks/config.yml:2-150`); `haproxy-config`
    only templates
    (`roles/haproxy-config/tasks/main.yml:2-23`).
  - If a service is disabled (`enable_X: no`), its `include_role` is skipped (`when: enable_X`). The old
    `/etc/kolla/haproxy/services.d/X.cfg` stays and is loaded by `haproxy_run.sh` on the next restart.
  - The same is true for removed custom `node_custom_config/haproxy/services.d/*.cfg` files.
  - BUG/oddity (code fact).
- **(E) `-t haproxy` also runs `common` on haproxy hosts.** **No longer holds in Xena.** No role has a `common`
  meta dependency and `common` is its own play, tagged `common` only (`site.yml:91-102`). Ansible's own parse lists no
  `common` tag in the loadbalancer play ([list-tags-site.txt](../listings/list-tags-site.txt), play #6). So
  `kolla-ansible -t haproxy reconfigure` no longer touches fluentd, cron or kolla-toolbox.
- **(F) Upgrade "Stopping all slave keepalived containers".** **No longer exists in Xena.**
  `roles/loadbalancer/tasks/upgrade.yml:2` only imports `deploy.yml`, so `upgrade` is the deploy flow. A keepalived
  image or configuration change is applied by the staged handlers (1.5).
  - **Likely BUG 1** (no `when: enable_keepalived`; `stop_container` failing on a missing container) is gone with the
    task. The backup keepalived stop handler also passes `ignore_missing: true` (`handlers/main.yml:39`).
  - **Likely BUG 2** (`ansible_facts[api_interface]` with the raw interface name) is gone with the task: the handlers
    read the addresses with `ip addr show dev {{ api_interface }}` instead of facts (`handlers/main.yml:9-15`). It
    survives in the precheck: Xena still reads `ansible_facts[kolla_external_vip_interface]['active']` with the raw
    name (`roles/loadbalancer/tasks/precheck.yml:91-95`), so an external VIP interface whose name contains `-`
    makes the precheck fail with an undefined key; the `replace('-', '_')` arrives in 2023.1.
- **(G) Things that run on every deploy, reconfigure and upgrade:**
  - The IPv6 check, sysctl and modprobe (config-host).
  - The 10 tasks of `config.yml` (directories, templates, copies) and the `copy-certs.yml` include.
  - 2× `compare_container`, each of which does a `docker exec kolla_set_configs --check`.
  - Plus up to 45 service includes, each importing `haproxy-config` (one template task,
    `roles/haproxy-config/tasks/main.yml:2-23`).
  - The cost scales with the number of loadbalancer hosts, not with computes.
  - The `sysctl` task with `KOLLA_UNSET` *removes* any manual `net.ipv4.tcp_retries2` line from `/etc/sysctl.conf` on
    every run (`roles/loadbalancer/tasks/config-host.yml:2-19`).
- **(H) Non-local bind is needed.**
  - `ip_nonlocal_bind=1` is set only when `set_sysctl` is true (`roles/loadbalancer/tasks/config-host.yml:13-14,18`).
    Backup nodes bind VIP addresses (`roles/loadbalancer/templates/haproxy/haproxy_main.cfg.j2:49`; every frontend,
    `roles/haproxy-config/templates/haproxy_single_service_split.cfg.j2:48`).
  - NOT AVAILABLE: whether haproxy starts on non-VIP nodes with `set_sysctl: no` and no manual sysctl.
- **(I) VRRP router id collisions.** `keepalived_virtual_router_id` defaults to `51` with multicast. Two Kolla clouds on
  the same L2 segment collide unless it is changed (`group_vars/all.yml:187`,
  `roles/loadbalancer/defaults/main.yml:39`).

### 1.9 What exactly happens in the haproxy play for `-t <service>` and `-t haproxy`

How the tags combine (the mechanics):
1. **Play tags.** They are inherited by everything statically in the play: the role tasks, the `block`, and each
   `include_role` statement. A loadbalancer role task ends up with tags `{haproxy, keepalived, loadbalancer}`. `tags`
   is an extending attribute that collects the role, dependency chain and play values (ansible-core 2.11.12
   `lib/ansible/playbook/taggable.py:31`, `lib/ansible/playbook/block.py:326-354`).
2. **Include tags.** The `include_role` statement for keystone has tags `{keystone, haproxy, keepalived, loadbalancer}`.
3. **Dynamic include boundary.** `include_role` is *dynamic*. ansible-core 2.11 does not pass the include's own tags
   to the included tasks: when the parent is not `statically_loaded`, `Task._get_parent_attribute` skips to the
   grandparent (ansible-core 2.11.12 `lib/ansible/playbook/task.py:490-495`; the same for blocks,
   `lib/ansible/playbook/block.py:306-311`; an include is not statically loaded,
   `lib/ansible/playbook/task_include.py:56`). So the tasks inside `keystone/tasks/loadbalancer.yml` would only carry
   the play tags, and would be filtered out under `-t keystone`.
4. **The `tags: always` workaround.** Kolla works around this with `tags: always` on the
   `import_role: haproxy-config` in every `loadbalancer.yml`, e.g.
   `ansible/roles/keystone/tasks/loadbalancer.yml:2-7`:
   ```yaml
   - name: "Configure haproxy for {{ project_name }}"
     import_role:
       name: haproxy-config
     vars:
       project_services: "{{ keystone_services }}"
     tags: always
   ```
   Xena has no `loadbalancer-config` indirection. The same applies to `nova-cell`
   (`ansible/roles/nova-cell/tasks/loadbalancer.yml:55,91,127`, `proxy_loadbalancer.yml:19`,
   `cell_proxy_loadbalancer.yml:12`).
5. **Handlers ignore tags.** They run whenever they are notified (see common mechanics).

**`kolla-ansible -t keystone reconfigure`.** From the rules above and the tag test in ansible-core 2.11.12
`lib/ansible/playbook/taggable.py:66-76` (`always` always matches):
- loadbalancer role tasks are **skipped**. They are tagged only with the play tags. That covers config-host,
  config.yml (haproxy.cfg, keepalived.conf, pems, haproxy_run.sh, custom services.d) and check-containers.
- Exactly **one** `include_role` runs: keystone's (`site.yml:209-213`). It is skipped if `enable_keystone` is false.
  The other 45 `include_role` statements are skipped by tag.
- haproxy-config renders `/etc/kolla/haproxy/services.d/keystone.cfg` only, on every loadbalancer host. Only service
  keys that have a `haproxy:` dict and are enabled are rendered.
- If and only if that file changed, the `Restart haproxy container` handlers run at the end of the play: haproxy
  stops and starts on all backups at once, the play waits for their monitor port, then haproxy stops and starts on
  the VIP holder (1.5).
  - **keepalived is not restarted**, because nothing notifies its topic. Whether the VIP still moves because of (B) is
    NOT AVAILABLE.
- The restart re-reads **all** `services.d/*` files.
  - Any drift left in `/etc/kolla/haproxy/` by earlier runs (e.g. a previous `genconfig`, or stale files) goes live too.
  - Other services' `.cfg` files are **not re-rendered**. If another service's backend list changed (say, a new
    controller), it is not updated by `-t keystone`.
- Cert rotation for the VIP needs `-t haproxy` (or `-t loadbalancer`). The pem copy is a loadbalancer role task.
- `--skip-tags haproxy` skips the whole play, including all per-service includes: each one carries the inherited
  play tag, and a task with a skipped tag does not run (ansible-core 2.11.12 `lib/ansible/playbook/taggable.py:78-87`).
- Tag aliases:
  - `-t nova` hits both nova and nova-cell (269-282).
  - `-t memcache` (alias tag of the memcached play, `site.yml:426-428`) does **not** hit memcached's include, which is
    tagged only `memcached` (240-244).

**`kolla-ansible -t haproxy reconfigure`** (`-t keepalived` and `-t loadbalancer` select the same play and the same
tasks: they are all play tags, `site.yml:110-113`).
- **Changed since Ussuri:** `common` does not run. The loadbalancer role runs `reconfigure.yml` → `deploy.yml`:
  config-host, config.yml (all files in 1.4), check-containers.
- **All 46** `include_role` statements match, through the inherited play tags. Every enabled service's
  `services.d/*.cfg` is re-rendered.
  - `placement`'s include has **no `when`** (`site.yml:264-267`). `placement-api.cfg` is always written, and is empty
    if `enable_placement` is false (`ansible/roles/placement/defaults/main.yml:7,13,20`).
- End-of-play handlers: the staged sequence of 1.5 for whichever topics were notified (haproxy, keepalived),
  backups first, then the VIP holder, then the waits.
- No service containers (keystone etc.) are touched.

**`kolla-ansible reconfigure` (no tags).** Same as `-t haproxy`, plus all the other plays. It is still a single
staged haproxy restart per run, at the end of the loadbalancer play (the fix for LP#1864810/LP#1875228,
`releasenotes/notes/bug-1864810-5a5d0f91c0171b19.yaml`; role and `tasks:` share one flush, ansible-core 2.11.12
`lib/ansible/playbook/play.py:282-284`). The restart happens only if any rendered file changed.

**`deploy-containers` and `-t <svc> deploy-containers`.** Only loadbalancer `check-containers.yml` runs, and only
under `-t haproxy`/`keepalived`/`loadbalancer` or no tags. The services.d includes do not run (`site.yml:352`).

---

## 2. `haproxy-config` role

### 2.1 How it is applied

- Imported directly (with `tags: always`) from the 45 `ansible/roles/*/tasks/loadbalancer.yml` files
  (e.g. `roles/keystone/tasks/loadbalancer.yml:2-7`; Xena has no `loadbalancer-config` role), which are
  `include_role`'d by the loadbalancer play (`site.yml:118-349`).
  - Every role that has a `loadbalancer.yml` is included; a diff of the two lists is empty.
  - `nova-cell` loops over cells (`ansible/roles/nova-cell/tasks/proxy_loadbalancer.yml:5-19` →
    `cell_proxy_loadbalancer.yml:3-12`, using `namespace_haproxy_for_cell`).
- No defaults-level `_services` dict of its own. It consumes `project_services`.

### 2.2 Task (`ansible/roles/haproxy-config/tasks/main.yml:2-21`), the only task

In Xena the template task is `roles/haproxy-config/tasks/main.yml:2-23`, the only task of the role (there is no
firewalld task).

```yaml
- name: "Copying over {{ project_name }} haproxy config"
  vars:
    service: "{{ item.value }}"
    haproxy_templates:
      - "{{ node_custom_config }}/haproxy-config/{{ inventory_hostname }}/{{ item.key }}.cfg"
      - "{{ node_custom_config }}/haproxy-config/{{ item.key }}.cfg"
      - "{{ node_custom_config }}/haproxy-config/{{ inventory_hostname }}/{{ haproxy_service_template }}"
      - "{{ node_custom_config }}/haproxy-config/{{ haproxy_service_template }}"
      - "templates/{{ haproxy_service_template }}"
    template_file: "{{ query('first_found', haproxy_templates) | first }}"
  template:
    src: "{{ template_file }}"
    dest: "{{ node_config_directory }}/haproxy/services.d/{{ item.key }}.cfg"
    mode: "0660"
  become: true
  when: [ service.enabled | bool, service.haproxy is defined, enable_haproxy | bool ]
  with_dict: "{{ project_services }}"
  notify: [ Restart haproxy container ]
```
- **Template choice.** `haproxy_service_template` defaults to `haproxy_single_service_split.cfg.j2` (frontend/backend
  split) (`roles/haproxy-config/defaults/main.yml:2`); it is the only template the role ships (the Ussuri
  `haproxy_single_service_listen.cfg.j2` is gone). Operators can override per service key (`<key>.cfg`), per host or
  globally under `/etc/kolla/config/haproxy-config/` (task lines 5-10).
- **Extras and health checks.**
  - Global extras: `haproxy_frontend_http_extra: [option httplog, option forwardfor]` and
    `haproxy_frontend_tcp_extra: [option tcplog]` (`roles/haproxy-config/defaults/main.yml:5-11`).
  - Health check: `check inter 2000 rise 2 fall 5`, or with `check-ssl` (13-14).
- **Backend list.** From the split template:
  `{% for host in groups[host_group] %} … server {{ host_name }} {{ host_ip }}:{{ listen_port }} …`
  with `host_name = hostvars[host].ansible_facts.hostname` and `host_ip = 'api'|kolla_address(host)`
  (`roles/haproxy-config/templates/haproxy_single_service_split.cfg.j2:96-105`).
  - `host_group` defaults to `service.group` (127). `custom_member_list` overrides the list (80-83, 119). Xena has no
    `active_passive` option: memcached builds its single active backend through `custom_member_list` instead.
  - New per-host weight: `haproxy_<service>_weight` in hostvars, 1-256 (99-103).
- **Binding and TLS.**
  - External entries bind `kolla_external_vip_address`; internal entries bind `kolla_internal_vip_address` (33-48).
  - External entries are dropped when `haproxy_enable_external_vip` is false (114).
  - `tls_backend` adds `ssl verify required ca-file <haproxy_backend_cacert>` when `kolla_verify_tls_backend`, else
    `ssl verify none` (86-92).

### 2.3 Handler

It has none of its own. It notifies `Restart haproxy container`, a `listen` topic of the loadbalancer role's handlers
(`roles/loadbalancer/handlers/main.yml:18-20, :30-32, :67-69, :146-148`). The topic is resolvable because
the loadbalancer role is in the same play.

`include_role` also *appends the included role's handlers* to the play (ansible-core 2.11.12
`lib/ansible/playbook/role_include.py:112-117`; the play's handler list is extended there directly).
They are never notified here, so this is harmless.

### 2.4 Notable

- **Stale files are not removed** (see 1.8 D).
- If a service's `enabled` is false, the task is skipped and the file is left as it was. It is not emptied.
- **File name.** The file is named after the `<svc>_services` *key* (e.g. `keystone.cfg`, `placement-api.cfg`), not the
  project name.
- **Facts are required.** It depends on facts for every backend host
  (`hostvars[host].ansible_facts.hostname`, split template line 97).
- **Precedence.** Variables come from the service role's defaults, evaluated on the loadbalancer host. Inventory or
  group_vars overrides of service variables therefore apply when set for the loadbalancer hosts or for `all`.
  - The new backend weight is read from the backend host's own hostvars (`hostvars[host][service_weight]`, split
    template 101-102).
  - NOT AVAILABLE: whether other per-host overrides set only on backend hosts are seen by haproxy-config, outside the
    places where the code explicitly uses `hostvars[…]` (nova-cell, the weight).

---

## 3. `memcached` role

### 3.1 Play

`site.yml:419-428`: hosts `memcached` ∩ `enable_memcached_True`, `serial: kolla_serial`, role tags
`[memcache, memcached]`. No meta dependency on `common` (no role has one in Xena). The default inventory is
`[memcached:children] control` (`inventory/multinode:146-147`).

### 3.2 `memcached_services` (`ansible/roles/memcached/defaults/main.yml:2-21`)

In Xena: `roles/memcached/defaults/main.yml:2-21`.

| key | container | group | enabled | flags |
|---|---|---|---|---|
| memcached | `memcached` | memcached | `true` | not privileged; volumes are only config, localtime and timezone (51-54); a `healthcheck_listen` container healthcheck (38-49) |

- **Haproxy entry.** It has a haproxy sub-entry `memcached` (tcp, port `memcached_port` 11211, `group_vars/all.yml:395`)
  with `enabled: enable_memcached and enable_haproxy_memcached` (13).
  - `enable_haproxy_memcached: "no"` by default (`group_vars/all.yml:601-604`). The comment there: clients do
    client-side hashing.
  - **Changed since Ussuri:** its backend list is a `custom_member_list` built from `haproxy_members` (21, 26): the
    first host is active, the others are `backup` (section 2.2).
- **Tunables.** `memcached_connection_limit: "5000"` and `memcached_max_memory: "256"` (MB) (60, 63).
- **Container command:** `memcached -v -l <api_interface_address> -p 11211 -c 5000 -U 0 -m 256`
  (`templates/memcached.json.j2:2`), with `"config_files": []` (3).

### 3.3 Task flow

- `main.yml:2` is `include_tasks "{{ kolla_action }}.yml"` (no host guard).
- **deploy** = `config.yml` + `check-containers.yml` (`deploy.yml:2-4`). No flush; the handler runs at the end of the
  memcached play.
- **reconfigure** = deploy (`reconfigure.yml:2`).
- **upgrade** = config + check-containers (`upgrade.yml:2-4`).
- **deploy-containers** = check-containers.
- **pull** = service-images-pull.
- **stop** = service-stop.
- **precheck** = `service-precheck` + free port on `api_interface_address:11211` when the container is absent
  (`roles/memcached/tasks/precheck.yml:2-25`).
- **check** = empty.
- **config** = config.yml.
- Loadbalancer part: `roles/memcached/tasks/loadbalancer.yml:2-7`, through the loadbalancer play (`site.yml:239-243`,
  tag `memcached`).

### 3.4 Config files

- **Only `/etc/kolla/memcached/config.json`** (`roles/memcached/tasks/config.yml:13-26`), which notifies
  `Restart memcached container`.
- No custom-override path (there is no config file).
- The directory task has no group guard (`roles/memcached/tasks/config.yml:2-11`).

### 3.5 Handlers

- `Restart memcached container` (`roles/memcached/handlers/main.yml:2-15`): `recreate_or_restart_container`,
  `when: kolla_action != "config"`.
- It runs on all memcached hosts in parallel at the end of the play.

### 3.6 Bootstrap

None.

### 3.7 Dependencies (consumers of memcached)

- **Every service builds its memcache server list from `groups['memcached']`.**
  - 33 roles loop `for host in groups['memcached']` in their templates (grep over `ansible/roles`).
  - Keystone example: `backend = oslo_cache.memcache_pool` and
    `memcache_servers = {% for host in groups['memcached'] %}…`
    (`ansible/roles/keystone/templates/keystone.conf.j2:48-51`).
  - Horizon uses memcached as the **session store** when `horizon_backend_database` is false
    (`SESSION_ENGINE = 'django.contrib.sessions.backends.cache'`,
    `ansible/roles/horizon/templates/local_settings.j2:177-182`).
    `horizon_backend_database` defaults to `enable_murano` (`group_vars/all.yml:1045`).

### 3.8 Operationally notable

- **All memcached instances restart at once.** FACT: they restart simultaneously (serial 0); the container mounts no
  data volume (`roles/memcached/defaults/main.yml:51-54`) and its command has no persistence option
  (`templates/memcached.json.j2:2`).
  - NOT AVAILABLE: whether a restart therefore empties every cache at the same time, whether Horizon users are logged
    out (cache session backend), and whether the cold Keystone and keystonemiddleware token-validation caches give a
    load spike on Keystone and the DB.
  - Triggers are rare: a change of `api_interface_address`, port, memory or connection limit, or an image change on
    upgrade. A change confined to `config.json` is only applied by a deploy/reconfigure that rewrites it; after a
    separate `genconfig`, `kolla_set_configs --check` sees no `config_files` to compare ([F14](../findings.md#f14)).
- **Adding or removing a memcached host is expensive.** It changes the `memcache_servers` of almost every service
  config, which means a restart of most API containers on the next full reconfigure. That cost sits outside this role.
- **Tag aliases differ.** `-t memcache` reconfigures the container but not its haproxy file. Only `-t memcached` does
  both. With defaults the include renders no frontend (`enable_haproxy_memcached: "no"`), so the difference is not
  visible.
- **memcached has no `common` dependency.** No longer specific to memcached: in Xena no role has one.

---

## 4. `chrony` role

**No longer exists in Xena.** `ansible/roles/` has no `chrony` directory, `site.yml` has no chrony play (the first
service play is "Apply role common", `site.yml:91-102`), the `group_by` list has no `enable_chrony` entry
(`site.yml:20-82`), `group_vars/all.yml` has no `enable_chrony` or `external_ntp_servers`, `inventory/multinode` has
no `chrony` or `chrony-server` group, and kolla Xena has no `docker/chrony` image. Kolla-Ansible no longer deploys a
time service. What is left is the way out of it: `kolla-ansible prechecks` fails while a `chrony` container runs on
a host (`roles/prechecks/tasks/timesync_checks.yml:4-21`), and the new `kolla-ansible chrony-cleanup` command
(`tools/kolla-ansible:510-512`) removes it (section 4.4). Host time sync is then only checked by the prechecks
(`timesync_checks.yml:23-68`, see [Chrony](../../components/chrony.md)). The subsections below keep their headings so that links still resolve.

### 4.1 Play

None in Xena (see above). Ussuri ran a chrony play on every host, computes included, before haproxy.

### 4.2 `chrony_services` (Ussuri; removed)

Gone: there is no chrony role, so no `chrony` container, privileged or not, and no `chrony_bindaddress`.

### 4.3 Task flow

None in Xena. In `site.yml`, `-t chrony` selects only the `always`-tagged plays (fact gathering and host grouping);
the only play tagged `chrony` is the cleanup playbook's (`ansible/chrony-cleanup.yml:8-9`).

### 4.4 Config files (`ansible/roles/chrony/tasks/config.yml`)

None: no `/etc/kolla/chrony/` files are written. A `chrony` container and its configuration left by an earlier release
are handled in two places only (no other `chrony` reference in `ansible/`):
- `prechecks` fails on any host where a `chrony` container is running (`roles/prechecks/tasks/timesync_checks.yml:4-21`);
  `kolla_container_facts` calls `client.containers()` without `all=True` (`library/kolla_container_facts.py:72`), which
  in the Docker SDK lists running containers only, so a stopped one would pass (Docker SDK behaviour, not in the
  sources read).
- `kolla-ansible chrony-cleanup` runs `ansible/chrony-cleanup.yml`: one play on `chrony-server` and `chrony` if those
  groups still exist in the inventory, otherwise on `all`, under `kolla_serial`, tagged `chrony`. On each host where
  `systemctl is-active docker.service` succeeds it stops and removes the `chrony` container and deletes
  `/etc/kolla/chrony` (`ansible/chrony-cleanup.yml:2-33`). It installs no host NTP daemon: that is left to the
  operator, and the time between the cleanup and a working host daemon is a window with no managed time sync.

### 4.5 Handlers

None.

### 4.6 Bootstrap

None.

### 4.7 Dependencies

- None of the Ussuri dependencies applies: the VIP is no longer a time source, `ip_nonlocal_bind` no longer matters
  for chrony, and `external_ntp_servers` no longer exists.
- The host NTP daemon is outside the Kolla-Ansible code. The prechecks require one of `chrony`, `chronyd`, `ntp`,
  `ntpd` or `systemd-timesyncd` to be active and `timedatectl` to report a synchronised clock, while
  `prechecks_enable_host_ntp_checks` is true (`roles/prechecks/tasks/timesync_checks.yml:23-68`,
  `roles/prechecks/defaults/main.yml:6`).
- `bootstrap-servers` (Kolla-Ansible's own `baremetal` role in Xena) neither installs nor configures an NTP daemon, and
  no longer touches a chronyd AppArmor profile (no `chrony` or `ntp` in `roles/baremetal`).

### 4.8 Operationally notable

- No chrony container restarts, steps the clock or runs on computes in Xena: the Ussuri items (low data-plane risk,
  cost per host, dependence on the haproxy group, the VIP as internal time source) do not apply.
- NOT AVAILABLE: which time source the hosts use. The precheck only proves that a known daemon is active and that
  `timedatectl` reports a synchronised clock at precheck time; no deploy or reconfigure task checks it again.

---

## 5. `ovn` role

### 5.1 Play

`site.yml:697-709`: hosts `ovn-controller` ∪ `ovn-nb-db` ∪ `ovn-northd` ∪ `ovn-sb-db`, ∩ `enable_ovn_True`;
`serial: kolla_serial`; role tag `ovn`.
- `enable_ovn: "{{ enable_neutron | bool and neutron_plugin_agent == 'ovn' }}"` (`group_vars/all.yml:702`).
- Default inventory (`inventory/multinode:739-759`):
  - `ovn-controller` = `ovn-controller-compute` (= compute) + `ovn-controller-network` (= network).
  - `ovn-database` = control.
  - `ovn-northd`, `ovn-nb-db` and `ovn-sb-db` are each `ovn-database`.
- So the play covers **all computes**. It runs after the openvswitch/ovs-dpdk plays and before neutron.

### 5.2 `ovn_services` (`ansible/roles/ovn/defaults/main.yml:2-30`)

| key | container | group | enabled | flags / volumes |
|---|---|---|---|---|
| ovn-controller | `ovn_controller` | ovn-controller | true | **`/run/openvswitch:/run/openvswitch:shared`**, kolla_logs (60-64); not privileged |
| ovn-northd | `ovn_northd` | ovn-northd | true | config, localtime, logs (65-68) |
| ovn-nb-db | `ovn_nb_db` | ovn-nb-db | true | named volume **`ovn_nb_db:/var/lib/openvswitch/ovn-nb/`** (69-73) |
| ovn-sb-db | `ovn_sb_db` | ovn-sb-db | true | named volume **`ovn_sb_db:/var/lib/openvswitch/ovn-sb/`** (74-78) |

`ovn_remote_probe_interval: "60000"` (92). Since Victoria: `ovn_base_mac: "52:54:00"` (90).

### 5.3 Task flow

- `main.yml:2`: `include_tasks "{{ kolla_action }}.yml"`.
- **deploy** = `config.yml` → `check-containers.yml` → **`bootstrap.yml`** (only on `ovn-controller` hosts, a guard added in
  Wallaby) → `meta: flush_handlers` (`deploy.yml:2-10`).
- **reconfigure** = deploy. **upgrade** = config, check-containers and flush, **without bootstrap** since Wallaby
  (`upgrade.yml:2-7`).
- **deploy-containers** = check-containers only (no bootstrap, no explicit flush).
- **pull**/**stop** use the generic roles (`stop.yml` uses `ovn_services`).
- **precheck** = free-port checks for 6641/6642 only (`ovn/tasks/precheck.yml:2-31`). There is **no `service-precheck`
  group validation**.
- **check** = empty. **config** = config.yml.

**bootstrap.yml runs on every deploy and reconfigure** (no longer on upgrade). Since Wallaby, it no longer runs
`docker exec openvswitch_vswitchd ovs-vsctl` commands: both tasks run Ansible modules of the `openvswitch.openvswitch`
collection inside the `kolla_toolbox` container through `kolla_toolbox` (`bootstrap.yml:2-36`). That collection is
installed in the kolla-toolbox image (kolla `docker/kolla-toolbox/requirements.yml:12-13`, version below 3), and the
`kolla_toolbox` container reaches the local OVSDB through its `/run/:/run/:shared` volume
(`roles/common/defaults/main.yml:98-104`). `kolla_toolbox` returns the inner module's result, `changed` included
(`library/kolla_toolbox.py:175-208,236`); whether `openvswitch_bridge` and `openvswitch_db` report *changed* only when a
value differs is upstream collection behaviour, [NOT AVAILABLE] here.

| task (lines) | hosts | effect |
|---|---|---|
| Create br-int bridge (2-10) | ovn-controller | `openvswitch_bridge`: `br-int`, `state: present`, `fail_mode: secure` |
| Configure OVN in OVSDB (12-36), one `openvswitch_db` call per item on `Open_vSwitch . external_ids` | ovn-controller | `ovn-encap-ip=<tunnel_interface_address>`, `ovn-encap-type=geneve`, `ovn-remote=<ovn_sb_connection>`, `ovn-remote-probe-interval=60000` (29-32) |
| item `ovn-bridge-mappings` (33) | present on ovn-controller-network, or on computes if `computes_need_external_bridge` (`group_vars/all.yml:1002`); **absent** (removed) elsewhere | `physnet1:<br>,…` from `neutron_bridge_name` (14) |
| item `ovn-chassis-mac-mappings` (34) | present on ovn-controller-compute, absent elsewhere | `physnet1:<mac>,…`, one MAC per bridge of `neutron_bridge_name`, from `ovn_base_mac` with `random_mac(seed=inventory_hostname+bridge)` (15). Since Ansible 2.10 `random_mac` is no longer built in: it is redirected to `community.general.random_mac` (ansible-core 2.11.12 `lib/ansible/config/ansible_builtin_runtime.yml:9432-9433`), whose source is not in the trees read; whether the seeded value stays the same on every run is [NOT AVAILABLE] |
| item `ovn-cms-options` (35) | `enable-chassis-as-gw` on ovn-controller-network; **absent** (removed) on the other ovn-controller hosts | (16) |

### 5.4 Config files

Only `config.json` per service (`config.yml:15-26`), which notifies `Restart <key> container`. There are no other files
and no custom-override paths. The entire configuration is on the command line:
- **ovn-nb-db and ovn-sb-db** (`templates/ovn-nb-db.json.j2:2`, `ovn-sb-db.json.j2:2`):
  - `ovn-ctl run_nb_ovsdb --db-nb-create-insecure-remote=yes --db-nb-addr=<api ip> --db-nb-cluster-local-addr=<api ip>`.
  - For every host except `groups['ovn-nb-db'][0]`: `--db-nb-cluster-remote-addr=<api ip of groups['ovn-nb-db'][0]>`.
  - In other words: always a RAFT cluster, with the first inventory host as the seed. Plaintext TCP, no SSL.
- **ovn-northd** (`ovn-northd.json.j2:2`): `--ovnnb-db={{ ovn_nb_connection }} --ovnsb-db={{ ovn_sb_connection }}`.
  - Those are lists of all DB hosts (`group_vars/all.yml:436-439`).
- **ovn-controller** (`ovn-controller.json.j2:2`): `ovn-controller … tcp:127.0.0.1:{{ ovsdb_port }}`, i.e. the local
  OVSDB on 6640 (`group_vars/all.yml:447`). The SB remote comes from `external_ids:ovn-remote` set in bootstrap.

### 5.5 Handlers (`ansible/roles/ovn/handlers/main.yml`), in definition order

1. `Restart ovn-nb-db container` (2-15): `recreate_or_restart_container`.
2. `Restart ovn-sb-db container` (17-30).
3. `Wait for ovn-nb-db` (32-44).
   - `wait_for api_interface_address:6641`, timeout 60, `until success retries 10 delay 6`.
   - **`listen: "Restart ovn-nb-db container"`**.
4. `Wait for ovn-sb-db` (46-58). Same, with `listen: "Restart ovn-sb-db container"`.
5. `Restart ovn-northd container` (60-73).
6. `Restart ovn-controller container` (75-88).

All handlers have `when: kolla_action != "config"`. There is no `run_once`, `serial` or rolling logic.
- **All NB members restart in the same step, then all SB members.**
- The waits check only that the local TCP port is open. They do not check RAFT membership or leadership.

### 5.6 Bootstrap / registration

- No Keystone, MariaDB or RabbitMQ registration.
- **Cluster creation.** It is implicit, through `ovn-ctl` and the `--db-*-cluster-*` flags.
- **Chassis registration** (`bootstrap.yml`) **re-runs on every deploy and reconfigure**, not on upgrade.

### 5.7 Dependencies

- **openvswitch role and kolla_toolbox.** Since Wallaby the bootstrap no longer names `openvswitch_vswitchd`: it needs
  the `kolla_toolbox` container of the `common` play on every ovn-controller host (`bootstrap.yml:4,18`), the OVSDB
  socket under `/run` that the openvswitch role provides, and ovn-controller uses the local OVSDB on TCP 6640
  (`ansible/roles/openvswitch/templates/start-ovsdb-server.j2:11`).
- **neutron.** `ml2_conf.ini.j2:39-40` and `neutron_ovn_metadata_agent.ini.j2:17-18` use `ovn_nb_connection` and
  `ovn_sb_connection`.
  - Adding or removing a DB host therefore also needs a neutron reconfigure, and it changes the ovn-northd command
    line (restart on all northd hosts) and `ovn-remote` on every chassis.
- **Shared variables.** `neutron_bridge_name` (`group_vars/all.yml:993`), `tunnel_interface_address` (262),
  `computes_need_external_bridge` (1002).

### 5.8 Operationally notable

- **(A) The whole DB cluster restarts at once.** Any change to `ovn-nb-db`/`ovn-sb-db` restarts every member at once
  under serial 0. That covers config.json, i.e. the IP, the first-host seed or the group order, and also an image change
  on upgrade.
  - NOT AVAILABLE: whether RAFT loses quorum, how the neutron-server OVN driver and ovn-northd reconnect, and whether
    the data plane keeps its installed flows while the SB is unreachable.
  - Mitigation: `ANSIBLE_SERIAL` gives a rolling restart, at the cost of making every play serial.
- **(B) Whether the seed host is a single point of failure for re-deploys is NOT AVAILABLE.** The DB on
  `groups[...][0]` gets no `cluster-remote-addr`.
  - NOT AVAILABLE: what ovn-ctl does if that first host is replaced or its `ovn_nb_db`/`ovn_sb_db` volume is lost, in
    particular whether it **creates a new, separate single-node cluster** instead of joining the existing one (split
    brain, with clients load-balancing across two clusters).
  - There is no code for member removal or replacement (`cluster/kick`, `cluster/leave`), and none for backups (grep:
    no `ovsdb-client backup` anywhere in roles).
- **(C) ovn-controller restarts.** They happen on image or container-parameter change (upgrade, `deploy-containers`) or
  when a deploy/reconfigure rewrites its `config.json`, and hit **all computes and network nodes in parallel**. The OVN
  manifests have no `config_files` (`roles/ovn/templates/*.json.j2`), so `kolla_set_configs --check` always exits 0: a
  command-line change written by `genconfig` is applied neither by `deploy-containers` nor by a later run, until the
  container restarts for another reason ([Kolla images
  §3](../../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).
  - NOT AVAILABLE: whether Xena-era OVN clears and re-installs OpenFlow flows on restart, and so whether there is a
    short data-plane interruption per chassis, plus north-south traffic loss when all gateway chassis (network nodes)
    restart together.
  - NOT AVAILABLE: whether there is also an SB DB reconnect storm whose size scales with the number of computes.
- **(D) Bootstrap cost scales with computes.** It runs 2 `kolla_toolbox` tasks per ovn-controller host, the second
  with 7 loop items, each item a `docker exec` into `kolla_toolbox` that starts an inner `ansible` run
  (`bootstrap.yml:2-36`, `library/kolla_toolbox.py:109-128`), on every deploy and reconfigure (in Victoria: 5
  `docker exec ovs-vsctl` per compute, always *changed*).
  - NOT AVAILABLE: whether the collection modules report *changed* for identical values, whether re-setting identical
    `external_ids` is a no-op for ovn-controller, and whether a changed `ovn_sb_connection` makes every chassis
    reconnect.
- **(E) Gateway options and mappings are now managed in both directions.**
  - `ovn-cms-options` is set to `enable-chassis-as-gw` on network nodes and removed on the other ovn-controller hosts
    (`bootstrap.yml:16,35`), on every deploy and reconfigure.
  - Any manual `ovn-cms-options` value, such as availability-zone hints, is overwritten or removed (the code above). The
    impact of that loss is NOT AVAILABLE.
  - Since Wallaby, `ovn-bridge-mappings` and `ovn-chassis-mac-mappings` are also *removed* from hosts outside their
    groups (`bootstrap.yml:33-34`); in Victoria bridge mappings were only ever set.
- **(F) Security.** NB and SB listen with `create-insecure-remote=yes` on plain TCP.
- **(G) OVN + DPDK cannot work in this release (inference from code):**
  - With `enable_ovs_dpdk` the openvswitch play is skipped (`site.yml:679`).
  - ovs-dpdk containers are only enabled when `neutron_plugin_agent in ['openvswitch']`
    (`ansible/roles/ovs-dpdk/defaults/main.yml:10,24`).
  - Since Wallaby the OVN bootstrap goes through `kolla_toolbox` and the OVSDB socket, not `openvswitch_vswitchd`;
    whether that would reach an `ovsdpdk_db` socket is NOT AVAILABLE.
- **(H) Missing inventory groups are not caught.** There is no group validation precheck. An old inventory without the
  `ovn-*` groups only surfaces as Jinja errors on `groups['ovn-…']`.

---

## 6. `ovs-dpdk` role

### 6.1 Play

`site.yml:686-695`: hosts `openvswitch` ∩ `enable_openvswitch_True_enable_ovs_dpdk_True`, `serial: kolla_serial`,
role tag `ovs-dpdk`.
- `enable_ovs_dpdk: "no"` (`group_vars/all.yml:703`).
- The openvswitch play is mutually exclusive with it (`site.yml:675-684`).
- Default `openvswitch` group = network, compute, manila-share (`inventory/multinode:132-135`).
- No `meta/` directory (no `common` dependency).

### 6.2 `ovsdpdk_services` (`ansible/roles/ovs-dpdk/defaults/main.yml:6-35`)

| key | container | mapping | enabled | flags / volumes |
|---|---|---|---|---|
| ovsdpdk-db | `ovsdpdk_db` | `host_in_groups`: compute, manila-share (if enabled), neutron-dhcp-agent, -l3-agent, -metadata-agent (11-18) | `neutron_plugin_agent in ['openvswitch']` | `/run/openvswitch:shared`, named volume `ovsdpdk_db:/var/lib/openvswitch/` (71-77) |
| ovsdpdk-vswitchd | `ovsdpdk_vswitchd` | same expression (26-33) | same | **privileged: True**; **`/lib/modules:ro`, `/run/openvswitch:shared`, `/dev:/dev:shared`** (78-85) |

- Container commands: `start-ovsdb-server 127.0.0.1` and `ovs-vswitchd unix:/run/openvswitch/db.sock … --mlockall`
  (`roles/ovs-dpdk/templates/*.json.j2`).
- **Changed since Ussuri:** the role default `neutron_bridge_name: "br_dpdk"` is gone; `group_vars/all.yml:993` now sets
  `br_dpdk` when `enable_ovs_dpdk` (else `br-ex`, or `br-dvs` for vmware_dvs). The Ussuri shadowing of the role
  default no longer exists.
- **Templating bug in `ovs_cidr_mappings`** (44), unchanged. For multiple bridges it emits the literal text
  `{neutron_bridge_name.split(',')[0]}` (single braces) instead of a Jinja expression.

### 6.3 Task flow

- **deploy** = `config.yml` → `check-containers.yml` → `meta: flush_handlers` (`roles/ovs-dpdk/tasks/deploy.yml:2-7`).
- **reconfigure** and **upgrade** = deploy.
- **deploy-containers** = check-containers.
- **precheck** = service-precheck (`roles/ovs-dpdk/tasks/precheck.yml:2-6`).
- **check** = empty.
- **config (genconfig)** = **config.yml**. This *includes host-mutating NIC binding* (see below).
- **pull.** **The Ussuri BUG still holds in Xena.** `roles/ovs-dpdk/vars/main.yml:2` sets only `project_name: "ovs"`
  (no `kolla_role_name`), and `service-images-pull` looks up `(kolla_role_name | default(project_name)) + '_services'`
  (`ansible/roles/service-images-pull/tasks/main.yml:2,14`), i.e. `ovs_services`, which no role or group_vars file
  defines; the role's dict is `ovsdpdk_services` (`roles/ovs-dpdk/defaults/main.yml:6`). So `kolla-ansible pull` fails
  on the ovs-dpdk hosts when `enable_ovs_dpdk` is set [CODE]. The `kolla_role_name: "ovsdpdk"` fix is in Yoga.
- **stop** = service-stop with `ovsdpdk_services` (works).

`config.yml` key tasks (all of them run on deploy, reconfigure, upgrade **and genconfig**):
- **Config dirs and config.json** (2-26), gated by `enabled` and `host_in_groups`.
  - **Changed since Ussuri:** the `config.json` copy now has `become: true` (16). The Ussuri non-root question is gone.
- **"Copying ovs-dpdkctl tool"** (28-33). `copy src: ovs-dpdkctl.sh` (now `roles/ovs-dpdk/files/ovs-dpdkctl.sh`), with
  `become` and **no `when`**.
- **"Install ovs-dpdkctl service and config"** (35-46). `command: ovs-dpdkctl.sh install`, which always reports
  changed and has no `when`. Inside `roles/ovs-dpdk/files/ovs-dpdkctl.sh`:
  - `gen_config` runs **only if the conf file does not exist** (350-353). Later changes to bridge, port or cidr mappings
    in globals are **silently ignored**.
  - `modprobe` of the DPDK driver.
  - Install and enable the `ovs-dpdkctl` systemd unit (`bind_nics` on boot).
  - Rewrite the ifcfg or interfaces file for the bridge every run, and on RedHat start `ovs-dpdk-bridge`
    (`tools/ovs-dpdkctl.sh:218-258, 270-318, 350-367`).
- **"Binds the interface to the target driver"** (48-59). `ovs-dpdkctl.sh bind_nics` unbinds and rebinds the NICs listed
  in `port_mappings` when their current driver differs (`tools/ovs-dpdkctl.sh:116-127`).
  - **This runs even under `kolla-ansible genconfig`.**

### 6.4 Config files

- `/etc/kolla/ovsdpdk-{db,vswitchd}/config.json`, which notify their restart handlers.
- `/etc/kolla/ovsdpdk-db/ovs-dpdkctl.sh` and `/etc/kolla/ovsdpdk-db/ovs-dpdkctl.conf` (generated once).
- Systemd units `/etc/systemd/system/ovs-dpdkctl.service` and `ovs-dpdk-bridge.service`, plus the network ifcfg or
  interfaces file. These notify no handler.
- There are no custom-override paths.

### 6.5 Handlers (`ansible/roles/ovs-dpdk/handlers/main.yml`), in definition order

1. `Restart ovsdpdk-db container` (2-22). It **notifies 6 handlers** (16-22): wait db, bridges indexed, **Restart
   vswitchd**, bridges named, `wait for dpdk tunnel ip`, `ovs-dpdk gather facts`.
   - In Xena the notify names match the handler names exactly, lower case included (`wait for dpdk tunnel ip`, 21 and
     88; `ovs-dpdk gather facts`, 22 and 94). The Yoga study found a case mismatch here (`Wait for …`); it does not
     exist in Xena.
2. `Waiting the ovs db service to be ready` (24-34). `docker exec ovsdpdk_db ovs-vsctl --no-wait show`, retries 30 delay
   2.
3. `Ensuring ovsdpdk bridges are properly setup indexed` (36-52). `ovs-dpdkctl.sh init`, only if
   `ovs_physical_port_policy == 'indexed'`.
4. `Restart ovsdpdk-vswitchd container` (54-68).
5. `Ensuring ovsdpdk bridges are properly setup named` (70-86). `init`, when the policy is `named` (the default,
   `defaults/main.yml:54`).
6. **`wait for dpdk tunnel ip`** (88-92). `wait_for: host: <dpdk_tunnel_interface_address> timeout: 300 sleep: 5`, with
   **no port and no path**.
   - `wait_for` then just does `time.sleep(timeout)` (ansible-core 2.11.12
     `lib/ansible/modules/wait_for.py:523-524`).
   - So **every DB restart costs a fixed 300 s sleep** per batch: the `Restart ovsdpdk-db container` handler notifies
     it (21).
7. `ovs-dpdk gather facts` (94-102). `setup` re-gathers facts.

### 6.6 Bootstrap

OVS DB init (`ovs-dpdkctl.sh init`: `other_config:dpdk-*`, bridges, DPDK ports,
`tools/ovs-dpdkctl.sh:164-216`) runs **only
from handlers**, i.e. when `ovsdpdk-db` restarts. It is not re-asserted on a plain reconfigure.

### 6.7 Dependencies

- neutron (openvswitch agent with `ovs_datapath: netdev`, `group_vars/all.yml:727`).
- Hugepages (`ovs_hugepage_mountpoint`, `defaults/main.yml:47`).
- `dpdk_tunnel_interface` (defaults to `neutron_external_interface`, `group_vars/all.yml:243`) and its address (279).
- `neutron_plugin_agent == 'openvswitch'`.

### 6.8 Operationally notable

- **Any `ovsdpdk-db` restart also restarts `ovs-vswitchd`.** That means an image change or config.json drift.
  - NOT AVAILABLE: whether this is a data-plane outage for all VMs on that host (vhost-user reconnect).
  - It happens **on all DPDK computes in parallel**, followed by the mandatory 5-minute sleep of 6.5.
- **NIC rebinding and unit installation run on every deploy, reconfigure, upgrade and genconfig.** They are idempotent
  only as long as the driver already matches.
- **Sticky configuration.** `ovs-dpdkctl.conf` is never regenerated, so mapping changes require deleting it manually.

---

## 7. `service-cert-copy` role

### 7.1 How it is applied

- `import_role: service-cert-copy` from `<role>/tasks/copy-certs.yml` in 44 roles (aodh … zun, plus `common` and
  `loadbalancer`).
- Usually it is gated with `when: kolla_copy_ca_into_containers | bool or <svc>_enable_tls_backend | bool`, e.g.
  `ansible/roles/keystone/tasks/config.yml:41-43`.
- **loadbalancer gates only on `kolla_copy_ca_into_containers`** (`roles/loadbalancer/tasks/config.yml:130-132`).
- memcached, ovn and ovs-dpdk do **not** use it.

### 7.2 Tasks (`ansible/roles/service-cert-copy/tasks/main.yml`)

| task (lines) | dest | when | notifies |
|---|---|---|---|
| Copy extra CA certs (2-12) | `/etc/kolla/<item.key>/ca-certificates` from `{{kolla_certificates_dir}}/ca/` | `kolla_copy_ca_into_containers` | `Restart <item.key> container` |
| Backend TLS cert (14-34) | `/etc/kolla/<item.key>/<project_name>-cert.pem`. first_found: `certificates/<host>/<project>-cert.pem` → `certificates/<host>-cert.pem` → `certificates/<project>-cert.pem` → `kolla_tls_backend_cert` | the service has an enabled haproxy entry with `tls_backend` true, and not `kolla_externally_managed_cert` | `Restart <item.key> container` |
| Backend TLS key (36-56) | `…/<project_name>-key.pem` (mode 0600), with the same lookup order for `-key.pem` | same | same |

The loop is `with_dict: project_services | select_services_enabled_and_mapped_to_host`
(`kolla_ansible/filters.py:78-87`).

### 7.3 Notable

- **For the loadbalancer role, the loop includes `keepalived`**.
  - A CA bundle change (e.g. a root CA rotation with `kolla_copy_ca_into_containers: yes`) therefore notifies
    `Restart keepalived container` together with `Restart haproxy container`: the staged sequence of 1.5 with
    keepalived, i.e. backups first, then haproxy and keepalived stopped on the VIP holder
    (`roles/loadbalancer/handlers/main.yml:34-47, :78-99, :102-126, :157-177`).
  - Whether that moves or flaps the VIP is NOT AVAILABLE. `keepalived.json.j2` does not reference the CA files.
  - The kolla image does install them: keepalived starts through `kolla_start`, which runs `kolla_copy_cacerts` at every
    start. That script deletes the old `kolla-customca-*` entries and installs every file of
    `/var/lib/kolla/config_files/ca-certificates/` (kolla `docker/base/start.sh:16`, `docker/base/copy_cacerts.sh:6-27`;
    [Kolla images §2.4](../../concepts/kolla-images.md#24-kolla_copy_cacerts-and-kolla_httpd_setup)).
- **A CA or backend cert rotation restarts every container of every service using it** (whole fleet,
  per-play parallel).
- It is a pure file copy, with no expiry check.

---

## 8. `certificates.yml` playbook / `certificates` role

### 8.1 Play

`ansible/certificates.yml:1-10`:
- `import_playbook: gather-facts.yml` when `kolla_enable_tls_backend`, `rabbitmq_enable_tls` or
  `certificates_generate_libvirt` (2-6) (to obtain the API IPs of `tls-backend` hosts).
- Then `hosts: localhost`, `roles: [certificates]` (8-11).
- No serial, no tags, no `become`. It runs from `kolla-ansible certificates` (`tools/kolla-ansible:486-489`).
- The docs call it a "private test Certificate Authority" (`doc/source/admin/tls.rst:68-69`).

### 8.2 Flow (`ansible/roles/certificates/tasks/main.yml:2-6`)

In Xena `roles/certificates/tasks/main.yml:2-6`: `generate-root.yml` → `generate.yml` → `generate-backend.yml`
(when `kolla_enable_tls_backend` or `rabbitmq_enable_tls`) → `generate-libvirt.yml` (when
`certificates_generate_libvirt`).
- **Root CA** (`generate-root.yml`).
  - `root.key` RSA 4096 and `root.crt`, CN=KollaTestCA, **1024 days**, each guarded by `creates:` (14-33).
  - The CA is copied to `{{kolla_certificates_dir}}/ca/root.crt` (41-45). That is the source that
    `service-cert-copy` distributes.
- **External and internal certs** (`generate.yml`).
  - Key, CSR and cert with **365 days**, each `creates:`-guarded; the certs are now signed with the `v3_req`
    extensions of the generated config.
  - They are assembled into `kolla_external_fqdn_cert` and `kolla_internal_fqdn_cert` (14-70, 83-141).
  - The internal cert is a copy of the external one when both TLS flags are on and the VIPs are the same (72-81).
  - SAN: **changed since Ussuri**, the VIP address as `IP.1`, plus the FQDN as `DNS.1` when it differs from the VIP
    (`templates/openssl-kolla.cnf.j2:15-19`, same in `openssl-kolla-internal.cnf.j2`).
- **Backend cert** (`generate-backend.yml`).
  - One shared cert (**500 days**) whose SANs are the API IPs of **all `tls-backend` hosts**
    (`templates/openssl-kolla-backend.cnf.j2:15-18`; `[tls-backend:children] control`, `inventory/multinode:42-43`).
  - Copied to `backend-cert.pem` and `backend-key.pem` (56-66), and, with `rabbitmq_enable_tls`, to
    `rabbitmq-cert.pem`/`rabbitmq-key.pem` (68-79).
- Global paths: `kolla_certificates_dir: "{{ node_config }}/certificates"` (`group_vars/all.yml:831`, normally
  `/etc/kolla/certificates`).

### 8.3 Notable

- **No rotation or renewal.** Every generating step is `creates:`-guarded, so re-running never renews expired
  certificates. External and internal certs expire after 365 days; the files must be deleted manually.
- **Adding a `tls-backend` host does not update the backend SANs.** `backend.csr` and `backend.crt` exist
  (`generate-backend.yml:32,48`), so the cert is not re-issued.
  - NOT AVAILABLE: whether haproxy then rejects the new backend with `kolla_verify_tls_backend: yes`
    (`group_vars/all.yml:849`).
- **Oddity in key generation.** The backend key task writes `private/backend/backend.key` but its `creates:` checks
  `kolla_tls_backend_key` (`generate-backend.yml:16-21`).
  - If an operator pre-supplies `backend-key.pem`, keygen is skipped but the CSR step still needs `backend.key`.
- **Distribution needs a separate run.** Certs only reach containers through `kolla-ansible -t haproxy reconfigure`
  (pem files) or a per-service reconfigure (backend and CA). Each of those means a container restart (sections 1.4 and
  7).

---

## 9. Cross-cutting summary: restart triggers and blast radius

| Component | Restarted when | Hosts at once (default) | Blast radius |
|---|---|---|---|
| haproxy | any `services.d`/haproxy.cfg/run.sh/pem/CA/config.json change, image change, any keepalived restart | all backups, then the VIP holder (all hosts at once if none holds the VIP) | all APIs plus MariaDB and other VIP traffic on the VIP holder while it restarts; VIP failover: NOT AVAILABLE |
| keepalived | keepalived.conf (inventory order!), config.json, CA copy, image change | all backups, then the VIP holder (stopped last) | VIP move or outage: NOT AVAILABLE |
| memcached | config.json (IP, port, memory, limit), image | all memcached hosts | whether all caches are emptied and Horizon users logged out: NOT AVAILABLE |
| chrony | no chrony role in Xena | n/a | n/a |
| ovn-nb/sb-db | config.json (IPs, first-host seed), image | all DB hosts | NB/SB API down; quorum re-election: NOT AVAILABLE |
| ovn-northd | NB/SB host list, image | all northd hosts | logical-flow processing pause: NOT AVAILABLE |
| ovn-controller | image, drift | **all computes and network nodes** | data-plane blip per chassis: NOT AVAILABLE |
| ovsdpdk-db → vswitchd | image, drift (db restart always notifies the vswitchd restart) | **all DPDK hosts** | VM data-plane outage: NOT AVAILABLE; then a fixed 300 s sleep (6.5) |

Things that run on **every** reconfigure, regardless of changes:
- loadbalancer config-host (sysctl/modprobe) and the template set, plus 45 service includes (`-t haproxy` or no tags).
- OVN bootstrap (2 `kolla_toolbox` tasks per chassis, the second with 7 items; section 5.3).
- ovs-dpdk `install` + `bind_nics` (per DPDK host, **also on genconfig**).
- `compare_container` with a `docker exec kolla_set_configs --check` for every container on every host.

Things whose cost scales with the number of computes: ovn-controller config + bootstrap, ovs-dpdk. The load
balancer, memcached, the OVN DB and certificates scale only with control or loadbalancer hosts. Chrony no longer
runs on computes.

## Related

- [verification and errata for all sheets](index.md#verification-and-errata)
- [service index](../../components/index.md)
- [everything marked NOT AVAILABLE](../../troubleshooting/what-is-not-known.md)
