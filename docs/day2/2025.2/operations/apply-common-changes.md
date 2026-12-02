---
title: Apply common changes (fluentd, cron, kolla_toolbox)
description: How to push fluentd, cron and kolla_toolbox changes in 2025.2, where common, cron and fluentd are three plays with three tags; which runs reach them, what restarts and how to verify.
tags: [fluentd, cron, kolla-toolbox, common, reconfigure, tags, kolla-set-configs]
impact: [restarts-on-drift]
---

# Apply `common` changes (fluentd, cron, kolla_toolbox)

How to push changes of fluentd, cron and kolla_toolbox to hosts. **Changed in 2025.2** [CODE]: the 2025.1 `common` role
is split in three roles with a play and a tag each. `common` keeps kolla_toolbox and the `kolla_logs` volume (tag
`common`), `cron` renders `logrotate.conf` (tag `cron`) and `fluentd` renders `fluentd.conf` (tag `fluentd`)
(`site.yml:87-129`). So `-t common` alone no longer reaches fluentd or cron.

The page uses the definition of [drift](index.md#drift) of the Operations hub.

> [!NOTE]
> **Key answers**
>
> - **`-t common` reconfigures kolla_toolbox only** [CODE] ([§2](#2-the-tag-does-nothing)). fluentd and cron need
>   `-t fluentd` and `-t cron`; to push all three, use `-t common,cron,fluentd`
>   ([R25](../risk/risk-register.md#r25), [F2](../reference/findings.md#f2)).
> - **A service tag reaches none of them** [CODE]: `-t nova` or `-t neutron` run neither of the three plays
>   ([§3](#3-how-common-actually-reaches-hosts)).
> - **Only the container that differs restarts** (since 2025.1) [CODE]. Each role's `check-containers.yml` imports the
>   shared `service-check-containers` role, which notifies the handlers of the changed containers only.
> - **No image pull in the config step** (since 2025.1) [CODE]; `genconfig` needs no registry
>   ([§1.1](#11-apply-common-changes-fluentd-cron-kolla_toolbox)).

> [!WARNING]
> [R2](../risk/risk-register.md#r2): fleet-wide restarts of fluentd and cron after an `enable_*` change, see "Hidden
> coupling" in [§3](#3-how-common-actually-reaches-hosts). [R25](../risk/risk-register.md#r25): a 2025.1 procedure that
> says `-t common` leaves `fluentd.conf` and `logrotate.conf` unchanged and reports success.

## 1. Commands

### 1.1 Apply `common` changes (fluentd, cron, kolla_toolbox)

```bash
# 2025.2: three plays, three tags (site.yml:87-129)
kolla-ansible reconfigure -i multinode -t common,cron,fluentd
kolla-ansible reconfigure -i multinode -t fluentd,cron            # logging changes only
kolla-ansible reconfigure -i multinode -t fluentd --limit 'compute[0:49]'
# 2025.1 form, now kolla_toolbox only: kolla-ansible reconfigure -i multinode -t common
```

- **Plays and hosts** [CODE]:
  - "Apply role common" targets the groups `kolla-logs` and `kolla-toolbox` (`site.yml:87-100`, tag at `:97-98`);
  - "Apply role cron" targets `cron` (`site.yml:102-114`, tag at `:111-112`);
  - "Apply role fluentd" targets `fluentd` hosts that are also in `enable_fluentd_True` (`site.yml:116-129`, tag at
    `:126-127`). That group is set by the grouping play from `enable_fluentd` (`site.yml:20-36`; default `yes`,
    `group_vars/all/fluentd.yml:2`), so with `enable_fluentd: no` the play reaches no host.

  In the shipped inventory the four groups are children of `common` (control, network, compute, storage, monitoring)
  (`inventory/multinode:49-54`, `:200-210`).
- **Batches:** each play runs with `serial: kolla_serial` (`site.yml:92`, `:106`, `:121`), but **`reconfigure` always
  passes `kolla_serial=0`** (`kolla_ansible/cli/commands.py:128-139`, [F19](../reference/findings.md#f19)). The plays
  are therefore batched only with `--limit`, or with `deploy -e kolla_serial=N`, which renders and applies the same
  ([F5](../reference/findings.md#f5); [Controlled batches](controlled-batches.md)). Each play takes its
  `max_fail_percentage` from `<role>_max_fail_percentage` (`common_`, `cron_`, `fluentd_`), then
  `kolla_max_fail_percentage`, then 100 (`site.yml:93-96`, `:107-110`, `:122-125`); with the default 100 none stops
  early.
- The `chrony` tag used for this in Ussuri does not exist: there is no `chrony` role or play in 2025.2 (no
  `roles/chrony`, no `chrony` in `site.yml`).
- **Registry:** no config task pulls or reads an image (`roles/common/tasks/config.yml:1-80`,
  `roles/cron/tasks/config.yml:1-101`, `roles/fluentd/tasks/config.yml:1-142` have no `ensure_image` and no image-info
  task) [CODE]. The image is needed only when a container is created or recreated.

## 2. The tag does nothing

Half true again in 2025.2 [CODE]. `roles/common/tasks/main.yml:1-2` is a bare `include_tasks: "{{ kolla_action }}.yml"`
with no tag; the tag `common` is set on the play (`site.yml:97-98`). A block extends its tags with those of its parents
up to the play (ansible-core 2.19.15 `lib/ansible/playbook/block.py:293-364`; `tags` is an extending field,
`lib/ansible/playbook/taggable.py:42`), so the included `reconfigure.yml` tasks carry `common` and run. But they are
only the kolla_toolbox tasks and the log volume: `fluentd.conf` and `logrotate.conf` are rendered by the `fluentd` and
`cron` roles (`roles/fluentd/tasks/config.yml:69-132`, `roles/cron/tasks/config.yml:27-91`), whose plays carry the tags
`fluentd` and `cron` only (`site.yml:111-112`, `:126-127`). For a fluentd or logrotate change, `-t common` does nothing
([R25](../risk/risk-register.md#r25)). The same inheritance makes `-t cron` and `-t fluentd` work
(`roles/cron/tasks/main.yml:1-2`, `roles/fluentd/tasks/main.yml:1-2`). Tag semantics: [Tags
§2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code).

## 3. How `common` actually reaches hosts

- **Where it runs:** each role runs only in its own play [CODE] (`site.yml:87-129`). No role declares `common`,
  `cron` or `fluentd` as a dependency (no `roles/*/meta` directory in 2025.2).

  | Command | `common` (kolla_toolbox) | `cron` | `fluentd` |
  |---|---|---|---|
  | `reconfigure` (no tag) | yes | yes | yes (if `enable_fluentd`) |
  | `-t common` | yes | no | no |
  | `-t cron` / `-t fluentd` | no | yes / no | no / yes |
  | `-t common,cron,fluentd` | yes | yes | yes |
  | `-t nova`, `-t neutron` | no: the nova and neutron plays (`nova.yml:103-150`, `site.yml:689-711`) include none of them | no | no |
  | `-t haproxy` | no: the loadbalancer play (`site.yml:131-348`) includes none of them | no | no |
  | `-t chrony` | no: no play carries the tag; only the `always`-tagged plays (fact gathering, host grouping) run | no | no |
- **What it can change:**
  - `config.json` of each container (`roles/common/tasks/config.yml:24-30`, `roles/cron/tasks/config.yml:19-25`,
    `roles/fluentd/tasks/config.yml:29-35`). fluentd's command is fixed:
    `fluentd -c /etc/fluentd/fluentd.conf -o /var/log/kolla/fluentd/fluentd.log`, and `fluentd.conf` is copied to
    `/etc/fluentd/fluentd.conf` (`roles/fluentd/templates/fluentd.json.j2:2-8`). With `kolla_copy_ca_into_containers`,
    each of the three files copies the CA certificates to `/var/lib/kolla/share/ca-certificates`
    (`roles/cron/templates/cron.json.j2:10-16`, `roles/fluentd/templates/fluentd.json.j2:9-15`,
    `roles/common/templates/kolla-toolbox.json.j2:21-27`);
  - `fluentd.conf` (`roles/fluentd/tasks/config.yml:69-132`). It is built from `fluentd_input_openstack_services`
    (the `enable_*` flags of the OpenStack services, `roles/fluentd/defaults/main.yml:84-136`), read by
    `roles/fluentd/templates/conf/input/00-global.conf.j2:2-5` and `roles/fluentd/templates/conf/input/13-uwsgi.conf.j2:2-5`;
    the inputs enabled by `enable_nova`/`enable_nova_libvirt_container`, `enable_prometheus_fluentd_integration`,
    `enable_letsencrypt`, `enable_fluentd_systemd` (the journal) and `enable_valkey` (`roles/fluentd/tasks/config.yml:89-102`);
    the OVN log inputs when `enable_ovn`, on the OVN hosts only
    (`roles/fluentd/templates/conf/input/10-openvswitch.conf.j2:31-84`); the local syslog outputs of
    `syslog_facilities` (haproxy and the glance TLS proxy, each only on its own hosts; the neutron TLS proxy is gone,
    `roles/fluentd/defaults/main.yml:44-54`); the Elasticsearch (`elasticsearch_address` defined) and OpenSearch
    outputs (`roles/fluentd/tasks/config.yml:71-74`, `:120-126`), with `fluentd_bulk_message_request_threshold` and
    `fluentd_buffer_chunk_limit_size` (`roles/fluentd/defaults/main.yml:77`, `:82`); and custom files under
    `{{ node_custom_config }}/fluentd/` (`roles/fluentd/tasks/config.yml:37-67`) [CODE]. **Changed in 2025.2:** the
    OpenSearch output lists the hosts of the `opensearch` group, no longer `opensearch_address`
    (`roles/fluentd/templates/conf/output/03-opensearch.conf.j2:5-6`), see [Common:
    Dependencies](../components/common.md#dependencies);
  - `logrotate.conf` (cron, built from the list at `roles/cron/tasks/config.yml:34-80`, task at `:27-91`). A file at
    `{{ node_custom_config }}/cron/<host>/cron-logrotate-global.conf` or
    `{{ node_custom_config }}/cron/cron-logrotate-global.conf` replaces the template (`roles/cron/tasks/config.yml:88-91`);
  - the RabbitMQ Erlang cookie, `rabbitmq-env.conf` and `erl_inetrc` in kolla_toolbox (only with `enable_rabbitmq`,
    `roles/common/tasks/config.yml:32-80`);
  - on CentOS or Rocky hosts, the host directory `/var/log/journal` (`roles/fluentd/tasks/config.yml:19-27`; 2025.1:
    EL10 only);
  - container definitions of kolla_toolbox, cron and fluentd (image tag, volumes, environment, dimensions). fluentd
    mounts `/var/log/journal:/var/log/journal:ro` (`roles/fluentd/defaults/main.yml:62`); kolla_toolbox mounts `/run`
    with `:shared` only under Docker, plus `run_default_volumes_<engine>` (`roles/common/defaults/main.yml:13`, `:32`;
    `group_vars/all/common.yml:81-88`).

  **No longer done by these roles in 2025.2:** `/etc/systemd/system/kolla.target` and, with Podman,
  `/etc/tmpfiles.d/kolla.conf` are written by `bootstrap-servers` (ansible-collection-kolla
  `roles/baremetal/tasks/post-install.yml:44-49`, `roles/podman/tasks/config.yml:88-94`) [CODE].
- **What restarts:** only the containers that differ [CODE]. Each role's `check-containers.yml` imports
  `service-check-containers` (`roles/common/tasks/check-containers.yml:2-3`, `roles/cron/tasks/check-containers.yml:2-3`,
  `roles/fluentd/tasks/check-containers.yml:2-3`), whose looped `compare_container` carries no `notify` and whose next
  task notifies `Restart <name> container` for the changed items only
  (`roles/service-check-containers/tasks/main.yml:4-41`; [Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-in-20251-code)).
  The config tasks notify nothing. `compare_container` runs `kolla_set_configs --check` in the container, which also
  compares the `command` ([Kolla images §3.1](../concepts/kolla-images.md#31-what-is-compared)).
  - **First 2025.2 run after 2025.1:** the three containers move to their 2025.2 images. [NOT AVAILABLE] Which other
    differences the check finds on a real platform (to be confirmed by the community).
  - A `permissions`-only change of `config.json` is still not seen by the check ([Kolla images
    §3.2](../concepts/kolla-images.md#32-what-is-still-not-compared)).
- **Impact:**
  - fluentd: log shipping gap. The Elasticsearch and OpenSearch outputs buffer to files under `/var/lib/fluentd/data`,
    the `fluentd_data` volume, which a restart or a recreate keeps (`roles/fluentd/defaults/main.yml:61`;
    `roles/fluentd/templates/conf/output/01-es.conf.j2:35-37`, `roles/fluentd/templates/conf/output/03-opensearch.conf.j2:25-27`).
    The tail read positions are in `/var/run/fluentd/`, on no volume
    (`roles/fluentd/templates/conf/input/00-global.conf.j2:13`): [NOT AVAILABLE] whether they survive a config-only
    restart and whether they are lost when the container is recreated (e.g. an image or volume change) ([Kolla images
    §5](../concepts/kolla-images.md#5-per-image-start-behaviour)).
  - cron: log rotation is delayed.
  - kolla_toolbox: no service template references it (only `roles/common/templates/kolla-toolbox.json.j2` names it
    under `roles/*/templates`); Kolla's own tasks use it through the `kolla_toolbox` module, which fails when the
    container is not running (`library/kolla_toolbox.py:113-122`) [CODE]. Its command exits 0 on TERM or QUIT (kolla
    `docker/kolla-toolbox/kolla_toolbox.sh:3-16`).
  - **VM and API impact:** [NOT AVAILABLE]. None of the three is a container that [Tags
    §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites) traces to running
    VMs [CODE].
- **Hidden coupling:** enabling a service that appears in either list (most OpenStack services, e.g. barbican) changes
  `fluentd.conf` and/or `logrotate.conf` on *every* host of the `fluentd` and `cron` groups ([Repository architecture
  §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard)). In 2025.2 [CODE]:
  - `enable_valkey` changes both files on every host (`roles/fluentd/tasks/config.yml:101-102`,
    `roles/cron/tasks/config.yml:75`). With Octavia and the amphora driver, the jobboard is on by default
    (`group_vars/all/octavia.yml:4`) and the Octavia precheck requires Valkey (`roles/octavia/tasks/precheck.yml:68-74`;
    Redis is gone), so enabling Octavia brings this change along;
  - `enable_letsencrypt` adds an input to `fluentd.conf` on every fluentd host (`roles/fluentd/tasks/config.yml:95-96`);
    `letsencrypt` is not in the logrotate list (`roles/cron/tasks/config.yml:34-80`), so `logrotate.conf` does not
    change;
  - `enable_ovn` changes `fluentd.conf` only on the hosts of the OVN groups
    (`roles/fluentd/templates/conf/input/10-openvswitch.conf.j2:31-84`).

  The changed containers restart on every host whose files changed at the next run that includes their play: any run
  without tags, or a run with `-t fluentd`, `-t cron` (or both). A tagged run such as `-t nova` or `-t common` does
  not trigger it ([Reconfigure Nova §3](reconfigure-nova.md#3-what-changes-per-type-of-change-code)).

## 4. Sequence, risks and verification

- **Sequence:** the three plays run one after the other, each on all its hosts before the next: common, then cron,
  then fluentd (`site.yml:87-129`). In each, from `roles/<role>/tasks/deploy.yml:2-9` (`reconfigure.yml` imports it,
  `roles/<role>/tasks/reconfigure.yml:2`):
  1. config:
     - common (`roles/common/tasks/config.yml:2-80`): the kolla-toolbox config directory, CA certificates if
       `kolla_copy_ca_into_containers`, `config.json`, then the RabbitMQ Erlang cookie, `rabbitmq-env.conf` and
       `erl_inetrc`;
     - cron (`roles/cron/tasks/config.yml:2-101`): directory, certificates, `config.json`, `logrotate.conf`;
     - fluentd (`roles/fluentd/tasks/config.yml:2-142`): directory, certificates, `/var/log/journal` on CentOS or
       Rocky, `config.json`, custom fluentd files (found once, on the deploy host, `run_once` + `delegate_to:
       localhost`, `roles/fluentd/tasks/config.yml:37-67`), `fluentd.conf`.

     None of these tasks notifies a handler; a change is found by the next step, since the files are listed in the
     containers' `config.json` (e.g. `roles/common/templates/kolla-toolbox.json.j2:4-21`);
  2. check-containers: `service-check-containers`, one `compare_container` per enabled container, then one task that
     notifies the handlers of the changed ones;
  3. bootstrap: in common only, the `kolla_logs` volume and the `/var/log/kolla` link to `container_engine_volumes_path`
     (`roles/common/tasks/bootstrap.yml:1-16`; `group_vars/all/common.yml:74`); the cron and fluentd `bootstrap.yml` are
     empty;
  4. flush handlers: Restart kolla-toolbox container (then the toolbox `ansible --version` init, with
     `kolla_container_engine exec`; `roles/common/handlers/main.yml:2-22`), Restart cron container
     (`roles/cron/handlers/main.yml:2-14`) and Restart fluentd container (`roles/fluentd/handlers/main.yml:2-14`), each
     in its own play.
- **`genconfig`** (`kolla_action=config`, `kolla_ansible/cli/commands.py:113-125`) runs `config.yml` only
  (`roles/<role>/tasks/main.yml:2`): no check, so no restart, and no image pull [CODE].
- **Hosts, parallelism:** all hosts of a play at once, unless batched with `--limit` or `deploy -e kolla_serial=N`
  ([§1.1](#11-apply-common-changes-fluentd-cron-kolla_toolbox)).
- **Interruption:** one stop/start per changed container. With Docker, a restart goes through the container's systemd
  unit and a recreate stops it through the unit when one exists; the unit's `ExecStop` is `<engine> stop <name> -t
  <graceful_timeout>`, with `docker_graceful_timeout: 60` (`module_utils/kolla_docker_worker.py:426-442`, `:450-470`;
  `module_utils/kolla_systemd_worker.py:33`; `group_vars/all/common.yml:55`, `:67`; [Repository architecture
  §6](../concepts/repository-architecture.md#6-custom-modules--container-lifecycle-via-kolla_container)). A recreate
  pulls the image first when it is absent (`module_utils/kolla_docker_worker.py:352-374`). Log shipping pauses, cron
  rotation is delayed, and Kolla's own `kolla_toolbox` tasks fail while the container is not running. [NOT AVAILABLE]
  Whether VMs, APIs, networking or storage are affected ([§3](#3-how-common-actually-reaches-hosts)).
- **Risks:** [R2](../risk/risk-register.md#r2) (fleet-wide restarts after an `enable_*` change),
  [R25](../risk/risk-register.md#r25) (`-t common` believed to reconfigure fluentd and cron; applies again in 2025.2,
  see [§2](#2-the-tag-does-nothing)).
- **Verification:**
  - before: `genconfig -t common,cron,fluentd`, then `docker exec -u root <c> /usr/local/bin/kolla_set_configs --check;
    echo $?` in each of `fluentd`, `cron` and `kolla_toolbox` (`podman exec` with Podman). 1 in one of them = that
    container will restart; a `logrotate.conf`-only change, e.g. toggling `enable_grafana`, shows up only in `cron`.
    The check covers the files and the command; it does not cover image, volume or unit-file changes, which
    `compare_container` compares itself. `kolla-ansible check -t common,cron,fluentd` reports containers that are
    missing or stopped, not pending changes; in 21.3.0 it does not report unhealthy ones
    ([F23](../reference/findings.md#f23));
  - after: `docker ps --filter name=fluentd --filter name=cron --filter name=kolla_toolbox` shows fresh start times
    for the changed containers; `docker logs fluentd` has no parse errors; logs still reach the configured output.

## Related

- [Risk register](../risk/risk-register.md) — the risks this page names: [R2](../risk/risk-register.md#r2) (fleet-wide
  restarts after an `enable_*` change) and [R25](../risk/risk-register.md#r25) (`-t common` believed to reconfigure
  fluentd and cron)
- [Common: fluentd, cron, kolla_toolbox](../components/common.md) — service card and where to look
- [Chrony](../components/chrony.md) — the Ussuri tag used to push `common` changes; the role does not exist in 2025.2
- [Pre-execution checklist](pre-execution-checklist.md) — the checks before every production run
- [Controlled batches](controlled-batches.md) — `genconfig` first, then batches; `kolla_serial` and `--limit`
- [Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code) — dynamic `include_tasks` and tag
  inheritance: the tag semantics behind §2
- [Repository architecture §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard) —
  the `common` role and the `common_run` guard (gone since 2023.1)
- [Why a small change creates a large workload](../risk/small-change-large-workload.md) —
  `enable_<new service>: yes` changes fluentd/logrotate on every host
