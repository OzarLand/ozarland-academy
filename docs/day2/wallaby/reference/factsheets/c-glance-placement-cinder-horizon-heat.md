---
title: Fact sheet C
description: "Fact sheet for Glance, Placement, Cinder, Horizon and Heat: per-role flow, bootstrap on reconfigure, dependencies and restart impact."
tags: [glance, placement, cinder, horizon, heat, reconfigure, one-shot]
---

# Fact sheet C

All paths are relative to the repo root (`$SRC`). Every claim comes from reading source code only: kolla-ansible at the
tag `wallaby-eol`, the kolla images repo, and, for Ansible semantics, the Ansible source (cited as ansible-base 2.10.17
`lib/ansible/...:N`; the kolla-toolbox image of Wallaby installs the `ansible==2.10.*` package, kolla
`docker/kolla-toolbox/Dockerfile.j2:79`. The modules it runs that moved to collections in Ansible 2.10, such as
`mysql_user`, `mysql_db` and the OpenStack `os_*` modules, are not in the ansible-base tree, so their behaviour is
[NOT AVAILABLE] unless the Kolla code settles it).
- **FACT** (the default, not written out): shown by the cited source lines.
- **NOT AVAILABLE**: the sources do not establish it, for example upstream OpenStack runtime behaviour, durations, or
  what a restart does to work in progress.

Behaviour inside the images (what `KOLLA_BOOTSTRAP`, `KOLLA_UPGRADE`, `KOLLA_OSM`, `GLANCE_DB_EXPAND` and similar
variables actually run) is defined in the separate `kolla` images repo. That repo is **not** in this checkout, but its
`wallaby-eol` tag was read separately (see [Kolla images](../../concepts/kolla-images.md)). A statement that cites a
kolla path, written as kolla `docker/...` (for example kolla `docker/glance/glance-api/extend_start.sh` or kolla
`docker/base/set_configs.py`), is read from that source like any other code claim. Image-side behaviour without such a
citation is NOT AVAILABLE.

---

## 0. Cross-cutting facts (apply to all five roles)

| Topic | Fact | Evidence |
|---|---|---|
| Task dispatch | Every role's `tasks/main.yml` is `- include_tasks: "{{ kolla_action }}.yml"`. | e.g. `ansible/roles/glance/tasks/main.yml:2` (identical in placement/cinder/horizon/heat) |
| `reconfigure` | `reconfigure.yml` is just `- import_tasks: deploy.yml` in **all five** roles, so reconfigure performs keystone registration, DB create/grant and **the bootstrap (db sync) container**, exactly as deploy does. | `ansible/roles/{glance,placement,cinder,horizon,heat}/tasks/reconfigure.yml:2` |
| `common` | No longer holds since Victoria: none of the five roles has a `meta/` directory. `common` is a play of its own tagged `common`, so `-t glance` (and the others) no longer runs it. | `ansible/site.yml:94-105` |
| Serial | Every play uses `serial: '{{ kolla_serial|default("0") }}'`. The CLI passes `kolla_serial=${ANSIBLE_SERIAL}` (default `0`) only for `upgrade` and `reconfigure`. | `ansible/site.yml:619,648,659,756,767`; `tools/kolla-ansible:245,454,463` |
| run_once + serial | Bootstrap, DB and keystone tasks are `run_once: True`. When `kolla_serial` > 0, Ansible runs the whole play once per batch and sends a `run_once` task only to the first host of the current batch, so `run_once` tasks run **once per batch**. So db sync and keystone registration repeat for each batch. This matters for glance rolling upgrade ([§1.8](#18-operational-notes)). | e.g. `ansible/roles/cinder/tasks/bootstrap_service.yml:19-20`; ansible-base 2.10.17 `lib/ansible/executor/playbook_executor.py:161-169`, `lib/ansible/plugins/strategy/linear.py:290,317-318` |
| Bootstrap container | `kolla_docker action=start_container, detach: False`. The module waits for exit and then removes the container (`remove_on_exit` defaults to True). Nothing guards it with "already bootstrapped", so it **runs on every deploy/reconfigure**. | `ansible/library/kolla_docker.py:913-953,945-947,1168` |
| Restart semantics | Handlers use `recreate_or_restart_container`. The stop timeout is `graceful_timeout`, default **10 s**, and no role here overrides it. Docker sends SIGTERM, then SIGKILL if the container is still running after 10 s. | `ansible/library/kolla_docker.py:889-911,1046-1048,1067-1077,1167`; `ansible/group_vars/all.yml:149` (comment: SIGTERM, then SIGKILL after the timeout) |
| Handler skip | All handlers have `when: kolla_action != "config"`, so `genconfig` never restarts anything. | e.g. `ansible/roles/cinder/handlers/main.yml:15-16` |
| Network | All containers run with `network_mode: host`, so the container hostname is the node hostname (this matters for cinder `host`). | `ansible/library/kolla_docker.py:810` |
| Empty volume strings | Volume lists contain `''` entries (timezone, dev-mode). `generate_volumes` skips empty entries, so the places that pass lists without `reject('equalto','')` (placement/cinder upgrade OSM, horizon) are harmless. | `ansible/library/kolla_docker.py:750-752` |
| Shared endpoints | `database_address: "{{ kolla_internal_fqdn }}"` (DB is reached through the VIP). `rpc_transport_url` / `notify_transport_url` enumerate **every** host in the rabbit groups. | `ansible/group_vars/all.yml:101,214,224` |
| memcached | Every service template (glance, placement, cinder, heat, horizon) enumerates **all** `groups['memcached']` hosts. Adding or removing a memcached or rabbitmq node therefore changes the config of all five services, and they restart on the next deploy/reconfigure. | e.g. `ansible/roles/heat/templates/heat.conf.j2:60,66` |
| Workers | `openstack_service_workers: "{{ [ansible_facts.processor_vcpus, 5]|min }}"`. The value is per host. | `ansible/group_vars/all.yml:563` |
| Sanity checks | `kolla_enable_sanity_checks: "no"`, so glance/cinder `check.yml` are no-ops by default. | `ansible/group_vars/all.yml:56,60-61` |
| HAProxy | Each role's `loadbalancer.yml` is applied from the **haproxy play** (`site.yml:119-360`), which only runs for `kolla_action in ['deploy','reconfigure','upgrade','config']`. | `ansible/site.yml:358-360` |
| TLS backend certs | `service-cert-copy` copies `<project>-cert.pem`/`-key.pem` into a service's config dir only when one of its haproxy entries has `tls_backend` true. It notifies the container restart. | `ansible/roles/service-cert-copy/tasks/main.yml:14-56` |
| Service-to-host mapping | `host_in_groups` (used only by glance) takes precedence over `group` in the filter `select_services_enabled_and_mapped_to_host`. That filter drives pull/stop/cert-copy. | `kolla_ansible/filters.py:42-66,82-91` |
| Ansible forks | No `ansible.cfg` ships in the repo, so "all hosts restart together" really means up to `forks` hosts at once (Ansible default 5): Ansible starts at most `min(forks, batch size)` workers and queues each host's task on a free one. The `forks` value in use depends on the operator's config (`ansible.cfg`, `ANSIBLE_FORKS` or `kolla-ansible --forks`) and is NOT AVAILABLE here. | `find . -name ansible.cfg` → none; `tools/kolla-ansible:329-330`; ansible-base 2.10.17 `lib/ansible/config/base.yml:644-650`, `lib/ansible/executor/task_queue_manager.py:256-257`, `lib/ansible/plugins/strategy/__init__.py:365,381-404` |

### site.yml order (relevant slice)

`common` play (94) → `haproxy` play (119) → … → **glance** (614) → ironic (625) → **cinder** (640) → **placement**
(654) → `import_playbook: nova.yml` (667) → … → **heat** (749) → **horizon** (762). Placement is therefore (re)deployed before
nova, and glance before cinder.

---

## 1. GLANCE

### 1.1 Play

```yaml
# ansible/site.yml:614-623
- name: Apply role glance
  gather_facts: false
  hosts:
    - glance-api
    - '&enable_glance_True'
  serial: '{{ kolla_serial|default("0") }}'
  roles:
    - { role: glance, tags: glance, when: enable_glance | bool }
```
- The LB include is at `ansible/site.yml:177-181` (tag `glance`, `when: enable_glance`).
- `enable_glance: "{{ enable_openstack_core | bool }}"` (`ansible/group_vars/all.yml:586`).

### 1.2 `glance_services` (`ansible/roles/glance/defaults/main.yml:2-66`)

| key | container | group / mapping | enabled | flags |
|---|---|---|---|---|
| glance-api | `glance_api` | `group: glance-api`, **`host_in_groups: inventory_hostname in glance_api_hosts`** (:6) | `true` | `privileged: enable_cinder and enable_cinder_backend_iscsi` (:10); `environment: glance_api_container_proxy`, which defaults to `container_proxy` (:9, :179). This is the only service in scope that receives http(s)_proxy. Volumes (:159-168): `glance_file_datadir_volume:/var/lib/glance/` (default named volume `glance`), and **`iscsi_info:/etc/iscsi` plus `/dev:/dev` when cinder iSCSI is enabled** (:167-168). Since Victoria: a healthcheck, `healthcheck_curl` on the API port (:13, :133-144). |
| glance-tls-proxy | `glance_tls_proxy` | same `host_in_groups` (:38) | `glance_enable_tls_backend` (= `kolla_enable_tls_backend`, `all.yml:919`) | HAProxy image (`...-haproxy`, :125-127). It listens on the API port of `api_interface_address` with TLS and forwards to glance-api on the loopback address, same port (`templates/glance-tls-proxy.cfg.j2:42-47`; glance-api `bind_host = 127.0.0.1` when TLS, `templates/glance-api.conf.j2:8-12`). Since Victoria: a `stats` listener on port 9293 (`templates/glance-tls-proxy.cfg.j2:33-40`, `group_vars/all.yml:323`), used by its healthcheck (:43, :145-156), and `timeout http-keep-alive 10s` (`templates/glance-tls-proxy.cfg.j2:24`). |

**Critical mapping rule:**
```yaml
# ansible/group_vars/all.yml:908,912-913,917
glance_backend_file: "{{ not (glance_backend_ceph | bool or glance_backend_swift | bool or glance_backend_vmware | bool) }}"
glance_backend_swift: "{{ enable_swift | bool }}"
glance_file_datadir_volume: "glance"
glance_api_hosts: "{{ [groups['glance-api']|first] if glance_backend_file | bool and glance_file_datadir_volume == 'glance' else groups['glance-api'] }}"
```
With the default file backend on a local named volume, glance-api runs **only on the first host of `glance-api`**.
HAProxy members are built from `glance_api_hosts` too (`defaults/main.yml:71-72`), so glance has **no HA**. A glance-api
restart is a full Image API outage. The docs confirm this: "By default when using file backend only one glance-api
container can be running" (`doc/source/reference/shared-services/glance-guide.rst:27`).

HAProxy: client and server timeouts are **6h** (`defaults/main.yml:112-113`). In TLS mode the HAProxy members always get
`ssl verify required ca-file ...` and **ignore `kolla_verify_tls_backend`** (`defaults/main.yml:72`). Other services
honour it in `haproxy-config/templates/haproxy_single_service_split.cfg.j2:83-89`.

### 1.3 Task flow per action

| action | flow |
|---|---|
| deploy / reconfigure | `deploy.yml`: `register.yml` → `config.yml` → `check-containers.yml` → (`clone.yml` if dev) → `bootstrap.yml` → `meta: flush_handlers` → `check.yml` (`tasks/deploy.yml:1-17`; `reconfigure.yml:2`) |
| upgrade | `upgrade.yml:1-6`: `rolling_upgrade.yml` if `glance_enable_rolling_upgrade` (default `no`, `all.yml:914`), else `legacy_upgrade.yml`. **No `register.yml`** in either path, so endpoints are not refreshed on upgrade. |
| legacy upgrade | `config.yml` → `check-containers.yml` → `bootstrap_service.yml` (db sync, new image) → flush (`tasks/legacy_upgrade.yml:1-9`). It does **not** stop glance-api first. The docs claim "This upgrade method will stop APIs during database schema migrations" (`glance-guide.rst:115`), but the code does not do that: the old glance-api keeps serving while the new-image bootstrap migrates the schema. |
| rolling upgrade | see [§1.8](#18-operational-notes) |
| deploy-containers | `check-containers.yml` only, then handlers (`tasks/deploy-containers.yml:2`) |
| pull | `service-images-pull`. Only hosts where `host_in_groups` is true pull (`roles/service-images-pull/tasks/main.yml:14`). |
| stop | `service-stop` with `glance_services` (`tasks/stop.yml:2-6`) |
| precheck | `service-precheck` (groups exist) plus a free-port check on 9292 when glance_api is not running (`tasks/precheck.yml:1-25`) |
| check | `check.yml`: create/delete a `glance_sanity_check` image, delegated to `groups['glance-api'][0]`, only if `kolla_enable_sanity_glance` (`tasks/check.yml:1-32`). This file **also runs at the end of every deploy/reconfigure** (`deploy.yml:17`). |
| config | `config.yml` only. Handlers are notified but skipped. |

### 1.4 Config files (`ansible/roles/glance/tasks/config.yml`)

| dest (under `/etc/kolla/`) | source / merge order | when | notifies |
|---|---|---|---|
| `glance-api/` and `glance-tls-proxy/` dirs | `file` | enabled and mapped (:2-13) | – |
| `glance-api/ceph.conf` | `template: {{node_custom_config}}/glance/ceph.conf` (a single file, no merge) | `glance_backend_ceph` (`config.yml:15-17`; `external_ceph.yml:2-10`) | Restart glance-api |
| `glance-api/<ceph_glance_keyring>` | `copy {{node_custom_config}}/glance/ceph.client.glance.keyring` | ceph (`external_ceph.yml:12-20`) | Restart glance-api |
| policy file | first found of `supported_policy_format_list` in `{{node_custom_config}}/glance/` (:19-36, :156-169) | if found | Restart glance-api |
| CA/TLS certs | `copy-certs.yml` → service-cert-copy (:38-40) | `kolla_copy_ca_into_containers or glance_enable_tls_backend` | Restart `<svc>` |
| `glance-tls-proxy/glance-cert-and-key.pem` | `assemble` of `glance-(cert|key).pem` (:42-54) | TLS proxy enabled | **no notify** (the cert copy notifies instead) |
| `<svc>/config.json` | `glance-api.json.j2`, `glance-tls-proxy.json.j2` (:56-67) | – | Restart `<svc>` |
| `glance-api/glance-api.conf` | merge: `templates/glance-api.conf.j2` → `global.conf` → `glance.conf` → `glance/glance-api.conf` → `glance/<host>/glance-api.conf` (:69-86) | – | Restart glance-api |
| `glance-api/glance-cache.conf` | merge: template → `glance-cache.conf` → `glance/glance-cache.conf` → `glance/<host>/glance-cache.conf` (:88-105). Note that **no `global.conf`** is in this merge. | `enable_glance_image_cache` | Restart glance-api |
| `glance-api/glance-swift.conf` | merge: template → `glance-swift.conf` → `glance/glance-swift.conf` → `glance/<host>/...` (:107-124) | `glance_backend_swift` | Restart glance-api |
| `glance-api/glance-image-import.conf` | Since Victoria: `copy` of `{{node_custom_config}}/glance/glance-image-import.conf`, no merge, no template (:126-139) | `glance_enable_interoperable_image_import` (default `no`, `all.yml:916`) | Restart glance-api |
| `glance-api/property-protections-rules.conf` | Since Victoria: `copy` of `{{node_custom_config}}/glance/property-protections-rules.conf` (:141-154); `glance-api.conf` then sets `property_protection_file` (`templates/glance-api.conf.j2:24-26`) | `glance_enable_property_protection` (default `no`, `all.yml:915`) | Restart glance-api |
| `glance-tls-proxy/glance-tls-proxy.cfg` | first_found: `glance/<host>/glance-tls-proxy.cfg` → `glance/glance-tls-proxy.cfg` → role template (:171-187) | TLS proxy | Restart glance-tls-proxy |

`glance-api.json.j2:53-64` has
`"permissions": [{"path": "/var/lib/glance", "owner": "glance:glance", "recurse": true}]`. `/var/lib/glance` is the
`glance_file_datadir_volume` mount (`defaults/main.yml:162`), which with the file backend is the **entire image store**
(`filesystem_store_datadir = /var/lib/glance/images/`, `templates/glance-api.conf.j2:76`). kolla_set_configs walks it
and calls `os.chown` on every directory and file, unconditionally (kolla `docker/base/set_configs.py:340-350,374-381`).
It does this at every container start under the default `COPY_ALWAYS` (kolla `docker/base/start.sh:11`,
`set_configs.py:387-389`; `ansible/group_vars/all.yml:43`), and only on a container's first start under `COPY_ONCE`
(kolla `set_configs.py:390-398`); see
[Kolla images §2](../../concepts/kolla-images.md#2-start-path-common-to-every-image). NOT AVAILABLE: how long this
recursive chown takes at container start with a big NFS-backed `glance_file_datadir_volume`.

### 1.5 Handlers (`ansible/roles/glance/handlers/main.yml`)

- `Restart glance-api container` (:2-18): recreate_or_restart. It passes `privileged`, `environment` (the proxy),
  volumes, dimensions and, since Victoria, `healthcheck`.
- `Restart glance-tls-proxy container` (:20-34): recreate_or_restart.
- Neither has special logic beyond `kolla_action != "config"`. There is no rolling restart and no wait for the API to
  come back.

### 1.6 Bootstrap

| step | where | re-runs on reconfigure? |
|---|---|---|
| `mysql_db glance` | `tasks/bootstrap.yml:2-15`, run_once, delegate `groups['glance-api'][0]`, unless `use_preconfigured_databases` | yes (idempotent) |
| `mysql_user glance` with password and `ALL` on `glance.*` | `bootstrap.yml:17-34` | yes. The task runs `mysql_user` through `kolla_toolbox` (`ansible/library/kolla_toolbox.py:107-109`), whose image installs `ansible==2.10.*` in Wallaby (kolla `docker/kolla-toolbox/Dockerfile.j2:79`). In Ansible 2.10 `mysql_user` is no longer part of ansible-base (it moved to a collection), so whether each run resets the password, and under which comparison, is [NOT AVAILABLE] from the sources read here. |
| **Set GLOBAL `log_bin_trust_function_creators=1`** | `bootstrap_service.yml:2-16`, uses DB root creds | **yes, on every deploy/reconfigure** |
| `bootstrap_glance` container, `KOLLA_BOOTSTRAP`: `glance-manage db_sync` then `glance-manage db_load_metadefs` (kolla `docker/glance/glance-api/extend_start.sh:5-9`) | `bootstrap_service.yml:18-36`, delegate `glance_api_hosts[0]` | **yes, so a schema sync runs on every reconfigure** |
| Set `log_bin_trust_function_creators=0` | `bootstrap_service.yml:38-52` | yes |
| Keystone: service `glance`/`image`, 3 endpoints, user `glance` (admin in `service`) | `tasks/register.yml`; `defaults/main.yml:77-90` | yes (deploy/reconfigure); **not** on upgrade |

**Oddity / risk:** the enable/db_sync/disable sequence is not wrapped in `block/always`. If the bootstrap container
fails, the global MariaDB variable stays at `1`. Whether this leftover state has security consequences is NOT AVAILABLE.
A related upstream fix for keystone appears in
`releasenotes/notes/bug-1987982-fix-keystone-log_bin_trust_function_creators-variables-*.yaml`.

**Reconfigure as uncontrolled upgrade:** if an operator bumps `openstack_tag`/`glance_tag` and runs `reconfigure`, the
new image runs the `KOLLA_BOOTSTRAP` branch (`glance-manage db_sync` and `db_load_metadefs`, kolla
`docker/glance/glance-api/extend_start.sh:5-9`) and the handler recreates glance-api on the new image. For the glance
role that is the default legacy upgrade (`glance_enable_rolling_upgrade: "no"`, `all.yml:914`): `legacy_upgrade.yml:2-9`
runs the same config, check-containers, `bootstrap_service.yml` and flush steps, and reconfigure only adds registration,
DB/user creation, the dev-mode clone and the sanity check, off by default (`deploy.yml:2-17`).

### 1.7 Dependencies (from `templates/glance-api.conf.j2`)

- **MariaDB** via the VIP (:37-41); **RabbitMQ**: `transport_url = rpc_transport_url` (:30) and notifications (:119-126;
  topics only if ceilometer, `defaults/main.yml:95-97`; Searchlight was removed in Wallaby); since Victoria, `[oslo_messaging_rabbit]` TLS
  when `om_enable_rabbitmq_tls` (:128-133); new in Wallaby, `heartbeat_in_pthread = false` (:129) and
  `amqp_durable_queues` with `om_enable_rabbitmq_high_availability` (:134-136).
- **Keystone**: `www_authenticate_uri = keystone_internal_url`, `auth_url = keystone_admin_url` (:43-54; new in Wallaby,
  `service_type = image`, :44). **memcached**: all hosts (:56-58).
- **Cinder**: `cinder_catalog_info = volume:cinder:internalURL` (:28), and `enabled_backends` contains `cinder:cinder`
  whenever `enable_cinder` (`defaults/main.yml:255-257`; template :17-19). **Oddity:** in Wallaby cinder registers only
  `cinderv3/volumev3` (`roles/cinder/defaults/main.yml:274-281`; `cinderv2` is gone). No `volume/cinder` catalog
  entry exists, and the template has no `[cinder]` store section, so the glance cinder store is enabled without a
  matching catalog entry or store section. Whether it works if used is NOT AVAILABLE. Nova, by contrast, uses
  `catalog_info = volumev3:cinderv3:internalURL` (`roles/nova-cell/templates/nova.conf.j2:108`).
- **Ceph**: `[rbd] rbd_store_user/pool` (:79-84). `show_multiple_locations = True` is set when ceph is the backend
  (:20-22). It exposes image locations; it is needed for COW clones but it is security-sensitive.
- **Swift**: `[swift]` section (:86-96) with **`swift_store_auth_insecure = True` hard-coded**. `glance-swift.conf`
  authenticates against `openstack_auth.auth_url/v3` (the keystone admin URL) as `service:glance`
  (`templates/glance-swift.conf.j2:1-8`).
- **Barbican** (:151-156), **osprofiler** (:143-149), **VMware** (:98-105).
- Cinder iSCSI flag toggles glance-api `privileged`, `/dev` and `iscsi_info` (`defaults/main.yml:10,167-168`). The code
  comment says this is "to support Cinder iSCSI backends" (`defaults/main.yml:166`). How glance uses these mounts is NOT
  AVAILABLE.

### 1.8 Operational notes

1. **Backend switch via unrelated flags:** `glance_backend_swift` defaults to `enable_swift` (`all.yml:912`), and
   `glance_backend_file` is the negation of ceph/swift/vmware (`all.yml:908`). Enabling Swift (or `glance_backend_ceph`)
   on a running cloud does three things:
   - removes `file` from `enabled_backends` and drops the `[file]` section (`defaults/main.yml:184-186`; template
     :17,74-77);
   - changes `default_backend` (:63-72);
   - expands `glance_api_hosts` to every `glance-api` host (`all.yml:917`).

   NOT AVAILABLE: whether existing images in the file store stay readable after the switch.

   A related doc mismatch: the guide says ceph is enabled "automatically" (`glance-guide.rst:43`), but the default is
   `glance_backend_ceph: "no"` (`all.yml:909`).
2. **Inventory order matters:** with the file backend, glance runs on `groups['glance-api']|first`. The INI parser reads
   the file line by line and adds each host in that order, and Ansible lists a group's hosts in the order they were
   added (ansible-base 2.10.17 `lib/ansible/plugins/inventory/ini.py:160,217`,
   `lib/ansible/plugins/inventory/__init__.py:201-202`, `lib/ansible/inventory/group.py:225-228,267-279`,
   `lib/ansible/inventory/data.py:272-280`), so reordering the inventory moves glance-api to another host, and the
   HAProxy members follow it (`all.yml:917`; `defaults/main.yml:71-72`). NOT AVAILABLE: what the `glance` volume on the
   new host contains.
3. **Restart impact:** the HAProxy client and server timeouts are 6h (`defaults/main.yml:112-113`). Restarting
   glance-api stops it with the 10 s graceful timeout ([§0](#0-cross-cutting-facts-apply-to-all-five-roles)). With the
   file backend this is a total Image API outage, because glance-api is the only backend
   ([§1.2](#12-glance_services-ansiblerolesglancedefaultsmainyml2-66)). NOT AVAILABLE: what the restart does to
   in-flight uploads, downloads, nova snapshots and cinder upload-to-image operations, whether images are left in
   `saving`/`queued`, and whether nova boots that need an uncached image fail during the window.
4. **Rolling upgrade** (`tasks/rolling_upgrade.yml`):
   - Sequence: config on host[0] (:7-8) → **stop glance-api on host[0]** (:10-11) → enable log_bin (:13-27) →
     `GLANCE_DB_EXPAND` (:29-48) → `GLANCE_DB_MIGRATE`, which notifies restart (:50-71) → config on the other hosts
     (:74-75) → check-containers (:77) → **flush handlers**, so all glance-api containers restart in the same handler
     run (:79-80) → `GLANCE_DB_CONTRACT` (:82-101) → disable log_bin (:103-117).
   - The `glance_upgrading` fact (:2-4, :159-161) is set but never read anywhere (dead code).
   - With `kolla_serial` > 0, each batch re-runs the run_once expand/migrate/**contract** on `glance_api_hosts[0]`
     (:47-48, :69-70, :140-141), because Ansible runs the play once per batch and sends a `run_once` task to the first
     host of each batch ([§0](#0-cross-cutting-facts-apply-to-all-five-roles)). The contract therefore runs at the end
     of batch 1, while hosts in later batches still run the old glance-api containers.
   - The docs warn that rolling upgrade with a non-shared file backend leads to "a corrupt state"
     (`glance-guide.rst:108`).
5. **Image cache** is never pruned. The docs say "Glance caches are not cleaned up automatically"
   (`glance-guide.rst:145`); there is no cron/pruner container.
6. **Sanity check** (if enabled) creates and deletes an image on every deploy/reconfigure (`deploy.yml:17`).
7. Glance does not touch compute hosts. Nova-compute reaches glance through `[glance] api_servers` = internal VIP
   (`roles/nova-cell/templates/nova.conf.j2:100-104`), and cinder through `glance_api_servers`
   (`roles/cinder/templates/cinder.conf.j2:19`).

---

## 2. PLACEMENT

### 2.1 Play

```yaml
# ansible/site.yml:654-663 (condensed)
- name: Apply role placement
  hosts: [placement-api, '&enable_placement_True']
  serial: '{{ kolla_serial|default("0") }}'
  roles: [{ role: placement, tags: placement, when: enable_placement | bool }]
```
- `enable_placement: "{{ enable_nova | bool or enable_zun | bool }}"` (`all.yml:701`).
- **Oddity:** the LB include for placement **has no `when: enable_placement`** (`site.yml:267-270`), unlike every other
  service. When placement is disabled it still writes an (effectively empty) `services.d/placement-api.cfg`, because
  `placement-api.enabled: True` (`roles/placement/defaults/main.yml:7`) and the haproxy-config task checks only
  `service.enabled`, `service.haproxy` and `enable_haproxy` (`roles/haproxy-config/tasks/main.yml:17-20`). Only the
  inner haproxy entries carry `enable_placement` (`roles/placement/defaults/main.yml:13,20`), and the template skips
  disabled entries (`roles/haproxy-config/templates/haproxy_single_service_listen.cfg.j2:83,87`).
- The play sits right before `import_playbook: nova.yml` (`site.yml:667`).

### 2.2 `placement_services` (`ansible/roles/placement/defaults/main.yml:2-26`)

| key | container | group | enabled | flags |
|---|---|---|---|---|
| placement-api | `placement_api` | `placement-api` | `True` | Plain Apache/mod_wsgi. No privileged, no host paths beyond config, localtime and logs (:59-63). HAProxy internal and external on 8780, `tls_backend: placement_enable_tls_backend` (:11-25). Since Victoria: healthcheck `healthcheck_curl` on the API port (:10, :45-57), and `KeepAliveTimeout {{ kolla_httpd_keep_alive }}` in `placement-api-wsgi.conf` (`templates/placement-api-wsgi.conf.j2:16`). New in Wallaby: `TimeOut {{ kolla_httpd_timeout }}` (:15) and `display-name=placement-api` instead of `%{GROUP}` (:23). |

### 2.3 Task flow

| action | flow |
|---|---|
| deploy / reconfigure | `register.yml` → (clone) → `config.yml` → `check-containers.yml` → `bootstrap.yml` → flush (`tasks/deploy.yml:1-14`) |
| upgrade | `register.yml` → (clone) → `config.yml` → `check-containers.yml` → `bootstrap.yml` (`KOLLA_BOOTSTRAP` with the new image: `placement-manage db sync` **and** `db online_data_migrations`, kolla `docker/placement/placement-api/extend_start.sh:5-9`, while the old placement-api is still running; the image's `KOLLA_UPGRADE` branch, db sync only, `:11-15`, is not used) → flush (all placement-api restart) → **`KOLLA_OSM` online data migrations** container, which runs them a second time (`tasks/upgrade.yml:1-34`) |
| deploy-containers | `check-containers.yml` |
| pull / stop | service-images-pull / service-stop |
| precheck | groups exist, port 8780 free if not running (`tasks/precheck.yml:1-28`) |
| check | empty file (`tasks/check.yml:1`) |
| config | `config.yml` |

### 2.4 Config files (`ansible/roles/placement/tasks/config.yml`)

| dest | sources | notifies |
|---|---|---|
| `placement-api/config.json` | `placement-api.json.j2` (:38-49) | Restart placement-api |
| `placement-api/placement.conf` | merge: template → `global.conf` → `placement.conf` → `placement/placement-api.conf` → `placement/<host>/placement.conf` (:51-69) | Restart |
| `placement-api/placement-api-wsgi.conf` | first_found: `placement/<host>/placement-api-wsgi.conf` → `placement/placement-api-wsgi.conf` → template (:71-87) | Restart |
| `placement-api/migrate-db.rc` | `migrate-db.rc.j2` (:89-101) | Restart |
| policy | `{{node_custom_config}}/placement/` (:15-32, :103-115) | Restart |
| certs | service-cert-copy (:34-36) | Restart |

`migrate-db.rc` contains the **nova_api DB user and password** together with the placement DB creds
(`templates/migrate-db.rc.j2:1-8`; vars at `defaults/main.yml:103-106`). It is a leftover from the Stein→Train extraction
of placement from nova_api. It spreads a nova secret into the placement container and is notified on change.

### 2.5 Handlers

`Restart placement-api container`: recreate_or_restart (with `healthcheck` since Victoria), no special logic
(`handlers/main.yml:2-16`).

### 2.6 Bootstrap

- `mysql_db placement` and `mysql_user` (`tasks/bootstrap.yml:2-34`) re-run on reconfigure.
- `bootstrap_placement` with `KOLLA_BOOTSTRAP` (kolla image: `placement-manage db sync` then
  `placement-manage db online_data_migrations`, kolla `docker/placement/placement-api/extend_start.sh:5-9`) runs once,
  delegated to `groups['placement-api'][0]` (`bootstrap_service.yml:2-20`). **It re-runs on every reconfigure.**
- Keystone registration (service `placement`, 3 endpoints, user `placement`) happens in deploy, reconfigure **and
  upgrade** (`upgrade.yml:2`), unlike glance/cinder/heat.
- Online data migrations: the separate `KOLLA_OSM` container runs **only** in upgrade (`upgrade.yml:16-34`). Because the
  bootstrap container above also runs `db online_data_migrations`, placement OSM also runs on every deploy/reconfigure
  (`deploy.yml:11`, `reconfigure.yml:2`) and twice in upgrade (bootstrap at `upgrade.yml:11`, then `KOLLA_OSM`).

### 2.7 Dependencies (`templates/placement.conf.j2`)

- MariaDB `[placement_database]` with **`max_overflow = 1000` hard-coded** (:24-29).
- memcached `[cache]` and `keystone_authtoken` (:31-52); Keystone (:37-48; new in Wallaby, `service_type = placement`,
  :38).
- `transport_url = rpc_transport_url` (:13) is configured even though placement does no RPC.
- Leftovers: `osapi_compute_listen`, `my_ip` (:8-11).
- **Dead variables:** `placement_notification_topics` / `placement_enabled_notification_topics`
  (`defaults/main.yml:83-89`) are not referenced by any template. There is no `[oslo_messaging_notifications]` section.

### 2.8 Operational notes and the relation to nova

- **Consumers authenticate as the placement user.** nova-api/conductor/scheduler
  (`roles/nova/templates/nova.conf.j2:175-185`) and **nova-compute on every compute host**
  (`roles/nova-cell/templates/nova.conf.j2:213-223`) use `username = {{ placement_keystone_user }}` /
  `password = {{ placement_keystone_password }}`, `valid_interfaces = internal`. Neutron does the same
  (`roles/neutron/templates/neutron.conf.j2:189-200`), as do zun and cyborg. Rotating `placement_keystone_password`
  therefore needs a reconfigure of placement **and** nova (all computes) **and** neutron. This dependency scales with
  the number of compute hosts.
- NOT AVAILABLE (upstream nova): how scheduling and the nova-compute resource tracker periodic task behave during a
  placement-api outage or restart. With serial=0 every placement-api restarts in the same handler flush, up to `forks`
  hosts at once ([§0](#0-cross-cutting-facts-apply-to-all-five-roles)); whether and for how long no placement-api is
  serving is NOT AVAILABLE.
- The upgrade db sync and online data migrations (bootstrap container) run while the old placement-api is still serving
  (no stop).

---

## 3. CINDER

### 3.1 Play

```yaml
# ansible/site.yml:640-652 (condensed)
- name: Apply role cinder
  hosts: [cinder-api, cinder-backup, cinder-scheduler, cinder-volume, '&enable_cinder_True']
  serial: '{{ kolla_serial|default("0") }}'
  roles: [{ role: cinder, tags: cinder, when: enable_cinder | bool }]
```
- LB include: `site.yml:147-151`.
- Defaults: `enable_cinder: "no"`, `enable_cinder_backup: "yes"`,
  `enable_cinder_backend_iscsi: "{{ enable_cinder_backend_lvm }}"`, `enable_cinder_backend_lvm: "no"`
  (`all.yml:612-618`). `cinder_backend_ceph: "no"`, `cinder_backup_driver: "ceph"` (`all.yml:949,957`).
- Sample inventory: `cinder-api`/`cinder-scheduler` sit under `[cinder:children] control`.
  **`cinder-volume`/`cinder-backup` sit under `storage`** (`ansible/inventory/multinode:147-148,343-353`).

### 3.2 `cinder_services` (`ansible/roles/cinder/defaults/main.yml:2-53`)

| key | container | group | enabled | flags / host volumes |
|---|---|---|---|---|
| cinder-api | `cinder_api` | cinder-api | true | Apache/mod_wsgi on 8776; HAProxy internal and external (:11-25). New in Wallaby: healthcheck `healthcheck_curl` on the API port (:10, :89-100) |
| cinder-scheduler | `cinder_scheduler` | cinder-scheduler | true | New in Wallaby: healthcheck `healthcheck_port cinder-scheduler <om_rpc_port>` (:33, :102-113) |
| cinder-volume | `cinder_volume` | cinder-volume | true | **`privileged: True`, `ipc_mode: host`** (:39-40). Volumes (:164-175): **`/dev/:/dev/`, `/lib/modules:ro`, `/run/:/run/:shared`**, `cinder:/var/lib/cinder`, **`iscsi_info:/etc/iscsi`** (if `enable_iscsid`), **`target_config:/etc/target`** (LVM and `lioadm`). New in Wallaby: `tmpfs: cinder_volume_tmpfs`, a tmpfs on `/var/lib/cinder/conversion` only when `cinder_enable_conversion_tmpfs` (default `false`) (:41, :183-187), and a healthcheck `healthcheck_port cinder-volume <om_rpc_port>` (:44, :115-126). |
| cinder-backup | `cinder_backup` | cinder-backup | `enable_cinder_backup` | **`privileged: True`** (no ipc host). Volumes (:147-157): `/dev/`, `/lib/modules`, `/run/:shared`, `cinder:/var/lib/cinder`, `iscsi_info`. New in Wallaby: healthcheck `healthcheck_port cinder-backup <om_rpc_port>` (:53, :128-139). |

Related: `cinder_target_helper` is `lioadm` on RedHat and `tgtadm` otherwise (`all.yml:952`). With `tgtadm` the targets
are served by a **separate `tgtd` container** from the `iscsi` role, which also deploys `iscsid` on `compute`,
`cinder-volume` and `cinder-backup` hosts (`roles/iscsi/defaults/main.yml:2-20,65-76`; play `site.yml:458-468`).

### 3.3 Task flow

| action | flow |
|---|---|
| deploy / reconfigure | `register.yml` → `config.yml` → `check-containers.yml` → (clone) → `bootstrap.yml` → flush → `check.yml` (`tasks/deploy.yml:1-16`) |
| upgrade | `config.yml` **only on `groups['cinder-api'][0]`** (:4-5) → `bootstrap_service.yml` (db sync, new image, old services still running) (:7) → `config.yml` on all (:9) → `check-containers.yml` (:11) → flush, so **every cinder container on every host restarts in this flush (serial 0)**, cinder-volume and cinder-backup included (:13-14); since Victoria, the flush also runs `Wait for cinder services to update service versions`, a 30 s pause, once (`handlers/main.yml:78-88`, `defaults/main.yml:211`) → since Victoria, `reload.yml` restarts **every cinder container a second time** to lift the RPC version pin (:16; `tasks/reload.yml:1-10`) → `KOLLA_OSM` online migrations (:18-36) → new in Wallaby, `Remove Cinder v2 service`: `os_keystone_service` with `state: absent` for `cinderv2`/`volumev2`, run once through `kolla_toolbox` (:38-52). No `register.yml`. |
| deploy-containers | check-containers |
| pull / stop | helpers |
| precheck | groups; API port free; **at least one backend enabled** unless `skip_cinder_backend_check` (:27-39); **`vgs cinder-volumes`** on cinder-volume hosts if LVM (`tasks/precheck.yml:41-51`) |
| check | create a 1 GB `kolla_test_volume` and delete it, if `kolla_enable_sanity_cinder` (`tasks/check.yml`). This also runs at the end of deploy/reconfigure. |
| config | `config.yml` |

### 3.4 Config files (`ansible/roles/cinder/tasks/config.yml`)

| dest | sources | when | notifies |
|---|---|---|---|
| `<svc>/ceph.conf` (cinder-volume, cinder-backup) | **merge** `cinder/ceph.conf` + `cinder/<svc>/ceph.conf` (`external_ceph.yml:2-20`) | `cinder_backend_ceph` and host in volume/backup (`config.yml:15-19`) | Restart `<svc>` |
| `cinder-volume/<ceph_cinder_keyring>` | `cinder/cinder-volume/ceph.client.cinder.keyring` (`external_ceph.yml:22-33`) | cephx | Restart cinder-volume |
| `cinder-backup/` keyrings (cinder plus cinder-backup) | `cinder/cinder-backup/...` (`external_ceph.yml:35-50`) | cephx | Restart cinder-backup |
| policy | `{{node_custom_config}}/cinder/` (:21-38, :95-107) | | Restart `<svc>` |
| certs | service-cert-copy (:40-42) | | |
| `<svc>/config.json` | `<svc>.json.j2` (:44-55) | | Restart `<svc>` |
| `cinder-api/cinder-wsgi.conf` | first_found: `cinder/<host>/cinder-wsgi.conf` → `cinder/cinder-wsgi.conf` → template (:57-73) | | Restart cinder-api |
| `<svc>/cinder.conf` (one per service, `service_name` var) | merge: template → `global.conf` → `cinder.conf` → `cinder/<svc>.conf` → `cinder/<host>/cinder.conf` (:75-93) | | Restart `<svc>` |
| `cinder-volume/nfs_shares` | first_found among 8 paths (`nfs_shares.j2` variants, then plain), `skip` unless NFS or HNAS (:109-128) | host in cinder-volume | Restart cinder-volume |

### 3.5 Handlers (`ansible/roles/cinder/handlers/main.yml`)

Four handlers (api :2-16, scheduler :18-32, volume :34-51, backup :53-68), all recreate_or_restart, and since Wallaby all
four pass `healthcheck`. The volume handler passes `privileged`, `ipc_mode` and, new in Wallaby, `tmpfs`; the backup
handler passes `privileged`. There is no drain logic. Since Victoria, a
fifth handler listens to the four restarts and, on `upgrade` only, pauses `cinder_rpc_version_startup_delay` (30 s)
once (`run_once`) (:78-88). Cinder containers have a healthcheck since Wallaby (see [§3.2](#32-cinder_services-ansiblerolescinderdefaultsmainyml2-53)).

### 3.6 Bootstrap

- `mysql_db cinder` and `mysql_user` run every deploy/reconfigure (`bootstrap.yml:2-34`).
- `bootstrap_cinder` (`KOLLA_BOOTSTRAP`: `cinder-manage db sync`, kolla `docker/cinder/cinder-api/extend_start.sh:6-9`),
  run_once on `groups['cinder-api'][0]` (`bootstrap_service.yml:2-20`). **It re-runs on every reconfigure.**
- Online data migrations (`KOLLA_OSM`) run only in upgrade.
- Keystone: in Wallaby only `cinderv3/volumev3`, with 3 `/v3/%(tenant_id)s` endpoints, plus user `cinder`
  (`defaults/main.yml:274-287`). Registered on deploy/reconfigure, not on upgrade; the upgrade removes the old
  `cinderv2` service (`tasks/upgrade.yml:38-52`).

### 3.7 Dependencies (`templates/cinder.conf.j2`)

- **Glance**: `glance_api_servers` = internal VIP:9292 (:19).
  **`glance_num_retries = {{ groups['glance-api'] | length }}`** (:21) scales with the number of glance hosts. With the
  glance file backend only one glance-api exists, yet retries equal the group size.
- **Nova**: `[nova]` section authenticates with **`nova_keystone_user`/`nova_keystone_password`** (:93-103), so rotating
  the nova password needs a cinder reconfigure. In the other direction, nova-api and nova-compute use
  **`cinder_keystone_user/password`** (`roles/nova-cell/templates/nova.conf.j2:106-118`,
  `roles/nova/templates/nova.conf.j2:61-73`), so rotating the cinder password needs a reconfigure of all computes.
  Manila also uses the cinder creds (`roles/manila/templates/manila-share.conf.j2:29-30`).
- MariaDB (:105-109); RabbitMQ RPC and notify (:64-73; topics for ceilometer/vitrage, `defaults/main.yml:238-244`;
  since Victoria, `[oslo_messaging_rabbit]` TLS, :77-80; new in Wallaby, `heartbeat_in_pthread` true for cinder-api
  only, :76, and `amqp_durable_queues` with `om_enable_rabbitmq_high_availability`, :81-83); Keystone and memcached
  (:111-131); Barbican (:213-218); osprofiler (:205-211).
- New in Wallaby, `[keystone_authtoken]` sets `service_type = volume`, `service_token_roles_required = true` and
  `service_token_roles = admin`, with a comment pointing to OSSA-2023-003 (:112-117). What cinder then accepts as a
  service token is upstream behaviour, [NOT AVAILABLE].
- **Ceph**: `[rbd-1]` with `rbd_secret_uuid = cinder_rbd_secret_uuid` (:147-160). The same UUID is installed into
  libvirt on computes by `roles/nova-cell/tasks/external_ceph.yml:92,134`, so the two must stay in sync.
- **Swift** backup: `backup_swift_url` internal (:47-53).
- **Coordination**: redis or **etcd: only `groups['etcd'][0]`** (:220-229; the comment says multiple endpoints are not
  supported). The etcd lock service is therefore a single point of failure. Default `cinder_coordination_backend` is
  `''` unless redis or etcd is enabled (`all.yml:954`).
- **LVM/iSCSI**: `target_helper`, `target_protocol = iscsi` (:138-145).

### 3.8 Operational notes

1. **No `host`/`backend_host`/`cluster` set in cinder.conf** (`templates/cinder.conf.j2` has none;
   `grep backend_host ansible/roles/cinder` returns nothing). Because of `network_mode: host`, each cinder-volume
   container has the node hostname ([§0](#0-cross-cutting-facts-apply-to-all-five-roles)). Whether cinder then registers
   it as `<node-hostname>@<backend>` is upstream cinder behaviour and NOT AVAILABLE here.
   - NOT AVAILABLE (upstream cinder): whether, with a shared backend (ceph `rbd-1`) on several cinder-volume hosts,
     every volume is owned by the host that created it.
   - NOT AVAILABLE: whether, if that node is down, its volumes cannot be attached, detached, deleted or snapshotted
     until the node returns or `cinder-manage volume update_host` is run.
   - The same question applies to renaming or replacing a storage node. The docs also note LVM issues in a
     multi-controller setup (`doc/source/reference/storage/cinder-guide.rst:52-55`).
2. **cinder-volume restart impact** (upstream cinder and os-brick behaviour, NOT AVAILABLE beyond the code facts):
   - Code facts: with LVM, the LIO config is kept in the `target_config` volume (`defaults/main.yml:173`) or the targets
     are served by the separate `tgtd` container ([§3.2](#32-cinder_services-ansiblerolescinderdefaultsmainyml2-53));
     with Ceph, the RBD secret is installed into libvirt on computes ([§3.7](#37-dependencies-templatescinderconfj2)).
     NOT AVAILABLE: whether the data path for attached volumes bypasses cinder-volume, and so whether existing
     attachments survive a cinder-volume restart.
   - In-flight operations: the stop sends SIGKILL if cinder-volume is still running after the 10 s graceful timeout
     ([§0](#0-cross-cutting-facts-apply-to-all-five-roles)). NOT AVAILABLE: whether this kills `qemu-img`/`dd` copies
     (image→volume, volume→image, migrate, retype) and what state they leave.
   - NOT AVAILABLE: what `init_host` does on start with resources left in `creating`, `downloading` or `uploading`, and
     whether it re-runs `ensure_export` for in-use volumes.
3. **cinder-backup restart:** NOT AVAILABLE: whether backups and restores in progress are killed and marked `error` on
   the next start. Because of the `cinder_backup_driver` default, see oddity 5.
4. **Upgrade restarts every cinder-volume and cinder-backup at once, twice** (flush at `upgrade.yml:13-14`, then
   `reload.yml` at `upgrade.yml:16`; serial 0 unless `ANSIBLE_SERIAL` is set). There is no `[upgrade_levels]` pinning in
   the template. In Ussuri the role restarted the services only in the flush; since Victoria it adds the 30 s wait and the second
   restart "to remove RPC version pin", as the code comment says (`handlers/main.yml:70-88`, `tasks/reload.yml:2`). The
   second restart uses `restart_container`, so it applies to every enabled cinder container of the host whether or not
   it changed (`tasks/reload.yml:6-10`). NOT AVAILABLE: whether 30 s is enough for every service to report its version.
5. **Oddity: backup driver vs. ceph files.** `cinder_backup_driver: "ceph"` is the default even when
   `cinder_backend_ceph` is `no`. cinder.conf then sets `backup_driver = ...CephBackupDriver`,
   `backup_ceph_conf=/etc/ceph/ceph.conf` (:31-40). But `cinder-backup.json.j2` only lists ceph.conf and the keyrings
   `{% if cinder_backend_ceph %}` (:15-36), and `external_ceph.yml` only runs for `cinder_backend_ceph`. With an LVM or
   NFS-only deployment and default backup settings, kolla-ansible therefore gives cinder-backup no ceph config. Whether
   its driver then fails is NOT AVAILABLE.
6. **Multipath** is never configured: no `use_multipath_for_image_xfer` / `volume_use_multipath` in cinder or nova
   templates (`grep multipath` returns nothing). The `multipathd` container is off by default (`all.yml:676`).
7. **Compute-host touchpoints:** the cinder role itself does not target computes. However, `iscsid` on computes (iscsi
   role) shares `iscsi_info`, nova-compute uses the cinder creds, and the RBD secret is shared with nova-libvirt.
   Enabling `enable_cinder_backend_iscsi`/LVM also flips glance-api to privileged with `/dev`, so **glance-api is
   recreated** (`roles/glance/defaults/main.yml:10,167-168`).
8. External Ceph needs cinder-volume and cinder-backup hosts in the `storage` group, otherwise "Cinder and related
   services relying on this group [will] fail" (`doc/source/reference/storage/external-ceph-guide.rst:72-79`).
9. The sanity check (if enabled) creates a 1 GB volume on every deploy/reconfigure.

---

## 4. HORIZON

### 4.1 Play

```yaml
# ansible/site.yml:762-771 (condensed)
- name: Apply role horizon
  hosts: [horizon, '&enable_horizon_True']
  serial: '{{ kolla_serial|default("0") }}'
  roles: [{ role: horizon, tags: horizon, when: enable_horizon | bool }]
```
- LB include: `site.yml:197-201`. `enable_horizon: "{{ enable_openstack_core | bool }}"` (`all.yml:632`).
- Horizon is the last of these plays.

### 4.2 `horizon_services` (`ansible/roles/horizon/defaults/main.yml:2-73`)

| key | container | group | enabled | flags |
|---|---|---|---|---|
| horizon | `horizon` | horizon | true | **`environment`: 22 `ENABLE_<PLUGIN>` flags plus `FORCE_GENERATE`** (:8-31; Victoria dropped `ENABLE_CONGRESS` and `ENABLE_FWAAS`, Wallaby `ENABLE_KARBOR`, `ENABLE_QINLING` and `ENABLE_SEARCHLIGHT`). **Host `/tmp:/tmp` bind** (:116). Settings use `LOCAL_PATH = '/tmp'` (`templates/local_settings.j2:154`). HAProxy uses `balance source` (:44-45, :61-62) and adds http→https redirect frontends when TLS is on (:47-52, :64-69). Since Victoria: both frontends send `/.well-known/acme-challenge/` to an `acme_client` backend built from `acme_client_servers` (:42-43, :59-60, :70-73), the TLS port is `horizon_tls_port` (`group_vars/all.yml:345`), and a healthcheck `healthcheck_curl` on `horizon_listen_port` (:34, :95-106). |

Because the plugin flags live in the container environment, and `check-containers` compares `environment`
(`tasks/check-containers.yml:11`), **enabling or disabling any service that has a horizon plugin** (designate, octavia,
magnum, …) changes the env. The horizon container is then **recreated** on the next deploy/reconfigure even if no
horizon config changed.

### 4.3 Task flow

| action | flow |
|---|---|
| deploy / reconfigure | `config.yml` → `check-containers.yml` → (clone) → `bootstrap.yml` **only if `horizon_backend_database`** → flush (`tasks/deploy.yml:1-14`). There is **no keystone registration**. |
| upgrade | `config.yml` → `check-containers.yml` → (clone) → `bootstrap_service.yml` if DB backend → flush (`tasks/upgrade.yml:1-14`) |
| precheck | groups; port 80 (`horizon_listen_port`) free (`tasks/precheck.yml`) |
| check | empty |
| pull / stop / deploy-containers / config | standard |

### 4.4 Config files (`ansible/roles/horizon/tasks/config.yml`)

| dest | source | notifies |
|---|---|---|
| per-service policy files (`<svc>_policy.json/yaml`) | for each enabled service in the list (:19-47; `congress` is gone since Victoria, `karbor`, `qinling` and `searchlight` since Wallaby), `policy_item.yml` looks for `{{node_custom_config}}/horizon/<svc>_<policy file>` (`tasks/policy_item.yml:1-25`) and copies the matches (:117-130) | Restart horizon |
| `horizon/config.json` | `horizon.json.j2` (:49-61) | Restart horizon |
| `horizon/horizon.conf` (Apache) | first_found: `horizon/<host>/horizon.conf` → `horizon/horizon.conf` → template (:63-79). This is a **whole-file override**, not a merge. | Restart horizon |
| `horizon/local_settings` | first_found: `horizon/<host>/local_settings` → `horizon/local_settings` → `local_settings.j2` (:81-97). Whole-file override. | Restart horizon |
| `horizon/custom_local_settings` | first_found, same pattern; the default template is empty (:99-115). It is imported last by `local_settings` (`local_settings.j2:862-863`). | Restart horizon |
| certs | service-cert-copy (:132-134) | |

### 4.5 Handlers

`Restart horizon container` (`handlers/main.yml:2-17`): recreate_or_restart. It passes `environment` and, since
Wallaby, `healthcheck`; there is no other logic.

### 4.6 Bootstrap

- `horizon_backend_database: "{{ enable_murano | bool }}"` (`all.yml:1044`). Only then does deploy/reconfigure create the
  DB and user and run `bootstrap_horizon` (`KOLLA_BOOTSTRAP`: Django `manage.py migrate --noinput`, then exits; kolla
  `docker/horizon/extend_start.sh:46-49`) (`tasks/bootstrap.yml`, `bootstrap_service.yml:2-20`). In that case **the
  bootstrap re-runs on every reconfigure**.
- There is no keystone registration at all.

### 4.7 Dependencies (`templates/local_settings.j2`)

- **Keystone**: `OPENSTACK_KEYSTONE_URL = horizon_keystone_url` = `keystone_internal_url/v3`, or, new in Wallaby,
  `keystone_public_url/v3` when `horizon_use_keystone_public_url` (default `False`) (`defaults/main.yml:124,150`;
  template :209). `OPENSTACK_HOST = kolla_internal_fqdn` (:207). `OPENSTACK_ENDPOINT_TYPE = "internalURL"` (:423), so
  Horizon talks to **every** service's internal endpoint from its own container.
- **memcached**: `SESSION_ENGINE = cache` with all memcached hosts **unless** the DB backend is used (:177-185). With
  the DB backend: `SESSION_ENGINE = db` plus MariaDB (:32-44).
- **Cinder**: `enable_backup` follows `enable_cinder_backup` (:313). **Murano + Barbican**: `KEY_MANAGER` with murano
  creds (:848-857).
- **Keystone federation (new in Wallaby):** when `enable_keystone_federation` (`all.yml:590`), `WEBSSO_ENABLED = True`,
  `WEBSSO_KEYSTONE_URL` is the keystone **public** URL, and `WEBSSO_CHOICES` / `WEBSSO_IDP_MAPPING` list one entry per
  `keystone_identity_providers` item (:212-247).
- `SECRET_KEY = horizon_secret_key` (:165), which is the same on all nodes.
- Multi-region `AVAILABLE_REGIONS` (:198-205).
- TLS: `SECURE_PROXY_SSL_HEADER` and secure cookies when either internal or external TLS is on (:58-62). The Ussuri
  `Header edit Location` rule and its FIXME ("enabling of either tls will break the other if not enabled too") are gone
  from the Wallaby `horizon.conf.j2`, whose VirtualHost now binds to `api_interface_address`
  (`templates/horizon.conf.j2:16`). New in Wallaby, its `WSGIDaemonProcess` sets `display-name=horizon` instead of
  `%{GROUP}` (`templates/horizon.conf.j2:23`), so the first Wallaby run changes the file and restarts horizon.

### 4.8 Operational notes

- Sessions live in memcached unless the DB backend is used (`local_settings.j2:177-185`), HAProxy uses `balance source`
  ([§4.2](#42-horizon_services-ansibleroleshorizondefaultsmainyml2-73)), and `LOCAL_PATH=/tmp` is the **host's** `/tmp`
  ([§4.2](#42-horizon_services-ansibleroleshorizondefaultsmainyml2-73)). NOT AVAILABLE: whether a horizon restart or a
  **memcached restart** logs users out, what restarting a node does to in-flight requests (including legacy image
  uploads that go through Horizon), and whether those uploads are staged in `LOCAL_PATH`.
- Image side (kolla `docker/horizon/extend_start.sh`): every start syncs each `ENABLE_<PLUGIN>` dashboard file into
  `openstack_dashboard/local/enabled` (`:51-65,342-369`). `manage.py collectstatic --noinput --clear` and
  `compress --force` run **only** when `/var/lib/kolla/.settings.md5sum.txt` is missing, the md5 of `local_settings` +
  `custom_local_settings` + `local_settings.d` differs from it, a plugin file was just copied in or removed, or
  `FORCE_GENERATE=yes` (`:57-63,325-340,371-375`). kolla-ansible sets `FORCE_GENERATE=yes` only when `horizon_dev_mode`
  is on, and `no` otherwise (`defaults/main.yml:31,141`). The settings set `COMPRESS_OFFLINE = True`
  (`local_settings.j2:13`). `/var/lib/kolla` is not a volume (`defaults/main.yml:108-116`), so the hash file lives in the
  container layer. The handler restarts the container under `COPY_ALWAYS` (default, `all.yml:43`) and recreates it when
  image, env or volumes differ, or under `COPY_ONCE` (`kolla_docker.py:901-911`). Only this start script writes the hash
  file (`:6,402`; no other file under kolla `docker/` names it), so a new container starts without one. `collectstatic`
  and `compress` therefore run on the first start after a recreate (new image, plugin flag change, `COPY_ONCE`) or after
  a `local_settings`/`custom_local_settings` change, and not on a plain restart with unchanged settings and plugin
  flags. NOT AVAILABLE: how long they take. See
  [Kolla images §5](../../concepts/kolla-images.md#5-per-image-start-behaviour).
- Horizon config is independent of host count except for the memcached list.

---

## 5. HEAT

### 5.1 Play

```yaml
# ansible/site.yml:749-760 (condensed)
- name: Apply role heat
  hosts: [heat-api, heat-api-cfn, heat-engine, '&enable_heat_True']
  serial: '{{ kolla_serial|default("0") }}'
  roles: [{ role: heat, tags: heat, when: enable_heat | bool }]
```
- LB include: `site.yml:192-196`. `enable_heat: "{{ enable_openstack_core | bool }}"` (`all.yml:631`).

### 5.2 `heat_services` (`ansible/roles/heat/defaults/main.yml:2-56`)

| key | container | group | enabled | flags |
|---|---|---|---|---|
| heat-api | `heat_api` | heat-api | true | Apache/mod_wsgi on 8004, HAProxy internal and external (:11-25). Since Victoria: healthcheck `healthcheck_curl` on the API port (:10, :92) |
| heat-api-cfn | `heat_api_cfn` | heat-api-cfn | true | Apache/mod_wsgi on 8000, HAProxy internal and external (:34-48). Since Victoria: healthcheck `healthcheck_curl` (:33, :105) |
| heat-engine | `heat_engine` | heat-engine | true | No haproxy, not privileged. Volumes are config, localtime and logs only (:139-144). Since Victoria: healthcheck `healthcheck_port heat-engine <om_rpc_port>` (:56, :118) |

### 5.3 Task flow

| action | flow |
|---|---|
| deploy / reconfigure | `register.yml` → `config.yml` → `check-containers.yml` → (clone) → `bootstrap.yml` → flush (`tasks/deploy.yml:1-15`) |
| upgrade | `config.yml` → `check-containers.yml` → `bootstrap_service.yml` (db sync with new image while the old engine and APIs still run) → remove `heat-engine/_deprecated.yaml` (:8-13) → flush, which restarts **all** heat-api, heat-api-cfn and heat-engine containers together (`tasks/upgrade.yml:1-16`). No `register.yml`. |
| precheck | ports 8004/8000 free on api/cfn hosts (`tasks/precheck.yml:16-36`). heat-engine is not checked. |
| check | empty |
| pull / stop / deploy-containers / config | standard |

### 5.4 Config files (`ansible/roles/heat/tasks/config.yml`)

| dest | sources | notifies |
|---|---|---|
| `<svc>/config.json` | `<svc>.json.j2` (:38-49) | Restart `<svc>` |
| `<svc>/heat.conf` (`service_name` per container) | merge: template → `global.conf` → `heat.conf` → `heat/<svc>.conf` → `heat/<host>/heat.conf` (:51-69) | Restart `<svc>` |
| policy | `{{node_custom_config}}/heat/` (:15-32, :71-83) | Restart `<svc>` |
| `heat-api/wsgi-heat-api.conf`, `heat-api-cfn/wsgi-heat-api-cfn.conf` | `src: "{{ role_path }}/templates/..."` (:85-111). **No override path exists**, unlike cinder/placement wsgi. | Restart heat-api / heat-api-cfn |
| certs | service-cert-copy (:34-36) | |

**Ussuri oddity, no longer holds since Victoria:** the Ussuri `wsgi-heat-api.conf.j2` set a `python-path` that was not the
venv path. In Wallaby none of the heat, placement, cinder or keystone WSGI templates sets `python-path` any more
(`templates/wsgi-heat-api.conf.j2:32`, `roles/placement/templates/placement-api-wsgi.conf.j2:23`), and they all have
`KeepAliveTimeout {{ kolla_httpd_keep_alive }}` (`templates/wsgi-heat-api.conf.j2:16`). New in Wallaby, the heat and
placement WSGI files gain `TimeOut {{ kolla_httpd_timeout }}` (`templates/wsgi-heat-api.conf.j2:15`,
`roles/placement/templates/placement-api-wsgi.conf.j2:15`) and a fixed `display-name` (`heat-api`, `heat-api-cfn`,
`placement-api`) instead of `%{GROUP}`, which changes the files and so restarts those API containers on the first
Wallaby run.

### 5.5 Handlers

Three handlers: heat-api (:2-16), heat-api-cfn (:18-32), heat-engine (:34-48). All recreate_or_restart (with
`healthcheck` since Victoria), with no special logic.

### 5.6 Bootstrap

- `mysql_db heat` and `mysql_user` (`tasks/bootstrap.yml:2-34`) run every deploy/reconfigure.
- `bootstrap_heat` container (`bootstrap_service.yml:2-29`) gets `KOLLA_BOOTSTRAP` plus the **cloud admin credentials as
  env vars** (`OS_AUTH_URL`, `OS_USERNAME`, `OS_PASSWORD`, `OS_PROJECT_NAME`, …) and `HEAT_DOMAIN_ADMIN_PASSWORD`. The
  image runs `heat-manage db_sync`, then `openstack domain list`. Only if `heat_user_domain` is absent does it create
  the domain, the `heat_domain_admin` user (password `HEAT_DOMAIN_ADMIN_PASSWORD`) and that user's `admin` role on the
  domain (kolla `docker/heat/heat-api/extend_start.sh:5-17`). **It re-runs on every reconfigure** (and on upgrade,
  `tasks/upgrade.yml:6`), but once the domain exists it never touches the user. A changed `heat_domain_admin_password`
  (`etc/kolla/passwords.yml:113`) is therefore **not** pushed to Keystone, while `heat.conf` gets the new value
  (`templates/heat.conf.j2:11-12`). NOT AVAILABLE: whether stack-domain operations then fail authentication. The check
  looks only at the domain name, so if a run fails partway and leaves the domain without the user or its role, no later
  run repairs it. The container is removed on exit, after a failure too (`kolla_docker.py:945-953`), so the passwords do
  not linger in `docker inspect`. But `kolla_start` runs with xtrace: when the bootstrap creates the domain, the
  `openstack user create … --password` line goes to stderr with `HEAT_DOMAIN_ADMIN_PASSWORD` expanded. `kolla_docker`
  returns that stderr in the task result (`kolla_docker.py:940-944`), which Ansible prints on failure or with `-v`
  (ansible-base 2.10.17 `lib/ansible/plugins/callback/default.py:78-97,136-137`,
  `lib/ansible/plugins/callback/__init__.py:101-103`), and the task sets no `no_log` (kolla `docker/base/start.sh:6`,
  `docker/heat/heat-api/extend_start.sh:12`;
  [Kolla images §2.2](../../concepts/kolla-images.md#22-kolla_start-step-by-step)).
- Keystone: services `heat/orchestration` (`/v1/%(tenant_id)s`) and `heat-cfn/cloudformation` (`/v1`); user `heat`;
  roles `heat_stack_owner` and `heat_stack_user`; **`heat_stack_owner` granted to the cloud admin user in the admin
  project** (`defaults/main.yml:193-222`; `tasks/register.yml:2-9`). This runs on deploy/reconfigure, not on upgrade.

### 5.7 Dependencies (`templates/heat.conf.j2`)

- **Public endpoints reached from inside VMs:** `heat_metadata_server_url` and `heat_waitcondition_server_url` use
  **`heat_cfn_public_base_endpoint`**, that is `public_protocol` and `heat_cfn_external_fqdn` (:6-7;
  `defaults/main.yml:158`). `server_keystone_endpoint_type = public` (:23). Instances
  that use wait conditions or software deployments must be able to reach the **external** VIP on 8000 and the public
  keystone endpoint.
- **All other services:** `[clients] endpoint_type = internalURL` (:104-106). heat-engine calls nova, neutron, cinder,
  glance, swift, etc. through their internal catalog endpoints. The real dependency set is whatever the users' templates
  use.
- Keystone: `keystone_authtoken`, plus `[trustee]` with the heat service user (:69-75), plus `[ec2authtoken]` (:77-78). New in Wallaby,
  `[keystone_authtoken] service_type = orchestration` (:46).
  `stack_domain_admin` = `heat_domain_admin` / `heat_domain_admin_password` (:11-13).
- MariaDB (:39-43); RabbitMQ RPC (:19) and notifications (ceilometer only, `defaults/main.yml:184-188`); since Victoria,
  `[oslo_messaging_rabbit]` TLS (:91-94); new in Wallaby, `heartbeat_in_pthread` true for heat-api and heat-api-cfn
  (:90) and `amqp_durable_queues` with `om_enable_rabbitmq_high_availability` (:95-97); memcached for authtoken and
  `[cache]` (:58-66).
- `num_engine_workers = openstack_service_workers` (≤5) per engine host (:15-17).

### 5.8 Operational notes

- **heat-engine restarts with stacks in progress:** Docker sends SIGTERM, then SIGKILL if heat-engine is still running
  after 10 s (`kolla_docker.py:1046-1048`; [§0](#0-cross-cutting-facts-apply-to-all-five-roles)). NOT AVAILABLE (upstream
  heat): how that compares with the duration of long resource creates; whether stacks that a killed engine owned stay
  `*_IN_PROGRESS` until some engine starts again; whether heat-engine's `reset_stack_status` then marks them `FAILED`
  ("Engine went down during stack …"); and whether users must then run `stack update` or a check/resume.
- With serial 0, **every heat-engine restarts in the same handler flush** on any heat.conf change. A memcached or rabbit
  membership change, a password rotation or an `openstack_service_workers` change is enough. Every in-progress stack in
  the cloud is therefore affected, not just a fraction.
- On upgrade the db sync runs while old engines are still active, and all engines restart together after it.
- Heat does not touch compute hosts. Its dependency on instance reachability to the external VIP (above) is the main
  network coupling.

---

## 6. Summary matrix: what `reconfigure` does per role

| role | keystone register | DB create/grant | bootstrap container (schema sync) on reconfigure | extra side effects on reconfigure | restarts (serial 0) |
|---|---|---|---|---|---|
| glance | yes | yes | **yes** (`KOLLA_BOOTSTRAP` on `glance_api_hosts[0]`) | **toggles GLOBAL `log_bin_trust_function_creators` 1→0**; optional sanity image | glance-api (and tls-proxy) on `glance_api_hosts` only (1 host with the file backend) |
| placement | yes | yes | **yes** (also runs online data migrations) | – | all placement-api |
| cinder | yes | yes | **yes** | optional sanity volume | api, scheduler, **volume, backup on all storage hosts** at once if their config changed (on `upgrade`, Wallaby restarts them all a second time, [§3.3](#33-task-flow)) |
| horizon | **no** | only if `horizon_backend_database` | only if `horizon_backend_database` | env-driven recreate when plugin flags change | all horizon |
| heat | yes (also roles and a grant to admin) | yes | **yes** (with admin creds in env) | – | api, api-cfn, **all engines** |

The separate online-data-migration container (`KOLLA_OSM`) runs **only on `upgrade`**, for placement
(`upgrade.yml:16-34`) and cinder (`upgrade.yml:18-36`). Glance's expand/migrate/contract runs only in the rolling path.
A reconfigure with a bumped image tag therefore runs cinder's `db sync` without its OSM step (kolla
`docker/cinder/cinder-api/extend_start.sh:6-14`), while placement's bootstrap container runs both `db sync` and
`db online_data_migrations` (kolla `docker/placement/placement-api/extend_start.sh:5-9`). Whether this leaves cinder in
a partially upgraded state is NOT AVAILABLE. See
[Kolla images §4](../../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run).

## 7. Things that scale with host count

- memcached and rabbit host lists in every config ([§0](#0-cross-cutting-facts-apply-to-all-five-roles)). Any membership
  change rewrites the config of all 5 services and restarts every container of every service.
- `glance_num_retries = len(groups['glance-api'])` (`roles/cinder/templates/cinder.conf.j2:21`).
- HAProxy backend lists: glance uses `glance_api_hosts` (`roles/glance/defaults/main.yml:71-72`); the others use
  `groups[service.group]` (`roles/haproxy-config/templates/haproxy_single_service_split.cfg.j2:92-97`).
- Placement and cinder credentials are embedded in nova-compute config on **every compute**. Password rotation therefore
  needs a reconfigure of the whole compute fleet ([§2.8](#28-operational-notes-and-the-relation-to-nova),
  [§3.7](#37-dependencies-templatescinderconfj2)).
- `run_once` tasks repeat per batch when `ANSIBLE_SERIAL` is set ([§0](#0-cross-cutting-facts-apply-to-all-five-roles)).

## 8. NOT AVAILABLE list

1. NOT AVAILABLE: whether an existing glance file-store image stays readable after `enable_swift: yes` or
   `glance_backend_ceph: yes` is applied by reconfigure.
2. Answered from code: Glance rolling upgrade with `ANSIBLE_SERIAL=1` runs the contract at the end of batch 1, before
   later batches are upgraded ([§1.8](#18-operational-notes) note 4;
   [§0](#0-cross-cutting-facts-apply-to-all-five-roles) run_once + serial).
3. NOT AVAILABLE: Glance-api start time with a large NFS `glance_file_datadir_volume` (recursive chown,
   `glance-api.json.j2:54-58`).
4. NOT AVAILABLE: whether the glance cinder store works with `cinder_catalog_info = volume:cinder:internalURL` and no
   `[cinder]` store section.
5. NOT AVAILABLE: whether cinder-backup works with default `cinder_backup_driver=ceph` and `cinder_backend_ceph=no`
   (kolla-ansible gives it no ceph config, [§3.8](#38-operational-notes) oddity 5).
6. NOT AVAILABLE: whether the volumes owned by one of several RBD cinder-volume nodes (`host`) can still be managed
   while that node is down, and what state an in-flight create-from-image is in after a cinder-volume restart.
7. Answered from code for Wallaby: after `kolla-ansible upgrade`, the role waits 30 s and restarts every cinder
   container a second time to remove the RPC version pin ([§3.3](#33-task-flow)). NOT AVAILABLE: whether 30 s is always
   enough.
8. NOT AVAILABLE: Heat-engine restart with `CREATE_IN_PROGRESS` stacks: final state and recovery steps.
9. NOT AVAILABLE: Horizon restart: session survival (memcached) and start-up duration. When collectstatic/compress run
   is answered from kolla source ([§4.8](#48-operational-notes)).
10. Answered from kolla source: `bootstrap_heat` does **not** update the `heat_domain_admin` password once
    `heat_user_domain` exists (kolla `docker/heat/heat-api/extend_start.sh:10-14`; [§5.6](#56-bootstrap)). Remaining NOT
    AVAILABLE: how heat behaves after `heat_domain_admin_password` changes, when `heat.conf` gets the new value
    (`roles/heat/templates/heat.conf.j2:12`) but Keystone keeps the old one.

## Related

- [verification and errata for all sheets](index.md#verification-and-errata)
- [service index](../../components/index.md)
- [everything marked NOT AVAILABLE](../../troubleshooting/what-is-not-known.md)
