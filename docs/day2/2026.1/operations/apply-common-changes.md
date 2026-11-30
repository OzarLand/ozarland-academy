---
title: Apply common changes (fluentd, cron, kolla_toolbox)
description: How the four plays that replace the common role in 2026.1 (logs, kolla_toolbox, cron, fluentd) reach every host, which tags reach which play, what restarts and how to verify.
tags: [fluentd, cron, kolla-toolbox, common, logs, reconfigure, tags, kolla-set-configs]
impact: [restarts-on-drift]
---

# Apply `common` changes (fluentd, cron, kolla_toolbox)

How to push changes of fluentd, cron and kolla_toolbox to hosts. **Changed in 2026.1:** the `common` role is split into
four roles with a play each, `logs`, `kolla_toolbox`, `cron` and `fluentd` (`site.yml:84-140`), and only the first two
carry the tag `common`. `-t common reconfigure` therefore no longer updates fluentd or cron.

The page uses the definition of [drift](index.md#drift) of the Operations hub.

> [!NOTE]
> **Key answers**
>
> - **Changed in 2026.1: `-t common` reaches `logs` and `kolla_toolbox` only** [CODE]. Use
>   `-t common,cron,fluentd` to reach all four plays, or a run without tags ([§1.1](#11-apply-common-changes-fluentd-cron-kolla_toolbox),
>   [§2](#2-the-tag-does-nothing), [F2](../reference/findings.md#f2)).
> - **Since 2025.1: only the container that differs restarts** [CODE]. The restart decision is the shared
>   `service-check-containers` role, which notifies the handlers of the changed containers only
>   ([§3](#3-how-common-actually-reaches-hosts), [F1](../reference/findings.md#f1)).
> - **New in 2026.1: the toolbox comes first at the upgrade** [CODE]. Every other role's `kolla_toolbox` tasks need the
>   2026.1 toolbox image, and the inventory groups `kolla-logs` and `kolla-toolbox` are renamed `kolla_logs` and
>   `kolla_toolbox` ([§4](#4-sequence-risks-and-verification), [F23](../reference/findings.md#f23)).

> [!WARNING]
> [R2](../risk/risk-register.md#r2): fleet-wide restarts after an `enable_*` change — see "Hidden coupling" in
> [§3](#3-how-common-actually-reaches-hosts). [R25](../risk/risk-register.md#r25) applies again in 2026.1: a
> `-t common` run succeeds and leaves fluentd and cron unchanged.

## 1. Commands

### 1.1 Apply `common` changes (fluentd, cron, kolla_toolbox)

```bash
# 2026.1: four plays; -t common reaches logs and kolla_toolbox only (site.yml:84-140)
kolla-ansible reconfigure -i multinode -t common,cron,fluentd
kolla-ansible reconfigure -i multinode -t cron,fluentd --limit 'compute[0:49]'
# 2025.1 form, no longer enough: kolla-ansible reconfigure -i multinode -t common
```

- The four plays target the groups `kolla_logs`, `kolla_toolbox`, `cron` and `fluentd` (the last also
  `&enable_fluentd_True`), all children of `common` (control, network, compute, storage, monitoring) in the shipped
  inventory [CODE] (`site.yml:84-140`; `inventory/multinode:49-54`, `:187-197`). Each runs with
  `serial: kolla_serial` (`site.yml:87`, `:102`, `:117`, `:132`), but **`reconfigure` always passes `kolla_serial=0`**
  (`kolla_ansible/cli/commands.py:143-155`, [F19](../reference/findings.md#f19)), so the plays are batched only with
  `--limit`, or with `deploy -e kolla_serial=N`, which renders and applies the same ([F5](../reference/findings.md#f5);
  [Controlled batches](controlled-batches.md)). Each play's `max_fail_percentage` comes from its own variable
  (`logs_`, `common_` for the toolbox, `cron_`, `fluentd_max_fail_percentage`), then `kolla_max_fail_percentage`, then
  100 (`site.yml:88-91`, `:103-106`, `:118-121`, `:133-136`); with the default 100 it never stops a play early.
- The `chrony` tag used for this in Ussuri does not exist: there is no `chrony` role or play in 2026.1 (no
  `roles/chrony`, no `chrony` in `site.yml`).
- **Registry:** since 2025.1 the config step no longer pulls or reads the fluentd image [CODE]. The image is needed only
  when a container is created or recreated.

## 2. The tag does nothing

**Partly true again in 2026.1** [CODE]. `-t common` is not a no-op: the `logs` and `kolla_toolbox` plays carry the play
tag `common` (`site.yml:92-94`, `:107-109`), and the tasks of each role's bare `include_tasks: "{{ kolla_action }}.yml"`
(`roles/kolla_toolbox/tasks/main.yml:2-3`) inherit it: a block extends its tags with those of its parents up to the
play (ansible-core 2.20.12 `lib/ansible/playbook/block.py:250-300`; `tags` is an extending field,
`lib/ansible/playbook/taggable.py:46`), and the included block is then filtered by tag
(`lib/ansible/plugins/strategy/linear.py:274`). But the `cron` and `fluentd` plays carry only `cron` and `fluentd`
(`site.yml:122-123`, `:137-138`), so for a logging or logrotate change `-t common` does nothing, and says nothing about
it. Tag semantics: [Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code).

## 3. How `common` actually reaches hosts

- **Where it runs:** each role runs only in its own play [CODE] (`site.yml:84-140`). No role declares them as a
  dependency (no `roles/*/meta` directory in 2026.1), and there is no `common_run` guard.

  | Command | Plays that run |
  |---|---|
  | `reconfigure` (no tag) | all four, right after the prechecks play (`site.yml:73-140`) |
  | `-t common` | `logs` and `kolla_toolbox` |
  | `-t cron`, `-t fluentd` | that play only |
  | `-t common,cron,fluentd` | all four (recommended way to push these changes) |
  | `-t nova`, `-t neutron` | none: the nova and neutron plays do not include these roles [CODE] |
  | `-t chrony` | none: no play carries the tag in 2026.1, only the `always`-tagged plays (fact gathering, host grouping) run |
  | `-t haproxy` | none: the loadbalancer play (`site.yml:142-386`) does not include them |
- **What it can change:**
  - `config.json` of the three containers (e.g. `roles/cron/tasks/config.yml:20-26`). fluentd's command is fixed:
    `fluentd -c /etc/fluentd/fluentd.conf -o /var/log/kolla/fluentd/fluentd.log`
    (`roles/fluentd/templates/fluentd.json.j2:2-8`). With `kolla_copy_ca_into_containers`, each of the three files
    copies the CA certificates to `/var/lib/kolla/share/ca-certificates` (`roles/cron/templates/cron.json.j2:10-16`,
    `roles/fluentd/templates/fluentd.json.j2:9-15`, `roles/kolla_toolbox/templates/kolla-toolbox.json.j2:33-39`);
  - `fluentd.conf` (fluentd play). It is built from `fluentd_input_openstack_services` (the `enable_*` flags of the
    OpenStack services, `roles/fluentd/defaults/main.yml:77-125`) read by `conf/input/00-global.conf.j2:2-5` and
    `conf/input/13-uwsgi.conf.j2:2-6`; the input files enabled by `enable_keystone_federation`, `enable_ironic`,
    `enable_skyline`, `enable_nova`/`enable_nova_libvirt_container`, `enable_prometheus_fluentd_integration`,
    `enable_letsencrypt`, `enable_fluentd_systemd` (the journal) and `enable_valkey`
    (`roles/fluentd/tasks/config.yml:79-103`); the OVN log inputs when `enable_ovn`, on the OVN hosts only
    (`roles/fluentd/templates/conf/input/10-openvswitch.conf.j2:31-84`); the local syslog outputs of
    `syslog_facilities` (`roles/fluentd/defaults/main.yml:43`); the Elasticsearch and OpenSearch outputs, with
    `bulk_message_request_threshold` and `chunk_limit_size` (`roles/fluentd/defaults/main.yml:70,75`); and custom files
    under `{{ node_custom_config }}/fluentd/` [CODE] (`roles/fluentd/tasks/config.yml:38-131`). **Changed in 2026.1:**
    the OpenSearch output lists every host of the `opensearch` group instead of one address, and in 22.2.0 ignores
    `opensearch_address` (`roles/fluentd/templates/conf/output/03-opensearch.conf.j2:1-6`; [Known bugs and
    limitations](../troubleshooting/known-bugs-and-limitations.md));
  - `logrotate.conf` (cron play, built from `cron_logrotate_services`, task at `roles/cron/tasks/config.yml:28-88`). A
    file at `{{ node_custom_config }}/cron/<host>/cron-logrotate-global.conf` or
    `{{ node_custom_config }}/cron/cron-logrotate-global.conf` replaces the template (`:85-88`);
  - in kolla_toolbox (kolla_toolbox play): the RabbitMQ Erlang cookie, `rabbitmq-env.conf` and `erl_inetrc` (only with
    `enable_rabbitmq`, `roles/kolla_toolbox/tasks/config.yml:28-74`) and, **new in 2026.1**, `clouds.yaml` (`:76-83`);
  - on CentOS and Rocky hosts, the host directory `/var/log/journal` (fluentd play,
    `roles/fluentd/tasks/config.yml:20-28`; EL10 only in 2025.1);
  - the `kolla_logs` volume and the `/var/log/kolla` link (logs play, `roles/logs/tasks/main.yml:2-17`, `deploy` and
    `reconfigure` only);
  - container definitions of fluentd, cron and kolla_toolbox (image tag, volumes, environment, dimensions). fluentd
    mounts `/var/log/journal:/var/log/journal:ro` (`roles/fluentd/defaults/main.yml:55`); kolla_toolbox mounts `/run`
    with `:shared` only under Docker, plus `run_default_volumes_<engine>` (`roles/kolla_toolbox/defaults/main.yml:13,29`;
    `group_vars/all/common.yml:81-88`).
  - **No longer here in 2026.1:** `kolla.target` and the Podman `/etc/tmpfiles.d/kolla.conf`, which `bootstrap-servers`
    writes (collection `roles/baremetal/tasks/post-install.yml:47-52`, `roles/podman/tasks/config.yml:88-94`).
- **What restarts:** only the containers that differ [CODE]. Each `check-containers.yml` imports
  `service-check-containers` (`roles/cron/tasks/check-containers.yml:2-4`), whose looped `compare_container` carries no
  `notify` and whose next task notifies `Restart <name> container` for the changed items only
  (`roles/service-check-containers/tasks/main.yml:4-42`; [Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code)).
  The config tasks notify nothing. `compare_container` runs `kolla_set_configs --check` in the container, which also
  compares the `command` ([Kolla images §3.1](../concepts/kolla-images.md#31-what-is-compared)), and **since 2026.1**
  returns the reasons under `comparison_failures` (`module_utils/kolla_container_worker.py:61-85`).
  - **First 2026.1 run after 2025.1:** the toolbox differs by its image and its new `clouds.yaml`; fluentd differs
    when OpenSearch is enabled (the new output) [CODE]. No unit-file change this time ([F16](../reference/findings.md#f16)).
  - A `permissions`-only change of `config.json` is still not seen by the check ([Kolla images
    §3.2](../concepts/kolla-images.md#32-what-is-still-not-compared)).
- **Impact:**
  - fluentd: log shipping gap. The Elasticsearch and OpenSearch outputs buffer to files under `/var/lib/fluentd/data`,
    the `fluentd_data` volume, which a restart or a recreate keeps (`roles/fluentd/defaults/main.yml:54`;
    `roles/fluentd/templates/conf/output/01-es.conf.j2:34-39`, `roles/fluentd/templates/conf/output/03-opensearch.conf.j2:24-29`).
    The tail read positions are in `/var/run/fluentd/`, on no volume (`roles/fluentd/templates/conf/input/00-global.conf.j2:13`):
    [NOT AVAILABLE] whether they survive a config-only restart and whether they are lost when the container is
    recreated ([Kolla images §5](../concepts/kolla-images.md#5-per-image-start-behaviour)).
  - cron: log rotation is delayed.
  - kolla_toolbox: Kolla's own tasks use it through the `kolla_toolbox` module, which fails when the container is not
    running (`library/kolla_toolbox.py:240-249`) or, **since 2026.1**, has no `ansible-runner` (`:369-376`) [CODE]. Its
    command exits 0 on TERM or QUIT (kolla `docker/kolla-toolbox/kolla_toolbox.sh:3-16`).
  - **VM and API impact:** [NOT AVAILABLE]. None of the three is a container that [Tags
    §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites) traces to running
    VMs [CODE].
- **Hidden coupling:** enabling a service that appears in either list (most OpenStack services, e.g. barbican) changes
  `fluentd.conf` and/or `logrotate.conf` on *every* host ([Repository architecture
  §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard)). In 2026.1 [CODE]:
  - `enable_valkey` changes both files on every host (`roles/fluentd/tasks/config.yml:102-103`,
    `roles/cron/tasks/config.yml:73`). With Octavia and the amphora driver, the jobboard is on by default
    (`group_vars/all/octavia.yml:4`) and the Octavia precheck now requires Valkey (`roles/octavia/tasks/precheck.yml:69-75`),
    so enabling Octavia brings this change along;
  - `enable_letsencrypt` adds an input to `fluentd.conf` on every fluentd host (`roles/fluentd/tasks/config.yml:96-97`);
    its logrotate template is not in the logrotate list (`roles/cron/tasks/config.yml:35-78`);
  - `enable_ovn` changes `fluentd.conf` only on the hosts of the OVN groups
    (`roles/fluentd/templates/conf/input/10-openvswitch.conf.j2:31-84`).

  The changed containers restart at the next run that includes their play: any run without tags, or a run with
  `-t cron`, `-t fluentd` or `-t common` as relevant. A tagged run such as `-t nova` does not trigger it
  ([Reconfigure Nova §3](reconfigure-nova.md#3-what-changes-per-type-of-change-code)).

## 4. Sequence, risks and verification

- **Sequence:** the four plays run one after the other, each over all its hosts: `logs`, then `kolla_toolbox`, then
  `cron`, then `fluentd` (`site.yml:84-140`). In each of the last three, the role's `deploy.yml` (which
  `reconfigure.yml` imports, e.g. `roles/cron/tasks/reconfigure.yml:2-3`) runs on each host:
  1. config (`roles/kolla_toolbox/tasks/config.yml:2-83`, `roles/cron/tasks/config.yml:2-98`,
     `roles/fluentd/tasks/config.yml:2-141`); custom fluentd files are found once, on the deploy host (`run_once` +
     `delegate_to: localhost`, `:38-68`). None of these tasks notifies a handler; a change is found by the next step,
     since the files are listed in the containers' `config.json`;
  2. check-containers: `service-check-containers`, one `compare_container` per enabled container, then one task that
     notifies the handlers of the changed ones;
  3. bootstrap: an empty `bootstrap.yml` in each role;
  4. flush handlers: `Restart kolla-toolbox container`, followed by the toolbox `ansible --version` init through
     `kolla_container_engine exec` (`roles/kolla_toolbox/handlers/main.yml:2-25`), `Restart cron container`
     (`roles/cron/handlers/main.yml:2`) or `Restart fluentd container` (`roles/fluentd/handlers/main.yml:2`).
     **Changed in 2026.1:** each restart happens in its own play, so the toolbox restarts on every host before cron and
     fluentd are even configured (2025.1 order: fluentd, toolbox, cron, in one flush).
- **At the upgrade (new in 2026.1):** rename the inventory groups `kolla-logs` and `kolla-toolbox` before the run; with
  the old names the `logs` and `kolla_toolbox` plays have no hosts and nothing fails until the next `kolla_toolbox`
  task of another role ([Q24](../troubleshooting/open-questions.md#q24)). Update the toolbox before any tagged run of
  another service ([F23](../reference/findings.md#f23)).
- **`genconfig`** (`kolla_action=config`, `kolla_ansible/cli/commands.py:128-140`) runs `config.yml` only
  (`roles/cron/tasks/main.yml:2-3`): no check, so no restart, and no image pull [CODE].
- **Hosts, parallelism:** all reached hosts at once, play by play, unless batched with `--limit` or
  `deploy -e kolla_serial=N` ([§1.1](#11-apply-common-changes-fluentd-cron-kolla_toolbox)).
- **Interruption:** one stop/start per changed container. A restart goes through the container's systemd unit and a
  recreate stops it through the unit when one exists; the unit's `ExecStop` is `<engine> stop <name> -t
  <graceful_timeout>`, with `docker_graceful_timeout: 60` (`module_utils/kolla_docker_worker.py:431-447`, `:455-475`;
  `module_utils/kolla_systemd_worker.py:33`; `group_vars/all/common.yml:55,67`; [Repository architecture
  §6](../concepts/repository-architecture.md#6-custom-modules--container-lifecycle-via-kolla_container)). A recreate
  pulls the image first when it is absent (`module_utils/kolla_docker_worker.py:357-379`). Log shipping pauses, cron
  rotation is delayed, and Kolla's own `kolla_toolbox` tasks fail while the container is not running. [NOT AVAILABLE]
  Whether VMs, APIs, networking or storage are affected ([§3](#3-how-common-actually-reaches-hosts)).
- **Risks:** [R2](../risk/risk-register.md#r2) (fleet-wide restarts after an `enable_*` change),
  [R25](../risk/risk-register.md#r25) (`-t common` mistaken for a fluentd or cron reconfigure, again in 2026.1, see
  [§2](#2-the-tag-does-nothing)), [F23](../reference/findings.md#f23) (the toolbox image at the upgrade).
- **Verification:**
  - before: `genconfig`, then `docker exec -u root <c> /usr/local/bin/kolla_set_configs --check; echo $?` in each of
    `fluentd`, `cron` and `kolla_toolbox` (`podman exec` with Podman). 1 in one of them = that container will restart;
    a `logrotate.conf`-only change shows up only in `cron`. The check covers the files and the command; it does not
    cover image, volume or unit-file changes, which `compare_container` compares itself, and lists with `-v` under
    `comparison_failures`. `kolla-ansible check -t common,cron,fluentd` reports missing or stopped containers, not
    pending changes; in 22.2.0 it misses unhealthy ones ([F25](../reference/findings.md#f25));
  - after: `docker ps --filter name=fluentd --filter name=cron --filter name=kolla_toolbox` shows fresh start times
    for the changed containers; `docker logs fluentd` has no parse errors; logs still reach the configured output.

## Related

- [Risk register](../risk/risk-register.md) — the risks this page names: [R2](../risk/risk-register.md#r2) (fleet-wide
  restarts after an `enable_*` change) and [R25](../risk/risk-register.md#r25) (`-t common` mistaken for a
  fluentd or cron reconfigure)
- [Common: logs, kolla_toolbox, cron, fluentd](../components/common.md) — service card and where to look
- [Chrony](../components/chrony.md) — the Ussuri tag used to push `common` changes; the role does not exist in 2026.1
- [Pre-execution checklist](pre-execution-checklist.md) — the checks before every production run
- [Controlled batches](controlled-batches.md) — `genconfig` first, then batches; `kolla_serial` and `--limit`
- [Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code) — dynamic `include_tasks` and tag
  inheritance: the tag semantics behind §2
- [Repository architecture §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard) —
  the `common` role and the `common_run` guard (gone since 2023.1)
- [Why a small change creates a large workload](../risk/small-change-large-workload.md) —
  `enable_<new service>: yes` changes fluentd/logrotate on every host
