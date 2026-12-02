---
title: Fact sheet A
description: Fact sheet for the haproxy, haproxy-config, memcached, chrony, ovn, ovs-dpdk and service-cert-copy roles and the certificates playbook.
tags: [haproxy, keepalived, memcached, chrony, ovn, handlers, tags, serial]
---

# Fact sheet A

Scope: roles `haproxy` (incl. keepalived and the per-service `loadbalancer.yml` fan-out), `haproxy-config`,
`memcached`, `chrony`, `ovn`, `ovs-dpdk`, `service-cert-copy`, and the `certificates.yml` playbook/role.

All paths are relative to the repo root (`$SRC`). Tag `wallaby-eol`, HEAD `9090418`.
Supported Ansible: 2.9 to 2.10 (`tools/kolla-ansible:58-59`); this sheet cites ansible-base 2.10.17.

How the evidence was gathered:
- **Code reading.** Every claim cites `path:line`.
- **Ansible semantics.** Tag inheritance, handler order and serial batches cite the ansible-base 2.10.17 source as ansible
  2.10.17 `lib/ansible/<path>:N`. Ansible's own parse of `site.yml` is in
  [list-tags-site.txt](../listings/list-tags-site.txt).
- **Labels.** A claim with a `path:line` citation is a FACT read from the sources. `NOT AVAILABLE` marks what the
  sources do not establish, for example timings and runtime outcomes.

Common mechanics that apply to every role below (all verified in code):
- **All containers use host networking.** `kolla_docker` always uses host networking: `build_host_config` sets
  `'network_mode': 'host'` (`ansible/library/kolla_docker.py:808-810`). "net=host" is therefore never a role flag.
- **A config-only change means a full stop+start.** `config_strategy: "COPY_ALWAYS"` (`ansible/group_vars/all.yml:43`)
  is passed as `KOLLA_CONFIG_STRATEGY` in `docker_common_options` (`ansible/group_vars/all.yml:153-163`). With
  COPY_ALWAYS and no parameter drift, `recreate_or_restart_container` calls `restart_container`
  (`ansible/library/kolla_docker.py:889-909`), which does `dc.stop(name, timeout=graceful_timeout)` then `dc.start`
  (`kolla_docker.py:1065-1077`). `docker_graceful_timeout: 60` (`ansible/group_vars/all.yml:150`) arrives only through
  `common_options`, which the module default `graceful_timeout: 10` overrides, so the effective timeout is 10 s
  (`kolla_docker.py:1167,1214-1224`; stop-timeout erratum in the [Per-role fact sheets](index.md)). **There is no
  "reload" path anywhere in scope.** The haproxy image ships a reload helper, `kolla_ensure_haproxy_latest_config`
  (kolla `docker/haproxy/Dockerfile.j2:20-21`, `docker/haproxy/ensure_latest_config.sh:5-14`), but kolla-ansible wallaby
  never calls it (grep finds no caller). The helper would not reload haproxy here anyway: it signals
  `haproxy-systemd-wrapper` (`:11`), which `haproxy_run.sh` does not start
  (`ansible/roles/haproxy/templates/haproxy_run.sh.j2:9`).
- **`kolla_serial` is only set for two actions.** The CLI passes it only for `upgrade` and `reconfigure`
  (`tools/kolla-ansible:454,463`), from `ANSIBLE_SERIAL`, which defaults to `0` = all hosts at once
  (`tools/kolla-ansible:245`).
- **Handlers fire in definition order across all hosts of the batch in lockstep** (linear strategy).
  - With the default serial 0, a handler restarts that container on **every host of the play at the same time**.
  - Ansible walks the play's handler list in order. It queues each notified handler on every notified host, then waits
    for all results before the next handler (ansible-base 2.10.17 `lib/ansible/plugins/strategy/__init__.py:992-1000`,
    `:1032-1048`). A notify sent by a handler is recorded while its results are processed (`:619-634`, `:785`;
    `lib/ansible/playbook/handler.py:47-51`), so a handler defined later and notified that way runs in the same flush.
- **Handlers are not tag-filtered in Ansible 2.10.**
  - Tags filter only the play's compiled task blocks and dynamically included blocks (ansible-base 2.10.17
    `lib/ansible/executor/play_iterator.py:186-189`, `lib/ansible/plugins/strategy/linear.py:373`). `run_handlers`
    has no tag check (`lib/ansible/plugins/strategy/__init__.py:985-1000`). So under `-t <service>` the handler
    `Restart haproxy container` still runs, although it only carries the inherited play tag `haproxy`.

---

## 0. Plays in `ansible/site.yml` (summary table)

| Role | Play (lines) | Host pattern | Tags | serial |
|---|---|---|---|---|
| chrony | `site.yml:107-117` | `chrony-server`, `chrony`, `&enable_chrony_True` (110-112); matches no host with the Wallaby default `enable_chrony: no` | role-level `chrony` (116) | `kolla_serial` (113) |
| haproxy (+keepalived) | `site.yml:119-360` | `haproxy`, `&enable_haproxy_True` (122-123) | **play-level** `haproxy` (125-126) | `kolla_serial` (124) |
| haproxy-config | no play of its own. 44× `include_role <svc> tasks_from: loadbalancer` in a `block`, inside the haproxy play (`site.yml:131-360`) | haproxy hosts | per include: `<svc>`; nova/nova-cell: `[nova, nova-api]` / `[nova, nova-cell]` (274-276, 281-283). Plus the inherited play tag `haproxy` | inherited |
| memcached | `site.yml:427-436` | `memcached`, `&enable_memcached_True` | role-level `[memcache, memcached]` (435) | `kolla_serial` (432) |
| ovs-dpdk | `site.yml:680-689` | `openvswitch`, `&enable_openvswitch_True_enable_ovs_dpdk_True` | role-level `ovs-dpdk` (688) | `kolla_serial` (685) |
| ovn | `site.yml:691-703` | `ovn-controller`, `ovn-nb-db`, `ovn-northd`, `ovn-sb-db`, `&enable_ovn_True` | role-level `ovn` (702) | `kolla_serial` (699) |
| service-cert-copy | no play. Imported from `<role>/tasks/copy-certs.yml` (49 roles, including haproxy) | caller's | caller's | caller's |
| certificates | separate playbook `ansible/certificates.yml:1-10` (`kolla-ansible certificates`, `tools/kolla-ansible:478-481`) | `localhost` | none | none |

- **Pattern groups.** The `enable_*` pattern groups are created by `group_by` in `site.yml:16-85`:
  - chrony line 25, haproxy 37, memcached 52, openvswitch/ovs_dpdk 60, ovn 62.
- **Play order matters.** It runs common (94) → chrony (107) → haproxy (119) → … mariadb (417) → memcached (427) → …
  `nova.yml` (667) → openvswitch (669) → ovs-dpdk (680) → ovn (691) → … neutron (705).
- **No common dependency any more.** In Ussuri haproxy, chrony, ovn and ovs-dpdk carried the meta dependency
  `- { role: common }`. In Wallaby no role has a `meta/` directory: `common` is a play of its own (`site.yml:94-105`),
  its entry point is only `include_tasks: "{{ kolla_action }}.yml"` (`ansible/roles/common/tasks/main.yml:1-2`), and
  `common_run` no longer exists ([Repository architecture
  §5.1](../../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard)).

---

## 1. `haproxy` role (haproxy + keepalived)

### 1.1 Play

- **Play:** `site.yml:119-360`. Hosts `haproxy` ∩ `enable_haproxy_True`, `serial: kolla_serial`, play-level
  `tags: [haproxy]`.
- **Role entry:** `- { role: haproxy, when: enable_haproxy | bool }` (128-129).
- **The loadbalancer block.** The play then has a `tasks:` block of 44 `include_role` statements (131-357) guarded by
  (358-360):
  ```yaml
  when:
    - enable_haproxy | bool
    - kolla_action in ['deploy', 'reconfigure', 'upgrade', 'config']
  ```
- **Role entry point.** `ansible/roles/haproxy/tasks/main.yml:2-3` is
  `include_tasks: "{{ kolla_action }}.yml"` with `when: inventory_hostname in groups['haproxy']`.
- **Default inventory.** `[haproxy:children] network` (`ansible/inventory/multinode:102-103`).

### 1.2 `haproxy_services` (`ansible/roles/haproxy/defaults/main.yml:2-19`)

| key | container | group | enabled | privileged | notable volumes |
|---|---|---|---|---|---|
| haproxy | `haproxy` | haproxy | `true` | **True** | `/etc/kolla/haproxy/:/var/lib/kolla/config_files/:ro`, named volume `haproxy_socket:/var/lib/kolla/haproxy/` (64-68); healthcheck `healthcheck_curl` on `api_interface_address:haproxy_monitor_port` (11, 51-62), new in Wallaby |
| keepalived | `keepalived` | haproxy | `enable_keepalived` | **True** | `/lib/modules:/lib/modules:ro`, `haproxy_socket:/var/lib/kolla/haproxy/` (69-74); no healthcheck |

- **Keepalived default.** `enable_keepalived: "{{ enable_haproxy | bool }}"` (`ansible/group_vars/all.yml:588`) and
  `enable_haproxy: "yes"` (587).
- **Shared socket volume.** The `haproxy_socket` volume is shared between both containers. The haproxy stats socket is
  `stats socket /var/lib/kolla/haproxy/haproxy.sock` (`templates/haproxy_main.cfg.j2:15`).
  - Confirmed in the kolla source: keepalived's `/check_alive.sh` lives in the kolla *image*, not in this repo, and
    runs `echo "show info" | socat unix-connect:/var/lib/kolla/haproxy/haproxy.sock stdio` (kolla
    `docker/keepalived/check_alive.sh:6`, baked in by kolla `docker/keepalived/Dockerfile.j2:22,25`).
- No pid_mode or ipc_mode is set.

### 1.3 Task flow per `kolla_action`

| action | task files (in order) | notes |
|---|---|---|
| deploy | `deploy.yml` → `config-host.yml` → `config.yml` → `check-containers.yml` (`deploy.yml:2-6`) | **No `flush_handlers`.** Comment `deploy.yml:8-11`: "haproxy role handlers should not be flushed early. site.yml handles all haproxy things in a dedicated play… See bug 1875228". The per-service loadbalancer includes then run (site.yml block) and the handlers flush once at the end of the play. |
| reconfigure | `reconfigure.yml:2` → `import_tasks: deploy.yml` | identical to deploy |
| upgrade | `upgrade.yml:2` → `import_tasks: deploy.yml` | identical to deploy. The Ussuri task "Stopping all slave keepalived containers" is gone; the ordering is now in the handlers (1.5) |
| deploy-containers | `check-containers.yml` (`deploy-containers.yml:2`) | the loadbalancer block is **not** run (`site.yml:360`) |
| pull | `service-images-pull` (`pull.yml:2-3`): pulls images from `haproxy_services` (via `lookup('vars', project_name + '_services')`, `ansible/roles/service-images-pull/tasks/main.yml:14`) | |
| stop | `service-stop` with `haproxy_services` (`stop.yml:2-6`) | stops **both haproxy and keepalived on all haproxy hosts**, so no API frontend runs; whether the VIP is then released is NOT AVAILABLE. `skip_stop_containers` can exclude them (`ansible/roles/service-stop/tasks/main.yml:10-11`). |
| precheck | `precheck.yml` (858 lines, 69 tasks) | `service-precheck` group validation (2-6). Container facts (8-15). Whole-batch detection for the VIP checks (35-43, which skip when `--limit`/serial does not cover all haproxy hosts). Cert existence on localhost (44-83), skipped with `kolla_externally_managed_cert` (new in Wallaby, `defaults/main.yml:95`). External VIP iface present/active (85-95). VIPs not pingable (97-111, only when keepalived runs nowhere). Free ports (113-149). VIP in the same subnet as `api_interface` (151-164). `show stat` through the socket (166-176). Then one "free port" check per service on the VIP (178-858), skipped when that frontend already exists in `haproxy_stat`. |
| check | `check.yml` is empty | |
| config (genconfig) | `config.yml` only (no `config-host.yml`). The loadbalancer block **does** run (`'config'` is in the list, `site.yml:360`). | All handlers have `when: kolla_action != "config"` (`handlers/main.yml:64,92`), so nothing restarts. The next `deploy-containers` will detect drift through `kolla_set_configs --check` and restart. |

**Key tasks:**
- **`config-host.yml:2-26`.** These run on deploy, reconfigure and upgrade:
  - sysctl writes to `kolla_sysctl_conf_path` (`/etc/sysctl.conf`, `group_vars/all.yml:570`), only when
    `set_sysctl` (565): `net.ipv4.ip_nonlocal_bind=1`, `net.ipv6.ip_nonlocal_bind=1`,
    `net.ipv4.tcp_retries2=<haproxy_host_ipv4_tcp_retries2>`, `net.unix.max_dgram_qlen=128`.
  - The value `KOLLA_UNSET` (the default, `defaults/main.yml:91-93`) means `state: absent` (`config-host.yml:4-9`).
  - Then `module-load` with `ip_vs` (21-26). This is loaded even when `enable_keepalived` is false, because it has no
    `when`.
- **`check-containers.yml:2-18`.** `compare_container` for each enabled service, healthcheck included since Wallaby, notifying
  `"Restart {{ item.key }} container"`.

### 1.4 Config files generated (`ansible/roles/haproxy/tasks/config.yml`)

| dest (host) | source / override order | notifies |
|---|---|---|
| `/etc/kolla/{haproxy,keepalived}/` dirs (2-13), `/etc/kolla/haproxy/services.d/` (15-27) | n/a | none |
| `/etc/kolla/<svc>/config.json` (29-40) | `templates/haproxy.json.j2`, `templates/keepalived.json.j2` | `Restart haproxy container` / `Restart keepalived container` |
| `/etc/kolla/haproxy/haproxy.cfg` (42-58) | first_found: `{{node_custom_config}}/haproxy/<inventory_hostname>/haproxy_main.cfg` → `{{node_custom_config}}/haproxy/haproxy_main.cfg` → `haproxy_main.cfg.j2` | Restart haproxy container |
| `/etc/kolla/haproxy/services.d/*.cfg` (60-74) | `with_fileglob: {{node_custom_config}}/haproxy/services.d/*.cfg` (operator custom frontends) | Restart haproxy container |
| `/etc/kolla/keepalived/keepalived.conf` (76-92) | first_found: `…/keepalived/<host>/keepalived.conf` → `…/keepalived/keepalived.conf` → `keepalived.conf.j2` | Restart keepalived container |
| `/etc/kolla/haproxy/haproxy.pem` (94-109) | `copy` from `kolla_external_fqdn_cert` (`/etc/kolla/certificates/haproxy.pem`, `group_vars/all.yml:830`), when `kolla_enable_tls_external` and not `kolla_externally_managed_cert` (new in Wallaby) | Restart haproxy container |
| `/etc/kolla/haproxy/haproxy-internal.pem` (111-126) | from `kolla_internal_fqdn_cert` (831), when `kolla_enable_tls_internal` and not `kolla_externally_managed_cert` | Restart haproxy container |
| `/etc/kolla/{haproxy,keepalived}/ca-certificates/` (130-132 → `copy-certs.yml` → `service-cert-copy`) | `{{kolla_certificates_dir}}/ca/`, only when `kolla_copy_ca_into_containers` | **both** `Restart haproxy container` **and** `Restart keepalived container` (see section 7) |
| `/etc/kolla/haproxy/haproxy_run.sh` (134-150) | first_found: `…/haproxy/<host>/haproxy_run.sh` → `…/haproxy/haproxy_run.sh` → `haproxy_run.sh.j2` | Restart haproxy container |
| `/etc/kolla/haproxy/services.d/<service-key>.cfg` | written by **haproxy-config** (section 2) from each service role's `loadbalancer.yml` | Restart haproxy container |

Inside the container:
- **haproxy.json.j2.** It copies `haproxy_run.sh`, `haproxy.cfg`, the whole `services.d/` directory and the two pem
  files (marked optional when TLS is off) (`templates/haproxy.json.j2:2-36`).
- **haproxy_run.sh.j2:7-9.** It runs `haproxy -W -db -p /run/haproxy.pid -f /etc/haproxy/haproxy.cfg` plus one `-f`
  per file found by `find /etc/haproxy/services.d/ -mindepth 1`. That is *every* file, not only `*.cfg`.
  - It is started in master-worker mode (`-W`), which could do a SIGUSR2 reload, but Kolla never uses that.
- **haproxy_main.cfg.j2.**
  - Since Victoria: `timeout http-keep-alive {{ haproxy_http_keep_alive_timeout }}`, default `10s`
    (`defaults/main.yml:81`; `haproxy_main.cfg.j2:28`).
  - `listen stats` is on `api_interface_address:haproxy_stats_port` (1984) (37-44).
  - `frontend status` (monitor-uri) is on `api_interface_address:61313` and on `VIP:61313` (46-52).
  - `haproxy_monitor_port: "61313"` (`group_vars/all.yml:333`).
- **keepalived.conf.j2:**
  - `vrrp_script check_alive { script "/check_alive.sh" interval 2 fall 2 rise 10 }` (1-6).
  - `state BACKUP` + `nopreempt` (9-10).
  - **`priority {{ groups['haproxy'].index(inventory_hostname) + 1 }}`** (13).
  - Unicast peers are built from `groups['haproxy']` (15-27). The VIP(s) are at 28-33. `track_interface` for the
    external VIP (34-38). `auth_type PASS` (39-42). `track_script check_alive` (43-45).
  - `keepalived_virtual_router_id: "51"` (`group_vars/all.yml:192`). `keepalived_traffic_mode: "multicast"`
    (`defaults/main.yml:39`).

### 1.5 Handlers (`ansible/roles/haproxy/handlers/main.yml`). Definition order = run order (see common mechanics)

Since Victoria: no handler is named `Restart haproxy container` or `Restart keepalived container` any more. Both
names are `listen` topics, and a notify of either runs every handler that listens to it, in definition order. The
handlers first split the notified hosts into the VIP holder ("master") and the others ("backups"), then restart the
backups before the master (comment `handlers/main.yml:2-6`):

1. **`Check IP addresses on the API interface`** (9-20): `ip -4|-6 -o addr show dev {{ api_interface }}` on every
   notified host, for fresh VIP placement (the comment says facts may be old). Listens to both topics.
2. **`Group HA nodes by status`** (22-32): `group_by` into `kolla_ha_is_master_True` (the host that holds
   `kolla_internal_vip_address`) or `kolla_ha_is_master_False`. Listens to both topics.
3. **`Stop backup keepalived container`** (34-47): backups only, `ignore_missing: true`; keepalived topic only.
4. **`Restart backup haproxy container`** (49-71): `recreate_or_restart_container` on the backups; both topics;
   notifies `Wait for backup haproxy to start` (73-76: `wait_for` on `api_interface_address:haproxy_monitor_port`).
5. **`Start backup keepalived container`** (78-98): backups; keepalived topic; notifies `Wait for virtual IP to appear`.
6. **`Stop master haproxy container`** (102-113) and **`Stop master keepalived container`** (115-126): master only,
   keepalived topic only. Stopping haproxy first lets it close connections to the VIP before keepalived releases the
   VIP (comment 100-101).
7. **`Start master haproxy container`** (128-150): master; both topics; notifies `Wait for master haproxy to start`
   (152-155).
8. **`Start master keepalived container`** (157-177): master; keepalived topic; notifies `Wait for virtual IP to
   appear` (179-182: `wait_for` on `kolla_internal_vip_address:haproxy_monitor_port`).

Every handler has `when: kolla_action != "config"`. The waits are defined after the handlers that notify them, so
they run in the same flush (see common mechanics). Consequences:

- **A haproxy-only change** (`services.d`, `haproxy.cfg`, certificates) restarts haproxy on every backup at once, waits
  for them, then restarts haproxy on the master; keepalived is not touched, so the VIP stays on the master while its
  haproxy restarts. Whether keepalived's `check_alive` then moves the VIP to a backup is NOT AVAILABLE (1.8 (B)).
- **A keepalived change** restarts the backups' keepalived and haproxy first, then stops haproxy and keepalived on the
  master, which hands the VIP to a backup, and starts them again.
- **With no VIP holder among the notified hosts** (`enable_keepalived: no`, an external load balancer, or the VIP held
  by a host outside the batch) every notified host counts as a backup: all of them restart in the same step, as in
  Ussuri.
- With `kolla_serial`/`ANSIBLE_SERIAL`, the split is made per batch: in a one-host batch the host is either master or
  backup, and the play runs once per batch (ansible-base 2.10.17 `lib/ansible/executor/playbook_executor.py:161-169`,
  `:276-285`; flush points `lib/ansible/playbook/play.py:278-283`).
- No other role notifies these topics except through `haproxy-config` (`ansible/roles/haproxy-config/tasks/main.yml:23`)
  and `service-cert-copy` for the haproxy role's own containers (grep over `ansible/roles`).

### 1.6 Bootstrap / DB / Keystone / RabbitMQ registration

None.

### 1.7 Dependencies

- **VIP-related variables.** `kolla_internal_vip_address`, `kolla_external_vip_address` (`group_vars/all.yml:50-52`),
  `haproxy_enable_external_vip` (826), `api_interface`, `kolla_external_vip_interface` (238-239).
- **TLS:** `kolla_enable_tls_{internal,external}` and the cert paths (827-831); with `kolla_externally_managed_cert` (new in Wallaby) Kolla neither checks nor copies them. These are produced by the
  `certificates` playbook (section 8) or supplied by the operator.
- **Everything behind the VIP.** Every service's `loadbalancer.yml` (section 2) builds backend lists from
  `groups[<svc group>]` and `hostvars[host].ansible_facts.hostname`, so facts are needed for all backend hosts (handled
  by `ansible/gather-facts.yml`, including the `--limit` path at 29-50).
  - `database_address: "{{ kolla_internal_fqdn }}"` (`group_vars/all.yml:101`) and `kolla_internal_fqdn` = the VIP
    (51). So **all DB traffic goes through haproxy**.
- **chrony.** `chrony-server` = `haproxy` hosts (`inventory/multinode:55-56`), and chrony serves on the VIP (section 4).
- **Logging.** `syslog_server: "{{ api_interface_address }}"` and `syslog_udp_port` (fluentd) (`defaults/main.yml:35`,
  `group_vars/all.yml:517`). This needs fluentd from `common`.

### 1.8 Operationally notable behaviour

- **(A) Any change means a full restart of haproxy, never a reload; in Wallaby the backups go first.**
  - Every haproxy-relevant change notifies the `Restart haproxy container` topic, whose handlers use
    `recreate_or_restart_container` (docker stop with SIGKILL after 10 s at the latest, see the stop-timeout erratum in
    the [Per-role fact sheets](index.md), then docker start). That includes a change in any one service's
    `services.d/<svc>.cfg`, a cert, haproxy.cfg or haproxy_run.sh.
  - In Ussuri all haproxy hosts restarted in the same handler step. In Wallaby the backups restart together, then the
    master once the backups answer on their monitor port (1.5). With no VIP holder among the notified hosts (external
    load balancer) all hosts still restart together.
  - Every API, MariaDB (through the VIP, `group_vars/all.yml:101`), RabbitMQ management, etc. is served by the master's
    haproxy while it restarts, unless the VIP moves.
  - NOT AVAILABLE: how long the outage lasts per run, and whether established connections are cut. From the code:
    `haproxy_run.sh` does not `exec` haproxy (`haproxy_run.sh.j2:7-9`), so dumb-init's child is bash, not haproxy
    ([Kolla images §2.6](../../concepts/kolla-images.md#26-signals-and-pid-1)). Whether haproxy itself gets the SIGTERM
    of `docker stop` is NOT AVAILABLE; a container still running after 10 s is stopped with SIGKILL.
- **(B) Whether a haproxy restart causes VIP failover or a VIP outage is NOT AVAILABLE.**
  - keepalived tracks `check_alive` with `interval 2 fall 2 rise 10` (`keepalived.conf.j2:1-6`).
  - NOT AVAILABLE: whether keepalived goes to FAULT and drops the VIP while haproxy is down on the VIP holder, and how
    long the VIP is then absent. In Wallaby the backups' haproxy is already back when the master's restarts (1.5),
    so a backup can take the VIP. The "Wait for … haproxy to start" handlers check `api_interface_address`, not the
    VIP (`handlers/main.yml:73-76,152-155`).
  - `nopreempt` is set (line 10). Which node holds the VIP afterwards is NOT AVAILABLE.
  - The check itself is known: the image's `/check_alive.sh` only asks the haproxy stats socket for `show info`
    (kolla `docker/keepalived/check_alive.sh:6`), so it fails as soon as haproxy stops answering on the socket. The
    FAULT and `rise` timing is upstream keepalived behaviour. NOT AVAILABLE: the timing and keepalived's initial script
    state.
- **(C) keepalived priority depends on inventory order.**
  - `priority = index in groups['haproxy'] + 1` (`keepalived.conf.j2:13`).
  - Inserting, removing or re-ordering a haproxy host changes `keepalived.conf` on every host after it in the list. In
    unicast mode it changes on all hosts (peer list, 18-25). Each changed host restarts keepalived (in parallel).
    Whether that moves or flaps the VIP is NOT AVAILABLE.
- **(D) Stale frontends are never removed.**
  - Nothing in the tree deletes files in `services.d` (grep: no `state: absent` in `roles/haproxy*`).
  - If a service is disabled (`enable_X: no`), its `include_role` is skipped (`when: enable_X`). The old
    `/etc/kolla/haproxy/services.d/X.cfg` stays and is loaded by `haproxy_run.sh` on the next restart.
  - The same is true for removed custom `node_custom_config/haproxy/services.d/*.cfg` files.
  - BUG/oddity (code fact).
- **(E) `-t haproxy` also runs `common` on haproxy hosts.** No longer holds since Victoria: the haproxy role has no
  `meta/` dependency, `common` is a play of its own tagged `common` (`site.yml:94-105`), and Ansible's own parse lists
  no `common` task tag in the haproxy play ([list-tags-site.txt](../listings/list-tags-site.txt), play #8).
- **(F) Upgrade "Stopping all slave keepalived containers".** No longer holds since Victoria: `upgrade.yml:2` only imports
  `deploy.yml`, so the task and its two likely bugs (no `enable_keepalived` guard, raw interface name in
  `ansible_facts[api_interface]`) are gone. The backup-before-master ordering is now done by the handlers for every
  action (1.5). The same raw-name pattern is still in the precheck (`precheck.yml:95`,
  `ansible_facts[kolla_external_vip_interface]['active']`, ansible-base 2.10.17
  `lib/ansible/module_utils/facts/namespace.py:41`); whether it fails at run time for an interface name with `-` is NOT
  AVAILABLE.
- **(G) Things that run on every deploy, reconfigure and upgrade:**
  - sysctl + modprobe (config-host).
  - About 12 template/copy tasks.
  - 2× `compare_container`, each of which does a `docker exec kolla_set_configs --check`.
  - Plus up to 44 service includes, each compiling its role (no `common` dependency any more).
  - The cost scales with the number of haproxy hosts, not with computes.
  - The `sysctl` task with `KOLLA_UNSET` *removes* any manual `net.ipv4.tcp_retries2` line from `/etc/sysctl.conf` on
    every run (`config-host.yml:4-10`).
  - Since Victoria: the per-service files are rendered with `haproxy_single_service_split.cfg.j2` by default
    (`ansible/roles/haproxy-config/defaults/main.yml:3`; the `listen` template of Ussuri is deprecated), so the first
    Victoria run rewrites every `services.d/*.cfg` file and restarts haproxy (1.5).
  - New in Wallaby: `haproxy` gets a Docker healthcheck (`defaults/main.yml:11,51-62`) that `compare_container`
    compares, so the first Wallaby deploy or reconfigure recreates `haproxy` on every haproxy host even with the same
    image, through the backup-first handlers of 1.5 ([F16](../findings.md#f16)). `keepalived` has none.
- **(H) Non-local bind is needed.**
  - `ip_nonlocal_bind=1` is set only when `set_sysctl` is true (`config-host.yml:17-19`). Backup nodes bind VIP
    addresses (`haproxy_main.cfg.j2:49`, every frontend).
  - NOT AVAILABLE: whether haproxy starts on non-VIP nodes with `set_sysctl: no` and no manual sysctl.
- **(I) VRRP router id collisions.** `keepalived_virtual_router_id` defaults to `51` with multicast. Two Kolla clouds on
  the same L2 segment collide unless it is changed (`group_vars/all.yml:192`, `defaults/main.yml:39`).

### 1.9 What exactly happens in the haproxy play for `-t <service>` and `-t haproxy`

How the tags combine (the mechanics):
1. **Play tag.** It is inherited by everything statically in the play: the role tasks, the `block`, and each
   `include_role` statement. A role task ends up with tags `{haproxy}` (in Ussuri, common's tasks also got
   `{common, haproxy}` through the meta dependency; in Wallaby the role has none). `tags` is an extending attribute that collects
   the role, dependency chain and play values (ansible-base 2.10.17 `lib/ansible/playbook/taggable.py:31`,
   `lib/ansible/playbook/block.py:329-358`).
2. **Include tags.** The `include_role` statement for keystone has tags `{keystone, haproxy}`.
3. **Dynamic include boundary.** `include_role` is *dynamic*. Ansible 2.10 does not pass the include's own tags to the
   included tasks: when the parent is not `statically_loaded`, `Task._get_parent_attribute` skips to the grandparent
   (ansible-base 2.10.17 `lib/ansible/playbook/task.py:482-488`; the same for blocks, `lib/ansible/playbook/block.py:309-314`;
   an include is not statically loaded, `lib/ansible/playbook/task_include.py:56`). So the tasks inside
   `keystone/tasks/loadbalancer.yml` would only carry `{haproxy}`, and would be filtered out under `-t keystone`.
4. **The `tags: always` workaround.** Kolla works around this with `tags: always` on the
   `import_role: haproxy-config` in every `loadbalancer.yml`, e.g. `ansible/roles/keystone/tasks/loadbalancer.yml:2-7`:
   ```yaml
   - name: "Configure haproxy for {{ project_name }}"
     import_role:
       name: haproxy-config
     vars:
       project_services: "{{ keystone_services }}"
     tags: always
   ```
   The same applies to `nova-cell` (`ansible/roles/nova-cell/tasks/loadbalancer.yml:55,91,127`,
   `proxy_loadbalancer.yml:19`, `cell_proxy_loadbalancer.yml:12`).
5. **Handlers ignore tags.** They run whenever they are notified (see common mechanics).

**`kolla-ansible -t keystone reconfigure`.** From the rules above and the tag test in ansible-base 2.10.17
`lib/ansible/playbook/taggable.py:66-76` (`always` always matches):
- haproxy role tasks are **skipped**. They are tagged only `haproxy`. That covers config-host, config.yml (haproxy.cfg,
  keepalived.conf, pems, haproxy_run.sh, custom services.d) and check-containers.
- Exactly **one** `include_role` runs: keystone's (`site.yml:212-216`). It is skipped if `enable_keystone` is false.
  The other 43 `include_role` statements are skipped by tag.
- haproxy-config renders `/etc/kolla/haproxy/services.d/keystone.cfg` only, on every haproxy host. Only service keys
  that have a `haproxy:` dict and are enabled are rendered.
- If and only if that file changed, the `Restart haproxy container` topic runs at the end of the haproxy play: the
  backups restart haproxy together, then the master (1.5).
  - **keepalived is not restarted**, because nothing notifies its topic. Whether the VIP still moves because of (B) is
    NOT AVAILABLE.
- The restart re-reads **all** `services.d/*` files.
  - Any drift left in `/etc/kolla/haproxy/` by earlier runs (e.g. a previous `genconfig`, or stale files) goes live too.
  - Other services' `.cfg` files are **not re-rendered**. If another service's backend list changed (say, a new
    controller), it is not updated by `-t keystone`.
- Cert rotation for the VIP needs `-t haproxy`. The pem copy is a haproxy role task.
- `--skip-tags haproxy` skips the whole play, including all per-service includes: each one carries the inherited
  play tag, and a task with a skipped tag does not run (ansible-base 2.10.17 `lib/ansible/playbook/taggable.py:78-87`).
- Tag aliases:
  - `-t nova` hits both nova and nova-cell (271-284).
  - `-t memcache` (alias tag of the memcached play, `site.yml:435`) does **not** hit memcached's include, which is
    tagged only `memcached` (245).

**`kolla-ansible -t haproxy reconfigure`.**
- The haproxy role runs `reconfigure.yml` → `deploy.yml`: config-host, config.yml (all files in 1.4),
  check-containers. `common` does not run (in Ussuri it did).
- **All 44** `include_role` statements match, through the inherited play tag. Every enabled service's `services.d/*.cfg`
  is re-rendered.
  - `placement`'s include has **no `when`** (`site.yml:267-270`). `placement-api.cfg` is always written, and is empty
    if `enable_placement` is false (`ansible/roles/placement/defaults/main.yml:7,13,20`).
- End-of-play handlers: the backup-first sequence of 1.5, for the haproxy topic if anything haproxy-related changed,
  and for the keepalived topic if `keepalived.conf`, keepalived `config.json`, CA certs or container params changed.
- No service containers (keystone etc.) are touched.

**`kolla-ansible reconfigure` (no tags).** Same as `-t haproxy`, plus all the other plays. It is still a single haproxy
restart per run, at the end of the haproxy play (the fix for LP#1864810/LP#1875228,
`releasenotes/notes/bug-1864810-5a5d0f91c0171b19.yaml`). The restart happens only if any rendered file changed.

**`deploy-containers` and `-t <svc> deploy-containers`.** Only haproxy `check-containers.yml` runs, and only under
`-t haproxy` or no tags. The services.d includes do not run (`site.yml:360`).

---

## 2. `haproxy-config` role

### 2.1 How it is applied

- Only through `import_role` (with `tags: always`) from the 44 `ansible/roles/*/tasks/loadbalancer.yml` files, which are
  `include_role`'d by the haproxy play (`site.yml:132-357`).
  - Every role that has a `loadbalancer.yml` is included; a diff of the two lists is empty.
  - `nova-cell` loops over cells (`ansible/roles/nova-cell/tasks/proxy_loadbalancer.yml:5-19` →
    `cell_proxy_loadbalancer.yml:3-12`, using `namespace_haproxy_for_cell`).
- No defaults-level `_services` dict of its own. It consumes `project_services`.

### 2.2 Task (`ansible/roles/haproxy-config/tasks/main.yml:2-23`), the only task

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
  when: [ service.enabled | bool, service.haproxy is defined, enable_haproxy | bool ]
  with_dict: "{{ project_services }}"
  notify: [ Restart haproxy container ]
```
- **Template choice.** New in Wallaby: a per-service file `/etc/kolla/config/haproxy-config/[<host>/]<service-key>.cfg`
  is looked up first and used as the template for that service only (`tasks/main.yml:6-7`). Otherwise, since
  Victoria, `haproxy_service_template` defaults to `haproxy_single_service_split.cfg.j2`
  (`defaults/main.yml:2-3`; Ussuri used `haproxy_single_service_listen.cfg.j2`, now marked deprecated). The split
  template writes a `frontend <svc>_front` and a `backend <svc>_back` per entry, and an entry can drop either with
  `with_frontend`/`with_backend` (`templates/haproxy_single_service_split.cfg.j2:114-117`). Operators can override per
  host or globally under `/etc/kolla/config/haproxy-config/`.
- **Extras and health checks.**
  - Global extras: `haproxy_frontend_http_extra: [option httplog, option forwardfor]` and
    `haproxy_frontend_tcp_extra: [option tcplog]` (`defaults/main.yml:6-12`).
  - Health check: `check inter 2000 rise 2 fall 5`, or with `check-ssl` (14-15).
  - New in Wallaby: `haproxy_enable_federation_openid`, true when a Keystone identity provider uses OpenID (17).
- **Backend list.** From the split template:
  `{% for host in groups[host_group] %} … server {{ host_name }} {{ host_ip }}:{{ listen_port }} …`
  (`templates/haproxy_single_service_split.cfg.j2:93-96`).
  - `host_group` defaults to `service.group` (119). `custom_member_list` overrides it (77-78, 111), as in memcached and
    mariadb.
- **Binding and TLS.**
  - External entries bind `kolla_external_vip_address`; internal entries bind `kolla_internal_vip_address` (31-38).
  - External entries are dropped when `haproxy_enable_external_vip` is false (106).
  - `tls_backend` adds `ssl verify required ca-file <haproxy_backend_cacert>` when `kolla_verify_tls_backend` (83-88).

### 2.3 Handler

It has none of its own. It notifies `Restart haproxy container`, a `listen` topic of the haproxy role's handlers
(1.5). The topic is resolvable because the haproxy role is in the same play.

`include_role` also *appends the included role's handlers* to the play (ansible-base 2.10.17
`lib/ansible/playbook/role_include.py:111-115`).
They are never notified here, so this is harmless.

### 2.4 Notable

- **Stale files are not removed** (see 1.8 D).
- If a service's `enabled` is false, the task is skipped and the file is left as it was. It is not emptied.
- **File name.** The file is named after the `<svc>_services` *key* (e.g. `keystone.cfg`, `placement-api.cfg`), not the
  project name.
- **Facts are required.** It depends on facts for every backend host
  (`hostvars[host].ansible_facts.hostname`, split template line 94).
- **Precedence.** Variables come from the service role's defaults, evaluated on the haproxy host. Inventory or
  group_vars overrides of service variables therefore apply when set for the haproxy hosts or for `all`.
  - NOT AVAILABLE: whether per-host overrides set only on backend hosts are seen by haproxy-config, outside the places
    where the code explicitly uses `hostvars[groups[…][0]]` (nova-cell).

---

## 3. `memcached` role

### 3.1 Play

`site.yml:427-436`: hosts `memcached` ∩ `enable_memcached_True`, `serial: kolla_serial`, role tags
`[memcache, memcached]`. No meta dependency on `common` (in Wallaby no role has one). The default inventory is `[memcached:children] control`
(`inventory/multinode:156-157`).

### 3.2 `memcached_services` (`ansible/roles/memcached/defaults/main.yml:2-22`)

| key | container | group | enabled | flags |
|---|---|---|---|---|
| memcached | `memcached` | memcached | `true` | not privileged; volumes are only config, localtime and timezone (51-54); healthcheck `healthcheck_listen memcached <port>` (10, 38-49), new in Wallaby |

- **Haproxy entry.** It has a haproxy sub-entry `memcached` (tcp, port 11211) with
  `enabled: enable_memcached and enable_haproxy_memcached` (13).
  - `enable_haproxy_memcached: "no"` by default (`group_vars/all.yml:598-601`). The comment there: clients do
    client-side hashing.
  - Its backend list is `custom_member_list` built from `haproxy_members` (22, 27): the first host is active, the others
    are `backup`.
- **Tunables.** `memcached_connection_limit: 5000` and `memcached_max_memory: 256` (MB) (60-63).
- **Container command:** `memcached -v -l <api_interface_address> -p 11211 -c 5000 -U 0 -m 256`
  (`templates/memcached.json.j2:2`), with no `config_files`.

### 3.3 Task flow

- `main.yml:2` is `include_tasks "{{ kolla_action }}.yml"` (no host guard).
- **deploy** = `config.yml` + `check-containers.yml` (`deploy.yml:2-4`). No flush; the handler runs at the end of the
  memcached play.
- **reconfigure** = deploy.
- **upgrade** = config + check-containers (`upgrade.yml:2-4`).
- **deploy-containers** = check-containers.
- **pull** = service-images-pull.
- **stop** = service-stop.
- **precheck** = `service-precheck` + free port on `api_interface_address:11211` when the container is absent
  (`precheck.yml:2-25`).
- **check** = empty.
- **config** = config.yml.
- Loadbalancer part: `tasks/loadbalancer.yml:2-7`, through the haproxy play (`site.yml:242-246`, tag `memcached`).

### 3.4 Config files

- **Only `/etc/kolla/memcached/config.json`** (`config.yml:13-26`), which notifies `Restart memcached container`.
- No custom-override path (there is no config file).
- The directory task has no group guard (`config.yml:2-11`).

### 3.5 Handlers

- `Restart memcached container` (`handlers/main.yml:2-15`): `recreate_or_restart_container`, healthcheck included,
  `when: kolla_action != "config"`.
- It runs on all memcached hosts in parallel at the end of the play.

### 3.6 Bootstrap

None.

### 3.7 Dependencies (consumers of memcached)

- **Every service builds its memcache server list from `groups['memcached']`.**
  - 39 role files reference `groups['memcached']`; 36 role files set `memcache(d)_servers` (grep of `ansible/roles`).
  - Keystone example: `backend = oslo_cache.memcache_pool` and
    `memcache_servers = {% for host in groups['memcached'] %}…`
    (`ansible/roles/keystone/templates/keystone.conf.j2:49-51`).
  - Horizon uses memcached as the **session store** when `horizon_backend_database` is false
    (`SESSION_ENGINE = 'django.contrib.sessions.backends.cache'`,
    `ansible/roles/horizon/templates/local_settings.j2:177-185`).
    `horizon_backend_database` defaults to `enable_murano` (`group_vars/all.yml:1044`).

### 3.8 Operationally notable

- **All memcached instances restart at once.** FACT: they restart simultaneously (serial 0); the container mounts no
  data volume (`defaults/main.yml:51-54`) and its command has no persistence option (`templates/memcached.json.j2:2`).
  - NOT AVAILABLE: whether a restart therefore empties every cache at the same time, whether Horizon users are logged
    out (cache session backend), and whether the cold Keystone and keystonemiddleware token-validation caches give a
    load spike on Keystone and the DB.
  - Triggers are rare: a change of `api_interface_address`, port, memory or connection limit, or an image change on
    upgrade.
- **Adding or removing a memcached host is expensive.** It changes the `memcache_servers` of almost every service
  config, which means a restart of most API containers on the next full reconfigure. That cost sits outside this role.
- **Tag aliases differ.** `-t memcache` reconfigures the container but not its haproxy file. Only `-t memcached` does
  both.
- **memcached has no `common` dependency.** In Ussuri, unlike most roles, memcached did not pull in `common`; in
  Wallaby no role does.

---

## 4. `chrony` role

### 4.1 Play

`site.yml:107-117`: hosts `chrony-server` ∪ `chrony` ∩ `enable_chrony_True`, `serial: kolla_serial`, role tag `chrony`,
`when: enable_chrony`. **New in Wallaby: `enable_chrony: "no"`** (`group_vars/all.yml:611`), so by default the play matches
no host, and the role, when enabled, first prints a deprecation warning (removal announced for Xena,
`ansible/roles/chrony/tasks/main.yml:2-5`).
- Default inventory: `chrony-server` = haproxy (`inventory/multinode:55-56`); `chrony` = control, network, compute,
  storage, monitoring (58-63). So with `enable_chrony: yes` it runs on **every host, including all computes**.
- It is the first service play after the common play, before haproxy (`site.yml:94-119`).

### 4.2 `chrony_services` (`ansible/roles/chrony/defaults/main.yml:2-10`)

| key | container | group | enabled | flags |
|---|---|---|---|---|
| chrony | `chrony` | chrony | `True` | **privileged: True** (it sets the host clock); volumes: config, localtime, timezone, `kolla_logs` (24-28). There is no persistent `/var/lib/chrony` volume, so the drift file is lost on recreate. |

`chrony_bindaddress: "{{ kolla_internal_vip_address }}"` (12).

### 4.3 Task flow

- **deploy** = `config.yml` → `check-containers.yml` → **`meta: flush_handlers`** (`deploy.yml:2-7`).
- **reconfigure** = deploy. **upgrade** = deploy (`upgrade.yml:2`).
- **deploy-containers** = check-containers.
- **pull** and **stop** use the generic roles.
- **precheck** = service-precheck only (`precheck.yml:2-9`; a TODO notes that there is no UDP/123 check).
- **check** = empty. **config** = config.yml.

### 4.4 Config files (`ansible/roles/chrony/tasks/config.yml`)

| dest | source | notifies |
|---|---|---|
| `/etc/kolla/chrony/config.json` (19-34) | `chrony.json.j2` | Restart chrony container |
| `/etc/kolla/chrony/chrony.conf` (36-53) | first_found: `{{node_custom_config}}/chrony/<host>/chrony.conf` → `{{node_custom_config}}/chrony/chrony.conf` → `chrony.conf.j2` | Restart chrony container |

`chrony.conf.j2` content:
- `server <VIP> iburst` (3), plus `server` lines for each `external_ntp_servers` entry, on **all** hosts (5-9).
  - The default list is `0-3.pool.ntp.org` (`group_vars/all.yml:92-96`).
- On `chrony-server` hosts: `allow all`, `deny VIP`, `deny api_interface_address`, `local stratum 10` (30-35).
  Otherwise: `port 0`, `deny all` (36-38).
- `bindaddress {{ chrony_bindaddress }}` (41).
- `makestep 3 3` (22).

### 4.5 Handlers

`Restart chrony container` (`handlers/main.yml:2-16`): `recreate_or_restart_container`,
`when: kolla_action != "config"`.
It is flushed inside the chrony play.

### 4.6 Bootstrap

None.

### 4.7 Dependencies

- The VIP (keepalived, which is configured *later* in the same run) and the haproxy group (as `chrony-server`).
- `ip_nonlocal_bind`, which is set later by `haproxy/config-host.yml`.
  - NOT AVAILABLE: whether, on a first deploy, chronyd on a non-VIP chrony-server host can bind the VIP before
    `ip_nonlocal_bind` is set, and whether it then serves before a later restart.
- External NTP reachability.
- On Ubuntu, `baremetal` removes the host chronyd AppArmor profile
  (`ansible/roles/baremetal/tasks/post-install.yml:215-229`).

### 4.8 Operationally notable

- **Low data-plane risk.**
  - NOT AVAILABLE: whether a restart steps the clock. `makestep 3 3` is set (`chrony.conf.j2:22`).
- **Cost scales with the number of hosts.** One template, one config.json and one `compare_container` with a
  `docker exec` run on **every compute** on each run.
- **chrony.conf depends on the haproxy group.** It changes on a host when that host's membership in `chrony-server`
  changes, or when the VIP or `external_ntp_servers` change.
- **The VIP is the internal time source.** When the VIP fails over to another haproxy node, clients keep the same server
  IP but get a different clock source.
  - NOT AVAILABLE: whether reachable external NTP servers mitigate this.

- **Removal path, new in Wallaby.** With `enable_chrony: no`, the chrony container of an earlier deploy keeps
  running: nothing in `site.yml` removes it. `kolla-ansible chrony-cleanup` (`tools/kolla-ansible:502-504`) runs
  `ansible/chrony-cleanup.yml:1-14`, which stops and removes it and deletes `/etc/kolla/chrony`
  (`roles/chrony/tasks/cleanup.yml:1-12`). Until then the prechecks fail (`roles/prechecks/tasks/timesync_checks.yml:11-26`;
  [F20](../findings.md#f20)).

---

## 5. `ovn` role

### 5.1 Play

`site.yml:691-703`: hosts `ovn-controller` ∪ `ovn-nb-db` ∪ `ovn-northd` ∪ `ovn-sb-db`, ∩ `enable_ovn_True`;
`serial: kolla_serial`; role tag `ovn`.
- `enable_ovn: "{{ enable_neutron | bool and neutron_plugin_agent == 'ovn' }}"` (`group_vars/all.yml:697`).
- Default inventory (`inventory/multinode:763-783`):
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
- **deploy** = `config.yml` → `check-containers.yml` → **`bootstrap.yml`** (only on `ovn-controller` hosts, new guard in
  Wallaby) → `meta: flush_handlers` (`deploy.yml:2-10`).
- **reconfigure** = deploy. **upgrade** = config, check-containers and flush, **without bootstrap** in Wallaby
  (`upgrade.yml:2-7`).
- **deploy-containers** = check-containers only (no bootstrap, no explicit flush).
- **pull**/**stop** use the generic roles (`stop.yml` uses `ovn_services`).
- **precheck** = free-port checks for 6641/6642 only (`ovn/tasks/precheck.yml:2-31`). There is **no `service-precheck`
  group validation**.
- **check** = empty. **config** = config.yml.

**bootstrap.yml runs on every deploy and reconfigure** (no longer on upgrade). New in Wallaby, it no longer runs
`docker exec openvswitch_vswitchd ovs-vsctl` commands: both tasks run Ansible modules of the `openvswitch.openvswitch`
collection inside the `kolla_toolbox` container through `kolla_toolbox` (`bootstrap.yml:2-36`). That collection is
installed in the kolla-toolbox image (kolla `docker/kolla-toolbox/requirements.yml:1-4`, version 2.0.0), and the
`kolla_toolbox` container reaches the local OVSDB through its `/run/:/run/:shared` volume
(`roles/common/defaults/main.yml:98-104`). `kolla_toolbox` returns the inner module's result, `changed` included
(`library/kolla_toolbox.py:165-196`); whether `openvswitch_bridge` and `openvswitch_db` report *changed* only when a
value differs is upstream collection behaviour, [NOT AVAILABLE] here.

| task (lines) | hosts | effect |
|---|---|---|
| Create br-int bridge (2-10) | ovn-controller | `openvswitch_bridge`: `br-int`, `state: present`, `fail_mode: secure` |
| Configure OVN in OVSDB (12-36), one `openvswitch_db` call per item on `Open_vSwitch . external_ids` | ovn-controller | `ovn-encap-ip=<tunnel_interface_address>`, `ovn-encap-type=geneve`, `ovn-remote=<ovn_sb_connection>`, `ovn-remote-probe-interval=60000` (29-32) |
| item `ovn-bridge-mappings` (33) | present on ovn-controller-network, or on computes if `computes_need_external_bridge` (`group_vars/all.yml:1001`); **absent** (removed) elsewhere | `physnet1:<br>,…` from `neutron_bridge_name` (14) |
| item `ovn-chassis-mac-mappings` (34) | present on ovn-controller-compute, absent elsewhere | `physnet1:<mac>,…`, one MAC per bridge of `neutron_bridge_name`, from `ovn_base_mac` with `random_mac(seed=inventory_hostname+bridge)` (15). In Ansible 2.10 `random_mac` is no longer in ansible-base: it is redirected to `community.general.random_mac` (ansible-base 2.10.17 `lib/ansible/config/ansible_builtin_runtime.yml:9416-9417`), whose source is not in the trees read; whether the seeded value stays the same on every run is [NOT AVAILABLE] |
| item `ovn-cms-options` (35) | `enable-chassis-as-gw` on ovn-controller-network; **absent** (removed) on the other ovn-controller hosts | (16) |

### 5.4 Config files

Only `config.json` per service (`config.yml:15-26`), which notifies `Restart <key> container`. There are no other files
and no custom-override paths. The entire configuration is on the command line:
- **ovn-nb-db and ovn-sb-db** (`templates/ovn-nb-db.json.j2:2`, `ovn-sb-db.json.j2:2`):
  - `ovn-ctl run_nb_ovsdb --db-nb-create-insecure-remote=yes --db-nb-addr=<api ip> --db-nb-cluster-local-addr=<api ip>`.
  - For every host except `groups['ovn-nb-db'][0]`: `--db-nb-cluster-remote-addr=<api ip of groups['ovn-nb-db'][0]>`.
  - In other words: always a RAFT cluster, with the first inventory host as the seed. Plaintext TCP, no SSL.
- **ovn-northd** (`ovn-northd.json.j2:2`): `--ovnnb-db={{ ovn_nb_connection }} --ovnsb-db={{ ovn_sb_connection }}`.
  - Those are lists of all DB hosts (`group_vars/all.yml:434-437`).
- **ovn-controller** (`ovn-controller.json.j2:2`): `ovn-controller … tcp:127.0.0.1:{{ ovsdb_port }}`, i.e. the local
  OVSDB on 6640 (`group_vars/all.yml:445`). The SB remote comes from `external_ids:ovn-remote` set in bootstrap.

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
- **Chassis registration** (`bootstrap.yml`) **re-runs on every deploy, reconfigure and upgrade.**

### 5.7 Dependencies

- **openvswitch role and kolla_toolbox.** Since Wallaby the bootstrap no longer names `openvswitch_vswitchd`: it needs
  the `kolla_toolbox` container of the `common` play on every ovn-controller host (`bootstrap.yml:4,18`), the OVSDB
  socket under `/run` that the openvswitch role provides, and ovn-controller uses the local OVSDB on TCP 6640
  (`ansible/roles/openvswitch/templates/start-ovsdb-server.j2:11`).
- **neutron.** `ml2_conf.ini.j2:39-40` and `neutron_ovn_metadata_agent.ini.j2:16-17` use `ovn_nb_connection` and
  `ovn_sb_connection`.
  - Adding or removing a DB host therefore also needs a neutron reconfigure, and it changes the ovn-northd command
    line (restart on all northd hosts) and `ovn-remote` on every chassis.
- **Shared variables.** `neutron_bridge_name` (`group_vars/all.yml:992`), `tunnel_interface_address` (265),
  `computes_need_external_bridge` (1001).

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
  - NOT AVAILABLE: whether Wallaby-era OVN clears and re-installs OpenFlow flows on restart, and so whether there is a
    short data-plane interruption per chassis, plus north-south traffic loss when all gateway chassis (network nodes)
    restart together.
  - NOT AVAILABLE: whether there is also an SB DB reconnect storm whose size scales with the number of computes.
- **(D) Bootstrap cost scales with computes.** It runs 2 `kolla_toolbox` tasks per ovn-controller host, the second
  with 7 loop items, each item a `docker exec` into `kolla_toolbox` that starts an inner `ansible` run
  (`bootstrap.yml:2-36`, `library/kolla_toolbox.py:107-115`), on every deploy and reconfigure (in Victoria: 5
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
  - With `enable_ovs_dpdk` the openvswitch play is skipped (`site.yml:673`).
  - ovs-dpdk containers are only enabled when `neutron_plugin_agent in ['openvswitch']`
    (`ansible/roles/ovs-dpdk/defaults/main.yml:10,24`).
  - Since Wallaby the OVN bootstrap goes through `kolla_toolbox` and the OVSDB socket, not `openvswitch_vswitchd`;
    whether that would reach an `ovsdpdk_db` socket is NOT AVAILABLE.
- **(H) Missing inventory groups are not caught.** There is no group validation precheck. An old inventory without the
  `ovn-*` groups only surfaces as Jinja errors on `groups['ovn-…']`.

---

## 6. `ovs-dpdk` role

### 6.1 Play

`site.yml:680-689`: hosts `openvswitch` ∩ `enable_openvswitch_True_enable_ovs_dpdk_True`, `serial: kolla_serial`,
role tag `ovs-dpdk`.
- `enable_ovs_dpdk: "no"` (`group_vars/all.yml:698`).
- The openvswitch play is mutually exclusive with it (`site.yml:669-678`).
- Default `openvswitch` group = network, compute, manila-share (`inventory/multinode:142-145`).

### 6.2 `ovsdpdk_services` (`ansible/roles/ovs-dpdk/defaults/main.yml:6-35`)

| key | container | mapping | enabled | flags / volumes |
|---|---|---|---|---|
| ovsdpdk-db | `ovsdpdk_db` | `host_in_groups`: compute, manila-share (if enabled), neutron-dhcp-agent, -l3-agent, -metadata-agent (11-18) | `neutron_plugin_agent in ['openvswitch']` | `/run/openvswitch:shared`, named volume `ovsdpdk_db:/var/lib/openvswitch/` (75-81) |
| ovsdpdk-vswitchd | `ovsdpdk_vswitchd` | same expression (26-33) | same | **privileged: True**; **`/lib/modules:ro`, `/run/openvswitch:shared`, `/dev:/dev:shared`** (82-89) |

- Container commands: `start-ovsdb-server 127.0.0.1` and `ovs-vswitchd unix:/run/openvswitch/db.sock … --mlockall`
  (`templates/*.json.j2`).
- `neutron_bridge_name: "br_dpdk"` (56) is a role default.
  - Ansible merges role defaults first and group variables after them (ansible-base 2.10.17
    `lib/ansible/vars/manager.py:203-207,222-224,296-299`), so it is **shadowed** by playbook
    `group_vars/all.yml:992` (`br-ex`). The role default is dead unless set in globals.
- **Templating bug in `ovs_cidr_mappings`** (44). For multiple bridges it emits the literal text
  `{neutron_bridge_name.split(',')[0]}` (single braces) instead of a Jinja expression.

### 6.3 Task flow

- **deploy** = `config.yml` → `check-containers.yml` → `meta: flush_handlers` (`deploy.yml:2-7`).
- **reconfigure** and **upgrade** = deploy.
- **deploy-containers** = check-containers.
- **precheck** = service-precheck (`precheck.yml:2-6`).
- **check** = empty.
- **config (genconfig)** = **config.yml**. This *includes host-mutating NIC binding* (see below).
- **pull = BUG.**
  - The `vars/main.yml:2` value `project_name: "ovs"` makes `service-images-pull` look up `ovs_services`
    (`ansible/roles/service-images-pull/tasks/main.yml:14`), which does not exist anywhere (grep).
  - For an undefined name and no `default`, the `vars` lookup raises `No variable found with this name: ovs_services`
    (ansible-base 2.10.17 `lib/ansible/plugins/lookup/vars.py:90-104`).
  - The lookup runs while Ansible builds the `with_dict` loop. The `Pull images` task has no `when` of its own, and
    the role's `when` is true on DPDK hosts (`site.yml:687-689`), so Ansible re-raises that error and the task fails
    on DPDK hosts (ansible-base 2.10.17 `lib/ansible/executor/task_executor.py:116-120,190-191,559-561`). The end-to-end
    outcome of `kolla-ansible pull` is NOT AVAILABLE.
- **stop** = service-stop with `ovsdpdk_services` (works).

`config.yml` key tasks (all of them run on deploy, reconfigure, upgrade **and genconfig**):
- **Config dirs and config.json** (2-26), gated by `enabled` and `host_in_groups`.
  - Since Wallaby the `config.json` copy has `become: true` (16), like the config dirs (root:root 0770,
    `config_owner_user: root`, `group_vars/all.yml:20-21`); the Victoria omission is fixed.
- **"Copying ovs-dpdkctl tool"** (28-33). `copy src: ../tools/ovs-dpdkctl.sh`, with `become: true` since Wallaby (29) and
  **no `when`**.
- **"Install ovs-dpdkctl service and config"** (35-46). `command: ovs-dpdkctl.sh install`, which always reports
  changed and has no `when`. Inside `tools/ovs-dpdkctl.sh`:
  - `gen_config` runs **only if the conf file does not exist** (350-353). Later changes to bridge, port or cidr mappings
    in globals are **silently ignored**.
  - `modprobe` of the DPDK driver.
  - Install and enable the `ovs-dpdkctl` systemd unit (`bind_nics` on boot).
  - Rewrite the ifcfg or interfaces file for the bridge every run, and on RedHat start `ovs-dpdk-bridge`
    (`ovs-dpdkctl.sh:218-258, 270-318, 350-367`).
- **"Binds the interface to the target driver"** (48-59). `ovs-dpdkctl.sh bind_nics` unbinds and rebinds the NICs listed
  in `port_mappings` when their current driver differs (`ovs-dpdkctl.sh:116-127`).
  - **This runs even under `kolla-ansible genconfig`.**

### 6.4 Config files

- `/etc/kolla/ovsdpdk-{db,vswitchd}/config.json`, which notify their restart handlers.
- `/etc/kolla/ovsdpdk-db/ovs-dpdkctl.sh` and `/etc/kolla/ovsdpdk-db/ovs-dpdkctl.conf` (generated once).
- Systemd units `/etc/systemd/system/ovs-dpdkctl.service` and `ovs-dpdk-bridge.service`, plus the network ifcfg or
  interfaces file. These notify no handler.
- There are no custom-override paths.

### 6.5 Handlers (`ansible/roles/ovs-dpdk/handlers/main.yml`), in definition order

1. `Restart ovsdpdk-db container` (2-22). It **notifies 6 handlers**: wait db, bridges indexed, **Restart vswitchd**,
   bridges named, wait tunnel ip, gather facts.
2. `Waiting the ovs db service to be ready` (24-34). `docker exec ovsdpdk_db ovs-vsctl --no-wait show`, retries 30 delay
   2.
3. `Ensuring ovsdpdk bridges are properly setup indexed` (36-52). `ovs-dpdkctl.sh init`, only if
   `ovs_physical_port_policy == 'indexed'`.
4. `Restart ovsdpdk-vswitchd container` (54-68).
5. `Ensuring ovsdpdk bridges are properly setup named` (70-86). `init`, when the policy is `named` (the default, line
   54).
6. **`wait for dpdk tunnel ip`** (88-92). `wait_for: host: <dpdk_tunnel_interface_address> timeout: 300 sleep: 5`, with
   **no port and no path**.
   - `wait_for` then just does `time.sleep(timeout)` (ansible-base 2.10.17 `lib/ansible/modules/wait_for.py:521-522`;
     the module moved there from `modules/utilities/logic/` with the 2.10 layout).
   - So **every DB restart costs a fixed 300 s sleep** per batch.
7. `ovs-dpdk gather facts` (94-102). `setup` re-gathers facts.

### 6.6 Bootstrap

OVS DB init (`ovs-dpdkctl.sh init`: `other_config:dpdk-*`, bridges, DPDK ports, `ovs-dpdkctl.sh:164-216`) runs **only
from handlers**, i.e. when `ovsdpdk-db` restarts. It is not re-asserted on a plain reconfigure.

### 6.7 Dependencies

- neutron (openvswitch agent with `ovs_datapath: netdev`, `group_vars/all.yml:725`).
- Hugepages (`ovs_hugepage_mountpoint`).
- `dpdk_tunnel_interface` (defaults to `neutron_external_interface`, `group_vars/all.yml:248`) and its address (254).
- `neutron_plugin_agent == 'openvswitch'`.

### 6.8 Operationally notable

- **Any `ovsdpdk-db` restart also restarts `ovs-vswitchd`.** That means an image change or config.json drift.
  - NOT AVAILABLE: whether this is a data-plane outage for all VMs on that host (vhost-user reconnect).
  - It happens **on all DPDK computes in parallel**, followed by a mandatory 5-minute sleep.
- **NIC rebinding and unit installation run on every deploy, reconfigure, upgrade and genconfig.** They are idempotent
  only as long as the driver already matches.
- **Sticky configuration.** `ovs-dpdkctl.conf` is never regenerated, so mapping changes require deleting it manually.

---

## 7. `service-cert-copy` role

### 7.1 How it is applied

- `import_role: service-cert-copy` from `<role>/tasks/copy-certs.yml` in 49 roles (aodh … zun, plus `common` and
  `haproxy`).
- Usually it is gated with `when: kolla_copy_ca_into_containers | bool or <svc>_enable_tls_backend | bool`, e.g.
  `ansible/roles/keystone/tasks/config.yml:41-43`.
- **haproxy gates only on `kolla_copy_ca_into_containers`** (`ansible/roles/haproxy/tasks/config.yml:130-132`).
- chrony, memcached, ovn and ovs-dpdk do **not** use it.

### 7.2 Tasks (`ansible/roles/service-cert-copy/tasks/main.yml`)

| task (lines) | dest | when | notifies |
|---|---|---|---|
| Copy extra CA certs (2-12) | `/etc/kolla/<item.key>/ca-certificates/` from `{{kolla_certificates_dir}}/ca/` | `kolla_copy_ca_into_containers` | `Restart <item.key> container` |
| Backend TLS cert (14-34) | `/etc/kolla/<item.key>/<project_name>-cert.pem`. first_found: `certificates/<host>/<project>-cert.pem` → `certificates/<host>-cert.pem` → `certificates/<project>-cert.pem` → `kolla_tls_backend_cert` | the service has an enabled haproxy entry with `tls_backend` true, and (new in Wallaby) not `kolla_externally_managed_cert` (default `False`, `ansible/roles/service-cert-copy/defaults/main.yml:3`) | `Restart <item.key> container` |
| Backend TLS key (36-56) | `…/<project_name>-key.pem` (mode 0600), with the same lookup order for `-key.pem` | same | same |

The loop is `with_dict: project_services | select_services_enabled_and_mapped_to_host`
(`kolla_ansible/filters.py:82-91`).

### 7.3 Notable

- **For haproxy, the loop includes `keepalived`.**
  - A CA bundle change (e.g. a root CA rotation with `kolla_copy_ca_into_containers: yes`) therefore triggers
    the `Restart keepalived container` topic on all haproxy hosts, together with the haproxy restart: in Wallaby the
    backups' keepalived and haproxy first, then the master's (1.5).
  - Whether that flaps the VIP is NOT AVAILABLE. `keepalived.json.j2` does not reference the CA files.
  - The kolla image does install them: keepalived starts through `kolla_start`, which runs `kolla_copy_cacerts` at every
    start. That script deletes the old `kolla-customca-*` entries and installs every file of
    `/var/lib/kolla/config_files/ca-certificates/` (kolla `docker/base/start.sh:16`, `docker/base/copy_cacerts.sh:7-27`;
    [Kolla images §2.4](../../concepts/kolla-images.md#24-kolla_copy_cacerts-and-kolla_httpd_setup)).
- **A CA or backend cert rotation restarts every container of every service using it** (whole fleet,
  per-play parallel).
- It is a pure file copy, with no expiry check.

---

## 8. `certificates.yml` playbook / `certificates` role

### 8.1 Play

`ansible/certificates.yml:1-10`:
- `import_playbook: gather-facts.yml` with `when: kolla_enable_tls_backend or rabbitmq_enable_tls` (since Victoria:
  RabbitMQ TLS also needs the backend certificate) (to obtain the API IPs of `tls-backend` hosts).
- Then `hosts: localhost`, `roles: [certificates]`.
- No serial, no tags, no `become`. It runs from `kolla-ansible certificates` (`tools/kolla-ansible:478-481`).
- The docs call it a "private test Certificate Authority" (`doc/source/admin/tls.rst:68-69`).

### 8.2 Flow (`ansible/roles/certificates/tasks/main.yml:2-6`)

`generate-root.yml` → `generate.yml` → `generate-backend.yml` (when `kolla_enable_tls_backend` or
`rabbitmq_enable_tls`).
- **Root CA** (`generate-root.yml`).
  - `root.key` RSA 4096 and `root.crt`, CN=KollaTestCA, **1024 days**, each guarded by `creates:` (14-33).
  - The CA is copied to `{{kolla_certificates_dir}}/ca/root.crt` (41-45). That is the source that
    `service-cert-copy` distributes.
- **External and internal certs** (`generate.yml`).
  - Key, CSR and cert with **365 days**, each `creates:`-guarded.
  - They are assembled into `kolla_external_fqdn_cert` and `kolla_internal_fqdn_cert` (14-80, 82-137).
  - The internal cert is a copy of the external one when the VIPs are the same (70-80).
  - SAN: a DNS entry for `kolla_{external,internal}_fqdn` when it differs from the VIP, plus an IP entry for the VIP
    (`ansible/roles/certificates/templates/openssl-kolla.cnf.j2:15-19`). Since Victoria, the signing step passes
    `-extensions v3_req -extfile …openssl-kolla.cnf` (`ansible/roles/certificates/tasks/generate.yml:49-50,119-120`);
    in Ussuri the signing command did not pass the extensions. Certificates generated by Ussuri are not re-issued
    (8.3).
- **Backend cert** (`generate-backend.yml`).
  - One shared cert (**500 days**) whose SANs are the API IPs of **all `tls-backend` hosts**
    (`templates/openssl-kolla-backend.cnf.j2:15-18`; `[tls-backend:children] control`, `inventory/multinode:42-43`).
  - Copied to `backend-cert.pem` and `backend-key.pem` (54-64).
- Global paths: `kolla_certificates_dir: "{{ node_config }}/certificates"` (`group_vars/all.yml:829`, normally
  `/etc/kolla/certificates`).

### 8.3 Notable

- **No rotation or renewal.** Every generating step is `creates:`-guarded, so re-running never renews expired
  certificates. External and internal certs expire after 365 days; the files must be deleted manually.
- **Adding a `tls-backend` host does not update the backend SANs.** `backend.csr` and `backend.crt` exist
  (`generate-backend.yml:32,48`), so the cert is not re-issued.
  - NOT AVAILABLE: whether haproxy then rejects the new backend with `kolla_verify_tls_backend: yes`
    (`group_vars/all.yml:847`).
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
| haproxy | any `services.d`/haproxy.cfg/run.sh/pem/CA/config.json change, image change | backups together, then the master (Wallaby handlers, 1.5) | all APIs plus MariaDB and other VIP traffic; VIP failover: NOT AVAILABLE |
| keepalived | keepalived.conf (inventory order!), config.json, CA copy, image change | backups together, then the master, which hands over the VIP (1.5) | VIP move or outage: NOT AVAILABLE |
| memcached | config.json (IP, port, memory, limit), image | all memcached hosts | whether all caches are emptied and Horizon users logged out: NOT AVAILABLE |
| chrony | only with `enable_chrony: yes` (default `no` in Wallaby): chrony.conf (VIP, NTP servers, chrony-server membership), image | all hosts incl. computes | low |
| ovn-nb/sb-db | config.json (IPs, seed host = `groups[...][0]`), image | all DB hosts | NB/SB API down; quorum re-election: NOT AVAILABLE |
| ovn-northd | NB/SB host list, image | all northd hosts | logical-flow processing pause |
| ovn-controller | image, drift | **all computes and network nodes** | data-plane blip per chassis: NOT AVAILABLE |
| ovsdpdk-db → vswitchd | image, drift (db restart always restarts vswitchd) | **all DPDK hosts** | VM data-plane outage: NOT AVAILABLE; then a 300 s sleep |

Things that run on **every** reconfigure, regardless of changes:
- haproxy config-host (sysctl/modprobe) and the template set, plus 44 service includes (`-t haproxy` or no tags).
- OVN bootstrap through `kolla_toolbox` (per chassis; no longer on upgrade).
- ovs-dpdk `install` + `bind_nics` (per DPDK host, **also on genconfig**).
- `compare_container` with a `docker exec kolla_set_configs --check` for every container on every host.

Things whose cost scales with the number of computes: chrony (when enabled), ovn-controller config + bootstrap, ovs-dpdk. haproxy,
memcached, the OVN DB and certificates scale only with control or haproxy hosts.

## Related

- [verification and errata for all sheets](index.md#verification-and-errata)
- [service index](../../components/index.md)
- [everything marked NOT AVAILABLE](../../troubleshooting/what-is-not-known.md)
