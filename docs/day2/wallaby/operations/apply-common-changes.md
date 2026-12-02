---
title: Apply common changes (fluentd, cron, kolla_toolbox)
description: How -t common reconfigure pushes common changes in Wallaby, where the common play runs, what restarts and how to verify.
tags: [fluentd, cron, kolla-toolbox, reconfigure, tags, loop-notify, kolla-set-configs]
impact: [restarts-on-drift]
---

# Apply `common` changes (fluentd, cron, kolla_toolbox)

How to push changes of the `common` role (fluentd, cron, kolla_toolbox) to hosts. In Wallaby `common` is a play of
its own, tagged `common`, so `-t common reconfigure` is the command. The Ussuri workaround (`-t chrony`) no longer
reaches `common`.

The page uses the definition of [drift](index.md#drift) of the Operations hub.

> [!NOTE]
> **Key answers**
>
> - **`-t common reconfigure` reconfigures the common containers on every host of the common play** [CODE]
>   ([§2](#2-the-tag-does-nothing)). A service tag such as `-t nova` or `-t chrony` no longer runs `common`; an untagged
>   run does ([§3](#3-how-common-actually-reaches-hosts)).

> [!WARNING]
> [R2](../risk/risk-register.md#r2): fleet-wide restarts after an `enable_*` change — see "Hidden coupling" in
> [§3](#3-how-common-actually-reaches-hosts).

## 1. Commands

### 1.1 Apply `common` changes (fluentd, cron, kolla_toolbox)

```bash
# Wallaby: common is its own play (site.yml:111-122), selected by its tag
kolla-ansible -i multinode -t common reconfigure
kolla-ansible -i multinode -t common reconfigure --limit 'compute[0:49]'
```

- Only the common play runs (plus the plays tagged `always`: facts and grouping); no other service is reconfigured.
- The play has `serial: kolla_serial` (`site.yml:101`), so `-e kolla_serial=…` batches it as well.

## 2. The tag does nothing

The heading is kept from the Ussuri study, where `-t common` was a no-op ([F2](../reference/findings.md#f2)). **No
longer holds in Wallaby** [CODE]. `roles/common/tasks/main.yml:1-2` is a dynamic `include_tasks` of
`{{ kolla_action }}.yml`, as before, but the role now runs in the play `Apply role common` (`site.yml:94-105`), which
carries the tag `common`. The included tasks inherit the tags of their parent blocks up to the play (ansible-base 2.10.17
`lib/ansible/playbook/block.py:329-360`), so `-t common reconfigure` selects them and reconfigures the hosts of the
play: the `cron`, `fluentd`, `kolla-logs` and `kolla-toolbox` groups, all children of `common` in the example
inventories (`inventory/multinode:48-53,268-279`) [CODE]. Tag semantics: [Tags
§2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code).

## 3. How `common` actually reaches hosts

- **Where it runs:** the `common` role (fluentd, cron, kolla_toolbox) runs once per run, in its own play, on the hosts
  of the `cron`, `fluentd`, `kolla-logs` and `kolla-toolbox` groups (`site.yml:94-105`). No role has a `meta/`
  dependency on it any more ([Repository architecture
  §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard)).

  | Command | Hosts that get `common` |
  |---|---|
  | `reconfigure` (no tag) | every host of the common play (all node types of the example inventory), before the chrony play |
  | `-t common` | the same hosts, and nothing else runs |
  | `-t nova`, `-t neutron`, `-t chrony`, `-t haproxy`, any other service tag | none: the common play carries only the tag `common` |
- **What it can change:**
  - `td-agent.conf` (fluentd inputs/outputs). It is built from the `enable_*` flags of the services in
    `fluentd_input_openstack_services`, `enable_swift`/`enable_haproxy` (local outputs on swift and haproxy hosts
    only), `glance_enable_tls_backend` (glance-tls-proxy output on every host), the fluentd image's `fluentd_version`
    label (selects the rewrite filter, 0.12 if absent), custom files under `{{ node_custom_config }}/fluentd/` and the
    Elasticsearch/Monasca settings;
  - `logrotate.conf` (cron, built from `cron_logrotate_services`);
  - the RabbitMQ erlang cookie in kolla_toolbox;
  - container definitions of fluentd, cron and kolla_toolbox (image tag, volumes).
- **What restarts:** any drift restarts **all three** containers on that host (loop-notify in `check-containers.yml`)
  [CODE] (`roles/common/tasks/check-containers.yml:2-17`; [Tags
  §2.4](../risk/tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code)).
- **Impact:**
  - fluentd: log shipping gap. The Elasticsearch and Monasca outputs buffer to files under `/var/lib/fluentd/data`, the
    `fluentd_data` volume, which a restart or a recreate keeps (`roles/common/defaults/main.yml:115`;
    `roles/common/templates/conf/output/01-es.conf.j2:28-31`, `02-monasca.conf.j2:15-17`). The tail read positions are
    in `/var/run/<fluentd_binary>/`, on no volume (`roles/common/templates/conf/input/00-global.conf.j2:14`):
    [NOT AVAILABLE] whether they survive a config-only restart and whether they are lost when the container is recreated
    (e.g. an image or volume change) ([Kolla images §5](../concepts/kolla-images.md#5-per-image-start-behaviour)).
  - cron: log rotation is delayed.
  - kolla_toolbox: no service template references it (`roles/*/templates`); Kolla's own tasks use it [CODE].
  - **VM and API impact:** [NOT AVAILABLE]. None of the three is a container that [Tags
    §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites) traces to running
    VMs [CODE].
- **Hidden coupling:** enabling a service that appears in either list (most OpenStack services, e.g. barbican) changes
  `td-agent.conf` and/or `logrotate.conf` on *every* host ([Repository architecture
  §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard)). The common containers
  In Wallaby they change only when the common play runs: enabling a service with `-t <service> deploy` leaves
  `td-agent.conf` and `logrotate.conf` stale on every host until the next untagged run or `-t common` run, which then
  restarts the common containers fleet-wide [CODE]. Run `-t common reconfigure` (in batches) right after an
  `enable_*` change, so the restart happens when you choose.

## 4. Sequence, risks and verification

- **Sequence on each host of the common play**, from `roles/common/tasks/deploy.yml:2-9`:
  1. config: config directories; fluentd image label check; `config.json` ×3; custom fluentd files; `td-agent.conf`;
     cron `logrotate.conf`; RabbitMQ Erlang cookie and env files for kolla_toolbox;
  2. check-containers: one looped `compare_container` over fluentd, kolla_toolbox and cron;
  3. bootstrap: `kolla_logs` volume and the `/var/log/kolla` link;
  4. flush handlers, in definition order: Restart fluentd → Restart kolla-toolbox (→ toolbox `ansible --version`
     init) → Restart cron.
- **Hosts, parallelism:** all reached hosts at once, unless batched.
- **Interruption:** one stop/start per container (stop up to 10 s, [Repository architecture
  §6](../concepts/repository-architecture.md#6-custom-modules--container-lifecycle-via-kolla_docker)). Log shipping
  pauses, cron rotation is delayed, and Kolla's own `kolla_toolbox` tasks wait. [NOT AVAILABLE] Whether VMs, APIs,
  networking or storage are affected ([§3](#3-how-common-actually-reaches-hosts)).
- **Risks:** [R2](../risk/risk-register.md#r2) (fleet-wide restarts after an `enable_*` change),
  [R25](../risk/risk-register.md#r25) (`-t common` mistaken for a reconfigure; no longer holds since Victoria).
- **Verification:**
  - before: `genconfig`, then `docker exec -u root <c> /usr/local/bin/kolla_set_configs --check; echo $?` in each of
    `fluentd`, `cron` and `kolla_toolbox` (1 in any of them = all three will restart, by loop-notify; a
    `logrotate.conf`-only change, e.g. toggling `enable_chrony` or `enable_mariadb`, shows up only in `cron`). The
    check does not cover image or volume changes;
  - after: `docker ps --filter name=fluentd --filter name=cron --filter name=kolla_toolbox` shows fresh start times;
    `docker logs fluentd` has no parse errors; logs still reach the configured output.

## Related

- [Risk register](../risk/risk-register.md) — the risks this page names: [R2](../risk/risk-register.md#r2) (fleet-wide
  restarts after an `enable_*` change) and [R25](../risk/risk-register.md#r25) (`-t common` mistaken for a
  reconfigure; no longer holds since Victoria)
- [Common: fluentd, cron, kolla_toolbox](../components/common.md) — service card and where to look
- [Pre-execution checklist](pre-execution-checklist.md) — the checks before every production run
- [Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code) — dynamic `include_tasks` and tag
  inheritance: the tag semantics behind §2
- [Repository architecture §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard) —
  the common play that replaced the `common_run` guard
- [Why a small change creates a large workload](../risk/small-change-large-workload.md) —
  `enable_<new service>: yes` changes fluentd/logrotate on every host
