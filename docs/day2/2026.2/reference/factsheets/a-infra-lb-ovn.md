---
title: Fact sheet A
description: "Fact sheet for the loadbalancer, haproxy-config, memcached, OVN, ovs-dpdk and service-cert-copy roles and the certificates playbook, 2026.1."
tags: [haproxy, keepalived, memcached, chrony, ovn, handlers, tags, serial]
---

# Fact sheet A

Scope: roles `haproxy` (in 2026.1, as since 2023.1, the `loadbalancer` role: haproxy, keepalived, proxysql, `haproxy_ssh`, and the per-service `loadbalancer.yml` fan-out), `haproxy-config`, `memcached`, `chrony` (gone since
2023.1), `ovn` (the `ovn-controller` and `ovn-db` roles), `ovs-dpdk`, `service-cert-copy`, and the `certificates.yml`
playbook/role.

Sources: kolla-ansible tag `23.0.0` (commit `4b493ef`), kolla `23.0.0` (commit `27e4241`). Paths that start
with `ansible/`, `tools/`, `kolla_ansible/`, `releasenotes/` or `doc/` are relative to the kolla-ansible repository
root; other kolla-ansible paths are relative to `ansible/`. Supported Ansible: ansible-core 2.19 (except 2.19.0) to 2.20 (`requirements.txt:4`); this sheet cites ansible-core 2.21.7, the only version read (2.19 is NOT AVAILABLE).

How the evidence was gathered:
- **Code reading.** Every claim cites `path:line` in the 2026.2 trees.
- **Ansible semantics.** Tag inheritance, handler order and serial batches cite the ansible-core 2.21.7 source as
  ansible-core 2.21.7 `lib/ansible/<path>:N`. Ansible's own parse of `site.yml` is in
  [list-tags-site.txt](../listings/list-tags-site.txt).
- **Labels.** A claim with a `path:line` citation is a FACT read from the sources. `NOT AVAILABLE` marks what the
  sources do not establish, for example timings, runtime outcomes and anything about Podman on a real host.

> [!NOTE]
> **Key answers**
>
> - **Since 2025.1, who restarts:** no config task of these roles notifies a handler any more; each role's
>   `check-containers.yml` imports `service-check-containers`, which notifies `Restart <name> container` only for the
>   containers `compare_container` reports changed (`roles/service-check-containers/tasks/main.yml:4-42`). For the load
>   balancer that compare also runs once more at the end of the play, from an include that carries only the play
>   tags (`site.yml:385-391`), so **`-t <service>` rewrites the service's HAProxy file but no longer restarts HAProxy**
>   ([1.9](#19-what-exactly-happens-in-the-haproxy-play-for--t-service-and--t-haproxy), [F18](../findings.md#f18)).
> - **Since 2025.1, load balancer:** ProxySQL on by default (following `enable_mariadb` in 2026.1), TLS 1.3 only by default, `haproxy_run.sh` `exec`s
>   HAProxy, the keepalived ProxySQL check logs in with the admin password, the PEM copies moved to `copy-certs.yml`,
>   and a backup that does not come back now stops the play on every host (`group_vars/all/haproxy.yml:24`, `group_vars/all/proxysql.yml:2`;
>   `roles/loadbalancer/templates/haproxy/haproxy_run.sh.j2:42`;
>   `roles/loadbalancer/handlers/main.yml:119,154`) ([1.2](#12-haproxy_services-ussuri-now-loadbalancer_services),
>   [1.5](#15-handlers-ansibleroleshaproxyhandlersmainyml-definition-order--run-order-see-common-mechanics)).
> - **Since 2025.1, OVN Southbound relays:** on by default, one relay per 50 `ovn-controller` hosts; the chassis and
>   the OVN agents connect to a relay, northd and neutron-server to the cluster (`group_vars/all/ovn.yml:8-25,3`).
>   The `ovn-controller` play runs first and points the chassis at relays that the `ovn-db` play creates afterwards
>   ([5.8](#58-operationally-notable), item I; NOT AVAILABLE what that does, to be confirmed by the community).
> - **Still holds:** a haproxy-relevant change is a staged stop/start of haproxy (backups first, then the VIP holder),
>   never a reload by Kolla-Ansible; stale `services.d` files are never removed; the OVN DB cluster and every
>   `ovn_controller` restart together under the default serial, which `reconfigure` and `upgrade` can no longer change
>   ([F19](../findings.md#f19)); `ovs-dpdkctl.sh install`/`bind_nics` run on every deploy, reconfigure, upgrade and
>   genconfig, and every `ovsdpdk-db` restart sleeps 300 s; certificates are never renewed
>   ([9](#9-cross-cutting-summary-restart-triggers-and-blast-radius)).
> - **Since 2026.1:** ProxySQL 3 is the only ProxySQL image (`roles/loadbalancer/defaults/main.yml:50`); the
>   memcached HAProxy frontend is gone ([3.2](#32-memcached_services-ansiblerolesmemcacheddefaultsmainyml2-10)); the
>   OVN containers share `/run/ovn` with the host and `ovn-northd` takes `ovn_northd_cmdline_extras`
>   ([5.2](#52-ovn_services-ussuri-now-split)); `openvswitch_vswitchd` runs in the host PID namespace
>   (`roles/openvswitch/defaults/main.yml:24`); the `certificates` role builds keys and certificates with
>   `community.crypto` modules instead of `openssl` commands ([8](#8-certificatesyml-playbook--certificates-role));
>   and no container of this sheet bind-mounts `/etc/timezone` any more, so on Debian and Ubuntu hosts each
>   container definition changes at the first 2026.1 run [CODE].

Common mechanics that apply to every role below (all verified in code):
- **All containers use host networking.** The container module is `kolla_container`; its Docker worker always
  sets `'network_mode': 'host'` (`module_utils/kolla_docker_worker.py:290-292`), and the Podman worker does too
  (`module_utils/kolla_podman_worker.py:79`). "net=host" is therefore never a role flag. `kolla_container_engine`
  defaults to `docker` (`ansible/group_vars/all/common.yml:221`); this sheet follows the Docker path, and how Podman behaves
  on a host is NOT AVAILABLE.
- **A config-only change means a full stop+start.** `config_strategy: "COPY_ALWAYS"` (`ansible/group_vars/all/common.yml:177`)
  is passed as `KOLLA_CONFIG_STRATEGY` in `docker_common_options` (`ansible/group_vars/all/common.yml:58-69`). With
  COPY_ALWAYS and no parameter drift, `recreate_or_restart_container` calls `restart_container`
  (`module_utils/kolla_docker_worker.py:358-380`). **Still holds in 2026.2:** for a container with a systemd unit
  (every container except one-shot ones) that is a systemd `RestartUnit` of `kolla-<name>-container.service`, after the
  unit file is rewritten when it differs (`module_utils/kolla_docker_worker.py:456-476`,
  `module_utils/kolla_systemd_worker.py:72,107-114,179-192`). The unit's `ExecStop` is now
  `/usr/bin/<engine> stop <name> -t <graceful_timeout>` (`module_utils/kolla_systemd_worker.py:33`), and
  `graceful_timeout` keeps the `common_options` value, `docker_graceful_timeout: 60` (`library/kolla_container.py:318`, `:364-396`; `ansible/group_vars/all/common.yml:55,67`) ([R24](../../risk/risk-register.md#r24)).
- **Since 2025.1, unit text:** the unit template changed (`PartOf=kolla.target`), and `compare_container` compares the whole unit text
  (`module_utils/kolla_container_worker.py:63-87`, `module_utils/kolla_systemd_worker.py:161-174`). The first 2025.1 check of a container whose unit 2024.1 wrote reported drift, and the restart handler ran ([F16](../findings.md#f16)). A 2025.1 cloud has already been through that.
- **There is no "reload" path in the roles in scope.** The haproxy image still ships a reload helper,
  `kolla_ensure_haproxy_latest_config` (kolla `kolla/docker/haproxy/haproxy/Dockerfile.j2:19,23`,
  `kolla/docker/haproxy/haproxy/ensure_latest_config.sh:5-14`), but kolla-ansible 2026.1 never calls it (grep finds no caller). The helper would not reload haproxy here anyway: it signals `haproxy-systemd-wrapper` (`:11`), which `haproxy_run.sh` does not start: it `exec`s `/usr/sbin/haproxy` itself (`roles/loadbalancer/templates/haproxy/haproxy_run.sh.j2:42`). **Since 2024.1:**
  with `enable_letsencrypt`, a renewed certificate is loaded into the running haproxy through its admin socket
  (`set ssl cert`, `commit ssl cert`) by the `haproxy_ssh` image's `update-loadbalancer-cert` (renamed from `update-haproxy-cert` in 2026.1), called over SSH by the lego container (kolla `kolla/docker/haproxy/haproxy-ssh/update-loadbalancer-cert.sh:23,50,123-125`,
  `kolla/docker/letsencrypt/letsencrypt-lego/sync-and-update-certificate.sh:83-89`). That path is outside the
  Kolla-Ansible handlers.
- **`kolla_serial` is forced for two actions.** The CLI sets it only for `reconfigure` and `upgrade` (`kolla_ansible/cli/commands.py:151,300`), to the constant `ANSIBLE_SERIAL = 0` = all hosts at once (`kolla_ansible/cli/commands.py:22`); these extra vars come after the user's `-e`, so neither action can be batched ([F19](../findings.md#f19)). The other actions leave it unset, and every play falls back to `0`; `deploy -e kolla_serial=N` batches.
- **Since 2024.1, `max_fail_percentage` on every play.** Each play in scope sets
  `max_fail_percentage: {{ <play>_max_fail_percentage | default(kolla_max_fail_percentage) | default(100) }}`
  (e.g. `ansible/site.yml:153-156`). It counts the failures of the current batch only: `PlaybookExecutor` runs
  `TaskQueueManager.run()` once per batch (ansible-core 2.21.7 `lib/ansible/executor/playbook_executor.py:173-179`)
  and `run()` clears `_failed_hosts` (`lib/ansible/executor/task_queue_manager.py:384-392`); with 100 it never stops a
  play early.
- **Handlers fire in definition order across all hosts of the batch in lockstep** (linear strategy).
  - With the default serial 0, a handler restarts that container on **every host of the play at the same time**
    (unless the handler itself selects hosts, as the loadbalancer handlers do, section 1.5).
  - In ansible-core 2.21 a notification is first saved per host by name (ansible-core 2.21.7
    `lib/ansible/plugins/strategy/__init__.py:635-659`, `lib/ansible/executor/play_iterator.py:653-657`) and
    resolved to handlers at the flush (`lib/ansible/plugins/strategy/__init__.py:870-880`). A name reaches the handler of that exact name
    and every handler that `listen`s to it (`lib/ansible/plugins/strategy/__init__.py:465-518`). At a flush, every host walks the play's
    handler list in definition order and runs the handlers it was notified for (`lib/ansible/executor/play_iterator.py:215,427-446`); the
    linear strategy keeps the hosts on the same handler (`lib/ansible/plugins/strategy/linear.py:52-96`). A notify sent
    by a handler while handlers run is applied at once (`lib/ansible/plugins/strategy/__init__.py:639-644`), so a handler defined later
    and notified that way runs in the same flush.
- **Handlers are not tag-filtered in ansible-core 2.21.**
  - Tags filter only the play's compiled task blocks and the blocks of non-handler includes (ansible-core 2.21.7
    `lib/ansible/executor/play_iterator.py:204-208`, `lib/ansible/plugins/strategy/linear.py:280-295`). The handler
    list is copied unfiltered (`lib/ansible/executor/play_iterator.py:215`) and handler selection has no tag check
    (`lib/ansible/executor/play_iterator.py:427-446`). So under `-t <service>` the handlers listening to `Restart haproxy container` still
    run, although they only carry the inherited play tags `haproxy`, `keepalived`, `loadbalancer`.

---

## 0. Plays in `ansible/site.yml` (summary table)

| Role | Play (lines) | Host pattern | Tags | serial |
|---|---|---|---|---|
| chrony | **none since 2023.1**: no chrony play, role, group or image ([Chrony](../../components/chrony.md)) | n/a | n/a | n/a |
| haproxy (+keepalived) | role `loadbalancer`, `site.yml:147-391` | `loadbalancer`, `&enable_loadbalancer_True` (144-146) | **play-level** `haproxy`, `keepalived`, `loadbalancer` (152-155) | `kolla_serial` (147) |
| haproxy-config | no play of its own. 35× `include_role <svc> tasks_from: loadbalancer` in a `block`, inside the loadbalancer play (`site.yml:169-384`; 38 in 2025.1), then one final `include_role loadbalancer tasks_from: check-containers` (`site.yml:385-391`, since 2025.1) | loadbalancer hosts | per include: `<svc>`; nova/nova-cell: `[nova, nova-api]` / `[nova, nova-cell]` (`site.yml:319-334`). Plus the inherited play tags | inherited |
| memcached | `site.yml:445-456` | `memcached`, `&enable_memcached_True` (447-449) | role-level `[memcache, memcached]` (456) | `kolla_serial` (450) |
| ovs-dpdk | `site.yml:639-650` | `openvswitch`, `&enable_openvswitch_True_enable_ovs_dpdk_True` (641-643) | role-level `ovs-dpdk` (650) | `kolla_serial` (644) |
| ovn | two plays: `ovn-controller` `site.yml:652-663`, `ovn-db` `site.yml:665-678` | `ovn-controller` / `ovn-nb-db`, `ovn-northd`, `ovn-sb-db`; each `&enable_ovn_True` | role-level `[ovn, ovn-controller]` (663) / `[ovn, ovn-db]` (678) | `kolla_serial` (657, 672) |
| service-cert-copy | no play. Imported from `<role>/tasks/copy-certs.yml` (39 roles, including `loadbalancer`; 40 in 2025.1) | caller's | caller's | caller's |
| certificates | separate playbook `ansible/certificates.yml:1-12` (`kolla-ansible certificates`, `kolla_ansible/cli/commands.py:202-213`) | `localhost` | none | none |

- **Every play in scope also sets `max_fail_percentage`** (default 100), e.g. `site.yml:153-156`, `:451-454`,
  `:645-648`, `:658-661`, `:673-676` (see common mechanics). The certificates play does not
  (`ansible/certificates.yml:9-12`).
- **Pattern groups.** The `enable_*` pattern groups are created by `group_by` in `site.yml:21-71`:
  - loadbalancer line 48 (`enable_loadbalancer` = haproxy or keepalived or proxysql enabled, `group_vars/all/loadbalancer.yml:2`),
    memcached 53, openvswitch/ovs_dpdk 61, ovn 62, letsencrypt 47. There is no chrony entry. Since 2025.1: valkey 66;
    swift is gone. Since 2026.1: the influxdb, kuryr, redis and telegraf entries are gone, and fluentd (37)
    and watcher (70) are new.
- **Play order matters.** It runs logs, kolla_toolbox, cron, fluentd (84-140) → loadbalancer (142) → opensearch (388) →
  letsencrypt (401) → … valkey (427) → `mariadb.yml` (442-443) → memcached (445) → … placement (613) → openvswitch
  (626) → ovs-dpdk (639) → ovn-controller (652) → ovn-db (665) → **`nova.yml` (682-683)** → neutron (685). **Since 2025.1:** `nova.yml` now runs after the OVS and
  OVN plays (2024.1 imported it just before the openvswitch play).

## 1. `haproxy` role (haproxy + keepalived)

**Still holds in 2026.2:** this role is `loadbalancer` (`ansible/roles/loadbalancer/`). It runs `haproxy`, `keepalived`
and, with `enable_proxysql`, `proxysql`; **since 2025.1** ProxySQL is on by default; **since 2026.1:**
`enable_proxysql: "{{ enable_mariadb }}"` (`group_vars/all/proxysql.yml:2`). With `enable_letsencrypt` (default `no`, `group_vars/all/letsencrypt.yml:2`) it also runs
`haproxy_ssh`. ProxySQL and `haproxy_ssh` are described here only where they change the haproxy/keepalived behaviour;
the database side of ProxySQL is on [MariaDB/Galera](../../components/mariadb.md).

### 1.1 Play

- **Play:** `site.yml:147-391`. Hosts `loadbalancer` ∩ `enable_loadbalancer_True`, `serial: kolla_serial`,
  `max_fail_percentage` (148-151), play-level `tags: [haproxy, keepalived, loadbalancer]` (152-155).
- **Role entry:** `- { role: loadbalancer }` (157), with no `when`.
- **The loadbalancer block.** The play then has a `tasks:` block (158-386) of 35 per-service `include_role` statements
  (38 in 2025.1: the influxdb, venus and zun includes are gone) and, **since 2025.1**, a last
  `include_role: name: loadbalancer, tasks_from: check-containers` with `when: kolla_action != 'config'`
  (`site.yml:385-391`). The block is guarded by (160-162):
  ```yaml
  when:
    - enable_haproxy | bool
    - kolla_action in ['deploy', 'reconfigure', 'upgrade', 'config']
  ```
  The final include carries only the inherited play tags; section 1.9 shows what that changes for `-t <service>`.
- **Role entry point.** `roles/loadbalancer/tasks/main.yml:2-4` is
  `include_tasks: "{{ kolla_action }}.yml"` with `when: inventory_hostname in groups['loadbalancer']`.
- **Default inventory.** `[loadbalancer:children] network` (`ansible/inventory/multinode:74-75`). There is no
  `haproxy` group. `[letsencrypt:children] loadbalancer` (`ansible/inventory/multinode:172-173`).

### 1.2 `haproxy_services` (Ussuri; now `loadbalancer_services`)

Since 2023.1 the dict is `loadbalancer_services` (`roles/loadbalancer/defaults/main.yml:2-36`); in 2026.1 the image
names are built from `docker_image_url` (`roles/loadbalancer/defaults/main.yml:42-56`, `group_vars/all/common.yml:31`),
and the 2025.1 `-3` suffix of the ProxySQL image is gone: there is a single `proxysql` image, built from the
ProxySQL 3.0.x repositories (kolla `kolla/template/repos.yaml:48-49`).

| key | container | group | enabled | privileged | notable volumes |
|---|---|---|---|---|---|
| haproxy | `haproxy` | loadbalancer | `true` | **True** | `/etc/kolla/haproxy/:/var/lib/kolla/config_files/:ro`, named volume `haproxy_socket:/var/lib/kolla/haproxy/`, named volume `letsencrypt_certificates:/etc/haproxy/certificates` (116-120) |
| proxysql | `proxysql` | loadbalancer | `enable_proxysql` (**default: follows `enable_mariadb`**) | False | `kolla_logs`, `proxysql:/var/lib/proxysql/`, `proxysql_socket:/var/lib/kolla/proxysql/` (122-127) |
| keepalived | `keepalived` | loadbalancer | `enable_keepalived` | **True** | `/lib/modules:/lib/modules:ro`, `haproxy_socket` when `enable_haproxy`, `proxysql_socket` when `enable_proxysql` (128-133) |
| haproxy-ssh | `haproxy_ssh` | loadbalancer | `enable_letsencrypt` | not set (False) | `haproxy_socket`, and with letsencrypt `letsencrypt:/etc/letsencrypt` and `letsencrypt_certificates:/etc/haproxy/certificates` (134-139); no `_extra_volumes` |

**Since 2026.1:** none of the four lists mounts `/etc/timezone` any more (2025.1 mounted it on Debian-family
hosts), so on Debian and Ubuntu hosts each container's volume list changes at the first 2026.1 run.

- **Keepalived default.** `enable_keepalived: "{{ enable_haproxy | bool }}"` (`ansible/group_vars/all/keepalived.yml:2`) and
  `enable_haproxy: true` (`group_vars/all/haproxy.yml:2`).
- **Since 2024.1, haproxy volumes.** The `letsencrypt_certificates` volume is always mounted, with or without
  Let's Encrypt (`roles/loadbalancer/defaults/main.yml:119`).
- **Shared socket volume.** The `haproxy_socket` volume is shared between haproxy, keepalived and `haproxy_ssh`.
  The haproxy stats socket is `stats socket /var/lib/kolla/haproxy/haproxy.sock`, with `level admin` when
  `haproxy_socket_level_admin` (`roles/loadbalancer/templates/haproxy/haproxy_main.cfg.j2:13`), which follows
  `enable_letsencrypt` (`roles/loadbalancer/defaults/main.yml:177`).
  - **Still holds in 2026.2:** the keepalived health check is rendered by kolla-ansible. `config.yml` writes one
    `check_alive_<service>.sh` per enabled haproxy/proxysql service into `/etc/kolla/keepalived/checks/`
    (`roles/loadbalancer/tasks/config.yml:78-93`) and removes those of disabled services (74-88); both tasks skip
    `haproxy-ssh` (85, 103) and run only with `keepalived_track_script_enabled` (83, 100). **Since 2025.1:**
    neither task notifies a handler any more. keepalived's `config.json` copies that directory to `/checks`
    (`templates/keepalived/keepalived.json.j2:10-15`). The haproxy check runs
    `echo "show info" | socat unix-connect:/var/lib/kolla/haproxy/haproxy.sock stdio`
    (`templates/keepalived/check_alive_haproxy.sh.j2:6`). **Since 2025.1:** the proxysql check runs
    `mariadb … --user=<proxysql_admin_user> --password=<proxysql_admin_password> -e "SELECT 1"` on the ProxySQL admin
    socket (`roles/loadbalancer/templates/keepalived/check_alive_proxysql.sh.j2:6-12`), instead of a `socat`
    `show info`, so the rendered check now holds the ProxySQL admin password. The image's `/check_alive.sh` runs every
    file under `/checks` and fails if one fails (kolla `kolla/docker/keepalived/check_alive.sh:9-32`, baked in by kolla
    `kolla/docker/keepalived/Dockerfile.j2:27,31`).
- Haproxy, proxysql and `haproxy_ssh` have a container healthcheck (`roles/loadbalancer/defaults/main.yml:76-113`;
  haproxy: a `healthcheck_curl` of the monitor port on `api_interface_address`, 80; `haproxy_ssh`:
  `healthcheck_listen sshd`, 106). keepalived has none (21-28).
- No pid_mode or ipc_mode is set.

### 1.3 Task flow per `kolla_action`

| action | task files (in order) | notes |
|---|---|---|
| deploy | `config-host.yml` → `config.yml` → `check-containers.yml` (`roles/loadbalancer/tasks/deploy.yml:2-9`) | **No `flush_handlers`.** Comment `roles/loadbalancer/tasks/deploy.yml:11-14`: "haproxy role handlers should not be flushed early. site.yml handles all haproxy things in a dedicated play… See bug 1875228". The per-service loadbalancer includes then run (site.yml block), **then the final `check-containers` include runs a second compare (since 2025.1, `site.yml:385-391`)**, and the handlers flush once at the end of the play. |
| reconfigure | `roles/loadbalancer/tasks/reconfigure.yml:2-3` → `import_tasks: deploy.yml` | identical to deploy |
| upgrade | **changed in 2026.2:** only `import_tasks: deploy.yml` (`roles/loadbalancer/tasks/upgrade.yml:1-3`); the removal of `prometheus_haproxy_exporter` and of three stale `services.d` files that 2026.1 ran first is gone | identical to deploy; the staged handlers (1.5) apply image changes. See 1.8 (F). |
| deploy-containers | `check-containers.yml` (`roles/loadbalancer/tasks/deploy-containers.yml:2-3`) | the loadbalancer block is **not** run (`site.yml:167-168`) |
| pull | `service-images-pull` (`roles/loadbalancer/tasks/pull.yml:2-4`): pulls the images of `loadbalancer_services` (`project_name: "loadbalancer"`, `roles/loadbalancer/vars/main.yml:2`) | `haproxy_ssh` only where enabled |
| stop | `service-stop` with `loadbalancer_services` (`roles/loadbalancer/tasks/stop.yml:2-7`) | stops **haproxy, keepalived (and proxysql, haproxy_ssh) on all loadbalancer hosts**, so no API frontend runs; whether the VIP is then released is NOT AVAILABLE. `skip_stop_containers` can exclude them (`ansible/roles/service-stop/tasks/main.yml:11-12`). |
| precheck | `precheck.yml` (739 lines, 58 named top-level tasks) | `service-precheck` group validation (2-7). Container facts (9-19) and grouping by running container (21-46). Whole-batch detection for the VIP checks (48-57, which skip when `--limit`/serial does not cover all loadbalancer hosts). Cert existence on localhost (59-97), skipped for the certificates that Let's Encrypt manages (`letsencrypt_managed_certs`, 62, 82). External VIP iface present/active (99-112). VIPs not pingable (114-126, only when keepalived runs nowhere). Free ports for stats, monitor, ProxySQL admin and the ProxySQL Prometheus exporter (128-216). VIP in the same subnet as `api_interface` (218-231). `show stat` through the socket (233-244). Then one "free port" check per service on the VIP (from 246), skipped when that frontend already exists in `haproxy_stat`, and firewalld checks at the end when `enable_external_api_firewalld` (720-739). |
| check | **since 2025.1:** `check.yml` imports `service-check` (`roles/loadbalancer/tasks/check.yml:2-4`) | see [`kolla-ansible check`](../../operations/command-quick-lookup.md) |
| config (genconfig) | `config.yml` only (no `config-host.yml`). The loadbalancer block **does** run (`'config'` is in the list, `site.yml:167-168`), but its final `check-containers` include does not (`site.yml:391`). | No config task notifies, and the loadbalancer handlers keep `when: kolla_action != "config"` (`roles/loadbalancer/handlers/main.yml:16-17`, …, `:346-347`), so nothing restarts. The next run of the play with a compare detects the drift through `kolla_set_configs --check` and restarts ([F14](../findings.md#f14)). |

**Key tasks:**
- **`roles/loadbalancer/tasks/config-host.yml:3-25`.** These run on deploy, reconfigure and upgrade:
  - The sysctl writes go through the `sysctl` role (`include_role`, 8-18), only when `set_sysctl` (default `yes`,
    `group_vars/all/common.yml:370`): `net.ipv6.ip_nonlocal_bind=1`, `net.ipv4.ip_nonlocal_bind=1`,
    `net.ipv4.tcp_retries2=<haproxy_host_ipv4_tcp_retries2>`, `net.unix.max_dgram_qlen=128` (12-16), written to
    `kolla_sysctl_conf_path` (`/etc/sysctl.conf`, `group_vars/all/common.yml:373`) by `roles/sysctl/tasks/main.yml:8-21`.
  - `KOLLA_UNSET` (the default, `roles/loadbalancer/defaults/main.yml:174`) means `state: absent`; `KOLLA_SKIP` skips
    the item; IPv6 keys are skipped when IPv6 is disabled (`roles/sysctl/tasks/main.yml:11-21`). The IPv6 check runs
    twice: in `roles/loadbalancer/tasks/config-host.yml:3-6` and again in the sysctl role (`roles/sysctl/tasks/main.yml:2-6`).
  - Then `module-load` with `ip_vs` (20-25). This is loaded even when `enable_keepalived` is false, because it has no
    `when`.
- **`roles/loadbalancer/tasks/check-containers.yml:2-4`.** **Since 2025.1:** it imports `service-check-containers`,
  which runs `compare_container` for each enabled service (`roles/service-check-containers/tasks/main.yml:4-29`) and
  then notifies `Restart <key> container` for the changed ones only (34-41). `compare_container` includes
  `kolla_set_configs --check` inside the running container (`module_utils/kolla_container_worker.py:22,63-87`), so
  a changed file under `/etc/kolla/<service>/` is a "change" when its `config.json` lists it.

### 1.4 Config files generated (`ansible/roles/haproxy/tasks/config.yml`)

In 2026.2: `roles/loadbalancer/tasks/config.yml` (18 entries: 17 tasks and the `copy-certs.yml` include). **Since
2025.1:** no task notifies; the column "detected by" names the container whose `compare_container` sees the
change, through its `config.json` entries (1.3).

| dest (host) | source / override order | detected by |
|---|---|---|
| `/etc/kolla/{haproxy,proxysql,keepalived,haproxy-ssh}/` dirs (2-10), `/etc/kolla/haproxy/services.d/` (12-22), `proxysql/{users,rules}` (24-37), `keepalived/checks/` (39-49) | n/a | none |
| `stat` of `{{kolla_certificates_dir}}/proxysql-ca.pem` on localhost, run once (51-61) | n/a | none |
| removes `/etc/kolla/haproxy/services.d/mariadb.cfg` when ProxySQL is enabled (63-72) | n/a | none (a removed source file is not compared, see 1.8 (D)) |
| `/etc/kolla/keepalived/checks/check_alive_<svc>.sh` (74-105) | removed for disabled services, templated for enabled ones; both only with `keepalived_track_script_enabled` | keepalived (`/checks`) |
| `/etc/kolla/<svc>/config.json` (107-113) | `templates/<svc>/<svc>.json.j2` | the same container |
| `/etc/kolla/haproxy/haproxy.cfg` (115-127) | first_found: `{{node_custom_config}}/haproxy/<inventory_hostname>/haproxy_main.cfg` → `{{node_custom_config}}/haproxy/haproxy_main.cfg` → `haproxy/haproxy_main.cfg.j2` | haproxy |
| `/etc/kolla/proxysql/proxysql.yaml` (129-141) | same pattern under `{{node_custom_config}}/proxysql/` | proxysql |
| `/etc/kolla/haproxy/services.d/external-frontend.cfg` (143-153) | `haproxy/haproxy_external_frontend.cfg.j2`, only when `haproxy_single_external_frontend` (default `false`, `group_vars/all/haproxy.yml:20`) | haproxy |
| `/etc/kolla/haproxy/services.d/*.cfg` (155-165) | `with_fileglob: {{node_custom_config}}/haproxy/services.d/*.cfg` (operator custom frontends) | haproxy |
| `/etc/kolla/keepalived/keepalived.conf` (167-179) | first_found: `…/keepalived/<host>/keepalived.conf` → `…/keepalived/keepalived.conf` → `keepalived/keepalived.conf.j2` | keepalived |
| `include_tasks: copy-certs.yml` (181-183), only when `loadbalancer_copy_certs` (`roles/loadbalancer/defaults/main.yml:195-203`: any of CA copy, external, internal or backend TLS, or database TLS) | **since 2025.1** in `copy-certs.yml`: `haproxy.pem` from `kolla_external_fqdn_cert` (`/etc/kolla/certificates/haproxy.pem`, `group_vars/all/haproxy.yml:14`) when `kolla_enable_tls_external` and Let's Encrypt does not manage the external certificate (`roles/loadbalancer/tasks/copy-certs.yml:2-16`); `haproxy-internal.pem` from `kolla_internal_fqdn_cert` (`group_vars/all/haproxy.yml:15`), same logic for internal (18-32); ProxySQL `proxysql-{ca,cert,key}.pem` with `database_enable_tls_internal` (34-72); then `service-cert-copy` for the CA bundle (74-79, section 7) | haproxy, proxysql; the CA bundle: every container of the role |
| `/etc/kolla/haproxy/haproxy_run.sh` (186-198), `/etc/kolla/proxysql/proxysql_run.sh` (200-212) | first_found: `…/<svc>/<host>/<svc>_run.sh` → `…/<svc>/<svc>_run.sh` → template | haproxy / proxysql |
| `/etc/kolla/haproxy-ssh/{sshd_config,id_rsa.pub}` (214-225) | templates, mode 0600, only where `haproxy-ssh` is enabled | haproxy-ssh |
| `/etc/kolla/haproxy/services.d/<service-key>.cfg` | written by **haproxy-config** (section 2) from each service role's `loadbalancer.yml` | haproxy, at the final compare (`site.yml:385-391`) |
| `/etc/kolla/haproxy/external-frontend-map` | written by **haproxy-config** with `blockinfile`, one block per service key, only with `haproxy_single_external_frontend` (`roles/haproxy-config/tasks/main.yml:23-49`) | haproxy, at the final compare |

Inside the container:
- **haproxy.json.j2.** It copies `haproxy_run.sh`, `haproxy.cfg` and the whole `services.d/` directory
  (`roles/loadbalancer/templates/haproxy/haproxy.json.j2:2-21`). **Since 2025.1:** the external-frontend map is
  always listed, as `optional` unless `haproxy_single_external_frontend` is on (22-27). `haproxy.pem` and
  `haproxy-internal.pem` are listed according to `letsencrypt_managed_certs` and are `optional` when their TLS side is
  off (28-42). The PEM files go to `/etc/haproxy/certificates/`, owned by `haproxy` (31-32, 38-39), the mount point of
  the `letsencrypt_certificates` named volume (1.2). With `kolla_copy_ca_into_containers` the CA bundle is listed too
  (42-48).
  - The 2024.1 oddity is gone: `external-frontend.cfg` reads `/etc/haproxy/external-frontend-map`
    (`templates/haproxy/haproxy_external_frontend.cfg.j2:11`), and the map is now copied whenever the single frontend
    is on.
  - `kolla_set_configs --check` compares the files of a listed directory one by one, from the source side only
    (kolla `kolla/docker/base/set_configs.py:214-232`), so a file that exists only in the container's `services.d` is not
    detected.
- **haproxy_run.sh.j2.** With TLS on, when a PEM file is missing in `/etc/haproxy/certificates/`, it first writes a
  one-day self-signed certificate there (6-40). **Since 2025.1:** it then runs
  `exec /usr/sbin/haproxy -W -db -p /run/haproxy.pid -f /etc/haproxy/haproxy.cfg -f /etc/haproxy/services.d/` (42).
  HAProxy loads every file of the directory given to `-f`; which files it skips is upstream behaviour, NOT AVAILABLE
  here.
  - It is started in master-worker mode (`-W`), which could do a SIGUSR2 reload, but Kolla never uses that.
- **haproxy_main.cfg.j2.**
  - `nbthread {{ haproxy_threads }}`, with a fixed `cpu-map auto:1/all 0-63` when `haproxy_thread_cpu_map` is on and
    more than one thread is set (9-12; `roles/loadbalancer/defaults/main.yml:66-67`).
  - **Since 2025.1:** with TLS on, the `global` section renders `haproxy_ssl_settings` line by line (15-21), whose
    default profile `modern` adds `no-tlsv12` on the bind and server sides (`group_vars/all/haproxy.yml:24-78`).
  - `listen stats` is on `api_interface_address:haproxy_stats_port` (1984) (37-44; `group_vars/all/haproxy.yml:80`).
  - `listen metrics` on `api_interface_address:prometheus_haproxy_exporter_port` (9101) with HAProxy's built-in
    `prometheus-exporter`, when `enable_prometheus_haproxy_exporter` (46-51), which defaults to `enable_haproxy`
    (`group_vars/all/prometheus.yml:52,8`).
  - `frontend status` (monitor-uri) is on `api_interface_address` and, when it differs, on the internal VIP, both on
    `haproxy_monitor_port` (53-59).
  - `haproxy_monitor_port: "61313"` (`group_vars/all/haproxy.yml:81`).
- **keepalived.conf.j2** (`roles/loadbalancer/templates/keepalived/keepalived.conf.j2`), unchanged since 2023.1:
  - `vrrp_script check_alive { script "/check_alive.sh" interval 2 fall 2 rise 10 }` (1-8), only while
    `keepalived_track_script_enabled` (default True, `roles/loadbalancer/defaults/main.yml:182`).
  - `state BACKUP` + `nopreempt` (11-12).
  - **`priority {{ groups['loadbalancer'].index(inventory_hostname) + 1 }}`** (15).
  - Unicast peers are built from `groups['loadbalancer']` only with `keepalived_traffic_mode == 'unicast'` (17-29). The
    VIP(s) are at 30-35. `track_interface` for the external VIP (36-40). `auth_type PASS` (41-44). `track_script
    check_alive` (45-49).
  - `keepalived_virtual_router_id: "51"` (`group_vars/all/keepalived.yml:8`). `keepalived_traffic_mode: "multicast"`
    (`roles/loadbalancer/defaults/main.yml:62`).

### 1.5 Handlers (`ansible/roles/haproxy/handlers/main.yml`). Definition order = run order (see common mechanics)

**Still holds in 2026.2:** the handlers are in `roles/loadbalancer/handlers/main.yml`; the only change since 2024.1 is
`any_errors_fatal: true` on the two "wait for backup" handlers. The names that the generic check notifies
(`Restart haproxy container`, `Restart proxysql container`, `Restart keepalived container`) are not handlers of their
own: they are `listen` topics of a staged sequence. The comment at 2-6 states the intent: delay restarting the master
keepalived and haproxy, which control the VIP, until the backups work, and let the master close its connections
before dropping the VIP by stopping keepalived. In definition order:

1. **`Check IP addresses on the API interface`** (9-21): `ip -4|-6 -o addr show dev <api_interface>`, on every
   notified host. Listens to all three topics.
2. **`Group HA nodes by status`** (23-34): `group_by` into `kolla_ha_is_master_True` (the host's address list contains
   `kolla_internal_vip_address`) or `kolla_ha_is_master_False`. Listens to all three topics.
3. **`Stop backup keepalived container`** (36-49): backups only; topic `Restart keepalived container`.
4. **`Stop backup haproxy container`** (54-68): backups; topics haproxy and keepalived.
5. **`Stop backup proxysql container`** (70-88): backups; all three topics (`ignore_missing`).
6. **`Start backup haproxy container`** (90-113): `recreate_or_restart_container`; topics haproxy and keepalived;
   notifies `Wait for backup haproxy to start` (115-119: `wait_for api_interface_address:haproxy_monitor_port`,
   **since 2025.1: `any_errors_fatal: true`**).
7. **`Start backup proxysql container`** (121-148), when enabled; notifies `Wait for backup proxysql to start`
   (150-154, **since 2025.1: `any_errors_fatal: true`**).
8. **`Start backup keepalived container`** (156-177): topic keepalived; notifies `Wait for virtual IP to appear`.
9. **`Stop master haproxy container`** (181-195), **`Stop master proxysql container`** (197-210, topics proxysql and
   keepalived), **`Stop master keepalived container`** (212-224, topic keepalived only).
10. **`Start master haproxy container`** (226-249) → `Wait for master haproxy to start` (251-254);
    **`Start master proxysql container`** (256-279) → `Wait for master proxysql to start` (281-284);
    **`Start master keepalived container`** (286-307) → `Wait for virtual IP to appear`.
11. **`Wait for haproxy to listen on VIP`** (309-319) and **`Wait for proxysql to listen on VIP`** (321-331):
    `wait_for kolla_internal_vip_address:<port>`, both `listen: Wait for virtual IP to appear`.
12. **`Restart haproxy-ssh container`** (333-347): a plain handler, no `listen`, no backup/master split: it restarts
    `haproxy_ssh` on every notified host at once, after the sequence above.

Every stop/start handler has `when: kolla_action != "config"`. The `wait_for` handlers set no timeout, so the module
default applies (300 s, ansible-core 2.21.7 `lib/ansible/modules/wait_for.py:487`), and only prove that a port
listens; they say nothing about the backends. **Since 2025.1:** when a backup's HAProxy or ProxySQL port does not
open within that time, `any_errors_fatal` fails every host of the play at once, so the master is never stopped
(`roles/loadbalancer/handlers/main.yml:119,154`). [NOT AVAILABLE] that this is how it behaves on a real cloud; to
be confirmed by the community.

Other properties:
- There is no `run_once`, `delegate_to` or serial logic inside the handlers. The backup/master split is the only
  ordering: all backups of the batch stop and start in the same handler step, then the master.
- **If no host of the batch holds the VIP** (e.g. `enable_keepalived: no` with an external load balancer, or the VIP
  is on no loadbalancer host), every host is grouped as a backup and all of them stop and start haproxy at once; the
  master handlers are skipped (`groups.kolla_ha_is_master_True is defined`, 191, 242).
- With `deploy -e kolla_serial=1`, Ansible runs the whole play, handler flushes included, once per one-host batch
  (ansible-core 2.21.7 `lib/ansible/executor/playbook_executor.py:169-179`, `:260-304`; flush points
  `lib/ansible/playbook/play.py:352-358`). `reconfigure` and `upgrade` cannot be batched ([F19](../findings.md#f19)).
- **Since 2025.1:** no task notifies these topics directly any more; the only notifier is
  `service-check-containers` (`roles/service-check-containers/tasks/main.yml:34-42`), reached from the role's
  `check-containers.yml` and from the final include of the play. `haproxy-config` and `proxysql-config` no longer
  notify (`ansible/roles/haproxy-config/tasks/main.yml:2-49`, `roles/proxysql-config/tasks/main.yml:2-18`).

### 1.6 Bootstrap / DB / Keystone / RabbitMQ registration

None.

### 1.7 Dependencies

- **VIP-related variables.** `kolla_internal_vip_address`, `kolla_external_vip_address` (`group_vars/all/common.yml:182-184`),
  `haproxy_enable_external_vip` (`group_vars/all/haproxy.yml:8`), `kolla_external_vip_interface` and `api_interface`
  (`group_vars/all/common.yml:238-239`).
- **TLS:** `kolla_enable_tls_{internal,external}` and the cert paths (`group_vars/all/haproxy.yml:11-15`). These are produced by the
  `certificates` playbook (section 8), supplied by the operator or by the `letsencrypt` role (`site.yml:406-417`).
- **Everything behind the VIP.** Every service's `loadbalancer.yml` (section 2) builds backend lists from
  `groups[<svc group>]` and `hostvars[host].ansible_facts.hostname`, so facts are needed for all backend hosts (handled
  by `ansible/gather-facts.yml`, including the `--limit` path).
  - `database_address: "{{ kolla_internal_fqdn }}"` (`group_vars/all/database.yml:5`) and `kolla_internal_fqdn` = the
    VIP (`group_vars/all/common.yml:183`). So **all DB traffic goes through the load balancer**, which in 2026.1 is
    ProxySQL whenever MariaDB is enabled, unless `enable_proxysql` is set to false
    (`group_vars/all/proxysql.yml:2`, `roles/loadbalancer-config/defaults/main.yml:2`).
- **chrony.** Not a dependency: 2026.1 has no chrony role (section 4).
- **Logging.** `syslog_server: "{{ api_interface_address }}"` (`roles/loadbalancer/defaults/main.yml:58`) and
  `syslog_udp_port` (fluentd) (`group_vars/all/fluentd.yml:6`). This needs fluentd from its own play (`site.yml:127-140`).

### 1.8 Operationally notable behaviour

- **(A) Any detected change means a full restart of haproxy on all loadbalancer nodes, never a reload by Kolla-Ansible.**
  - A change in any one service's `services.d/<svc>.cfg`, the external-frontend map, a cert, haproxy.cfg or
    haproxy_run.sh reaches the `Restart haproxy container` topic **when a compare runs**: the role's own
    `check-containers.yml` or the final include of the play (1.3). Under `-t <service>` neither runs (1.9).
  - **Still holds in 2026.2:** the restart is staged (1.5): `haproxy` stops and starts on all backups of the batch at
    once, the play waits for their monitor port, then it stops and starts on the VIP holder. Each stop is a systemd
    stop of the unit, i.e. `<engine> stop -t 60` ([R24](../../risk/risk-register.md#r24)). While the master's haproxy is
    stopped, every API, the database (through ProxySQL on the VIP) and so on that reaches the VIP holder is
    not served there.
  - Exception, since 2024.1: a Let's Encrypt renewal is loaded through the admin socket by the letsencrypt
    containers, without a Kolla-Ansible restart (common mechanics).
  - **Since 2025.1:** `haproxy_run.sh` now `exec`s haproxy (`roles/loadbalancer/templates/haproxy/haproxy_run.sh.j2:42`),
    so haproxy replaces bash as dumb-init's child and receives the engine's stop signal
    ([Kolla images §2.6](../../concepts/kolla-images.md#26-signals-and-pid-1)). NOT AVAILABLE: how long the outage lasts
    per run, and whether established connections are cut; a container still running after 60 s is killed.
- **(B) Whether a haproxy restart causes VIP failover or a VIP outage is NOT AVAILABLE.**
  - keepalived tracks `check_alive` with `interval 2 fall 2 rise 10`
    (`roles/loadbalancer/templates/keepalived/keepalived.conf.j2:2-7`).
  - NOT AVAILABLE: whether keepalived goes to FAULT and drops the VIP while haproxy is stopped on the VIP holder, and
    how long the VIP is then absent. The backups are already restarted at that point (1.5). The "Wait for master
    haproxy" handler checks `api_interface_address`, not the VIP (`roles/loadbalancer/handlers/main.yml:251-254`).
  - `nopreempt` is set (`roles/loadbalancer/templates/keepalived/keepalived.conf.j2:12`). Which node holds the VIP
    afterwards is NOT AVAILABLE.
  - The check itself is known: `/check_alive.sh` runs `check_alive_haproxy.sh`, which asks the haproxy stats socket
    for `show info`, and, with ProxySQL, `check_alive_proxysql.sh`, which logs in to the ProxySQL admin socket
    (section 1.2). So the check fails as soon as either stops answering. **Since 2025.1:** a wrong or changed
    `proxysql_admin_password` in the rendered check makes it fail too; what keepalived then does with the VIP is NOT
    AVAILABLE, to be confirmed by the community.
  - A keepalived change (`Restart keepalived container`) stops and starts keepalived on the backups, then stops
    haproxy, proxysql and keepalived on the VIP holder, which the handler comment describes as dropping the VIP
    (`roles/loadbalancer/handlers/main.yml:2-6,212-224`). Where the VIP goes and for how long is NOT AVAILABLE.
- **(C) keepalived priority depends on inventory order.**
  - `priority = index in groups['loadbalancer'] + 1` (`roles/loadbalancer/templates/keepalived/keepalived.conf.j2:15`).
  - Inserting, removing or re-ordering a loadbalancer host changes `keepalived.conf` on every host after it in the
    list. In unicast mode it changes on all hosts (peer list, 20-27). Each changed host goes through the staged
    keepalived sequence of 1.5. Whether that moves or flaps the VIP is NOT AVAILABLE.
- **(D) Stale frontends are never removed.**
  - Nothing in the tree deletes files in `services.d`, except `mariadb.cfg` when ProxySQL is enabled
    (`roles/loadbalancer/tasks/config.yml:51-60`); `haproxy-config` only templates and adds map blocks
    (`roles/haproxy-config/tasks/main.yml:2-49`).
  - If a service is disabled (`enable_X: no`), its `include_role` is skipped (`when: enable_X`). The old
    `/etc/kolla/haproxy/services.d/X.cfg` stays and is loaded by `haproxy_run.sh` on the next restart.
  - The same is true for removed custom `node_custom_config/haproxy/services.d/*.cfg` files, for
    `external-frontend.cfg` after `haproxy_single_external_frontend` is turned off (its task is then skipped,
    `roles/loadbalancer/tasks/config.yml:139-141`), and for a disabled service's block in `external-frontend-map` (the
    `blockinfile` task runs only for enabled services, `roles/haproxy-config/tasks/main.yml:45-49`).
  - **Since 2025.1:** a removed source file is not compared (the check walks the source side only, 1.4), so the
    removal of `mariadb.cfg` by itself does not restart haproxy; the container keeps its copy until it is restarted
    for another reason, and a copy-always restart copies the directory again without deleting the old file. Whether
    the old copy then stays loaded is NOT AVAILABLE, to be confirmed by the community.
  - BUG/oddity (code fact).
- **(E) `-t haproxy` also runs `common` on haproxy hosts.** **No longer holds (since 2023.1, still in 2026.2).** No
  role has a `common` meta dependency, and in 2026.1 the former `common` role is four plays of their own, `logs`,
  `kolla_toolbox`, `cron` and `fluentd` (`site.yml:84-140`). Ansible's
  own parse lists no `common` tag in the loadbalancer play ([list-tags-site.txt](../listings/list-tags-site.txt)).
  So `kolla-ansible reconfigure -i <inventory> -t haproxy` does not touch fluentd, cron or kolla-toolbox.
- **(F) Upgrade "Stopping all slave keepalived containers".** **Does not exist in 2026.2** (gone since 2023.1).
  `roles/loadbalancer/tasks/upgrade.yml` holds other tasks: the removal of the `prometheus_haproxy_exporter`
  container and its configuration on every loadbalancer host (4-19), since 2026.1 the removal of three stale
  `services.d` files (21-46), then the import of `deploy.yml` (48-49). A keepalived
  image or configuration change is applied by the staged handlers (1.5).
  - The Ussuri **Likely BUG 1** stays gone: the stop handlers pass `ignore_missing: true`
    (`roles/loadbalancer/handlers/main.yml:41,59,75,186,203,218`), and the exporter removal uses
    `stop_and_remove_container`, which does nothing when the container is absent
    (`module_utils/kolla_docker_worker.py:450-454`).
  - The Ussuri **Likely BUG 2** stays gone: the handlers read the addresses with `ip addr show dev {{ api_interface }}`
    instead of facts (`roles/loadbalancer/handlers/main.yml:9-15`), and the precheck converts the interface name:
    `ansible_facts[kolla_external_vip_interface | replace('-', '_')]` (`roles/loadbalancer/tasks/precheck.yml:130-136`).
- **(G) Things that run on every deploy, reconfigure and upgrade:**
  - The IPv6 check (twice), sysctl and modprobe (config-host and the `sysctl` role).
  - The 18 entries of `config.yml` (directories, checks, templates, copies).
  - **Two compare passes** (the role's `check-containers.yml` and the final include): each runs `compare_container`
    for haproxy and keepalived, plus proxysql (on by default) and, with Let's Encrypt, haproxy_ssh; each compare does an
    `<engine> exec kolla_set_configs --check`.
  - Plus up to 35 service includes, each importing `loadbalancer-config` → `haproxy-config` (one template task, the
    single-frontend `blockinfile` task and one firewalld task, `roles/haproxy-config/tasks/main.yml:2-67`) and, with
    ProxySQL, `proxysql-config`.
  - On upgrade, the exporter removal (two tasks) and, in 2026.1, three file removals.
  - The cost scales with the number of loadbalancer hosts, not with computes.
  - The `sysctl` task with `KOLLA_UNSET` *removes* any manual `net.ipv4.tcp_retries2` line from `/etc/sysctl.conf` on
    every run (`roles/loadbalancer/tasks/config-host.yml:15`, `roles/sysctl/tasks/main.yml:11-17`).
- **(H) Non-local bind is needed.**
  - `ip_nonlocal_bind=1` is set only when `set_sysctl` is true (`roles/loadbalancer/tasks/config-host.yml:13-14,17-18`).
    Backup nodes bind VIP addresses (`roles/loadbalancer/templates/haproxy/haproxy_main.cfg.j2:56`; every frontend,
    `roles/haproxy-config/templates/haproxy_single_service_split.cfg.j2:50`; the single external frontend,
    `roles/loadbalancer/templates/haproxy/haproxy_external_frontend.cfg.j2:10`).
  - NOT AVAILABLE: whether haproxy starts on non-VIP nodes with `set_sysctl: no` and no manual sysctl.
- **(I) VRRP router id collisions.** `keepalived_virtual_router_id` defaults to `51` with multicast. Two Kolla clouds on
  the same L2 segment collide unless it is changed (`group_vars/all/keepalived.yml:8`,
  `roles/loadbalancer/defaults/main.yml:62`).

### 1.9 What exactly happens in the haproxy play for `-t <service>` and `-t haproxy`

How the tags combine (the mechanics, ansible-core 2.21.7):
1. **Play tags.** They are inherited by everything statically in the play: the role tasks, the `block`, and each
   `include_role` statement. A loadbalancer role task ends up with tags `{haproxy, keepalived, loadbalancer}`. `tags`
   is an extending attribute that collects the parent, role, dependency chain and play values (ansible-core 2.21.7
   `lib/ansible/playbook/taggable.py:46`, `lib/ansible/playbook/block.py:226-277`).
2. **Include tags.** The `include_role` statement for keystone has tags `{keystone, haproxy, keepalived, loadbalancer}`.
   **Since 2025.1:** the final `include_role … tasks_from: check-containers` has no tag of its own, so it carries only
   `{haproxy, keepalived, loadbalancer}` (`site.yml:385-391`).
3. **Dynamic include boundary.** `include_role` is *dynamic*. The included role's blocks get the `include_role` as
   parent (ansible-core 2.21.7 `lib/ansible/playbook/role_include.py:106,112-113`); an include is not statically
   loaded (`lib/ansible/playbook/task_include.py:48`), so `Block._get_parent_attribute` skips it and takes the
   grandparent's value (`lib/ansible/playbook/block.py:228-231`). So the tasks inside `keystone/tasks/loadbalancer.yml`
   would only carry the play tags, and would be filtered out under `-t keystone` (included blocks are filtered on
   tags, `lib/ansible/plugins/strategy/linear.py:294`).
4. **The `tags: always` workaround.** Kolla works around this with `tags: always` on the
   `import_role: loadbalancer-config` in every `loadbalancer.yml`, e.g.
   `ansible/roles/keystone/tasks/loadbalancer.yml:9-14`:
   ```yaml
   - name: "Configure loadbalancer for {{ project_name }}"
     import_role:
       name: loadbalancer-config
     vars:
       project_services: "{{ keystone_services }}"
     tags: always
   ```
   `loadbalancer-config` imports `haproxy-config` and, with ProxySQL, `proxysql-config`
   (`roles/loadbalancer-config/tasks/main.yml:2-10`). The same applies to `nova-cell`
   (`ansible/roles/nova-cell/tasks/loadbalancer.yml:57,95,133`, `proxy_loadbalancer.yml:19`,
   `cell_proxy_loadbalancer.yml:13`). The final `check-containers` include gets no such workaround.
5. **Handlers ignore tags.** They run whenever they are notified (see common mechanics).

**`kolla-ansible reconfigure -i <inventory> -t keystone`** (2024.1 form: `kolla-ansible -i <inventory> -t keystone
reconfigure`). From the rules above and the tag test in ansible-core 2.21.7 `lib/ansible/playbook/taggable.py:93-103`
(`always` always matches, 94-95):
- loadbalancer role tasks are **skipped**. They are tagged only with the play tags. That covers config-host,
  config.yml (haproxy.cfg, keepalived.conf, checks, pems, haproxy_run.sh, custom services.d, external-frontend.cfg,
  haproxy-ssh files) and the role's check-containers.
- Exactly **one** service `include_role` runs: keystone's (`site.yml:259-264`). It is skipped if `enable_keystone` is
  false. The other 34 service includes are skipped by tag.
- haproxy-config renders `/etc/kolla/haproxy/services.d/keystone.cfg` only (and, with the single external frontend,
  keystone's block of `external-frontend-map`), on every loadbalancer host. Only service keys that have a `haproxy:`
  dict and are enabled are rendered.
- **Since 2025.1: haproxy is not restarted, even if `keystone.cfg` changed.** The file task does not notify, and
  the final `check-containers` include is skipped by tag ([F18](../findings.md#f18)). The running haproxy keeps the
  old keystone frontend. The new file goes live at the next run of the play that reaches a compare: `-t haproxy`,
  `-t keepalived`, `-t loadbalancer` or no tag, or the next restart of the haproxy container for any reason.
  - Until then, `/etc/kolla/haproxy/` and the running haproxy differ, and that drift is not visible to the operator
    except through `kolla_set_configs --check` in the container.
- Cert rotation for the VIP needs `-t haproxy` (or `-t loadbalancer`). The PEM copy is a loadbalancer role task.
- `--skip-tags haproxy` skips the whole play, including all per-service includes and the final compare: each one
  carries the inherited play tag, and a task with a skipped tag does not run (ansible-core 2.21.7
  `lib/ansible/playbook/taggable.py:105-114`).
- Tag aliases:
  - `-t nova` hits both nova and nova-cell (`site.yml:319-334`).
  - `-t memcache` (alias tag of the memcached play, `site.yml:456`) does **not** hit memcached's include, which is
    tagged only `memcached` (`site.yml:295-300`).

**`kolla-ansible reconfigure -i <inventory> -t haproxy`** (`-t keepalived` and `-t loadbalancer` select the same play
and the same tasks: they are all play tags, `site.yml:157-160`).
- `logs`, `kolla_toolbox`, `cron` and `fluentd` do not run. The loadbalancer role runs `reconfigure.yml` → `deploy.yml`: config-host, config.yml (all
  files in 1.4), check-containers (first compare).
- **All 35** service `include_role` statements match, through the inherited play tags. Every enabled service's
  `services.d/*.cfg` is re-rendered. Then the final include runs the second compare, which sees the `services.d`
  changes.
  - `placement`'s include has **no `when`** (`site.yml:313-317`). `placement-api.cfg` is always written, and is empty
    if `enable_placement` is false (`ansible/roles/placement/defaults/main.yml:7,14`).
- End-of-play handlers: the staged sequence of 1.5 for whichever topics were notified (haproxy, keepalived,
  proxysql), backups first, then the VIP holder, then the waits; then `Restart haproxy-ssh container` if notified.
  Both compares feed the same flush, so haproxy restarts at most once per run.
- No service containers (keystone etc.) are touched.
- The `letsencrypt` play is not selected by these tags: it carries only the role tag `letsencrypt`
  (`site.yml:417`).

**`kolla-ansible reconfigure -i <inventory>` (no tags).** Same as `-t haproxy`, plus all the other plays. It is still a
single staged haproxy restart per run, at the end of the loadbalancer play (the fix for LP#1864810/LP#1875228,
`releasenotes/notes/bug-1864810-5a5d0f91c0171b19.yaml`; role and `tasks:` share one flush, ansible-core 2.21.7
`lib/ansible/playbook/play.py:354-356`). The restart happens only if a compare reported drift.

**`deploy-containers` and `-t <svc> deploy-containers`.** Only loadbalancer `check-containers.yml` runs, and only
under `-t haproxy`/`keepalived`/`loadbalancer` or no tags. The services.d includes and the final include do not run
(`site.yml:167-168`); the one compare still sees the `services.d` drift, because it compares the whole directory.

---

## 2. `haproxy-config` role

### 2.1 How it is applied

- Only through `loadbalancer-config` (`roles/loadbalancer-config/tasks/main.yml:2-5`, when `haproxy_config_install`,
  true for every project except `mariadb` with ProxySQL, `roles/loadbalancer-config/defaults/main.yml:2`), which is
  imported (with `tags: always`) from the 35 `ansible/roles/*/tasks/loadbalancer.yml` files, which are `include_role`'d by the loadbalancer play (`site.yml:169-384`).
  - Every role that has a `loadbalancer.yml` is included; a diff of the two lists is empty.
  - `letsencrypt` has a `loadbalancer.yml` and an include, but its services define no `haproxy` entry
    (`roles/letsencrypt/defaults/main.yml:2-16`), so no frontend file is written for it (2.2).
  - `nova-cell` loops over cells (`ansible/roles/nova-cell/tasks/proxy_loadbalancer.yml:5-19` →
    `cell_proxy_loadbalancer.yml:3-13`, using `namespace_haproxy_for_cell`).
- No defaults-level `_services` dict of its own. It consumes `project_services`.

### 2.2 Task (`ansible/roles/haproxy-config/tasks/main.yml:2-21`), the only task

Since 2024.1 the role has three tasks. **Since 2025.1:** none of them notifies a handler. The template task is `roles/haproxy-config/tasks/main.yml:2-21`, then the single-frontend map task (23-49), then the firewalld task (51-67). The block below is the 2026.1 template task (2025.1 had the same logic under the name "Copying over {{ project_name }} haproxy config").

```yaml
- name: "Copying over haproxy config for {{ project_name }}"
  vars:
    service: "{{ item.value }}"
    haproxy_templates:
      - "{{ node_custom_config }}/haproxy-config/{{ inventory_hostname }}/{{ item.key }}.cfg"
      - "{{ node_custom_config }}/haproxy-config/{{ item.key }}.cfg"
      - "{{ node_custom_config }}/haproxy-config/{{ inventory_hostname }}/{{ haproxy_service_template }}"
      - "{{ node_custom_config }}/haproxy-config/{{ haproxy_service_template }}"
      - "templates/{{ haproxy_service_template }}"
    template_file: "{{ query('first_found', haproxy_templates) | first }}"
  ansible.builtin.template:
    src: "{{ template_file }}"
    dest: "{{ node_config_directory }}/haproxy/services.d/{{ item.key }}.cfg"
    mode: "0660"
  become: true
  when:
    - service.enabled | bool
    - service.haproxy is defined
    - enable_haproxy | bool
  with_dict: "{{ project_services }}"
```
- **Template choice.** `haproxy_service_template` defaults to `haproxy_single_service_split.cfg.j2` (frontend/backend
  split) (`roles/haproxy-config/defaults/main.yml:2`); it is the only template the role ships. Operators can override
  per service key (`<key>.cfg`), per host or globally under `/etc/kolla/config/haproxy-config/` (task lines 5-10).
- **Single external frontend (since 2024.1).** "Add configuration when using single external frontend for {{ project_name }}" (23-49) adds, with `blockinfile` and a `# BEGIN/END <service key>` marker, one line
  `<external_fqdn> <name>_back` per external, enabled HTTP entry that has a frontend, to
  `/etc/kolla/haproxy/external-frontend-map`, when `haproxy_single_external_frontend`; it no longer notifies. The split template then skips the external HTTP frontends (160-167), and the
  loadbalancer role writes the shared `external_frontend` (1.4). Every `<svc>_public_port` then becomes
  `haproxy_single_external_frontend_public_port`, 443 with external TLS, else 80 (e.g. `group_vars/all/aodh.yml:10`,
  `group_vars/all/haproxy.yml:21`).
- **Firewalld.** "Configuring firewall for {{ project_name }}" opens each external service port in
  `external_api_firewalld_zone` when `enable_external_api_firewalld`, skipped for `kolla_action == "config"` (51-67).
- **Extras and health checks.**
  - Global extras: `haproxy_frontend_http_extra: [option httplog, option forwardfor]`,
    `haproxy_frontend_tcp_extra: [option tcplog]` and, new, `haproxy_frontend_redirect_extra: []`
    (`roles/haproxy-config/defaults/main.yml:5-12`).
  - Health check: `check inter 2000 rise 2 fall 5`, or with `check-ssl` (14-15).
- **Backend list.** From the split template:
  `{% for host in groups[host_group] %} … server {{ host_name }} {{ host_ip }}:{{ listen_port }} …`
  with `host_name = hostvars[host].ansible_facts.hostname` and `host_ip = 'api'|kolla_address(host)`
  (`roles/haproxy-config/templates/haproxy_single_service_split.cfg.j2:105-114`).
  - `host_group` defaults to `service.group` (138). `custom_member_list` overrides the list (89-92, 130).
    `active_passive` marks every server but the first as `backup` (113).
  - Per-host weight: `haproxy_<service>_weight` in hostvars, 1-256 (108-112).
- **Binding and TLS.**
  - External entries bind `kolla_external_vip_address`; internal entries bind `kolla_internal_vip_address` (35-50).
  - External entries are dropped when `haproxy_enable_external_vip` is false, unless the single external frontend
    is on (125).
  - **Since 2024.1:** TLS binds use `/etc/haproxy/certificates/haproxy.pem` and `…/haproxy-internal.pem` and add
    `alpn h2,http/1.1` when `haproxy_enable_http2` (default `yes`) (2-5; `group_vars/all/haproxy.yml:9-10`). **Since 2026.1:** the redirect
    frontend exempts `/.well-known/acme-challenge/` from the HTTPS redirect only when `enable_letsencrypt == 'yes'`
    (53-57), a string test against a variable that now defaults to the boolean `false`
    (`group_vars/all/letsencrypt.yml:2`). An unquoted `enable_letsencrypt: yes` or `true` is a boolean, so the
    exemption, and Horizon's `acme_client_back` routing (`roles/horizon/defaults/main.yml:37,49,58,71`), are not
    rendered (Launchpad bug 2164956, fixed on `stable/2026.1` after 22.2.0 by commit `9c408e5af`). The quoted string
    `"yes"` passes both this test and the `| bool` tests elsewhere [CODE]. **Since 2026.2:** 23.0.0 tests
    `enable_letsencrypt | bool` here (53) and in the Horizon frontends, so the boolean works
    ([F29](../findings.md#f29)).
  - `tls_backend` adds `ssl verify required ca-file <haproxy_backend_cacert>` when `kolla_verify_tls_backend`, else
    `ssl verify none` (95-101).

### 2.3 Handler

It has none of its own. **Since 2025.1:** it notifies nothing either. Its files reach HAProxy only when a compare
of the `haproxy` container runs afterwards: the final `include_role … tasks_from: check-containers` of the loadbalancer
play (`site.yml:385-391`), which notifies the `Restart haproxy container` topic of the loadbalancer role's handlers
(`roles/loadbalancer/handlers/main.yml:18-21`, …) when it sees drift (1.3, 1.9).

`include_role` also *appends the included role's handlers* to the play (ansible-core 2.21.7
`lib/ansible/playbook/role_include.py:118-121`; `lib/ansible/plugins/strategy/linear.py:278`).
They are never notified here, so this is harmless.

### 2.4 Notable

- **Stale files are not removed** (see 1.8 D).
- If a service's `enabled` is false, the task is skipped and the file is left as it was. It is not emptied.
- **Since 2025.1:** a file written under `-t <service>` stays unapplied until a later run of the play reaches a
  compare (1.9).
- **File name.** The file is named after the `<svc>_services` *key* (e.g. `keystone.cfg`, `placement-api.cfg`), not the
  project name. The map blocks use the same key as marker.
- **Facts are required.** It depends on facts for every backend host
  (`hostvars[host].ansible_facts.hostname`, split template line 106).
- **Precedence.** Variables come from the service role's defaults, evaluated on the loadbalancer host. Inventory or
  group_vars overrides of service variables therefore apply when set for the loadbalancer hosts or for `all`.
  - The backend weight is read from the backend host's own hostvars (`hostvars[host][service_weight]`, split template
    110-111).
  - NOT AVAILABLE: whether other per-host overrides set only on backend hosts are seen by haproxy-config, outside the
    places where the code explicitly uses `hostvars[…]` (nova-cell, the weight).

---

## 3. `memcached` role

### 3.1 Play

`site.yml:445-456`: hosts `memcached` ∩ `enable_memcached_True`, `serial: kolla_serial`, `max_fail_percentage`
(451-454), role tags `[memcache, memcached]`. No meta dependency on `common` (no role has one in 2026.1). The default
inventory is `[memcached:children] control` (`ansible/inventory/multinode:106-107`).

### 3.2 `memcached_services` (`ansible/roles/memcached/defaults/main.yml:2-10`)

In 2026.2: `roles/memcached/defaults/main.yml:2-10`. **Since 2026.1:** the `haproxy` sub-entry is gone, the
image name is built from `docker_image_url` (15), and `/etc/timezone` is no longer mounted.

| key | container | group | enabled | flags |
|---|---|---|---|---|
| memcached | `memcached` | memcached | `true` | not privileged; volumes are only config and localtime (33-35); a `healthcheck_listen` container healthcheck (20-31) |

- **No HAProxy entry any more.** 2025.1 had a `memcached` sub-entry (tcp, port 11211, `active_passive`) enabled by
  `enable_haproxy_memcached`, off by default. In 2026.2 `memcached_services` has no `haproxy` key, so
  `enable_haproxy_memcached: false` (`group_vars/all/memcached.yml:7`) no longer changes anything; the include in the
  loadbalancer play still runs (`site.yml:295-300`) and renders nothing. A cloud that had turned it on keeps a stale
  `services.d/memcached.cfg` (1.8 D). `memcached_port` is 11211 (`group_vars/all/memcached.yml:9`).
- **Tunables.** `memcached_connection_limit: "5000"` and `memcached_max_memory: "256"` (MB) (41, 44).
- **Container command:** `memcached -v -l <api_interface_address> -p 11211 -c 5000 -U 0 -m 256`
  (`roles/memcached/templates/memcached.json.j2:2`), with `"config_files": []` (3).

### 3.3 Task flow

- `roles/memcached/tasks/main.yml:2-3` is `include_tasks "{{ kolla_action }}.yml"` (no host guard).
- **deploy** = `config.yml` + `check-containers.yml` (`roles/memcached/tasks/deploy.yml:2-6`). No flush; the handler
  runs at the end of the memcached play.
- **reconfigure** = deploy (`roles/memcached/tasks/reconfigure.yml:2-3`).
- **upgrade** = config + check-containers (`roles/memcached/tasks/upgrade.yml:2-6`).
- **deploy-containers** = check-containers.
- **pull** = service-images-pull.
- **stop** = service-stop.
- **precheck** = `service-precheck` + free port 11211 on `api_interface_address` when the container is absent
  (`roles/memcached/tasks/precheck.yml:2-28`).
- **check** = **since 2025.1:** `service-check` (`roles/memcached/tasks/check.yml:2-4`).
- **config** = config.yml.
- **Since 2025.1:** `check-containers.yml` imports `service-check-containers`
  (`roles/memcached/tasks/check-containers.yml:2-4`), which notifies `Restart memcached container` only when
  `compare_container` reports a change (section 1.3).
- Loadbalancer part: `roles/memcached/tasks/loadbalancer.yml:2-7`, through the loadbalancer play (`site.yml:295-300`,
  tag `memcached`).

### 3.4 Config files

- **Only `/etc/kolla/memcached/config.json`** (`roles/memcached/tasks/config.yml:13-23`). **Since 2025.1:** it no
  longer notifies.
- No custom-override path (there is no config file).
- The directory task has no group guard (`roles/memcached/tasks/config.yml:2-11`).

### 3.5 Handlers

- `Restart memcached container` (`roles/memcached/handlers/main.yml:2-13`): `recreate_or_restart_container`.
  **Since 2025.1:** the `when: kolla_action != "config"` guard is gone; it is not needed, because the `config`
  action never reaches a compare.
- It runs on all memcached hosts in parallel at the end of the play.

### 3.6 Bootstrap

None.

### 3.7 Dependencies (consumers of memcached)

- **Every service builds its memcache server list from `groups['memcached']`.**
  - 24 roles loop `for host in groups['memcached']` in their templates (grep over `ansible/roles`; 27 in 2025.1).
  - Keystone example: `backend = oslo_cache.memcache_pool` and
    `memcache_servers = {% for host in groups['memcached'] %}…`
    (`ansible/roles/keystone/templates/keystone.conf.j2:47-50`).
  - Horizon uses memcached as the **session store** when `horizon_backend_database` is false and the `memcached`
    group is not empty (`SESSION_ENGINE = 'django.contrib.sessions.backends.cache'`,
    `ansible/roles/horizon/templates/_9998-kolla-settings.py.j2:18-21`); `horizon_backend_database` defaults to
    `false` (`group_vars/all/horizon.yml:22`).

### 3.8 Operationally notable

- **All memcached instances restart at once.** FACT: they restart simultaneously (serial 0); the container mounts no
  data volume (`roles/memcached/defaults/main.yml:33-34`) and its command has no persistence option
  (`roles/memcached/templates/memcached.json.j2:2`).
  - NOT AVAILABLE: whether a restart therefore empties every cache at the same time, whether Horizon users are logged
    out (cache session backend), and whether the cold Keystone and keystonemiddleware token-validation caches give a
    load spike on Keystone and the DB.
  - Triggers are rare: a change of `api_interface_address`, port, memory or connection limit, or an image change on
    upgrade, and, once, the volume-list change on Debian and Ubuntu hosts at the first 2026.1 run (no more
    `/etc/timezone`).
  - **Since 2025.1:** a change confined to `config.json` is now detected by every compare, even after a separate
    `genconfig`: `kolla_set_configs --check` compares the `command` of the new `config.json` with the command the
    container started with (kolla `kolla/docker/base/set_configs.py:669-675`, `:678`). In 2024.1 a memcached setting changed
    by `genconfig` alone was never applied ([F14](../findings.md#f14)).
- **Adding or removing a memcached host is expensive.** It changes the `memcache_servers` of almost every service
  config, which means a restart of most API containers on the next full reconfigure. That cost sits outside this role.
- **Tag aliases differ.** `-t memcache` selects the memcached play but not the memcached include of the loadbalancer
  play; `-t memcached` selects both. In 2026.2 the include renders no frontend, so the difference is not visible.
- **memcached has no `common` dependency.** Not specific to memcached: in 2026.1 no role has one.

---

## 4. `chrony` role

**Does not exist in 2026.2** (gone since 2023.1). `ansible/roles/` has no `chrony` directory, `site.yml` has no chrony
play (the first service plays are `logs`, `kolla_toolbox`, `cron` and `fluentd`, `site.yml:84-140`), the `group_by`
list has no `enable_chrony` entry (`site.yml:8-71`), `group_vars/all/` has no `enable_chrony` or `external_ntp_servers`, `inventory/multinode`
has no `chrony` or `chrony-server` group, and kolla 2026.1 has no `kolla/docker/chrony` image. Kolla-Ansible deploys no time
service; host time sync is only checked by `kolla-ansible prechecks` (`roles/prechecks/tasks/timesync_checks.yml:2-48`,
see [Chrony](../../components/chrony.md)). The subsections below keep their headings so that links still resolve.

### 4.1 Play

None in 2026.1 (see above). Ussuri ran a chrony play on every host, computes included, before haproxy.

### 4.2 `chrony_services` (Ussuri; removed)

Gone: there is no chrony role, so no `chrony` container, privileged or not, and no `chrony_bindaddress`.

### 4.3 Task flow

None in 2026.1. `-t chrony` selects only the `always`-tagged plays (fact gathering and host grouping).

### 4.4 Config files (`ansible/roles/chrony/tasks/config.yml`)

None: no `/etc/kolla/chrony/` files are written. No 2026.1 task stops, removes or checks a `chrony` container or its
configuration left on a host by an earlier release (the only `chrony` references under `ansible/` are in the precheck
of host services, `roles/prechecks/tasks/timesync_checks.yml:8-9,28`). What such a leftover container does is NOT
AVAILABLE.

### 4.5 Handlers

None.

### 4.6 Bootstrap

None.

### 4.7 Dependencies

- None of the Ussuri dependencies applies: the VIP is not a time source, `ip_nonlocal_bind` does not matter for
  chrony, and `external_ntp_servers` does not exist.
- The host NTP daemon is outside the Kolla-Ansible code. While `prechecks_enable_host_ntp_checks` is true (default,
  `roles/prechecks/defaults/main.yml:6`), the prechecks run `systemctl is-active` on `chrony`, `chronyd`, `ntp`, `ntpd`
  and `systemd-timesyncd` and fail on a non-zero return code, then fail unless `timedatectl status` prints
  `synchronized: yes` (`roles/prechecks/tasks/timesync_checks.yml:3-48`).
- ansible-collection-kolla (`bootstrap-servers`) neither installs nor configures an NTP daemon (no `chrony` in its
  `roles/`).

### 4.8 Operationally notable

- No chrony container restarts, steps the clock or runs on computes in 2026.1: the Ussuri items (low data-plane risk,
  cost per host, dependence on the haproxy group, the VIP as internal time source) do not apply.
- NOT AVAILABLE: which time source the hosts use. The precheck only proves that a listed daemon is active and that
  `timedatectl` reports a synchronised clock at precheck time; no deploy or reconfigure task checks it again.

---

## 5. `ovn` role

**Still holds in 2026.2:** the role is split into `ovn-controller` (container `ovn_controller`) and `ovn-db`
(containers `ovn_northd`, `ovn_nb_db`, `ovn_sb_db` and, **since 2025.1**, one `ovn_sb_db_relay_<n>` per Southbound
relay), each with its own play. The anchors below keep the Ussuri `ovn` names.

### 5.1 Play

Two plays:
- `site.yml:652-663`: hosts `ovn-controller` ∩ `enable_ovn_True`; `serial: kolla_serial`; `max_fail_percentage`
  (658-661); role tags `[ovn, ovn-controller]`.
- `site.yml:665-678`: hosts `ovn-nb-db` ∪ `ovn-northd` ∪ `ovn-sb-db`, ∩ `enable_ovn_True`; `serial: kolla_serial`;
  `max_fail_percentage` (673-676); role tags `[ovn, ovn-db]`. The `ovn-sb-db-relay` group (since 2025.1) is not in the host
  list: the relays run on the hosts of the play that are in that group.
- `enable_ovn: "{{ enable_neutron | bool and neutron_plugin_agent == 'ovn' }}"` (`group_vars/all/ovn.yml:2`);
  since 2025.1 `enable_ovn_sb_db_relay: "{{ enable_ovn | bool }}"` (3).
- Default inventory (`ansible/inventory/multinode:577-600`):
  - `ovn-controller` = `ovn-controller-compute` (= compute) + `ovn-controller-network` (= network).
  - `ovn-database` = control.
  - `ovn-northd`, `ovn-nb-db`, `ovn-sb-db` and `ovn-sb-db-relay` are each `ovn-database`.
- So the `ovn-controller` play covers **all computes**. Both plays run after the openvswitch/ovs-dpdk plays;
  `ovn-controller` runs before `ovn-db`. **Since 2025.1:** `nova.yml` now runs after both, just before neutron
  (section 0).

### 5.2 `ovn_services` (Ussuri; now split)

In 2026.2: `ovn_controller_services` (`roles/ovn-controller/defaults/main.yml:2-9`) and `ovn_db_services`
(`roles/ovn-db/defaults/main.yml:2-41`).

| key | container | group | enabled | flags / volumes |
|---|---|---|---|---|
| ovn-controller | `ovn_controller` | ovn-controller | true | **`/run/openvswitch:/run/openvswitch:shared`**, **since 2026.1** `/run/ovn:/run/ovn:shared`, localtime, kolla_logs (`roles/ovn-controller/defaults/main.yml:22-26`); not privileged |
| ovn-northd | `ovn_northd` | ovn-northd | true | `environment` `OVN_NB_DB`, `OVN_SB_DB` (the SB cluster, not a relay) (`roles/ovn-db/defaults/main.yml:7-9`, since 2025.1); config, localtime, **`/run/ovn:/run/ovn:shared` (since 2026.1)**, logs (70-74) |
| ovn-nb-db | `ovn_nb_db` | ovn-nb-db | true | `environment` `OVN_NB_DB` (17-18); named volume **`ovn_nb_db:/var/lib/openvswitch/ovn-nb/`**, `/run/ovn` shared (75-80) |
| ovn-sb-db | `ovn_sb_db` | ovn-sb-db | true | `environment` `OVN_SB_DB` (26-27); named volume **`ovn_sb_db:/var/lib/openvswitch/ovn-sb/`**, `/run/ovn` shared (81-86) |
| ovn-sb-db-relay (since 2025.1) | `ovn_sb_db_relay_<n>`, n = 1 … `ovn_sb_db_relay_count` | ovn-sb-db-relay | `enable_ovn_sb_db_relay` | `iterate: true`, `environment` `RELAY_ID` (31-41); config dir `/etc/kolla/ovn-sb-db-relay-<n>/`, localtime, `/run/ovn` shared, logs, no data volume (87-91) |

**Since 2026.1:** every OVN container shares the host's `/run/ovn` (`roles/ovn-db/defaults/main.yml:72`, `:77`,
`:82`, `:86`, `roles/ovn-controller/defaults/main.yml:25`), and none mounts `/etc/timezone`. **Changed in 2026.2:**
the config steps no longer create `/run/ovn` on the host (2026.1 created it with mode `0770` and the config owner);
with Podman, `kolla_container` creates a missing bind-mount source with `os.makedirs` and default permissions
(`ansible/module_utils/kolla_podman_worker.py:606`, `:756-767`); with Docker the engine creates it. Whether a
directory with other permissions matters to the OVN processes is [NOT AVAILABLE]. `/etc/localtime` is not mounted
either and `TZ` is added, so the first 2026.2 run recreates every OVN container
([F35](../findings.md#f35)), as the image change of the upgrade does anyway. The Podman list of `/run` sub-mounts given to `kolla_toolbox` does not
include `/run/ovn` (`group_vars/all/common.yml:81-86`).

- `ovn_remote_probe_interval: "60000"` (`roles/ovn-controller/defaults/main.yml:36`), `ovn_openflow_probe_interval: "60"`
  (38), `ovn_monitor_all: "false"` (40), `ovn_db_inactivity_probe: "60000"` (`roles/ovn-db/defaults/main.yml:103`),
  `ovn_leader_election_pause: 5` (142); **since 2026.1** `ovn_northd_cmdline_extras: ""` (145), appended to the
  `ovn-northd` command (`roles/ovn-db/templates/ovn-northd.json.j2:2`).
- **Relay sizing (since 2025.1).** `ovn_sb_db_relay_count` = ceil(number of `ovn-controller` hosts /
  `ovn_sb_db_relay_compute_per_relay` (50)); relay `n` listens on `ovn_sb_db_relay_port_prefix` × 10 + n, i.e.
  16641, 16642, … (`group_vars/all/ovn.yml:8-10`; `roles/ovn-db/tasks/config-relay.yml:27`). Each relay connects to the
  SB cluster with an active probe of twice `ovn_db_inactivity_probe` (`roles/ovn-db/defaults/main.yml:106-110`,
  `roles/ovn-db/templates/ovsdb-relay.json.j2:1-18`).
- **Relay choice per client (since 2025.1).** Every host picks one relay number with
  `range(1, count + 1) | random(seed=inventory_hostname)`, and `ovn_sb_connection` becomes the list of all
  `ovn-sb-db-relay` hosts on that one port when relays are on (`group_vars/all/ovn.yml:11-25`).

### 5.3 Task flow

- Both roles: `main.yml:2-3`: `include_tasks "{{ kolla_action }}.yml"`; `reconfigure.yml` and `upgrade.yml` import
  `deploy.yml`.
- **ovn-controller deploy** = `config.yml` → `check-containers.yml` → **`setup-ovs.yml`** → `meta: flush_handlers`
  (`roles/ovn-controller/tasks/deploy.yml:2-12`).
- **ovn-db deploy** = `lookup_cluster.yml` (on NB/SB hosts) → `bootstrap-initial.yml` (hosts without a DB volume) →
  `config.yml` → `check-containers.yml` → `meta: flush_handlers` → `bootstrap-db.yml` (hosts in both `ovn-nb-db` and
  `ovn-sb-db`) (`roles/ovn-db/tasks/deploy.yml:2-27`).
- **Since 2025.1:** both `check-containers.yml` import `service-check-containers`
  (`roles/ovn-db/tasks/check-containers.yml:2-4`); the relays, marked `iterate`, go through
  `roles/service-check-containers/tasks/iterated.yml:2-48`, which compares `ovn_sb_db_relay_<n>` for each n, stores the
  changed ones and notifies `Restart ovn-sb-db-relay container` once if any changed.
- **deploy-containers** = check-containers only (no setup-ovs, no cluster lookup or bootstrap, no explicit flush).
- **pull**/**stop** use the generic roles (`stop.yml` uses `ovn_controller_services` / `ovn_db_services`).
- **precheck**: ovn-db = free-port checks for 6641/6642 only (`roles/ovn-db/tasks/precheck.yml:2-33`); none for the
  relay ports; ovn-controller = empty. There is **no `service-precheck` group validation** in either role.
- **check** = **since 2025.1:** `service-check` in both roles (`roles/ovn-controller/tasks/check.yml:2-4`,
  `roles/ovn-db/tasks/check.yml:2-4`). **config** = config.yml.

**`setup-ovs.yml` runs on every deploy, reconfigure and upgrade of `ovn-controller`.** **Still holds in 2026.2:** each
task runs an Ansible module inside the `kolla_toolbox` container (`kolla_toolbox` with `module_name:
openvswitch_bridge` / `openvswitch_db`, with `container_engine`), whose result, `changed` included, is the inner
module's. **Since 2026.1:** the module now runs the inner module through `ansible-runner` in the container and
parses its result from the runner events (`library/kolla_toolbox.py:371-435`, `:328-369`); it needs the 2026.1
`kolla_toolbox` image ([F23](../findings.md#f23)). These tasks notify nothing. The second task runs only on
`ovn-controller` hosts (61):

| task (lines) | hosts | effect |
|---|---|---|
| Create br-int bridge (2-11) | ovn-controller | `openvswitch_bridge` `br-int`, `fail_mode: secure` |
| Configure OVN in OVSDB (13-61), one loop item per key of `Open_vSwitch . external_ids` | ovn-controller | `ovn-encap-ip=<tunnel_interface_address>`, `ovn-encap-type=geneve`, `ovn-remote=<ovn_sb_connection>` (**a relay by default since 2025.1**), `ovn-remote-probe-interval`, `ovn-openflow-probe-interval`, `ovn-monitor-all` (48-53) |
| — `ovn-bridge-mappings` (54-56) | set on `ovn-controller-network`, or everywhere if `computes_need_external_bridge` (`group_vars/all/neutron.yml:43-48`); **removed** elsewhere | `<physnet>:<bridge>,…`; **since 2025.1:** the physnet names come from `neutron_physical_networks` (`group_vars/all/neutron.yml:34`, default `physnet1`, `physnet2`, … as before) (16) |
| — `ovn-chassis-mac-mappings` (57-59) | set on `ovn-controller-compute`, removed elsewhere | `<physnet>:<random_mac seeded by host+bridge>` (18-24; rewritten in 2026.1 with the same seed) |
| — `ovn-cms-options` (60) | set on `ovn-controller-network`, **removed** elsewhere | `enable-chassis-as-gw`, plus `,availability-zones=…` when `neutron_ovn_availability_zones` is set (25-34). **Since 2025.1:** the zones are joined with `:` instead of `,` (30). This **overwrites** the whole value. |

### 5.4 Config files

`config.json` per service (`roles/ovn-controller/tasks/config.yml:12-18`, `roles/ovn-db/tasks/config.yml:13-20`).
**Since 2025.1:** no config task notifies. The NB, SB, northd and controller `config.json` files have a `command`
and no `config_files`; **since 2026.2** they declare `/var/log/kolla` and `/var/log/kolla/openvswitch` in
`directories`, the service's log file in `files`, and a `0664` `permissions` entry on `*.log` instead of the recursive
`root:root` chown of 2026.1
(`roles/ovn-db/templates/ovn-nb-db.json.j2:1-29`, `roles/ovn-controller/templates/ovn-controller.json.j2:1-29`).
**Since 2025.1:** each relay gets `/etc/kolla/ovn-sb-db-relay-<n>/config.json` and `ovsdb-relay.json`
(`roles/ovn-db/tasks/config.yml:22-25`, `roles/ovn-db/tasks/config-relay.yml:2-32`); the relay's `config.json` copies
`ovsdb-relay.json` to `/etc/ovn/ovsdb-relay.json` (`roles/ovn-db/templates/ovn-sb-db-relay.json.j2:2-10`). The relay
tasks have no host check of their own: they run on every host of the `ovn-db` play. Apart from the relay file, the
entire configuration is on the command line:
- **ovn-nb-db and ovn-sb-db** (`roles/ovn-db/templates/ovn-nb-db.json.j2:2`, `ovn-sb-db.json.j2:2`), commands from
  `ovn_nb_command`/`ovn_sb_command` (`roles/ovn-db/defaults/main.yml:113-128`):
  - `/usr/share/ovn/scripts/ovn-ctl run_nb_ovsdb --db-nb-cluster-local-addr=<api ip> <bootstrap args> …`.
    **Since 2026.1:** the `--db-nb-addr` / `--db-sb-addr` options are gone from both commands, so the command,
    and with it the container's `config.json`, changes at the first 2026.1 run. What `ovn-ctl` then uses as the
    address: **to be confirmed by the community**.
  - The bootstrap args are set only by `bootstrap-initial.yml` (section 5.6). For a new cluster, every host except
    `groups['ovn-nb-db'][0]` gets `--db-nb-cluster-remote-addr=<api ip of groups['ovn-nb-db'][0]>`
    (`roles/ovn-db/tasks/bootstrap-initial.yml:5-17`); a member re-created on an existing cluster points at the
    current leader (65-77).
  - The client listener is set after the flush by `ovn-nbctl … set-connection ptcp:<6641>:0.0.0.0`
    (SB: `ovn-sbctl … ptcp:<6642>:0.0.0.0`) on the cluster leader (`roles/ovn-db/tasks/bootstrap-db.yml:21-36,47-62`).
    Plaintext TCP, no SSL, on all IPv4 addresses. Each `set-connection` is retried up to 3 times, 5 s apart (32-34,
    57-59); **since 2025.1:** it now talks to the local socket explicitly (`--db unix:/var/run/ovn/ovnnb_db.sock`,
    28; SB 53).
- **ovn-sb-db-relay (since 2025.1)** (`roles/ovn-db/defaults/main.yml:129-136`): `ovn-ctl run_sb_relay_ovsdb` with the
  relay config file (111-112). **Since 2026.1:** the Debian special case (remote and listener on the command
  line, for Debian's older OVS) is gone; every distribution uses the config file.
- **ovn-northd** (`roles/ovn-db/templates/ovn-northd.json.j2:2`):
  `--ovnnb-db={{ ovn_nb_connection }} --ovnsb-db={{ ovn_sb_connection_no_relay }}`, plus, since 2026.1,
  `ovn_northd_cmdline_extras` when set.
  - Those are lists of all DB hosts (`group_vars/all/ovn.yml:13-16,18-21`); northd never uses a relay.
- **ovn-controller** (`roles/ovn-controller/templates/ovn-controller.json.j2:2`):
  `ovn-controller … tcp:127.0.0.1:{{ ovsdb_port }}`, i.e. the local OVSDB on 6640 (`group_vars/all/openvswitch.yml:14`). The SB
  remote comes from `external_ids:ovn-remote` set by setup-ovs.

### 5.5 Handlers (`ansible/roles/ovn/handlers/main.yml`), in definition order

`roles/ovn-db/handlers/main.yml` and `roles/ovn-controller/handlers/main.yml`. **Since 2025.1:** there is a relay
handler, the DB handlers pass the `environment`, and none has a `when: kolla_action != "config"` guard.

1. `Restart ovn-nb-db container` (ovn-db 2-14): `recreate_or_restart_container`.
2. `Restart ovn-sb-db container` (ovn-db 16-28).
3. **Since 2025.1:** `Restart ovn-sb-db-relay container` (ovn-db 30-46): loops over the changed relay numbers only.
4. `Restart ovn-northd container` (ovn-db 48-60).
5. `Restart ovn-controller container` (ovn-controller 2-13), in its own play.

There are no `Wait for ovn-nb-db` / `Wait for ovn-sb-db` handlers. The `wait_for api_interface_address:6641/6642`
(timeout 60, `until success retries 10 delay 6`) and, since 2025.1, one wait per relay port run as tasks at the end
of `bootstrap-db.yml` (64-100), after the flush, on hosts in both DB groups.

There is no `run_once`, `serial` or rolling logic.
- **All NB members restart in the same step, then all SB members, then the changed relays, then all northd.**
- The waits check only that the local TCP port is open. They do not check RAFT membership or leadership.

### 5.6 Bootstrap / registration

- No Keystone, MariaDB or RabbitMQ registration.
- **Cluster lookup** (`roles/ovn-db/tasks/lookup_cluster.yml`), on every deploy, reconfigure and upgrade: groups hosts
  by whether their `ovn_nb_db`/`ovn_sb_db` volume exists (2-20; **since 2025.1:** through
  `kolla_container_facts` with `action: get_volumes`); on hosts that have it, fails the play (`any_errors_fatal`, 31,
  82) when not every `ovn-nb-db`/`ovn-sb-db` host is in the current batch (34-44, 85-95), probes the port, asks each
  live member whether it is leader, and fails if the cluster exists with followers but no leader (46-79, 97-130).
- **Cluster creation and member bootstrap** (`roles/ovn-db/tasks/bootstrap-initial.yml`), only on hosts without a
  volume: on an existing cluster, an old member with the same IP is removed with `cluster/kick` on the leader
  (19-63); the bootstrap args are set (5-17, 65-77); config, check-containers and a flush start the containers
  (79-86); `bootstrap-db.yml` runs (88-89); the args are unset (91-94). The block is `any_errors_fatal` (3); the
  kick tasks delegate to the leader only when a leader group exists (2026.1).
- **`bootstrap-db.yml`** (`roles/ovn-db/tasks/deploy.yml:23-27`): when a cluster existed, a pause of
  `ovn_leader_election_pause` seconds (7-10); then `set-connection` on the NB and SB leaders (12-62), with
  `changed_when: true` (25, 51, explicit in 2026.2), so it reports *changed* on every run on the leader; then the port
  waits (64-100).
- **Chassis registration** (`setup-ovs.yml`) **re-runs on every deploy, reconfigure and upgrade** of `ovn-controller`.

### 5.7 Dependencies

- **openvswitch role.** setup-ovs does not exec into `openvswitch_vswitchd`; it needs the `kolla_toolbox` container
  (from the `kolla_toolbox` play, `site.yml:98-111`) and an OVSDB on the host's `/run/openvswitch`. `kolla_toolbox` mounts `/run/:/run/:shared`
  with Docker, and `/run/` without `:shared` plus the `run_default_volumes_podman` sub-mounts
  (`/run/openvswitch:/run/openvswitch:shared` among them) with Podman (`roles/kolla_toolbox/defaults/main.yml:13,28`;
  `group_vars/all/common.yml:81-88`). `ovn_controller` itself connects to the local OVSDB on TCP 6640, which
  `ovsdb-server` listens on (**since 2025.1:** set in the container command,
  `ansible/roles/openvswitch/templates/openvswitch-db-server.json.j2:2`).
- **neutron and Octavia.** `ml2_conf.ini.j2:39-40` (neutron-server) and Octavia's `octavia.conf.j2:32-33` use
  `ovn_nb_connection` and `ovn_sb_connection_no_relay`; `ovn_agent.ini.j2:2-3` and
  `neutron_ovn_metadata_agent.ini.j2:17-18` use `ovn_sb_connection`, i.e. a relay (paths under `ansible/roles/neutron/templates/`
  and `ansible/roles/octavia/templates/`).
  - Adding or removing a DB host therefore also needs a neutron reconfigure, and it changes the ovn-northd command
    line (restart on all northd hosts), the relay configuration and `ovn-remote` on every chassis.
  - **Since 2025.1:** adding the 51st `ovn-controller` host raises `ovn_sb_db_relay_count` to 2
    (`group_vars/all/ovn.yml:8`), which creates a second relay and changes the seeded relay choice, and so
    `ovn-remote`, of part of the existing chassis and agents. What the chassis do when `ovn-remote` changes is NOT
    AVAILABLE, to be confirmed by the community.
- **Shared variables.** `neutron_bridge_name` and `neutron_physical_networks` (`group_vars/all/neutron.yml:33-34`),
  `tunnel_interface_address` (`group_vars/all/openvswitch.yml:11`), `computes_need_external_bridge`
  (`group_vars/all/neutron.yml:43`), `neutron_ovn_availability_zones` (`group_vars/all/neutron.yml:62`).

### 5.8 Operationally notable

- **(A) The whole DB cluster restarts at once.** Any change to `ovn-nb-db`/`ovn-sb-db` restarts every member at once
  under serial 0 (`roles/ovn-db/handlers/main.yml:2-28`). That covers the command line (the IP or the bootstrap args),
  an image change on upgrade and, **in 2026.1**, the volume list (`/run/ovn` added, `/etc/timezone` gone) and the
  NB/SB command line (`--db-*-addr` removed), which `compare_container` compares
  (`roles/service-check-containers/tasks/main.yml:19`): on the first 2026.1 run, every NB, SB, relay and northd
  container is expected to restart. [NOT AVAILABLE] that it does on a real cloud; to be confirmed by the community.
  - NOT AVAILABLE: whether RAFT loses quorum, how the neutron-server OVN driver, the relays and ovn-northd reconnect,
    and whether the data plane keeps its installed flows while the SB is unreachable.
  - `deploy -e kolla_serial=N` (or a `--limit`) is not a mitigation on an existing cluster: when the batch holds a DB
    host that has its volume but not every `ovn-nb-db` (or `ovn-sb-db`) host, `lookup_cluster.yml` fails the play
    (`roles/ovn-db/tasks/lookup_cluster.yml:34-44,85-95`); `reconfigure` and `upgrade` cannot be batched at all
    ([F19](../findings.md#f19)).
- **(B) Whether the seed host is a single point of failure for re-deploys is NOT AVAILABLE.**
  - The first host is the seed only for a new cluster (no member has a volume and no leader is found,
    `roles/ovn-db/tasks/bootstrap-initial.yml:5-17`). A member whose volume was lost is re-bootstrapped against the
    current leader, after its old entry is kicked (39-77). There is still no code for backups (grep: no
    `ovsdb-client backup` in `ansible/roles`).
  - NOT AVAILABLE: what happens when every volume is lost, or when no live member reports itself leader (the play
    then fails, `roles/ovn-db/tasks/lookup_cluster.yml:75-79,126-130`).
- **(C) ovn-controller restarts.** They happen on image or container-parameter change (upgrade, `deploy-containers`),
  on the one-time volume-list change of 2026.1 (`/run/ovn`), or when its `config.json` command changes, and hit **all computes and network
  nodes in parallel**. **Since 2025.1:** a command-line change written by `genconfig` is now detected by the next
  compare, because `kolla_set_configs --check` compares the `command` of `config.json` with the running one (kolla
  `kolla/docker/base/set_configs.py:669-675`, `:678`); in 2024.1 it was never applied until the container restarted for
  another reason ([Kolla images
  §3](../../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).
  - NOT AVAILABLE: whether this OVN release clears and re-installs OpenFlow flows on restart, and so whether there is
    a short data-plane interruption per chassis, plus north-south traffic loss when all gateway chassis (network nodes)
    restart together.
  - NOT AVAILABLE: whether there is also an SB reconnect storm whose size scales with the number of computes; the
    relays (one per 50 chassis) are meant to absorb it, which is also NOT AVAILABLE from the code.
- **(D) Bootstrap cost scales with computes.** Each ovn-controller host runs 2 tasks, i.e. 10 `kolla_toolbox` module
  invocations (1 bridge + 9 `external_ids` keys, `roles/ovn-controller/tasks/setup-ovs.yml:2-61`), on every deploy,
  reconfigure and upgrade. **Since 2026.1:** each invocation is an `ansible-runner` run inside the `kolla_toolbox`
  container, i.e. five `exec_run` calls and one `put_archive` (`library/kolla_toolbox.py:306,323-326,339,385,408,429`),
  so 50 container exec calls per chassis for setup-ovs alone.
  - NOT AVAILABLE: whether the `openvswitch_db`/`openvswitch_bridge` modules report changed on an unchanged host, and
    whether a changed `ovn_sb_connection` makes every chassis reconnect.
- **(E) Gateway options are clobbered.**
  - `ovn-cms-options` is *overwritten* on network nodes with `enable-chassis-as-gw` (plus `availability-zones=` from
    `neutron_ovn_availability_zones`) and *removed* on every other ovn-controller host, on every run
    (`roles/ovn-controller/tasks/setup-ovs.yml:25-34,60`).
  - Any manual `ovn-cms-options` value, such as availability-zone hints, is overwritten or removed on every
    deploy/reconfigure (the code above); zones belong in `neutron_ovn_availability_zones`. The impact of losing a
    manual value is NOT AVAILABLE.
  - **Since 2025.1:** with more than one zone, the value changes from `a,b` to `a:b` on the first 2026.1 run
    (30). How Neutron reads the new value is NOT AVAILABLE, to be confirmed by the community.
  - Bridge mappings are removed (`state: absent`) on hosts that are neither network nodes nor covered by
    `computes_need_external_bridge` (54-56).
- **(F) Security.** NB and SB clients and the relays connect over plain TCP (`ovn_nb_connection`,
  `ovn_sb_connection_no_relay` and `ovn_sb_connection_relay` use `tcp:`, `group_vars/all/ovn.yml:13-25`), the DB
  listener is `ptcp:<port>:0.0.0.0` (`roles/ovn-db/tasks/bootstrap-db.yml:31,57`), and a relay listens on
  `ptcp:<port>:<api address>` (`roles/ovn-db/templates/ovsdb-relay.json.j2:3`).
- **(G) OVN + DPDK cannot work in this release (inference from code):**
  - With `enable_ovs_dpdk` the openvswitch play is skipped (`site.yml:630`, `:637`).
  - ovs-dpdk containers are only enabled when `neutron_plugin_agent in ['openvswitch']`
    (`ansible/roles/ovs-dpdk/defaults/main.yml:10,24`), and OVN requires `neutron_plugin_agent == 'ovn'`
    (`group_vars/all/ovn.yml:2`).
  - So with OVN and `enable_ovs_dpdk`, Kolla-Ansible deploys no Open vSwitch container at all, while setup-ovs and
    `ovn_controller` need an OVSDB (5.7). Whether OVN works with an OVSDB provided outside Kolla-Ansible is NOT
    AVAILABLE.
- **(H) Missing inventory groups are not caught.** There is no group validation precheck in either role. An old
  inventory without the `ovn-*` groups only surfaces as Jinja errors on `groups['ovn-…']`. **Since 2025.1:** an
  inventory carried over from 2024.1 has no `ovn-sb-db-relay` group (an inventory updated for 2025.1 has it), while `enable_ovn_sb_db_relay` is on by default;
  what the first run then does is NOT AVAILABLE from the code beyond those Jinja lookups.
- **(I) Upgrade order, since 2025.1.** The `ovn-controller` play (`site.yml:652`) runs before the `ovn-db` play
  (`site.yml:665`). On the first 2026.1 run, setup-ovs sets `ovn-remote` to a relay on every chassis before the
  `ovn-db` play has created the relays. How long the chassis stay without a Southbound connection, and what that does
  to the data plane, is NOT AVAILABLE, to be confirmed by the community. Setting `enable_ovn_sb_db_relay: no` for
  the upgrade run keeps the 2024.1 connection.

---

## 6. `ovs-dpdk` role

### 6.1 Play

`site.yml:639-650`: hosts `openvswitch` ∩ `enable_openvswitch_True_enable_ovs_dpdk_True`, `serial: kolla_serial`,
`max_fail_percentage` (645-648), role tag `ovs-dpdk`.
- `enable_ovs_dpdk: "no"` (`group_vars/all/openvswitch.yml:3`).
- The openvswitch play is mutually exclusive with it (`site.yml:626-637`).
- Default `openvswitch` group = network, compute, manila-share (`inventory/multinode:95-98`).
- No `meta/` directory (no `common` dependency).

### 6.2 `ovsdpdk_services` (`ansible/roles/ovs-dpdk/defaults/main.yml:6-35`)

Unchanged since 2023.1, except the image names, built from `docker_image_url` in 2026.1 (67, 71), and the volumes,
which no longer mount `/etc/timezone` (2026.1).

| key | container | mapping | enabled | flags / volumes |
|---|---|---|---|---|
| ovsdpdk-db | `ovsdpdk_db` | `host_in_groups`: compute, manila-share (if enabled), neutron-dhcp-agent, -l3-agent, -metadata-agent (11-18) | `neutron_plugin_agent in ['openvswitch']` | `/run/openvswitch:shared`, named volume `ovsdpdk_db:/var/lib/openvswitch/` (77-82) |
| ovsdpdk-vswitchd | `ovsdpdk_vswitchd` | same expression (26-33) | same | **privileged: True**; **`/lib/modules:ro`, `/run/openvswitch:shared`, `/dev:/dev:shared`** (83-89) |

- Container commands: `start-ovsdb-server 127.0.0.1` and `ovs-vswitchd unix:/run/openvswitch/db.sock … --mlockall`
  (`roles/ovs-dpdk/templates/*.json.j2`).
- `neutron_bridge_name` is set in `group_vars/all/neutron.yml:33`: `br_dpdk` when `enable_ovs_dpdk` (else `br-ex`, or
  `br-dvs` for vmware_dvs); the role has no default of its own.
- **Since 2025.1, mappings:** `ovs_bridge_mappings` takes the physical network names from `neutron_physical_networks` (`group_vars/all/neutron.yml:34`, default `physnet1`, `physnet2`, … as before), and `ovs_port_mappings` is built with `zip` instead of an index loop; for the default values the result is the same (41, 43).
- **`ovs_cidr_mappings`, since 2026.1** (48-50): the 2025.1 single-brace bug is fixed; with several bridges the
  first bridge name is now rendered.
- **Since 2026.1, a stray quote in `tunnel_interface_network`** (44-46): the value became a folded block scalar but
  kept the closing `"` of the old quoted string, so the rendered text ends with `"`; `tunnel_interface_cidr` applies
  `ansible.utils.ipaddr('prefix')` to it (47). What that filter returns for such a string, and so the cidr written into
  a newly generated `ovs-dpdkctl.conf`, is NOT AVAILABLE; to be confirmed by the community. An existing conf file is
  never regenerated (below).

### 6.3 Task flow

- **deploy** = `config.yml` → `check-containers.yml` → `meta: flush_handlers` (`roles/ovs-dpdk/tasks/deploy.yml:2-9`).
- **reconfigure** and **upgrade** = deploy.
- **deploy-containers** = check-containers.
- **precheck** = service-precheck (`roles/ovs-dpdk/tasks/precheck.yml:2-7`).
- **check** = **since 2025.1:** `service-check` (`roles/ovs-dpdk/tasks/check.yml:2-4`).
- **Since 2025.1:** `check-containers.yml` imports `service-check-containers` (`roles/ovs-dpdk/tasks/check-containers.yml:2-4`), which notifies the restart handler of a changed container only.
- **config (genconfig)** = **config.yml**. This *includes host-mutating NIC binding* (see below).
- **pull.** Works: `roles/ovs-dpdk/vars/main.yml:4` sets `kolla_role_name: "ovsdpdk"`, and `service-images-pull`
  looks up `(kolla_role_name | default(project_name)) + '_services'`, i.e. `ovsdpdk_services`
  (`ansible/roles/service-images-pull/tasks/main.yml:2,14`).
- **stop** = service-stop with `ovsdpdk_services` (works).

`config.yml` key tasks (all of them run on deploy, reconfigure, upgrade **and genconfig**):
- **Config dirs and config.json** (2-18), gated by `select_services_enabled_and_mapped_to_host`; **since 2025.1:** the `config.json` copy no longer notifies.
- **"Copying ovs-dpdkctl tool"** (20-25). `copy src: ovs-dpdkctl.sh` (`roles/ovs-dpdk/files/ovs-dpdkctl.sh`), with
  `become` and **no `when`**.
- **"Install ovs-dpdkctl service and config"** (27-39). `command: ovs-dpdkctl.sh install`, which always reports
  changed (`changed_when: true`, explicit in 2026.2) and has no `when`. Inside `roles/ovs-dpdk/files/ovs-dpdkctl.sh` (`install`, 350-367):
  - `gen_config` runs **only if the conf file does not exist** (351-353). Later changes to bridge, port or cidr mappings
    in globals are **silently ignored**.
  - `modprobe` of the DPDK driver when it is not loaded, and persistence in `/etc/modules-load.d` or `/etc/modules`
    (`configure_kernel_modules`, 330-338).
  - Install and enable the `ovs-dpdkctl` systemd unit when its file is absent (355-357; `install_service`, 270-318),
    then `systemctl start ovs-dpdkctl` (362).
  - Rewrite the ifcfg or interfaces file for the bridge every run, and on RedHat start `ovs-dpdk-bridge`
    (`ovs-dpdkctl.sh:218-258,363-366`).
- **"Binds the interface to the target driver specified in the config"** (41-53), also `changed_when: true`. `ovs-dpdkctl.sh bind_nics` unbinds and rebinds the NICs listed in `port_mappings` when their current driver
  differs (`roles/ovs-dpdk/files/ovs-dpdkctl.sh:116-127`).
  - **This runs even under `kolla-ansible genconfig`.**
- **Since 2024.1, DPDK allow-list flag:** a generated configuration now lists the DPDK NICs with `-a <pci>`
  instead of `-w <pci>` (`ovs-dpdkctl.sh:45-56`); the value is stored in the conf file when it is generated (97) and
  read by `init` into `other_config:dpdk-extra` (171). Because the conf file is never regenerated, a host whose `ovs-dpdkctl.conf` was written by 2023.1 keeps `-w`. Whether the DPDK of the 2026.1 images accepts `-w` is NOT AVAILABLE. `ovs-dpdkctl.sh` is unchanged since 2024.1.

### 6.4 Config files

- `/etc/kolla/ovsdpdk-{db,vswitchd}/config.json`; a change is seen by the compare (the `command` check, kolla `kolla/docker/base/set_configs.py:669-675`).
- `/etc/kolla/ovsdpdk-db/ovs-dpdkctl.sh` and `/etc/kolla/ovsdpdk-db/ovs-dpdkctl.conf` (generated once).
- Systemd units `/etc/systemd/system/ovs-dpdkctl.service` and `ovs-dpdk-bridge.service`, plus the network ifcfg or
  interfaces file. These notify no handler.
- There are no custom-override paths.

### 6.5 Handlers (`ansible/roles/ovs-dpdk/handlers/main.yml`), in definition order

**Since 2025.1:** the two restart handlers lost their `when: kolla_action != "config"` guard; nothing else
changed.

1. `Restart ovsdpdk-db container` (2-20). It **notifies 6 handlers** (14-20): wait db, bridges indexed, **Restart
   vswitchd**, bridges named, `Wait for dpdk tunnel ip`, `OVS-DPDK gather facts`.
   - Since 2024.1 the notify is spelled `Wait for dpdk tunnel ip` (19), exactly the handler's name (84). ansible-core
     2.20 matches the name exactly (ansible-core 2.21.7 `lib/ansible/plugins/strategy/__init__.py:504-511`), so the
     notify reaches the handler, and no "handler not found" error is raised
     (`lib/ansible/plugins/strategy/__init__.py:650-659`; `lib/ansible/config/base.yml:1407-1414`; kolla-ansible ships
     no `ansible.cfg`).
2. `Waiting the ovs db service to be ready` (22-32). `<engine> exec ovsdpdk_db ovs-vsctl --no-wait show`, retries 30
   delay 2.
3. `Ensuring ovsdpdk bridges are properly setup indexed` (34-50). `ovs-dpdkctl.sh init`, only if
   `ovs_physical_port_policy == 'indexed'`.
4. `Restart ovsdpdk-vswitchd container` (52-64).
5. `Ensuring ovsdpdk bridges are properly setup named` (66-82). `init`, when the policy is `named` (the default,
   `roles/ovs-dpdk/defaults/main.yml:60`).
6. **`Wait for dpdk tunnel ip`** (84-88). `wait_for: host: <dpdk_tunnel_interface_address> timeout: 300 sleep: 5`, with
   **no port and no path**, and no `when`.
   - `wait_for` then just does `time.sleep(timeout)` (ansible-core 2.21.7 `lib/ansible/modules/wait_for.py:546-547`).
   - So **every `ovsdpdk-db` restart costs a fixed 300 s sleep**, on every DPDK host of the batch in parallel,
     before the play moves on (since 2024.1).
7. `OVS-DPDK gather facts` (90-98). `setup` re-gathers facts.

### 6.6 Bootstrap

OVS DB init (`ovs-dpdkctl.sh init`: `other_config:dpdk-*`, bridges, DPDK ports,
`roles/ovs-dpdk/files/ovs-dpdkctl.sh:164-216`) runs **only
from handlers**, i.e. when `ovsdpdk-db` restarts. It is not re-asserted on a plain reconfigure.

### 6.7 Dependencies

- neutron (openvswitch agent with `ovs_datapath: netdev`, `group_vars/all/openvswitch.yml:5`).
- Hugepages (`ovs_hugepage_mountpoint`, `roles/ovs-dpdk/defaults/main.yml:53`).
- `dpdk_tunnel_interface` (defaults to `neutron_external_interface`, `group_vars/all/openvswitch.yml:10`) and its address (12).
- `neutron_plugin_agent == 'openvswitch'`.

### 6.8 Operationally notable

- **Any `ovsdpdk-db` restart also restarts `ovs-vswitchd`.** That means an image change, config.json drift or, once,
  the volume-list change of the first 2026.1 run on Debian and Ubuntu hosts (no more `/etc/timezone`).
  - NOT AVAILABLE: whether this is a data-plane outage for all VMs on that host (vhost-user reconnect).
  - It happens **on all DPDK computes in parallel**, and is followed by the **300 s sleep** of 6.5.
- **NIC rebinding and unit installation run on every deploy, reconfigure, upgrade and genconfig.** They are idempotent
  only as long as the driver already matches.
- **Sticky configuration.** `ovs-dpdkctl.conf` is never regenerated, so mapping changes, and the new `-a` flag, require
  deleting it manually.

---

## 7. `service-cert-copy` role

### 7.1 How it is applied

- `import_role: service-cert-copy` from `<role>/tasks/copy-certs.yml` in 39 roles (aodh … watcher, plus `cron`,
  `fluentd`, `kolla_toolbox`, `loadbalancer`, `letsencrypt` and, since 2026.1, `prometheus-node-exporters`;
  `common`, `kuryr`, `telegraf`, `venus` and `zun` are gone).
- Usually the include is gated by `<role>_copy_certs`, e.g. `keystone_copy_certs` = `kolla_copy_ca_into_containers` or
  `keystone_enable_tls_backend` or `keystone_database_enable_tls_internal` (`ansible/roles/keystone/tasks/config.yml:38-41`,
  `ansible/roles/keystone/defaults/main.yml:314`).
- **loadbalancer gates on `loadbalancer_copy_certs`** (`roles/loadbalancer/tasks/config.yml:169-172`,
  `roles/loadbalancer/defaults/main.yml:195-203`), and imports the role with `project_name: mariadb`
  (`roles/loadbalancer/tasks/copy-certs.yml:73-78`), so its backend files are the `mariadb-*.pem` ones.
- memcached, ovn-controller, ovn-db and ovs-dpdk do **not** use it.

### 7.2 Tasks (`ansible/roles/service-cert-copy/tasks/main.yml`)

**Since 2025.1:** no task notifies, and the backend files follow a new gate. **Since 2026.1:** a service
marked `iterate` gets only the CA bundle, once per instance (`roles/service-cert-copy/tasks/main.yml:13-23`,
`roles/service-cert-copy/tasks/iterated.yml:2-10`). In 23.0.0 (as in 22.2.0) two services are marked `iterate`: the
OVN Southbound relays, whose role `ovn-db` does not import this one, and `nova-compute-ironic` when
`nova_multi_compute_ironic_config` is set (`roles/nova-cell/defaults/main.yml:75-76`), which nova-cell does import
(`roles/nova-cell/tasks/copy-certs.yml:2-6`); this corrects the 2026.1 sheet, which named the relays only.

| task (lines) | dest | when |
|---|---|---|
| Copy extra CA certs (2-11) | `/etc/kolla/<item.key>/ca-certificates` from `{{kolla_certificates_dir}}/ca/` | `kolla_copy_ca_into_containers` |
| Backend TLS cert (25-41) | `/etc/kolla/<item.key>/<project_name>-cert.pem`. first_found: `certificates/<host>/<project>-cert.pem` → `certificates/<host>-cert.pem` → `certificates/<project>-cert.pem` → `kolla_tls_backend_cert` | **new:** `kolla_copy_backend_tls_files` (`<role>_enable_tls_backend`, `roles/service-cert-copy/defaults/main.yml:4`) and the host is in `tls-backend` (38-40); the 2024.1 test on the service's haproxy entries and on `kolla_externally_managed_cert` is gone |
| Backend TLS key (43-59) | `…/<project_name>-key.pem` (mode 0600), with the same lookup order for `-key.pem` | same |

The loop is `with_dict: project_services | select_services_enabled_and_mapped_to_host`
(`kolla_ansible/filters.py:118-127`). The copied files reach a container only when its `config.json` lists them; the
compare then sees the change (section 1.3).

### 7.3 Notable

- **For the loadbalancer role, the loop includes `keepalived`** (and `proxysql`, and with Let's Encrypt
  `haproxy-ssh`, when enabled).
  - **Since 2025.1:** every `config.json` of the role now lists the CA bundle when `kolla_copy_ca_into_containers`
    is on (`roles/loadbalancer/templates/haproxy/haproxy.json.j2:44-48`,
    `roles/loadbalancer/templates/keepalived/keepalived.json.j2:15-21`, and the proxysql and haproxy-ssh files). A
    CA bundle change (e.g. a root CA rotation) is therefore detected for haproxy **and keepalived**, which gives the
    staged sequence of 1.5 with keepalived, i.e. backups first, then haproxy, proxysql and keepalived stopped on the
    VIP holder (`roles/loadbalancer/handlers/main.yml:36-49,156-177,212-224,286-307`), and, with Let's Encrypt,
    `Restart haproxy-ssh container` on every host at once (`:333-347`).
  - Whether that moves or flaps the VIP is NOT AVAILABLE.
  - The kolla image installs the bundle: keepalived starts through `kolla_start`, which runs `kolla_copy_cacerts` at
    every start. That script deletes the old `kolla-customca-*` entries and installs every file of the CA directory
    (kolla `kolla/docker/base/start.sh:16`, `kolla/docker/base/copy_cacerts.sh:6-27`;
    [Kolla images §2.4](../../concepts/kolla-images.md#24-kolla_copy_cacerts-and-kolla_httpd_setup)).
- **A CA or backend cert rotation restarts every container of every service using it** (whole fleet,
  per-play parallel), at the next run that reaches each role's compare.
- It is a pure file copy, with no expiry check.

---

## 8. `certificates.yml` playbook / `certificates` role

### 8.1 Play

`ansible/certificates.yml:1-12`:
- `import_playbook: gather-facts.yml` when `kolla_enable_tls_backend`, `rabbitmq_enable_tls` or
  `certificates_generate_libvirt` (2-7) (to obtain the API IPs of `tls-backend` hosts).
- Then `hosts: localhost`, `roles: [certificates]` (9-12).
- No serial, no tags, no `become`, no `max_fail_percentage`. It runs from `kolla-ansible certificates`
  (`kolla_ansible/cli/commands.py:202-213`).
- The docs call it a "private test Certificate Authority" (`doc/source/admin/tls.rst:68-69`).

### 8.2 Flow (`ansible/roles/certificates/tasks/main.yml:2-9`)

In 2026.2 `roles/certificates/tasks/main.yml:2-12`: `generate-root.yml` → `generate.yml` → `generate-backend.yml`
(when `kolla_enable_tls_backend`, `rabbitmq_enable_tls` or `database_enable_tls_backend`, 6-9) →
`generate-libvirt.yml` (when `certificates_generate_libvirt`, default `libvirt_tls`,
`roles/certificates/defaults/main.yml:9`).

**Since 2026.1:** the role no longer runs `openssl` commands guarded by `creates:` with generated `openssl-kolla*.cnf`
files (those templates are gone). Keys, CSRs and certificates are built by the `community.crypto` modules
`openssl_privatekey`, `openssl_csr` and `x509_certificate` (`provider: ownca` or self-signed), and the role's path
variables are renamed `certificates_<x>_dir` (`roles/certificates/defaults/main.yml:2-6`). The collection is pinned
below version 4 (`requirements-core.yml:12-14`).
- **Root CA** (`generate-root.yml`).
  - `root.key` RSA 4096 (14-19), a CSR with CN=KollaTestCA (21-33) and a self-signed `root.crt` valid **1024 days**
    (`selfsigned_not_after: "+1024d"`, 35-41).
  - The CA is copied to `{{kolla_certificates_dir}}/ca/root.crt` (43-47). That is the source that `service-cert-copy`
    distributes.
- **External and internal certs** (`generate.yml`).
  - Key, CSR and a certificate signed by the root CA, valid **365 days** (`ownca_not_after: "+365d"`, 41-50, 127-136).
  - They are assembled into `kolla_external_fqdn_cert` and `kolla_internal_fqdn_cert` (52-61, 138-147).
  - The internal cert is a copy of the external one when both TLS flags are on and the VIPs are the same (87-97).
  - **Since 2025.1:** the blocks follow `letsencrypt_managed_certs` (16, 59, 94, 101, 145), and the key pair is also
    generated for database internal TLS, copied to `proxysql-ca.pem`, `proxysql-cert.pem` and `proxysql-key.pem`
    (63-85, 149-164).
  - SAN: `IP:<VIP>`, plus `DNS:<FQDN>` when the FQDN differs from the VIP (`generate.yml:27-39`; internal 113-125).
- **Backend cert** (`generate-backend.yml`).
  - One shared cert (**500 days**, 31-40) whose SANs are the API IPs of **all `tls-backend` hosts** (15-29). The example
    inventory's `tls-backend` group is `control` and `network` (`ansible/inventory/multinode:42-44`).
  - Copied to `backend-cert.pem` and `backend-key.pem` (42-52), with `rabbitmq_enable_tls` to
    `rabbitmq-cert.pem`/`rabbitmq-key.pem` (54-66) and, with `database_enable_tls_backend`, to
    `mariadb-cert.pem`/`mariadb-key.pem` (68-81).
- Global paths: `kolla_certificates_dir: "{{ node_config }}/certificates"` (`group_vars/all/haproxy.yml:13`, normally
  `/etc/kolla/certificates`).

### 8.3 Notable

- **Renewal now depends on the collection.** The 2025.1 role never re-issued a file that existed (`creates:`). In
  2026.1 no task has `creates:` or `force`; whether `x509_certificate` re-issues an expired certificate, or one whose
  CSR changed, is the behaviour of `community.crypto`, which is not in the sources read: **NOT AVAILABLE, to be
  confirmed by the community**. The same holds for **adding a `tls-backend` host**: the backend CSR's SAN list changes
  (`roles/certificates/tasks/generate-backend.yml:24-29`); whether the CSR and then the certificate are rewritten is
  NOT AVAILABLE.
  - NOT AVAILABLE as well: whether haproxy rejects a new backend whose IP is not in the SANs with
    `kolla_verify_tls_backend: true` (`group_vars/all/common.yml:354`).
- **First `kolla-ansible certificates` run of 2026.1 on a directory written by 2025.1.** The modules meet keys, CSRs
  and certificates that `openssl` commands wrote. Whether they keep them or regenerate them (a new root CA would change
  every certificate and every CA bundle, and so restart every container that lists them at the next compare, 7.3) is
  NOT AVAILABLE; to be confirmed by the community. A copy of `/etc/kolla/certificates` before that run keeps the way
  back.
- **The 2025.1 key-generation oddity is gone:** the backend key is written and read at the same path
  (`roles/certificates/tasks/generate-backend.yml:8-13`, `:23`).
- **Distribution needs a separate run.** Certs only reach containers through `kolla-ansible reconfigure -i <inventory>
  -t haproxy` (PEM files) or a per-service reconfigure (backend and CA). Each of those means a container restart
  (sections 1.4 and 7).

---

## 9. Cross-cutting summary: restart triggers and blast radius

**Since 2025.1:** every restart below happens only when a compare of that container reports a change (image,
container parameters, unit text, `config.json` command, or a file its `config.json` lists); no config task notifies.
**At the first 2026.1 run** every container of this sheet is expected to restart: new images, and on Debian and Ubuntu
hosts a volume list without `/etc/timezone`; the OVN containers also gain `/run/ovn` [CODE].

| Component | Restarted when | Hosts at once (default) | Blast radius |
|---|---|---|---|
| haproxy | `services.d`/haproxy.cfg/run.sh/PEM/CA/external-frontend-map/config.json change seen by a compare of the loadbalancer play (not under `-t <service>`, [F18](../findings.md#f18)), image change, any keepalived restart, container-definition change | all backups, then the VIP holder (all hosts at once if none holds the VIP) | all APIs plus database (ProxySQL) and other VIP traffic on the VIP holder while it restarts; VIP failover: NOT AVAILABLE |
| keepalived | keepalived.conf (inventory order!), config.json, checks, CA bundle, image change | all backups, then the VIP holder (stopped last) | VIP move or outage: NOT AVAILABLE |
| proxysql (on by default) | proxysql.yaml, users/rules files, PEM/CA, config.json, image change (ProxySQL 3 in 2026.1) | all backups, then the VIP holder | database traffic through the VIP holder while it restarts: NOT AVAILABLE |
| haproxy_ssh | its files, config.json, CA bundle, image change (only with Let's Encrypt) | all loadbalancer hosts | certificate push by the lego container while it restarts: NOT AVAILABLE |
| memcached | config.json command (IP, port, memory, limit), image | all memcached hosts | whether all caches are emptied and Horizon users logged out: NOT AVAILABLE |
| chrony | no chrony role in 2026.2 | n/a | n/a |
| ovn-nb/sb-db | command line (IPs, bootstrap args; `--db-*-addr` removed in 2026.1), volumes (`/run/ovn`), image | all DB hosts | NB/SB API down; quorum re-election: NOT AVAILABLE |
| ovn-sb-db-relay (since 2025.1) | relay config file or command, image | the changed relay numbers on all relay hosts | chassis and agents on that relay lose their SB connection: NOT AVAILABLE |
| ovn-northd | NB/SB host list, `ovn_northd_cmdline_extras`, volumes (`/run/ovn`), image | all northd hosts | logical-flow processing pause: NOT AVAILABLE |
| ovn-controller | image, drift, config.json command | **all computes and network nodes** | data-plane blip per chassis: NOT AVAILABLE |
| ovsdpdk-db → vswitchd | image, drift (db restart always notifies the vswitchd restart) | **all DPDK hosts** | VM data-plane outage: NOT AVAILABLE; followed by a fixed 300 s sleep (6.5) |

Things that run on **every** reconfigure, regardless of changes:
- loadbalancer config-host (sysctl role/modprobe) and the template set, plus 35 service includes and the second
  compare (`-t haproxy` or no tags).
- OVN setup-ovs (10 `kolla_toolbox` module calls per chassis, each an `ansible-runner` run in 2026.1), the OVN DB cluster lookup, the leader
  `set-connection` and the relay port waits.
- ovs-dpdk `install` + `bind_nics` (per DPDK host, **also on genconfig**).
- `compare_container` with an `<engine> exec kolla_set_configs --check` for every container on every host.

Things whose cost scales with the number of computes: ovn-controller config + setup-ovs, the number of OVN relays,
ovs-dpdk. The load balancer, memcached, the OVN DB and certificates scale only with control or loadbalancer hosts.
Chrony does not run on computes.

## Related

- [verification and errata for all sheets](index.md#verification-and-errata)
- [service index](../../components/index.md)
- [everything marked NOT AVAILABLE](../../troubleshooting/what-is-not-known.md)
