---
title: Technical findings
description: The headline findings of the Kolla-Ansible wallaby-eol study, F1 to F20, with evidence and why each matters; F2 and F11 no longer hold, F18 to F20 are new in Wallaby.
tags: [evidence, loop-notify, tags, limit, serial, images, kolla-set-configs, one-shot, reconfigure, nova, neutron, docker]
remember:
  - "Restart blast radius is per role-on-host, not per container: a nova-compute-only change restarts <code>nova_libvirt</code> and <code>nova_ssh</code>. <span class=\"ev ev-code\">CODE</span>"
  - "<code>-t common</code> is no longer a no-op in Wallaby: <code>common</code> is a play of its own, which <code>-t common</code> selects and a service tag skips. <span class=\"ev ev-code\">CODE</span>"
  - "<code>docker_graceful_timeout</code> is ignored: every stop sends SIGKILL to a container still running 10 s after SIGTERM. <span class=\"ev ev-code\">CODE</span>"
  - "Same-tag image rebuilds are not picked up by <code>deploy</code>/<code>reconfigure</code>/<code>upgrade</code>: only absent images are pulled; an explicit <code>pull</code> is required. <span class=\"ev ev-code\">CODE</span>"
  - "<code>--limit</code> does not confine actions: \"only the new compute\" still executes DB-sync containers on a controller. <span class=\"ev ev-code\">CODE</span>"
quiz:
  - q: "In Wallaby, how long does a container still running after SIGTERM get before it is killed on a stop?"
    options: ["60 s, the value of <code>docker_graceful_timeout</code>", "10 s: the <code>kolla_docker</code> argument defaults override <code>common_options</code>"]
    answer: 1
    explain: "<code>docker_graceful_timeout</code> and <code>docker_client_timeout</code> are ignored <span class=\"ev ev-code\">CODE</span>: the argument defaults (10 s, 120 s) override <code>common_options</code>, so every stop sends SIGKILL to a container still running 10 s after SIGTERM. The release note claiming 60 s has no effect."
    see: "f3--docker_graceful_timeout-and-docker_client_timeout-are-ignored"
  - q: "In Wallaby, what does <code>-t common</code> do?"
    options: ["Nothing: it is a no-op, because tags on the dynamic <code>include_tasks</code> do not propagate to the included tasks", "It renders the common configs and restarts what changed"]
    answer: 1
    explain: "F2 no longer holds since Victoria <span class=\"ev ev-code\">CODE</span>: <code>common</code> is a play of its own tagged <code>common</code>, whose included tasks inherit the play tag. A service tag such as <code>-t nova</code> no longer runs it."
    see: "f2---t-common-is-a-no-op"
  - q: "In Wallaby, with default flags, does <code>reconfigure</code> run Neutron's DB sync?"
    options: ["Yes: as for most services, it re-runs the DB-sync bootstrap container", "Only when <code>neutron_enable_rolling_upgrade</code> is left at its default", "No: with the default <code>neutron_enable_rolling_upgrade: \"yes\"</code>, <code>bootstrap_neutron</code> runs on <code>deploy</code> but is skipped on <code>reconfigure</code>"]
    answer: 0
    explain: "The Ussuri Neutron exception is gone since Victoria <span class=\"ev ev-code\">CODE</span>: <code>bootstrap_neutron</code> has no condition any more and runs on every <code>deploy</code> and <code>reconfigure</code>, migrating neutron and each enabled subproject."
    see: "f5--reconfigure--deploy"
---

# Technical findings

The study consolidates three things. This page holds the first:

1. what was established and how (evidence level): the headline findings below;
2. implementation limitations and bugs found in `wallaby-eol`: [Known bugs and
   limitations](../troubleshooting/known-bugs-and-limitations.md);
3. what the sources do not establish: [Open questions](../troubleshooting/open-questions.md) and [What is not
   known](../troubleshooting/what-is-not-known.md).

> [!NOTE]
> **Key answers**
>
> - **Twenty headline findings ([F1–F20](#f1))**, each with its evidence and why it matters, among them loop-notify
>   amplification ([F1](#f1)), the ignored stop timeout ([F3](#f3)), same-tag image rebuilds ([F4](#f4)) and
>   `reconfigure` = `deploy` ([F5](#f5)) ([Headline findings](#headline-findings)). Two Ussuri findings no longer hold
>   in Wallaby: the `-t common` no-op ([F2](#f2)) and the `ml2_conf.ini` merge into the OVS agent ([F11](#f11)). Since
>   Victoria: healthcheck settings are part of the container comparison ([F16](#f16), on many more containers in
>   Wallaby), and Octavia's auto-configuration is on by default and replaces operator-set amphora resource ids
>   ([F17](#f17)). New in Wallaby: the first run recreates `nova_libvirt` on every compute ([F18](#f18)),
>   `bootstrap-servers` rewrites `daemon.json` and restarts Docker ([F19](#f19)), and the prechecks refuse a running
>   chrony container now that chrony is off by default ([F20](#f20)).

Evidence levels: **[CODE]** and **[NOT AVAILABLE]**, defined once, in [Evidence
labels](../start/conventions.md#evidence-labels). The study rests only on reading source code; no run against a host is
used as evidence.

## Headline findings

| # | Finding |
|---|---|
| [F1](#f1) | Loop-notify amplification |
| [F2](#f2) | `-t common` is a no-op (no longer holds since Victoria) |
| [F3](#f3) | `docker_graceful_timeout` and `docker_client_timeout` are ignored |
| [F4](#f4) | Same-tag image rebuilds are not picked up by `deploy`/`reconfigure`/`upgrade` |
| [F5](#f5) | `reconfigure` = `deploy` |
| [F6](#f6) | Global inputs are rendered into per-host files |
| [F7](#f7) | `--list-tasks` cannot show what a tag runs |
| [F8](#f8) | `--limit` does not confine actions |
| [F9](#f9) | With `--limit`, all hosts' facts are gathered sequentially |
| [F10](#f10) | `kolla_serial` makes `run_once` steps repeat per batch |
| [F11](#f11) | The `openvswitch_agent.ini` merge includes the operator's `ml2_conf.ini` overrides (no longer holds since Victoria) |
| [F12](#f12) | The L3 agent wrapper runs `neutron-netns-cleanup --force --agent-type l3` at start when `enable_neutron_agent_ha: yes` |
| [F13](#f13) | The Nova deploy order puts nova-compute before OVS and the Neutron agents on new computes |
| [F14](#f14) | `kolla_set_configs --check` has blind spots |
| [F15](#f15) | What the bootstrap containers run differs per image |
| [F16](#f16) | Healthcheck settings are part of the container comparison (since Victoria) |
| [F17](#f17) | Octavia auto-configuration is on by default and overrides the amphora resource ids (since Victoria) |
| [F18](#f18) | The first Wallaby run recreates `nova_libvirt` on every compute (new in Wallaby) |
| [F19](#f19) | `bootstrap-servers` rewrites `daemon.json` with the new Docker network defaults and restarts Docker (new in Wallaby) |
| [F20](#f20) | chrony is off by default and the prechecks fail while its container runs (new in Wallaby) |

<a id="f1"></a>

### F1 — Loop-notify amplification

| | |
|---|---|
| **Finding** | **Loop-notify amplification.** When a config/check task loops over a role's services and *one* item changes, Ansible 2.10 notifies the handlers of *all* executed items. In Kolla this means a change for one container restarts every container of that role on that host. A nova-compute-only change restarts `nova_libvirt` and `nova_ssh`; a scheduler-only change restarts `nova_api`; a change on a network node restarts all neutron agents there |
| **Evidence** | [CODE] ansible-base 2.10.17 `lib/ansible/plugins/strategy/__init__.py:618-625`, `lib/ansible/executor/task_executor.py:794`; `roles/nova-cell/tasks/check-containers.yml:2-22`, `roles/nova/tasks/config.yml:51-69`, `roles/neutron/tasks/check-containers.yml:2-19`; walk-through in [Tags §2.4](../risk/tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code) |
| **Why it matters** | Restart blast radius is per *role-on-host*, not per container. libvirt restarts far more often than operators expect |

<a id="f2"></a>

### F2 — `-t common` is a no-op

**No longer holds since Victoria** [CODE]. `common` is a play of its own, with play-level `tags: common`
(`site.yml:94-105`), and no role has a `meta/` directory, so nothing else reaches the role. The included tasks inherit
the play tag, so `-t common` renders the common configs and restarts what changed.

| | |
|---|---|
| **Finding** | **Ussuri:** `-t common` was a no-op, because tags on the dynamic `include_tasks` do not propagate to the included tasks. **Wallaby:** `roles/common/tasks/main.yml:1-2` is a bare `include_tasks: "{{ kolla_action }}.yml"`, reached only from the `Apply role common` play; `-t common` runs it on the `cron`, `fluentd`, `kolla-logs` and `kolla-toolbox` hosts, and a service tag (e.g. `-t nova`) skips it |
| **Evidence** | [CODE] `site.yml:94-105`; `roles/common/tasks/main.yml:1-2`; ansible-base 2.10.17 `lib/ansible/playbook/block.py:329-360`, `lib/ansible/plugins/strategy/linear.py:373` ([Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code)); [list-tags-site.txt](listings/list-tags-site.txt) play #6 |
| **Why it matters** | `common` changes (fluentd/cron/toolbox) are applied by a full run or by `-t common`, and no longer by a service run. Enabling a service with `-t <svc>` leaves its fluentd input and logrotate entry out until then ([Apply `common` changes](../operations/apply-common-changes.md)) |

<a id="f3"></a>

### F3 — `docker_graceful_timeout` and `docker_client_timeout` are ignored

| | |
|---|---|
| **Finding** | **`docker_graceful_timeout` and `docker_client_timeout` are ignored.** The `kolla_docker` argument defaults (10 s, 120 s) override `common_options`, so every stop sends SIGKILL to a container still running **10 s** after SIGTERM |
| **Evidence** | [CODE] `kolla_docker.py:1167,1188,1214-1224`; `group_vars/all.yml:150,162-163`; ansible-base 2.10.17 `lib/ansible/module_utils/basic.py:742,1947-1957` (argument defaults are filled in before the merge, so they are never `None`) |
| **Why it matters** | On every restart, a service still running 10 s after SIGTERM is SIGKILLed with its in-flight work (heat-engine, cinder copies, glance uploads); for `nova_libvirt` this matters only if libvirtd has not exited by then ([Nova deep dive §5](../components/nova-deep-dive.md#5-nova-libvirt-why-its-restart-is-special)). [NOT AVAILABLE] Whether services started by a shell wrapper that does not `exec` them (e.g. `neutron-l3-agent`, `haproxy`) receive SIGTERM at all ([Kolla images §2.6](../concepts/kolla-images.md#26-signals-and-pid-1)). The release note claiming 60 s (`releasenotes/notes/docker-stop-timeout-c8089f6bf92d6c28.yaml`) has no effect |

<a id="f4"></a>

### F4 — Same-tag image rebuilds are not picked up by `deploy`/`reconfigure`/`upgrade`

| | |
|---|---|
| **Finding** | **Same-tag image rebuilds are not picked up by `deploy`/`reconfigure`/`upgrade`.** Only absent images are pulled; an explicit `pull` is required |
| **Evidence** | [CODE] `kolla_docker.py:913-916`, `:449-459` |
| **Why it matters** | Mutable tags create silent drift between hosts. A later unrelated `pull` turns into a mass recreate |

<a id="f5"></a>

### F5 — `reconfigure` = `deploy`

| | |
|---|---|
| **Finding** | **`reconfigure` = `deploy`** for 67 of the 69 roles that have a `tasks/reconfigure.yml` (all via `import_tasks: deploy.yml`; only swift and bifrost have their own logic). A reconfigure re-runs Keystone registration, DB creation/grants and the DB-sync bootstrap containers of the services. The Ussuri Neutron exception is gone: `bootstrap_neutron` is imported without any condition and runs on every `deploy` and `reconfigure`; `neutron_enable_rolling_upgrade` is read only by `upgrade.yml` |
| **Evidence** | [CODE] `roles/*/tasks/reconfigure.yml`; `roles/neutron/tasks/bootstrap.yml:36`, `roles/neutron/tasks/bootstrap_service.yml:1-21`, `roles/neutron/tasks/upgrade.yml:2-6`, `roles/neutron/defaults/main.yml:615`. One-shot containers counted from the code: `-t nova` starts 5 on `control01` when cell0 is mapped and the cell is unchanged (API DB sync, `map_cell0`, cell DB sync, `list_cells` ×2: `roles/nova/tasks/bootstrap.yml:52-54`, `map_cell0.yml:2-26`, `roles/nova-cell/tasks/bootstrap.yml:38-40`, `create_cells.yml:2-3`, `discover_computes.yml:5`); on `-t neutron reconfigure` the neutron role starts one, `bootstrap_neutron` on the first `neutron-server` host (`roles/neutron/tasks/bootstrap_service.yml:17-21`). [NOT AVAILABLE] Totals for a run without a tag, which depend on the enabled services |
| **Why it matters** | A "reconfigure" applies schema migrations if the image tag moved, for Neutron too (`neutron-db-manage … upgrade head` for neutron and each enabled subproject, kolla `docker/neutron/neutron-server/extend_start.sh:5-13`; the separate Ussuri `bootstrap_neutron_sfc` container no longer exists). There is never a "config only" path except `genconfig` + `deploy-containers` |

<a id="f6"></a>

### F6 — Global inputs are rendered into per-host files

| | |
|---|---|
| **Finding** | **Global inputs are rendered into per-host files.** `enable_*` flags, RabbitMQ/memcached membership, service passwords and the external FQDN end up in compute-side files |
| **Evidence** | [CODE] `group_vars/all.yml:214,224`; `nova-cell/templates/nova.conf.j2`; `neutron/templates/neutron.conf.j2:126` (memcached list, shared by the OVS agent on computes); `common/tasks/config.yml:109-243` |
| **Why it matters** | Small central changes cause fleet-wide restarts |

<a id="f7"></a>

### F7 — `--list-tasks` cannot show what a tag runs

| | |
|---|---|
| **Finding** | **`--list-tasks` cannot show what a tag runs**, and `--list-hosts` shows 0 hosts for `&enable_*` plays |
| **Evidence** | [CODE] ansible-base 2.10.17 `lib/ansible/cli/playbook.py:146-148,181-186` (the listing walks the statically compiled play and resolves host patterns before any task runs), `lib/ansible/inventory/manager.py:439`; `site.yml:16-20` (the `enable_*` groups are created by `group_by` at run time); [list-tasks-nova.txt](listings/list-tasks-nova.txt) |
| **Why it matters** | Operators need `genconfig` or staging to predict a run |

<a id="f8"></a>

### F8 — `--limit` does not confine actions

| | |
|---|---|
| **Finding** | **`--limit` does not confine actions.** `delegate_to: groups[x][0]` runs work on hosts outside the limit. With `deploy --limit` set to a compute host, `control01` (the first `neutron-server` and `nova-conductor` host of the `multinode` inventory) runs the Neutron DB create/grant and the `bootstrap_neutron` container, plus cell discovery (`nova_list_cells`, `openstack compute service list`, `nova-manage cell_v2 discover_hosts`). The nova-cell RabbitMQ user/vhost creation is also delegated (to the first RabbitMQ host), but it runs only when the first nova-conductor is inside the limit, so a limit to compute hosts does not run it |
| **Evidence** | [CODE] `site.yml:705-719` and `nova.yml:117-126` (both plays include `compute`); `roles/neutron/tasks/bootstrap.yml:12-13,31-32`, `bootstrap_service.yml:20-21`; `roles/nova-cell/tasks/wait_discover_computes.yml:41-42,86-89`, `discover_computes.yml:4-21`, `get_cell_settings.yml:2-16`; `roles/nova-cell/tasks/rabbitmq.yml:10-12`; `inventory/multinode:3-5,136-137,292-293,314-315` |
| **Why it matters** | "Only the new compute" still executes DB-sync containers on a controller |

<a id="f9"></a>

### F9 — With `--limit`, all hosts' facts are gathered sequentially

| | |
|---|---|
| **Finding** | **With `--limit`, all hosts' facts are gathered sequentially** by the limited hosts (delegated loop) |
| **Evidence** | [CODE] `gather-facts.yml:29-50`; loop items run one after another (ansible-base 2.10.17 `lib/ansible/executor/task_executor.py:307,357`) |
| **Why it matters** | O(total hosts) serial latency on every limited run without fact caching |

<a id="f10"></a>

### F10 — `kolla_serial` makes `run_once` steps repeat per batch

| | |
|---|---|
| **Finding** | **`kolla_serial` makes `run_once` steps repeat per batch** (API DB sync ×3 with serial 1 and the three controllers of the `multinode` inventory) and orders a play's restarts by host-pattern order (computes before conductors in the nova-cell play) |
| **Evidence** | [CODE] ansible-base 2.10.17 `lib/ansible/executor/playbook_executor.py:161-169,257`, `lib/ansible/plugins/strategy/linear.py:290,317-318`, `lib/ansible/inventory/manager.py:425,442`; `roles/nova/tasks/bootstrap_service.yml:4-23`; `nova.yml:29-39,119-126`; `inventory/multinode:3-7,136-137,289-290` ([Tags §2.5](../risk/tags.md#25-run_once-with-serial-code)) |
| **Why it matters** | Batching reduces blast radius but multiplies bootstrap work, and exposes ordering within a play |

<a id="f11"></a>

### F11 — The `openvswitch_agent.ini` merge includes the operator's `ml2_conf.ini` overrides

**No longer holds since Victoria** [CODE]. `ml2_conf.ini` is rendered only for `neutron-server` and
`neutron-infoblox-ipam-agent`; `openvswitch_agent.ini` and `linuxbridge_agent.ini` have their own template and override
files ([R5](../risk/risk-register.md#r5)).

| | |
|---|---|
| **Finding** | **Ussuri:** the `openvswitch_agent.ini` merge included the operator's `ml2_conf.ini` overrides ("TODO(mnasiadka): Remove in V"). **Wallaby:** `openvswitch_agent.ini` merges `templates/openvswitch_agent.ini.j2` with `neutron/openvswitch_agent.ini` and `neutron/<host>/openvswitch_agent.ini` only |
| **Evidence** | [CODE] `roles/neutron/tasks/config.yml:145-165` (`services_need_ml2_conf_ini`), `:184-199` (`openvswitch_agent.ini`) |
| **Why it matters** | Server-side ML2 changes no longer restart every OVS agent; they restart `neutron_server`, and through loop-notify every neutron container on a host that also runs neutron-server ([F1](#f1), [R5](../risk/risk-register.md#r5)). An agent option that an Ussuri cloud kept in `ml2_conf.ini` stops reaching the agents on the first Victoria run; it belongs in `neutron/openvswitch_agent.ini` (or `linuxbridge_agent.ini`) |

<a id="f12"></a>

### F12 — The L3 agent wrapper runs `neutron-netns-cleanup --force --agent-type l3` at start when `enable_neutron_agent_ha: yes`

| | |
|---|---|
| **Finding** | **The L3 agent wrapper runs `neutron-netns-cleanup --force --agent-type l3` at start** when `enable_neutron_agent_ha: yes`; its comment says this removes all L3 namespaces (what the command does is neutron code: [NOT AVAILABLE]) |
| **Evidence** | [CODE] `neutron-l3-agent-wrapper.sh.j2:5-11` |
| **Why it matters** | [NOT AVAILABLE] Whether an L3 agent restart interrupts router traffic on that node ([Q4](../troubleshooting/open-questions.md#q4)) |

<a id="f13"></a>

### F13 — The Nova deploy order puts nova-compute before OVS and the Neutron agents on new computes

| | |
|---|---|
| **Finding** | **The Nova deploy order** puts nova-compute before OVS and the Neutron agents on new computes |
| **Evidence** | [CODE] `site.yml:667-724` |
| **Why it matters** | [NOT AVAILABLE] Whether instances can be scheduled on such a compute before the later plays finish ([Execution flow §2.4](../concepts/deployment-execution-flow.md#24-compute-node-deployment-what-one-compute-host-experiences)); relevant when adding computes one by one |

<a id="f14"></a>

### F14 — `kolla_set_configs --check` has blind spots

| | |
|---|---|
| **Finding** | **`kolla_set_configs --check` has blind spots.** It compares only the `config_files` entries of `config.json` (content, mode, owner). A change confined to `config.json` itself (`command`, `permissions`; all of memcached's settings) is never detected. A newly added optional file makes it exit 2, which fails `check-containers`, unless an entry listed before it already differs (then 1). `preserve_properties` entries (prometheus extras) and directory sources with subdirectories report drift on every run. A restart never removes the files of a dropped entry |
| **Evidence** | [CODE] kolla `docker/base/set_configs.py:61-66,133-153,162-237,297-317,384-389,403-428`; `kolla_docker.py:650-662` ([Kolla images §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)) |
| **Why it matters** | "`genconfig` + `--check`" ([Predict and inspect a run](../operations/predict-a-run.md)) under-reports some changes and over-reports others. A `config.json`-only change is applied by a normal deploy/reconfigure, because the changed template task notifies the restart handler. Once `genconfig` has written it, neither `deploy-containers` nor a later run (its template task is then unchanged) applies it until the container restarts for another reason |

<a id="f15"></a>

### F15 — What the bootstrap containers run differs per image

| | |
|---|---|
| **Finding** | **What the bootstrap containers run differs per image.** Nova's bootstrap containers run with `KOLLA_UPGRADE` (schema sync, no online data migrations outside `upgrade`). Placement's `KOLLA_BOOTSTRAP` container also runs `online_data_migrations`, on every deploy/reconfigure. Heat's does not re-apply a changed `heat_domain_admin_password` to Keystone. In Ussuri, neutron-server's bootstrap migrated `neutron-dynamic-routing`, which the rolling `upgrade` never migrated; in Wallaby both migrate neutron and the same enabled subprojects (`networking-sfc`, `neutron-dynamic-routing`, `neutron-vpnaas` when enabled) |
| **Evidence** | [CODE] kolla `docker/nova/nova-api/extend_start.sh:9-25`, `docker/nova/nova-conductor/extend_start.sh:3-17`, `docker/placement/placement-api/extend_start.sh:5-9`, `docker/heat/heat-api/extend_start.sh:5-17`, `docker/neutron/neutron-server/extend_start.sh:5-13,27-32`; `roles/nova/tasks/bootstrap_service.yml:13`, `roles/nova-cell/tasks/bootstrap_service.yml:11`, `roles/placement/tasks/bootstrap_service.yml:11`, `roles/heat/tasks/bootstrap_service.yml:11,21`, `roles/neutron/defaults/main.yml:563-569,610,616` |
| **Why it matters** | What a "reconfigure" or a tag-changing "deploy" does to databases depends on the image, not only on kolla-ansible ([Kolla images §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run)) |

<a id="f16"></a>

### F16 — Healthcheck settings are part of the container comparison

| | |
|---|---|
| **Finding** | **Since Victoria.** `kolla_docker` takes a `healthcheck` parameter and `compare_container` compares it with the container's. Healthchecks are on by default (`enable_container_healthchecks: "yes"`, interval, timeout, retries and start period in `group_vars/all.yml`); Victoria defined them for the containers of glance, heat, horizon, keystone, neutron, nova, nova-cell and placement, and **Wallaby adds haproxy, memcached, openvswitch (`openvswitch_db`, `openvswitch_vswitchd`), rabbitmq, keystone-fernet, nova-spicehtml5proxy, cinder, barbican, octavia, manila and most other OpenStack roles** (34 roles define a `*_healthcheck_test`). The first Wallaby run therefore recreates every container that gains one, even with the same image. Any change of these settings, and any container created without a healthcheck (by Ussuri code) while one is now configured, counts as drift: the next deploy or reconfigure recreates the containers concerned, nova_compute, nova_libvirt and the Neutron agents on every compute included, with no other change. Turning healthchecks off (`test` = `NONE`) is also a difference for containers that have one |
| **Evidence** | [CODE] `library/kolla_docker.py:227-232,380,603-625,979-1024`; `group_vars/all.yml:174-180`; e.g. `roles/nova-cell/defaults/main.yml:13,259,324`, `roles/haproxy/defaults/main.yml:11`, `roles/rabbitmq/defaults/main.yml:19`, `roles/memcached/defaults/main.yml:10`, kolla `docker/rabbitmq/healthcheck_rabbitmq`, `roles/nova-cell/tasks/check-containers.yml:16` ([Kolla images §2.7](../concepts/kolla-images.md#27-healthcheck-scripts), [§6](../concepts/kolla-images.md#6-day-2-consequences) item 20) |
| **Why it matters** | On an upgrade the images change as well, so these containers are recreated anyway; a same-tag `deploy` with Wallaby code on a Victoria cloud recreates HAProxy, RabbitMQ, memcached and Open vSwitch too. The comparison matters afterwards: a "harmless" global change of `enable_container_healthchecks` or of a `default_container_healthcheck_*` value is a fleet-wide restart of every API and agent of these roles, nova_libvirt included ([Q1](../troubleshooting/open-questions.md#q1)), in one handler flush unless batched ([Write config first, apply in controlled batches](../operations/controlled-batches.md)). Whether a run with unchanged settings always compares equal depends on how Docker stores the values [NOT AVAILABLE] |

<a id="f17"></a>

### F17 — Octavia auto-configuration is on by default and overrides the amphora resource ids

| | |
|---|---|
| **Finding** | **Since Victoria.** `octavia_auto_configure` defaults to `yes`. With it on, `deploy` creates the amphora flavor, SSH keypair, security groups and management network/subnet itself, by the names in `octavia_amp_flavor`, `octavia_amp_security_groups` and `octavia_amp_network`, and `octavia.conf` takes `amp_image_owner_id`, `amp_boot_network_list`, `amp_secgroup_list` and `amp_flavor_id` from what it finds by those names. The operator's own `octavia_amp_*_id`/`_list` variables (the Ussuri way) are used only when auto-configuration is off. `upgrade` does not create anything: it only looks the resources up by name (in Wallaby from `config.yml`, which every action that renders the config runs), and the comment above the default, moved to `group_vars/all.yml` in Wallaby, still says an upgrade from Ussuri must set `octavia_auto_configure: no` |
| **Evidence** | [CODE] `group_vars/all.yml:1210-1213`; `roles/octavia/tasks/deploy.yml:4-5`, `roles/octavia/tasks/config.yml:2-3`, `roles/octavia/tasks/upgrade.yml:2`; `roles/octavia/tasks/prepare.yml:1-136`, `roles/octavia/tasks/get_resources_info.yml:68-71`; `roles/octavia/templates/octavia.conf.j2:90-108` |
| **Why it matters** | An Ussuri deployment that set its amphora ids by hand and upgrades without reading the defaults keeps auto-configuration on: the upgrade looks for resources that do not exist under the default names, and a later `deploy` or `reconfigure` creates a second set of amphora resources and points new amphorae at them. What the upgrade does when the lookup finds nothing is [NOT AVAILABLE] |

<a id="f18"></a>

### F18 — The first Wallaby run recreates `nova_libvirt` on every compute

| | |
|---|---|
| **Finding** | **New in Wallaby.** `nova_libvirt` gets a default `memlock` ulimit of 64 MiB (soft and hard) merged into its dimensions, and `cgroupns_mode: "host"`. Ulimits are part of the dimensions that `compare_dimensions` compares, so a `nova_libvirt` created by Victoria code (no ulimit) differs: the next `deploy`, `reconfigure`, `deploy-containers` or `upgrade` that reaches its check recreates it on every compute, even with the same image. The cgroup namespace mode is compared only on Docker API 1.41 or later (Docker 20.10); a container created before Docker 20.10 counts as `host` |
| **Evidence** | [CODE] `roles/nova-cell/defaults/main.yml:9,236-246`; `library/kolla_docker.py:293-296,372,428-441,543-592`; `roles/nova-cell/tasks/check-containers.yml:2-22`, `roles/nova-cell/handlers/main.yml:74-148` |
| **Why it matters** | Recreating `nova_libvirt` restarts libvirtd under the running instances of every compute, in one handler flush unless batched, and loop-notify restarts `nova_compute` and `nova_ssh` with it ([F1](#f1)). What the instances see while libvirtd is recreated, and which CgroupnsMode an existing container reports on a given Docker daemon, are [NOT AVAILABLE] ([Q1](../troubleshooting/open-questions.md#q1)) |

<a id="f19"></a>

### F19 — `bootstrap-servers` rewrites `daemon.json` and restarts Docker

| | |
|---|---|
| **Finding** | **New in Wallaby.** `docker_disable_default_iptables_rules` defaults to `yes`, and `docker_disable_default_network` and `docker_disable_ip_forward` follow it. `bootstrap-servers` therefore writes `"iptables": false`, `"bridge": "none"` and `"ip-forward": false` into `/etc/docker/daemon.json`. On a host bootstrapped by Victoria with the old defaults the file changes, and the "Restart docker" task restarts the Docker daemon, which stops and starts every container of the host |
| **Evidence** | [CODE] `group_vars/all.yml:121-123`; `roles/baremetal/tasks/post-install.yml:94-133,139-145,251-257` |
| **Why it matters** | Re-running `bootstrap-servers` across the fleet with the Wallaby defaults restarts every container of every host in the batch, controllers and computes included ([fact sheet E §2](factsheets/e-host-bootstrap-ops-playbooks.md)). Setting the three variables to `no` keeps the Victoria behaviour. What the restart does to the instances, and to traffic that relied on Docker's iptables rules or `ip-forward`, is [NOT AVAILABLE] |

<a id="f20"></a>

### F20 — chrony is off by default and the prechecks fail while its container runs

| | |
|---|---|
| **Finding** | **New in Wallaby.** `enable_chrony` defaults to `no` and the chrony role is deprecated. With chrony disabled, `prechecks` runs `timesync_checks.yml`, which first fails when a `chrony` container is running, then (unless `prechecks_enable_host_ntp_checks` is false) when no host NTP daemon (chrony, chronyd, ntp, ntpd, systemd-timesyncd) is active or `timedatectl` does not report a synchronized clock. A cloud that kept the Victoria default fails `prechecks` until it sets `enable_chrony: yes` or runs `kolla-ansible chrony-cleanup` and installs a host NTP daemon. The chrony play itself no longer runs, and nothing but `chrony-cleanup` removes the container |
| **Evidence** | [CODE] `group_vars/all.yml:611`; `roles/prechecks/tasks/main.yml:5-7`, `roles/prechecks/tasks/timesync_checks.yml:1-73`; `ansible/chrony-cleanup.yml:1-14`, `roles/chrony/tasks/cleanup.yml:1-12`; `tools/kolla-ansible:502-504` |
| **Why it matters** | Time synchronization moves from Kolla to the host. The gap between removing the container and starting a host daemon is a window with no managed NTP on the host; its effect on Galera, RabbitMQ and token validation is [NOT AVAILABLE] |

## Related

- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md) — implementation limitations and bugs
  found in `wallaby-eol`
- [Open questions](../troubleshooting/open-questions.md) — [Q1–Q14](../troubleshooting/open-questions.md#q1), among them
  [Q4](../troubleshooting/open-questions.md#q4), which F12 refers to
- [What is not known](../troubleshooting/what-is-not-known.md) — everything marked [NOT AVAILABLE], by topic
- [Risk register](../risk/risk-register.md) — the risks [R1–R26](../risk/risk-register.md#r1)
- [Kolla images](../concepts/kolla-images.md) — the image side of F14 and F15, and the answer to
  [Q14](../troubleshooting/open-questions.md#q14)
- [Per-role fact sheets](factsheets/index.md) — errata with their evidence
