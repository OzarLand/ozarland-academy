---
title: Apply common changes (fluentd, cron, kolla_toolbox)
description: How -t common reconfigure reaches every host through the standalone common play in 2024.2, which runs bring common along, what restarts and how to verify.
tags: [fluentd, cron, kolla-toolbox, common, reconfigure, tags, loop-notify, kolla-set-configs]
impact: [restarts-on-drift]
---

# Apply `common` changes (fluentd, cron, kolla_toolbox)

How to push changes of the `common` role (fluentd, cron, kolla_toolbox) to hosts. In 2024.2 `common` is still a play
of its own, tagged `common`, so `reconfigure -t common` reconfigures every host of the `common` group. Changed in
2024.2: the role's config step no longer pulls the fluentd image or reads its labels.

The page uses the definition of [drift](index.md#drift) of the Operations hub.

> [!NOTE]
> **Key answers**
>
> - **`reconfigure -t common` reconfigures every common host** [CODE] ([§2](#2-the-tag-does-nothing)). `common` reaches
>   a
>   host only through the "Apply role common" play: a run without tags, or a run whose tags include `common`
>   ([§3](#3-how-common-actually-reaches-hosts)). `-t nova` or `-t neutron` do not bring it along.
> - **Changed in 2024.2: the config step no longer pulls the fluentd image** [CODE]. The fluentd command, file and
>   user are fixed to `fluentd`, and the file is now `fluentd.conf` (2024.1: `td-agent.conf`), so the first 2024.2 run
>   restarts fluentd on every common host ([§3](#3-how-common-actually-reaches-hosts)).
> - **Batches:** `reconfigure` always runs with `kolla_serial=0` in 2024.2 ([F18](../reference/findings.md#f18)); to
>   batch, use `--limit` or `deploy -t common -e kolla_serial=N` ([§1.1](#11-apply-common-changes-fluentd-cron-kolla_toolbox)).

> [!WARNING]
> [R2](../risk/risk-register.md#r2): fleet-wide restarts after an `enable_*` change — see "Hidden coupling" in
> [§3](#3-how-common-actually-reaches-hosts). Since 2024.1, `enable_redis`, `enable_letsencrypt` and `enable_ovn` are
> among the flags that change the common configs.

## 1. Commands

### 1.1 Apply `common` changes (fluentd, cron, kolla_toolbox)

```bash
# 2024.2: common is its own play, tagged common (site.yml:88-103)
kolla-ansible reconfigure -i multinode -t common
kolla-ansible reconfigure -i multinode -t common --limit 'compute[0:49]'
# batches of N hosts: deploy runs the same tasks for this role and honours kolla_serial
kolla-ansible deploy -i multinode -t common -e kolla_serial=10
```

- The play targets the groups `cron`, `fluentd`, `kolla-logs` and `kolla-toolbox`, all children of `common`
  (control, network, compute, storage, monitoring) in the shipped inventory [CODE] (`site.yml:88-103`;
  `inventory/multinode:49-54`, `:202-212`). It runs with `serial: kolla_serial` (`site.yml:95`). Changed in 2024.2:
  `reconfigure` always passes `kolla_serial=0` after the user's `-e` (`kolla_ansible/cli/commands.py:126`), so only
  `deploy -e kolla_serial=N` batches it ([F18](../reference/findings.md#f18)). Since 2024.1, the play also sets `max_fail_percentage` from
  `common_max_fail_percentage`, then `kolla_max_fail_percentage`, then 100 (`site.yml:96-99`); with the default 100 it
  never stops the play early ([Controlled batches](controlled-batches.md)).
- The `chrony` tag used for this in Ussuri does not exist: there is no `chrony` role or play in 2024.2 (no
  `roles/chrony`, no `chrony` in `site.yml`).
- **Registry:** changed in 2024.2, the config step no longer pulls the fluentd image (no `ensure_image` in
  `roles/common/tasks/config.yml`); a recreate still pulls an absent image
  (`module_utils/kolla_docker_worker.py:341-363`).

## 2. The tag does nothing

Still not true in 2024.2. `roles/common/tasks/main.yml:1-2` is a bare `include_tasks: "{{ kolla_action }}.yml"` with
no tag and no `common_run` guard; the tag `common` is set on the play (`site.yml:100-101`). The tasks of a dynamic
include keep the include's parent block (ansible-core 2.17.14 `lib/ansible/plugins/strategy/__init__.py:823-834`), a
block extends its tags with those of its play (`lib/ansible/playbook/block.py:350-359`; `tags` is an `extend=True`
field, `lib/ansible/playbook/taggable.py:40`), and the included block is then filtered by tag
(`lib/ansible/plugins/strategy/linear.py:274`). The included `reconfigure.yml` tasks therefore carry `common` and run
[CODE]. Tag semantics: [Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code).

## 3. How `common` actually reaches hosts

- **Where it runs:** the `common` role (fluentd, cron, kolla_toolbox) runs only in the "Apply role common" play, on the
  hosts of `cron`, `fluentd`, `kolla-logs` and `kolla-toolbox` [CODE] (`site.yml:88-103`). No role declares `common` as
  a dependency (no `roles/*/meta` directory in 2024.2), and there is no `common_run` guard.

  | Command | Hosts that get `common` |
  |---|---|
  | `reconfigure` (no tag) | all hosts of the `common` group, in the common play (the first play after the prechecks play, `site.yml:77-103`) |
  | `-t nova` | none: the nova plays (`nova.yml:103-150`) do not include the `common` role [CODE] |
  | `-t neutron` | none (same reason) |
  | `-t chrony` | none: no play carries the tag in 2024.2, only the `always`-tagged plays (fact gathering, host grouping) run |
  | `-t haproxy` | none: the loadbalancer play (`site.yml:105-326`) does not include `common` |
  | `-t common` | all hosts of the `common` group (recommended way to push `common` changes) |
- **What it can change:**
  - `config.json` of the three containers (`config.yml:42-50`). Changed in 2024.2: fluentd's command is fixed to
    `fluentd -c /etc/fluentd/fluentd.conf -o /var/log/kolla/fluentd/fluentd.log`, and the host file it copies is
    `fluentd.conf` (`roles/common/templates/fluentd.json.j2:2-8`); with the 2024.1 kolla image, whose labels already
    said `fluentd`, the command string is unchanged, but the source path is new, so `config.json` changes on every
    common host at the first 2024.2 run. kolla_toolbox's command is `kolla_toolbox`, as in 2024.1
    (`roles/common/templates/kolla-toolbox.json.j2:2`);
  - `fluentd.conf` (fluentd inputs/outputs; 2024.1: `td-agent.conf`). It is built from `fluentd_input_openstack_services` (the `enable_*`
    flags of the OpenStack services, `roles/common/defaults/main.yml:154-210`) read by
    `conf/input/00-global.conf.j2:2-5`; the input files enabled by `enable_nova`/`enable_nova_libvirt_container`,
    `enable_prometheus_fluentd_integration`, and, since 2024.1, `enable_letsencrypt` and `enable_fluentd_systemd`
    (the journal) (`config.yml:97-117`); the OVN log inputs when `enable_ovn`, on the OVN hosts only
    (`roles/common/templates/conf/input/10-openvswitch.conf.j2:31-67`); the local syslog outputs of
    `syslog_facilities` (swift and haproxy, and the glance and neutron TLS proxies, each only on its own hosts,
    `roles/common/defaults/main.yml:82-104`); the Elasticsearch (`elasticsearch_address` defined) and OpenSearch
    (`enable_opensearch` or an external `opensearch_address`) outputs, now with `bulk_message_request_threshold` and
    `chunk_limit_size` (`roles/common/defaults/main.yml:147,152`); and custom files under
    `{{ node_custom_config }}/fluentd/` [CODE] (`roles/common/tasks/config.yml:52-151`);
  - `logrotate.conf` (cron, built from `cron_logrotate_services`, task at `roles/common/tasks/config.yml:153-218`);
  - the RabbitMQ Erlang cookie, `rabbitmq-env.conf` and `erl_inetrc` in kolla_toolbox (only with `enable_rabbitmq`,
    `config.yml:220-270`);
  - with Podman only, `/etc/tmpfiles.d/kolla.conf` on the host, followed by `systemd-tmpfiles --create`
    (`config.yml:30-40`);
  - container definitions of fluentd, cron and kolla_toolbox (image tag, volumes, environment, dimensions). As in
    2024.1, fluentd always mounts `/var/log/journal:/var/log/journal:ro` (`roles/common/defaults/main.yml:124`), and
    kolla_toolbox mounts `/run` with `:shared` only under Docker, plus `run_default_volumes_<engine>`
    (`roles/common/defaults/main.yml:22,111`; `group_vars/all.yml:168-175`).
- **What restarts:** any drift restarts **all three** containers on that host (loop-notify in `check-containers.yml`)
  [CODE] (`roles/common/tasks/check-containers.yml:2-15`, `compare_container` with a looped
  `notify: "Restart {{ item.key }} container"`; ansible-core 2.17.14 `lib/ansible/executor/task_executor.py:122-128`,
  `lib/ansible/plugins/strategy/__init__.py:640-665`;
  [Tags §2.4](../risk/tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code)). The
  `config.json` task is looped with the same `notify` (`roles/common/tasks/config.yml:42-50`).
  - **First 2024.2 run after 2024.1:** the changed fluentd `config.json` notifies the restart handlers, and by
    loop-notify the three common containers restart on every common host [CODE]. [F16](../reference/findings.md#f16)
    does not apply: the unit template is unchanged since 2024.1.
  - Changed in 2024.2: a change of `config.json`'s `command` alone is now seen by `kolla_set_configs --check`
    ([F19](../reference/findings.md#f19), [Kolla images §3.1](../concepts/kolla-images.md#31-what-is-compared))
    [CODE].
- **Impact:**
  - fluentd: log shipping gap. The Elasticsearch and OpenSearch outputs buffer to files under `/var/lib/fluentd/data`,
    the `fluentd_data` volume, which a restart or a recreate keeps (`roles/common/defaults/main.yml:123`;
    `roles/common/templates/conf/output/01-es.conf.j2:28-33`, `03-opensearch.conf.j2:28-33`). The tail read positions
    are in `/var/run/fluentd/`, on no volume (`roles/common/templates/conf/input/00-global.conf.j2:12`; kolla `docker/fluentd/Dockerfile.j2:41-42`):
    [NOT AVAILABLE] whether they survive a config-only restart and whether they are lost when the container is recreated
    (e.g. an image or volume change) ([Kolla images §5](../concepts/kolla-images.md#5-per-image-start-behaviour)).
  - cron: log rotation is delayed.
  - kolla_toolbox: no service template references it (only `roles/common/templates/kolla-toolbox.json.j2` names it
    under `roles/*/templates`); Kolla's own tasks use it through the `kolla_toolbox` module, which fails when the
    container is not running (`library/kolla_toolbox.py:150-153`, `:208-218`) [CODE]. Its command exits 0 on TERM
    or QUIT (kolla `docker/kolla-toolbox/kolla_toolbox.sh:3-16`).
  - **VM and API impact:** [NOT AVAILABLE]. None of the three is a container that [Tags
    §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites) traces to running
    VMs [CODE].
- **Hidden coupling:** enabling a service that appears in either list (most OpenStack services, e.g. barbican) changes
  `fluentd.conf` and/or `logrotate.conf` on *every* host ([Repository architecture
  §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard)). Since 2024.1 [CODE]:
  - `enable_redis` changes `logrotate.conf` on every cron host (`roles/common/tasks/config.yml:202`). With Octavia and
    the amphora driver, the jobboard is on by default (`group_vars/all.yml:951`) and the Octavia precheck requires
    `enable_redis` (`roles/octavia/tasks/precheck.yml:68-73`), so enabling Octavia can bring this change along;
  - `enable_letsencrypt` adds an input to `fluentd.conf` on every fluentd host (`config.yml:114-115`); its logrotate
    template is not in the logrotate list (`config.yml:160-209`), so `logrotate.conf` does not change;
  - `enable_ovn` changes `fluentd.conf` only on the hosts of the OVN groups
    (`roles/common/templates/conf/input/10-openvswitch.conf.j2:31-67`).

  The common containers restart on every common host whose file changed at the next run that includes the common
  play: any run without tags, or a run with `-t common`. A tagged run such as `-t nova` does not trigger it
  ([Reconfigure Nova §3](reconfigure-nova.md#3-what-changes-per-type-of-change-code)).

## 4. Sequence, risks and verification

- **Sequence on each reached host**, from `roles/common/tasks/deploy.yml:2-9` (`reconfigure.yml` imports it,
  `roles/common/tasks/reconfigure.yml:2`):
  1. config (`roles/common/tasks/config.yml:2-270`): config directories; CA certificates if
     `kolla_copy_ca_into_containers`; with Podman, the tmpfiles config; `config.json` ×3 (changed in 2024.2: no
     fluentd image step before it); custom fluentd files (found once, on the deploy host, `run_once` +
     `delegate_to: localhost`); `fluentd.conf`; cron `logrotate.conf`; RabbitMQ
     Erlang cookie, `rabbitmq-env.conf` and `erl_inetrc` for kolla_toolbox. `rabbitmq-env.conf` and `erl_inetrc`
     notify no handler (`config.yml:244-270`); a change to them is found by the next step, since both are listed in
     kolla_toolbox's `config.json` (`roles/common/templates/kolla-toolbox.json.j2:10-21`);
  2. check-containers: one looped `compare_container` over fluentd, kolla_toolbox and cron;
  3. bootstrap: `kolla_logs` volume and the `/var/log/kolla` link, now to `container_engine_volumes_path`
     (`roles/common/tasks/bootstrap.yml:1-16`; `group_vars/all.yml:159-161`);
  4. flush handlers, in definition order: Restart fluentd → Restart kolla-toolbox (→ toolbox `ansible --version`
     init, with `kolla_container_engine exec`) → Restart cron (`roles/common/handlers/main.yml:2`, `:18`, `:37-40`,
     `:42`).
- **`genconfig`** (`kolla_action=config`, `kolla_ansible/cli/commands.py:111`) runs `config.yml` only: no restart, since every
  restart handler carries `when: kolla_action != "config"` (`roles/common/handlers/main.yml:15-16`); changed in 2024.2, it no
  longer pulls the fluentd image [CODE].
- **Hosts, parallelism:** all reached hosts at once, unless batched with `--limit` or `deploy -e kolla_serial=N`
  (`serial: kolla_serial`, `site.yml:95`; `reconfigure` forces 0, [R31](../risk/risk-register.md#r31)).
- **Interruption:** one stop/start per container. With Docker, a restart goes through the container's systemd unit
  and a recreate stops it through the unit when one exists; the unit's `ExecStop` is `<engine> stop <name> -t
  <graceful_timeout>`, with `docker_graceful_timeout: 60` (`module_utils/kolla_docker_worker.py:415-431`,
  `:439-459`; `module_utils/kolla_systemd_worker.py:32`; `group_vars/all.yml:142,154`; [Repository architecture
  §6](../concepts/repository-architecture.md#6-custom-modules--container-lifecycle-via-kolla_container)). A recreate
  pulls the image first when it is absent (`module_utils/kolla_docker_worker.py:341-363`). Log shipping pauses, cron
  rotation is delayed, and Kolla's own `kolla_toolbox` tasks fail while the container is not running. [NOT AVAILABLE]
  Whether VMs, APIs, networking or storage are affected ([§3](#3-how-common-actually-reaches-hosts)).
- **Risks:** [R2](../risk/risk-register.md#r2) (fleet-wide restarts after an `enable_*` change),
  [R25](../risk/risk-register.md#r25) (`-t common` mistaken for a reconfigure; in 2024.2 `-t common` does reconfigure,
  see [§2](#2-the-tag-does-nothing)), [R31](../risk/risk-register.md#r31) (`kolla_serial` ignored by `reconfigure`).
- **Verification:**
  - before: `genconfig`, then `docker exec -u root <c> /usr/local/bin/kolla_set_configs --check; echo $?` in each of
    `fluentd`, `cron` and `kolla_toolbox` (`podman exec` with Podman; 1 in any of them = all three will restart, by
    loop-notify; a `logrotate.conf`-only change, e.g. toggling `enable_redis`, shows up only in `cron`). The check
    does not cover image, volume or unit-file changes; since 2024.2 it covers `command` changes;
  - after: `docker ps --filter name=fluentd --filter name=cron --filter name=kolla_toolbox` shows fresh start times;
    `docker logs fluentd` has no parse errors; logs still reach the configured output.

## Related

- [Risk register](../risk/risk-register.md) — the risks this page names: [R2](../risk/risk-register.md#r2) (fleet-wide
  restarts after an `enable_*` change) and [R25](../risk/risk-register.md#r25) (`-t common` mistaken for a
  reconfigure)
- [Common: fluentd, cron, kolla_toolbox](../components/common.md) — service card and where to look
- [Chrony](../components/chrony.md) — the Ussuri tag used to push `common` changes; the role does not exist in 2024.2
- [Pre-execution checklist](pre-execution-checklist.md) — the checks before every production run
- [Controlled batches](controlled-batches.md) — `genconfig` first, then batches; `max_fail_percentage`
- [Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code) — dynamic `include_tasks` and tag
  inheritance: the tag semantics behind §2
- [Repository architecture §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard) —
  the `common` role and the `common_run` guard (gone since 2023.1)
- [Why a small change creates a large workload](../risk/small-change-large-workload.md) —
  `enable_<new service>: yes` changes fluentd/logrotate on every host
