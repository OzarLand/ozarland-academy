---
title: Manila
description: Where the 2026.2 study covers Manila (role manila), from its fact sheet and the external Ceph layout to the neutron agents on manila-share hosts.
tags: [manila, neutron, one-shot, dependencies, bugs, unknowns]
---

# Manila

This page is the starting point for Manila, the `manila` role: the containers `manila_api`, `manila_scheduler`,
`manila_share` and `manila_data`, on the control and network nodes of the example inventory (`manila` is a child of
`control`, `inventory/multinode:127-128`; `manila-share` a child of `network`, `inventory/multinode:326-327`), selected
by the tag `manila` (`site.yml:779-793`) [CODE]. The manila-share hosts also get neutron agents ([Component dependencies
§3](dependencies.md#3-control-plane-services)): the neutron play includes `manila-share` (`site.yml:685-705`; [fact
sheet D §4.1](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#41-plays)).

**Changed in 2026.2** [CODE]:

- **Volumes and logs:** `/etc/localtime` is no longer mounted and `TZ` is passed instead, so the first 2026.2 run
  recreates the manila containers ([F35](../reference/findings.md#f35)); the log directory is created through `config.json`
  `directories` and only its `*.log` files get `0664`.
- **VAST backend:** `enable_manila_backend_vast` (default `false`, `group_vars/all/manila.yml:9`) adds an NFS
  backend `vast1` (`roles/manila/defaults/main.yml:247-249`).

**Since 2026.1** [CODE]:

- **`manila-api` runs under uWSGI:** `uwsgi /etc/manila/manila-api-uwsgi.ini` (`roles/manila/templates/manila-api.json.j2:2`),
  configured by `service-uwsgi-config` with the module `manila.wsgi.api:application`
  (`roles/manila/defaults/main.yml:11`, `roles/manila/tasks/config.yml:42-55`; the task is named "Configure uWSGI for
  cloudkitty-api", a copy-paste of another role). The HAProxy backends check `GET /healthcheck` with an expected 200,
  and the container healthcheck calls `/healthcheck` (`roles/manila/defaults/main.yml:20-21`, `:30-31`, `:120-124`).
- **Database:** TLS to the database and the CA copy that goes with it (`roles/manila/defaults/main.yml:341`, `:338`,
  `roles/manila/templates/manila.conf.j2:31`).
- **First 2026.1 run:** every manila container is recreated for the new images; on Debian and Ubuntu the volume
  lists lose `/etc/timezone` (`roles/manila/defaults/main.yml:172-194`); `manila.conf` gets the prefetch of 50
  ([RabbitMQ](rabbitmq.md)).

**Since 2025.1** [CODE]:
- **Restarts:** the config tasks notify nothing; `check-containers.yml` imports `service-check-containers`, which
  restarts only the containers whose configuration or definition changed
  ([Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code)); the handlers have no `kolla_action != "config"`
  guard any more. New `check.yml` for `kolla-ansible check`.
- **No rolling reconfigure or upgrade through the CLI** ([F19](../reference/findings.md#f19)); a batched reconfigure
  is `kolla-ansible deploy -t manila -e kolla_serial=N`.
- **First 2025.1 run (done on a 2025.1 cloud):** `manila_api`, `manila_scheduler` and `manila_share` always mount `/dev/shm`
  (`roles/manila/defaults/main.yml:187`, `roles/manila/defaults/main.yml:182`, `roles/manila/defaults/main.yml:176`);
  `manila.conf` always renders `use_queue_manager` and the quorum settings and uses `keystone_public_url` for
  `www_authenticate_uri` (`roles/manila/templates/manila.conf.j2:38`, `roles/manila/templates/manila.conf.j2:63-74`;
  [F17](../reference/findings.md#f17)); `memcache_security_strategy` is a variable in both templates.
- **Linux Bridge is gone:** the `BridgeInterfaceDriver` branch of the generic backend is removed; the generic backend
  always writes the OVS interface driver (`roles/manila/templates/manila-share.conf.j2:76`). See
  [Neutron](neutron.md) for the Linux Bridge removal.
- **Ceph:** the backends take `cluster: "{{ ceph_cluster }}"` (`roles/manila/defaults/main.yml:258`,
  `roles/manila/defaults/main.yml:265`) and the keyring name is built from `ceph_manila_user`
  (`roles/manila/tasks/external_ceph.yml:27-36`); `ceph_manila_keyring` is removed, so an override of it is no longer
  read. With the defaults, the source and destination names are unchanged (`ceph.client.manila.keyring`).
- **New:** a Pure Storage FlashBlade backend, `fb1` (`roles/manila/defaults/main.yml:242-246`), and an
  `[oslo_concurrency]` lock path in `manila-share.conf`; the CA bundle is copied into the containers when
  `kolla_copy_ca_into_containers` is set; the two HAProxy backends add `option httpchk`
  (`GET /healthcheck` in 2026.1, `roles/manila/defaults/main.yml:20`, `:30`), rendered by `-t manila` without restarting HAProxy
  ([F18](../reference/findings.md#f18)).
- **The policy copy now uses `become: true`** (`roles/manila/tasks/config.yml:102-109`), which closes one of the fact
  sheet D oddities (below).

The lists below say where the study covers how to operate it, its impact, its dependencies and the evidence, what to
check around a run and what stays open; the service card follows them.

## Where to look

### Operate

No operation page gives a command line for the `manila` tag, and the tag has no row of its own in [Tags
§3](../risk/tags.md#3-what-a-tag-really-executes-master-table) or in the [Tag index](../risk/tag-index.md). What the
study says about running it is in fact sheet D: the plays the tag selects
([§4.1](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#41-plays)) and the task flow per
action ([§4.3](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#43-task-flow)). The tag also
selects the manila include of the loadbalancer play (`site.yml:277-282`) [CODE].

### Dependencies

- **Dependencies:** [Component dependencies §3](dependencies.md#3-control-plane-services)

### Evidence

- **Fact sheet:** [fact sheet D §4](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#4-manila)
- **Image side:** [Kolla images
  §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run) (row `manila-api`), [Kolla
  images §5](../concepts/kolla-images.md#5-per-image-start-behaviour)

### Before and after a run

- [fact sheet D §4.3](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#43-task-flow): the flow
  is unchanged since 2024.1 apart from the shared container check. `reconfigure` imports
  `deploy` (`roles/manila/tasks/reconfigure.yml:2-3`), which runs clone (dev mode only), register, config,
  check-containers, bootstrap (DB and DB user, then `bootstrap_manila`), flush (`roles/manila/tasks/deploy.yml:2-19`,
  `roles/manila/tasks/bootstrap.yml:2-41`). `upgrade` runs config, check-containers, `bootstrap_service.yml` and flush,
  without register or DB creation (`roles/manila/tasks/upgrade.yml:2-12`) [CODE].
- **External Ceph (multi-cluster layout since 2024.1)** [CODE]. With `enable_manila_backend_cephfs_native` or
  `_cephfs_nfs`, config
  still includes `external_ceph.yml` on manila-share hosts (`roles/manila/tasks/config.yml:12-16`), but the file now
  follows the multi-cluster layout:
    1. The Ceph backends are a list of their own, `manila_ceph_backends`, each with a `cluster` (default `ceph_cluster`,
     `"ceph"`) and a `share_name` (`roles/manila/defaults/main.yml:254-269`). `manila_enabled_backends` appends the enabled Ceph
     backends after the other ones (`:270-274`), so `enabled_share_backends` lists them last
     (`roles/manila/templates/manila-share.conf.j2:3`).
  2. A sub-directory `manila-share/ceph` is created (`roles/manila/tasks/external_ceph.yml:2-12`). For each enabled
     Ceph backend, `<cluster>.conf` is built by `merge_configs` from `/etc/kolla/config/manila/<cluster>.conf` and
     `/etc/kolla/config/manila/manila-share/<cluster>.conf` (`roles/manila/tasks/external_ceph.yml:14-25`), and the
     keyring is read from `manila/<cluster>.client.<ceph_manila_user>.keyring`
     (`roles/manila/tasks/external_ceph.yml:27-36`, `group_vars/all/manila.yml:11`). With the default cluster `ceph`, the
     operator's source names are `ceph.conf` and `ceph.client.manila.keyring`.
    3. Both files land in `/etc/kolla/manila-share/ceph/`, with mode `0660`, and `config.json` copies that whole
     directory to `/etc/ceph`
     (`roles/manila/templates/manila-share.json.j2:9-15`). The share sections point to `/etc/ceph/<cluster>.conf` and
     `cephfs_cluster_name = <cluster>` (`roles/manila/templates/manila-share.conf.j2:116-150`), so with the default cluster the paths inside
     the container stay `/etc/ceph/ceph.conf` and `/etc/ceph/ceph.client.manila.keyring`.
    4. Since 2025.1, the Ceph file tasks notify nothing (`roles/manila/tasks/external_ceph.yml:14-36`); a changed
     file restarts `manila_share` through the container check.
- **Containers** [CODE]: `manila_share` and `manila_data` mount `/run` as `/run:/run:shared` under Docker
  (`roles/manila/defaults/main.yml:174`, `roles/manila/defaults/main.yml:192`), as in 2024.1. On the first 2026.1
  run the containers are recreated for the new images (Since 2026.1 above).
- [fact sheet D §4.1](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#41-plays): in the
  default inventory `manila-share` is a child of `network`, and the `openvswitch` children include `manila-share`
  (`inventory/multinode:95-98,326-327`); the OVS agent, `openvswitch_db` and `openvswitch_vswitchd` run on
  manila-share hosts only with the generic backend (`roles/neutron/defaults/main.yml:70`,
  `roles/openvswitch/defaults/main.yml:11,28`) [CODE]. Still holds in 2026.2.
- [Reconfigure Neutron §2](../operations/reconfigure-neutron.md#2-execution-and-targets): `-t neutron reconfigure` runs
  the neutron play on `neutron-server`, every agent group, every compute and `manila-share` (`site.yml:685-705`) [CODE].
- [fact sheet D
  §4.6](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#46-operationally-notable): Kolla does
  not create share types, the service image or networks (no such task in `roles/manila/tasks/` in 2026.1) [CODE].

### Known limits and open points

- [fact sheet D §4.3](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#43-task-flow): the
  Ussuri `fix_cephfs_owner.yml`, which mounted CephFS with `secret=<keyring secret>` on the command line, is still
  absent in 2026.2: no task under `roles/manila/tasks/` mounts anything or passes `secret=` [CODE].
- [fact sheet D
  §4.6](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#46-operationally-notable),
  "Operationally notable", three points, checked against 2026.2 [CODE]: Kolla does not create share types, the service
  image or networks (still holds); the generic backend's service-instance credentials default to `manila`/`manila`
  (still holds, `roles/manila/defaults/main.yml:214-215`); endpoints use `kolla_internal_fqdn` and
  `kolla_external_fqdn` directly: no longer holds since 2024.1; in 2026.1 the base endpoints are defined in
  `group_vars/all/manila.yml` from `manila_internal_fqdn` and `manila_external_fqdn` through the `kolla_url` filter
  (`group_vars/all/manila.yml:13-16`), and the public endpoint uses `manila_api_public_port`, the single external frontend
  port when `haproxy_single_external_frontend` is set (`group_vars/all/manila.yml:18`).
- [fact sheet D
  §7](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#7-consolidated-bugs-and-oddities), item
  6: CephFS secret on the command line on every deploy; policy copy has no `become`; service-instance password defaults
  to `manila`; neutron `host_in_groups` for manila-share are asymmetric (OVS: generic only; LB: any backend). In 2026.2
  the CephFS point is still gone (see above); the policy copy now has `become: true`
  (`roles/manila/tasks/config.yml:102-109`); the password default still holds (`roles/manila/defaults/main.yml:215`);
  the asymmetry is gone with the Linux Bridge agent, and only the OVS condition is left
  (`roles/neutron/defaults/main.yml:70`) [CODE].
- [fact sheet D
  §7](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#7-consolidated-bugs-and-oddities), item
  15: Barbican and other bootstraps (octavia, manila, ceilometer, masakari, zun, cyborg) re-run their DB sync container
  on every deploy/reconfigure (manila: `roles/manila/tasks/deploy.yml:15-16`, `roles/manila/tasks/bootstrap.yml:40-41`)
  [CODE].
- [F5](../reference/findings.md#f5), "`reconfigure` = `deploy`": a reconfigure re-runs Keystone registration, DB
  creation/grants and the DB-sync bootstrap containers of most services [CODE].
- The share sections of `manila-share.conf.j2` loop over every entry of `manila_ceph_backends` whose `driver` matches,
  guarded only by the global `enable_manila_backend_cephfs_native` / `_cephfs_nfs` flag, not by the entry's `enabled`
  (`roles/manila/templates/manila-share.conf.j2:116-150`), while the file tasks skip disabled entries
  (`roles/manila/tasks/external_ceph.yml:24`, `roles/manila/tasks/external_ceph.yml:36`) [CODE]. With the default list (one entry per driver, each enabled by
  the same flag, `roles/manila/defaults/main.yml:254-269`) the two agree; [NOT AVAILABLE] how Manila behaves with an
  operator-defined list where they do not.
- [What is not known](../troubleshooting/what-is-not-known.md#in-the-fact-sheets): fact sheet D has its own
  NOT AVAILABLE list, and its §4.3 is among the sections that contain NOT AVAILABLE marks.
- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md), [Open
  questions](../troubleshooting/open-questions.md) and [Findings](../reference/findings.md) have no entry specific to
  Manila.

## Service card

The rows of the card are explained on the [Components](index.md#how-to-read-a-service-card) page.

<!-- BEGIN GENERATED: tools/service_cards.py manila -->

| Item | Value |
|---|---|
| Play | site.yml:779 |
| Tags | manila |
| Play host patterns | manila-api, manila-data, manila-share, manila-scheduler |
| Node types in play (example inventory) | control, network |
| Node types running its containers | control, network |
| Containers | `manila_api`, `manila_scheduler`, `manila_share`, `manila_data` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | task: Clone manila repository (if) → task: Register manila in Keystone → task: Configure manila → task: Check manila containers → task: Bootstrap manila service → task: Flush handlers |
| Task files | bootstrap.yml, bootstrap_service.yml, check-containers.yml, check.yml, clone.yml, config.yml, config_validate.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, external_ceph.yml, loadbalancer.yml, main.yml, precheck.yml, pull.yml, reconfigure.yml, register.yml, stop.yml, upgrade.yml |
| Templates | `manila-api.json.j2`, `manila-data.json.j2`, `manila-scheduler.json.j2`, `manila-share.conf.j2`, `manila-share.json.j2`, `manila.conf.j2` |
| Handlers (definition order) | Restart manila-api container; Restart manila-data container; Restart manila-scheduler container; Restart manila-share container |
| Key variables | `enable_manila`, `enable_manila_backend_*` |
| Role dependencies | none |

<!-- END GENERATED -->

## Related

- [fact sheet D §4](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#4-manila) — the per-role
  evidence: plays, services, task flow, config and dependencies
- [Neutron](neutron.md) — the neutron play includes `manila-share`
- [Open vSwitch](openvswitch.md) — the `openvswitch` group includes `manila-share`
- [Component dependencies §3](dependencies.md#3-control-plane-services) — Manila's config references Glance, Neutron,
  Nova, Cinder and Ceph (CephFS)
- [Findings F16](../reference/findings.md#f16) — why the first 2026.1 check restarts the manila containers
- [Components](index.md) — the other component pages
