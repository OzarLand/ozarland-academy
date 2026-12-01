---
title: Technical findings
description: Findings F1 to F33 of the earlier studies re-checked against 23.0.0, plus five new 2026.2 findings, each with its status, evidence and why it matters.
tags: [evidence, handlers, tags, limit, serial, images, kolla-set-configs, one-shot, reconfigure, nova, neutron, haproxy, docker, podman, systemd, rabbitmq, kolla-toolbox, prechecks, check]
remember:
  - "Since 2025.1: the restart blast radius is per container. A nova-compute-only change restarts <code>nova_compute</code> alone; loop-notify amplification is left in one 2026.1 task only, the node exporters' <code>config.json</code>. <span class=\"ev ev-code\">CODE</span>"
  - "Since 2025.1: <code>-t &lt;service&gt;</code> rewrites that service's HAProxy frontend but no longer restarts HAProxy, so the new frontend waits for a run of the loadbalancer play. <span class=\"ev ev-code\">CODE</span>"
  - "Since 2025.1: <code>reconfigure</code> and <code>upgrade</code> always run with <code>kolla_serial=0</code>, whatever you pass with <code>-e</code>; batch with <code>deploy -e kolla_serial=N</code>. <span class=\"ev ev-code\">CODE</span>"
  - "Since 2026.1: every task that uses the <code>kolla_toolbox</code> module fails until the <code>kolla_toolbox</code> container runs the 2026.1 image, which has <code>ansible-runner</code>. <span class=\"ev ev-code\">CODE</span>"
  - "Since 2026.1: <code>-t common</code> no longer reaches cron and fluentd, <code>genconfig</code> can restart three kinds of containers, and <code>kolla-ansible check</code> never reports an unhealthy container (still so in 23.0.0). <span class=\"ev ev-code\">CODE</span>"
  - "Since 2026.2: the upgrade removes the <code>keystone</code> container on every Keystone host before <code>keystone_api</code> starts, every container is recreated at the first 2026.2 run, and a service password changed in <code>passwords.yml</code> no longer reaches Keystone by default. <span class=\"ev ev-code\">CODE</span>"
quiz:
  - q: "In 2026.2, a config change touches one nova-compute container only. Which containers of that host restart?"
    options: ["Every container of that role on that host, as in 2024.1", "Only <code>nova_compute</code>, the container whose check reports a change"]
    answer: 1
    explain: "F1 no longer holds for nova in 2026.1 <span class=\"ev ev-code\">CODE</span>: the nova config tasks do not notify, and <code>service-check-containers</code> notifies only the items its <code>compare_container</code> loop found changed."
    see: "f1--loop-notify-amplification"
  - q: "In 2026.2, you add a backend option to Keystone's HAProxy frontend and run <code>kolla-ansible deploy -t keystone</code>. When does HAProxy use the new frontend?"
    options: ["At the end of the run: the frontend task restarts HAProxy", "Not until a run that includes the loadbalancer play's final check, for example <code>-t haproxy</code> or a run without tags"]
    answer: 1
    explain: "F18 <span class=\"ev ev-code\">CODE</span>: the frontend task no longer notifies, and the final <code>check-containers</code> include of the loadbalancer play carries only the play tags (<code>haproxy</code>, <code>keepalived</code>, <code>loadbalancer</code>), so <code>-t keystone</code> skips it. Ansible's own listing shows it. Left for the community to confirm."
    see: "f18---t-service-no-longer-restarts-haproxy"
  - q: "What does <code>kolla-ansible reconfigure -e kolla_serial=1</code> do in 2026.2?"
    options: ["Reconfigures one host at a time", "Runs with <code>kolla_serial=0</code>: the command adds its own value after yours"]
    answer: 1
    explain: "F19 <span class=\"ev ev-code\">CODE</span>: <code>Reconfigure</code> and <code>Upgrade</code> set <code>kolla_serial</code> to 0 in their own extra vars, which come after the user's <code>-e</code>, and the later value wins. Use <code>deploy -e kolla_serial=1</code>, which runs the same tasks."
    see: "f19--reconfigure-and-upgrade-cannot-be-batched"
  - q: "You run <code>kolla-ansible deploy -t keystone</code> right after pulling the 2026.1 images, before any run of the <code>kolla_toolbox</code> play. What happens to the Keystone registration tasks?"
    options: ["They run as in 2025.1", "They fail: the <code>kolla_toolbox</code> module now needs <code>ansible-runner</code>, which only the 2026.1 toolbox image has"]
    answer: 1
    explain: "F23 <span class=\"ev ev-code\">CODE</span>: the module checks for <code>/opt/ansible/bin/ansible-runner</code> in the running container and fails otherwise. A run without tags updates the toolbox first, in the second play of <code>site.yml</code>. Left for the community to confirm."
    see: "f23--the-kolla_toolbox-module-needs-the-20261-toolbox-image"
  - q: "You upgraded a Docker-based cloud on Ubuntu from 2024.1 to 2025.1. A container was left out of the upgrade. What happens at its next 2025.1 <code>deploy</code>, with no other change?"
    options: ["Nothing: its config and image are unchanged", "Its check reports a change: the unit file lacks <code>PartOf=kolla.target</code>, and its <code>ulimits</code> differ from the new defaults, so it is restarted or recreated"]
    answer: 1
    explain: "F16 <span class=\"ev ev-code\">CODE</span>: <code>compare_container</code> compares the whole unit file text and the container dimensions, ulimits included, and both changed between 2024.1 and 2025.1."
    see: "f16--the-first-20251-check-restarts-a-container-whose-unit-20241-wrote"
---

# Technical findings

The study consolidates three things. This page holds the first:

1. what was established and how (evidence level): the headline findings below;
2. implementation limitations and bugs found in `23.0.0`: [Known bugs and
   limitations](../troubleshooting/known-bugs-and-limitations.md);
3. what the sources do not establish: [Open questions](../troubleshooting/open-questions.md) and [What is not
   known](../troubleshooting/what-is-not-known.md).

> [!NOTE]
> **Key answers**
>
> - **Thirty-three headline findings ([F1–F33](#f1))**, first established on `ussuri-eol` (F16 and F17 on
>   `2024.1-eom`, F18 to F22 on `2025.1-eom`, F23 to F33 on `22.2.0`), re-checked against `23.0.0`, each with its
>   2026.2 evidence and why it matters, plus **five new 2026.2 findings** ([F34](#f34) to [F38](#f38))
>   ([Headline findings](#headline-findings)).
> - **Still hold in 2026.2:** same-tag image rebuilds ([F4](#f4)), `reconfigure` = `deploy` ([F5](#f5), now 50 of 51
>   roles), global inputs in per-host files ([F6](#f6)), [F7](#f7) and [F10](#f10) (re-read in ansible-core 2.21.7),
>   `--limit` not confining actions ([F8](#f8), with more delegated steps), sequential delegated facts ([F9](#f9), now
>   with a variable to narrow them), [F12](#f12), [F15](#f15), the unit-file restart after an upgrade ([F16](#f16),
>   for units that 2024.1 code wrote; 2026.1 adds no new unit text) and quorum queues ([F17](#f17), the only choice
>   since 2025.1). Since 2025.1, and unchanged: [F18](#f18) to [F22](#f22).
> - **Still no longer hold:** loop-notify amplification ([F1](#f1), except one task of the new node-exporter role), the
>   part of [F13](#f13) that put nova-compute before OVS, [F3](#f3), [F11](#f11). **Narrower since 2025.1:** the
>   `kolla_set_configs --check` blind spots ([F14](#f14)). **Holds again in part:** [F2](#f2), since `-t common` no
>   longer reaches cron and fluentd.
> - **Since 2025.1:** `-t <service>` no longer restarts HAProxy ([F18](#f18)); `reconfigure` and `upgrade` cannot be
>   batched with `kolla_serial` ([F19](#f19)); every compute asks the Nova API for all hypervisors, through the first
>   conductor, also in `genconfig` ([F20](#f20)); a dropped `config.json` entry makes the check restart the container on
>   every run until it is recreated ([F21](#f21)); `ovs_wrapper` does not reach the Open vSwitch daemons on stop
>   ([F22](#f22)). All five are read from the code and are left for the community to confirm.
> - **Since 2026.1:** the `kolla_toolbox` module needs the 2026.1 toolbox image ([F23](#f23)); `genconfig` can restart
>   containers ([F24](#f24)); `kolla-ansible check` reports no unhealthy container and skips the node
>   exporters, still in 23.0.0 ([F25](#f25)); `prechecks` fails with the default image registry ([F26](#f26)); operator override
>   templates render with `lstrip_blocks` ([F27](#f27)); `iscsid` is no longer enabled for iSCSI backends without LVM
>   ([F28](#f28)); `enable_letsencrypt: true` dropped the ACME routes in 22.2.0, no longer in 23.0.0 ([F29](#f29)); Galera no longer flushes
>   the InnoDB log at each commit ([F30](#f30)); the `rsync` SST switch of the MariaDB upgrade is undone before any
>   node restarts ([F31](#f31)); Nova cell mappings are never updated ([F32](#f32)); with LVM and another backend, Cinder hosts outside
>   `cinder-volume` get no Ceph or Huawei files ([F33](#f33)). All eleven are read from the code
>   (F28 and F32 also evaluated with ansible-core on a dummy local inventory) and are left for the community to
>   confirm; all but F29 still hold in 23.0.0.
> - **Since 2026.2:** the upgrade removes the `keystone` container on every Keystone host at once before
>   `keystone_api` starts ([F34](#f34)); every container is recreated at the first 2026.2 run, as the `/etc/localtime`
>   mount is gone and `TZ` is added ([F35](#f35)); a service password changed in `passwords.yml` no longer reaches the
>   Keystone user ([F36](#f36)); setting an availability zone in the inventory makes every run purge hosts from all AZ
>   aggregates ([F37](#f37)); internal TLS with ProxySQL needs a `proxysql-ca.pem` ([F38](#f38)). All five are read
>   from the code and are left for the community to confirm.

Evidence levels: **[CODE]** and **[NOT AVAILABLE]**, defined once, in [Evidence
labels](../start/conventions.md#evidence-labels). The study rests only on reading source code; no run against a host is
used as evidence. Paths are relative to the kolla-ansible `23.0.0` checkout (commit `4b493ef`); paths prefixed
`kolla` point into the kolla image repository (`23.0.0`, commit `27e4241`), and `ansible-core 2.21.7` into the
Ansible source.

## Headline findings

| # | Finding |
|---|---|
| [F1](#f1) | Loop-notify amplification (no longer holds, except one 2026.1 task) |
| [F2](#f2) | `-t common` is a no-op (holds again for cron and fluentd in 2026.1) |
| [F3](#f3) | `docker_graceful_timeout` and `docker_client_timeout` are ignored (no longer holds) |
| [F4](#f4) | Same-tag image rebuilds are not picked up by `deploy`/`reconfigure`/`upgrade` |
| [F5](#f5) | `reconfigure` = `deploy` |
| [F6](#f6) | Global inputs are rendered into per-host files |
| [F7](#f7) | `--list-tasks` cannot show what a tag runs |
| [F8](#f8) | `--limit` does not confine actions |
| [F9](#f9) | With `--limit`, all hosts' facts are gathered sequentially |
| [F10](#f10) | `kolla_serial` makes `run_once` steps repeat per batch |
| [F11](#f11) | The `openvswitch_agent.ini` merge includes the operator's `ml2_conf.ini` overrides (no longer holds) |
| [F12](#f12) | The L3 agent wrapper runs `neutron-netns-cleanup --force --agent-type l3` at start when `enable_neutron_agent_ha: yes` |
| [F13](#f13) | The Nova deploy order puts nova-compute before OVS and the Neutron agents on new computes (before the Neutron agents only, in 2026.1) |
| [F14](#f14) | `kolla_set_configs --check` has blind spots (fewer in 2026.1) |
| [F15](#f15) | What the bootstrap containers run differs per image |
| [F16](#f16) | The first 2025.1 check restarts a container whose unit 2024.1 wrote |
| [F17](#f17) | RabbitMQ quorum queues are on by default (the only choice since 2025.1) |
| [F18](#f18) | `-t <service>` no longer restarts HAProxy (since 2025.1) |
| [F19](#f19) | `reconfigure` and `upgrade` cannot be batched (since 2025.1) |
| [F20](#f20) | Every compute lists all hypervisors through the first conductor (since 2025.1) |
| [F21](#f21) | A dropped `config.json` entry restarts the container on every run until it is recreated (since 2025.1) |
| [F22](#f22) | `ovs_wrapper` does not stop the Open vSwitch daemons cleanly (since 2025.1) |
| [F23](#f23) | The `kolla_toolbox` module needs the 2026.1 toolbox image (since 2026.1) |
| [F24](#f24) | `genconfig` can restart containers (since 2026.1) |
| [F25](#f25) | `kolla-ansible check` reports no unhealthy container and skips the node exporters (22.2.0 and 23.0.0) |
| [F26](#f26) | `prechecks` fails with the default image registry (since 2026.1) |
| [F27](#f27) | Operator override templates render with `lstrip_blocks` (since 2026.1) |
| [F28](#f28) | `iscsid` is no longer enabled for iSCSI backends without LVM (since 2026.1) |
| [F29](#f29) | `enable_letsencrypt: true` drops the ACME routes in HAProxy (22.2.0 only; no longer holds in 2026.2) |
| [F30](#f30) | Galera no longer flushes the InnoDB log at each commit (since 2026.1) |
| [F31](#f31) | The `rsync` SST switch of the MariaDB upgrade is undone before any node restarts (since 2026.1) |
| [F32](#f32) | Nova cell mappings are never updated: `create_cell` always runs, `update_cell` never (new since 2025.2) |
| [F33](#f33) | With LVM and another backend, Cinder hosts outside `cinder-volume` get no Ceph or Huawei files (since 2026.1) |
| [F34](#f34) | The upgrade removes the `keystone` container on every Keystone host before `keystone_api` starts (since 2026.2) |
| [F35](#f35) | Every container is recreated at the first 2026.2 run (`/etc/localtime` mount gone, `TZ` added) (since 2026.2) |
| [F36](#f36) | A service password changed in `passwords.yml` no longer reaches the Keystone user (since 2026.2) |
| [F37](#f37) | An availability zone set in the inventory makes every run purge hosts from all AZ aggregates (since 2026.2) |
| [F38](#f38) | Internal TLS with ProxySQL needs `proxysql-ca.pem` in `kolla_certificates_dir` (since 2026.2) |

<a id="f1"></a>

### F1 — Loop-notify amplification

**Still no longer holds in 2026.2** [CODE], except in one task of the new `prometheus-node-exporters` role. The
ansible-core mechanism is still there; Kolla's other tasks no longer use it.

| | |
|---|---|
| **Finding** | **Ussuri to 2024.1:** when a looped config/check task notified `Restart {{ item.key }} container` and *one* item changed, the handlers of *all* executed items were notified, so a nova-compute-only change restarted `nova_libvirt` and `nova_ssh` too. **Since 2025.1:** the config tasks no longer notify. **2026.1** keeps three exceptions: the Cinder Huawei XML files, the `neutron_ovn_vpn_agent.ini` file and the `config.json` of the node exporters (Placement's WSGI file of 2025.1 is gone, [F24](#f24)). The last one is a looped task, so a change to one of its two items restarts both `prometheus_node_exporter` and `prometheus_cadvisor`: loop-notify amplification, in one role. Every role's `check-containers.yml` imports the shared `service-check-containers` role, which runs `compare_container` in a loop without `notify`, then notifies from a separate, non-looped task the handlers of only the items whose result is changed. A nova-compute-only change restarts `nova_compute` alone; a scheduler-only change restarts `nova_scheduler`; a change of one agent's file on a network node restarts that agent |
| **Evidence** | [CODE] `roles/service-check-containers/tasks/main.yml:4-29` (the loop, with `register: container_check` and no `notify`), `:34-42` (`notify` built from `container_check.results \| select('changed')`); `roles/nova-cell/tasks/check-containers.yml:2-4`, `roles/neutron/tasks/check-containers.yml:2-4` (import of the shared role); `roles/nova-cell/tasks/config.yml:117-125` (config task without `notify`); `releasenotes/notes/refactor-container-check-27624449c47f5e6e.yaml:3-21`. The 2026.1 exceptions: `roles/cinder/tasks/external_huawei.yml:2-11`, `roles/neutron/tasks/config.yml:298-311`, `roles/prometheus-node-exporters/tasks/config.yml:20-31` (looped over `prometheus_services`, the two services of `roles/prometheus-node-exporters/defaults/main.yml:5,13`). The ansible-core side is unchanged: a looped task with `notify` still notifies the handlers of every executed item when the task result is changed (ansible-core 2.21.7 `lib/ansible/plugins/strategy/__init__.py:621-635`); walk-through in [Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code) |
| **Why it matters** | Restart blast radius is now per container. libvirt restarts only when its own image, options or files change. A global input still restarts every container whose files it reaches ([F6](#f6)) |

<a id="f2"></a>

### F2 — `-t common` is a no-op

**Holds again in part in 2026.2** [CODE]. `-t common` is no longer a no-op, but since the `common` role was split it
reaches only two of the four plays that replace it: `logs` and `kolla_toolbox` carry the play tag `common`, `cron`
and `fluentd` do not.

| | |
|---|---|
| **Finding** | **Ussuri:** `-t common` was a no-op, because tags on the dynamic `include_tasks` do not propagate to the included tasks. **2023.1 to 2025.1:** `common` was a play of its own with play-level `tags: common`, so `-t common` rendered the fluentd, cron and kolla-toolbox configs and restarted what changed. **Since 2026.1:** the `common` role is gone; four plays replace it. `logs` (tags `common`, `logs`) and `kolla_toolbox` (tags `common`, `kolla_toolbox`) are reached by `-t common`; `cron` (tag `cron`) and `fluentd` (tag `fluentd`) are not. Each role's `main.yml` is still a bare `include_tasks: "{{ kolla_action }}.yml"`, reached only from its own play, whose tags the included tasks inherit. A service tag (e.g. `-t nova`) skips all four. The fluentd image is no longer pulled by `-t common`, and `kolla.target` is now written by `bootstrap-servers`, not by these plays |
| **Evidence** | [CODE] `site.yml:84-140` (the four plays; tags at `:92-94`, `:107-109`, `:122-123`, `:137-138`); `roles/cron/tasks/main.yml:2-3`, `roles/fluentd/tasks/main.yml:2-3`, `roles/kolla_toolbox/tasks/main.yml:2-3`; collection `roles/baremetal/tasks/post-install.yml:47-52` (`kolla.target`); ansible-core 2.21.7 `lib/ansible/playbook/taggable.py:46` (`tags` is an extending attribute), `lib/ansible/playbook/block.py:227-277` (a block's value extends its parent's, role's and play's, `:268-277` for the play), `lib/ansible/plugins/strategy/linear.py:294` (included blocks are filtered by tag) ([Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code); [R25](../risk/risk-register.md#r25); [Repository architecture §5.1](../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard)) |
| **Why it matters** | A 2025.1 habit breaks silently: `-t common` after a logging or logrotate change now runs, reports success and leaves `fluentd.conf` and the logrotate file unchanged. Use `-t cron,fluentd` (or `-t common,cron,fluentd` for all four) or a run without tags. As before, a service-tagged run never applies these changes: a fluentd/logrotate change made when enabling a service with `deploy -t <svc>` waits for a run of these plays ([R2](../risk/risk-register.md#r2)) |

<a id="f3"></a>

### F3 — `docker_graceful_timeout` and `docker_client_timeout` are ignored

**Still no longer holds in 2026.2** [CODE], as in 2023.1 to 2025.1. `kolla_container` still declares the two options
without an argument default, so the values from `docker_common_options` are used; containers (except one-shots) run
under a systemd unit whose `ExecStop` carries the graceful timeout, for Docker and Podman
([R24](../risk/risk-register.md#r24)).

| | |
|---|---|
| **Finding** | **Ussuri:** the `kolla_docker` argument defaults (10 s, 120 s) overrode `common_options`, so every stop sent SIGKILL 10 s after SIGTERM. **2023.1 to 2026.1:** `graceful_timeout` and `client_timeout` are declared without a default, so the `common_options` values (`docker_graceful_timeout: 60`, `docker_client_timeout: 120`) are taken; the 10 s and 120 s values apply only when neither is given. A restart or stop of a long-running container goes through the unit `kolla-<name>-container.service`, whose `ExecStop` is `/usr/bin/<engine> stop <name> -t <graceful_timeout>`. Without a unit file the Docker worker calls the engine's `stop` with the same timeout |
| **Evidence** | [CODE] `library/kolla_container.py:318,340` (no default), `:364-396` (common-options merge, fallback 10/120 at `:373-374`); `group_vars/all/common.yml:37,55,58-69`; `module_utils/kolla_systemd_worker.py:20-40` (template, `ExecStop` at `:33`), `:51-55` (engine dependency); `module_utils/kolla_docker_worker.py:432-448` (stop), `:456-476` (restart); `module_utils/kolla_podman_worker.py:127-129` (the timeout passed to Podman as `stop_timeout`), `:685-703,712-727` |
| **Why it matters** | A service still running 60 s after SIGTERM is killed with its in-flight work (heat-engine, cinder copies, glance uploads); raising `docker_graceful_timeout` has an effect (it reaches the unit on the next restart, [R24](../risk/risk-register.md#r24), and changing it changes the unit text, which `compare_container` detects, [F16](#f16)). [NOT AVAILABLE] systemd's own stop timeout for these units (the unit sets none) |

<a id="f4"></a>

### F4 — Same-tag image rebuilds are not picked up by `deploy`/`reconfigure`/`upgrade`

**Still holds in 2026.2** [CODE], for the Docker worker and for the Podman worker.

| | |
|---|---|
| **Finding** | **Same-tag image rebuilds are not picked up by `deploy`/`reconfigure`/`upgrade`.** Only absent images are pulled; an explicit `pull` is required. **Since 2025.1, one exception for `nova_libvirt`:** the libvirt version check reads the local image of the tag on the first compute and runs `libvirtd --version` in the running container of every compute whose image id differs; it reads, it does not pull ([F8](#f8)) |
| **Evidence** | [CODE] Docker: `module_utils/kolla_docker_worker.py:108-123` (the container's image id is compared with the local image of that tag), `:382-384` (`start_container`: `check_image`, then `pull_image` only when the image is absent), `:533-535` (`ensure_image`, same rule). Podman: `module_utils/kolla_podman_worker.py:359-377` (same comparison), `:814-816` (`ensure_image` pulls only an absent image). Version check: `roles/nova-cell/tasks/version-check.yml:36-39,51-62` ([R13](../risk/risk-register.md#r13)) |
| **Why it matters** | Mutable tags create silent drift between hosts. A later unrelated `pull` turns into a mass recreate |

<a id="f5"></a>

### F5 — `reconfigure` = `deploy`

**Still holds in 2026.2** [CODE], in 50 of 51 roles (swift is gone; bifrost keeps its own logic; 53 of 54 in the 2026.1 study was a miscount, 22.2.0 also has 51).

| | |
|---|---|
| **Finding** | **`reconfigure` = `deploy`** for 50 of the 51 roles that have a `tasks/reconfigure.yml` (only bifrost has its own logic). A reconfigure re-runs Keystone registration, DB creation/grants and the DB-sync bootstrap containers of the services. `bootstrap_neutron` is imported without any condition and runs on every `deploy` and `reconfigure`; the expand/contract path is only in `upgrade.yml` (since 2026.2 without a switch). No task tests `kolla_action == "reconfigure"` alone, so `deploy` and `reconfigure` run the same tasks, which is what makes `deploy -e kolla_serial=N` the batchable form of a reconfigure ([F19](#f19)) |
| **Evidence** | [CODE] `roles/*/tasks/reconfigure.yml` (e.g. `roles/nova-cell/tasks/reconfigure.yml:2-3`); `roles/neutron/tasks/deploy.yml:27-28`, `roles/neutron/tasks/bootstrap.yml:40-41`, `roles/neutron/tasks/bootstrap_service.yml:2-21`, `roles/neutron/tasks/upgrade.yml:5-6` (rolling upgrade only, since 2026.2) ([Repository architecture §4.2](../concepts/repository-architecture.md#42-reconfigure-is-deploy)). One-shot containers counted from the code: `-t nova` starts 6 on `control01` when cell0 is mapped and the cell is unchanged (API DB sync, `map_cell0`, `list_cells` ×3, cell DB sync: `nova.yml:49-55`, `roles/nova/tasks/bootstrap.yml:58-62`, `roles/nova/tasks/map_cell0.yml:2-42, :83-85`, `roles/nova-cell/tasks/bootstrap.yml:45-49`, `create_cells.yml:2-5`, `discover_computes.yml:9-11,5-6`, `get_cell_settings.yml:2-21`), and **since 2025.1**, 1 more on the first compute, `libvirt_version_check` (`roles/nova-cell/tasks/version-check.yml:9-27`; 2 in 2026.1, with `nova_libvirt_script_check`); on `reconfigure -t neutron` the neutron role starts one, `bootstrap_neutron`, on the first `neutron-server` host (`roles/neutron/tasks/bootstrap_service.yml:20-21`). [NOT AVAILABLE] Totals for a run without a tag, which depend on the enabled services |
| **Why it matters** | A "reconfigure" applies schema migrations if the image tag moved, for Neutron too (`neutron-db-manage … upgrade head` for neutron and each enabled subproject, kolla `kolla/docker/neutron/neutron-server/extend_start.sh:5-13`). There is never a "config only" path except `genconfig` + `deploy-containers` (`kolla_ansible/cli/commands.py:128-140`, `:264-275`) |

<a id="f6"></a>

### F6 — Global inputs are rendered into per-host files

**Still holds in 2026.2** [CODE].

| | |
|---|---|
| **Finding** | **Global inputs are rendered into per-host files.** `enable_*` flags, RabbitMQ/memcached membership, service passwords, the oslo.messaging options and the external FQDN end up in compute-side files |
| **Evidence** | [CODE] `group_vars/all/common.yml:274-277,287-290` (`rpc_transport_url`, `notify_transport_url`: every RabbitMQ host, user and password); `roles/nova-cell/templates/nova.conf.j2:53,73,204,222-227` (transport URLs, console base URL from the public FQDN, quorum and stream options, [F17](#f17)); `roles/neutron/templates/neutron.conf.j2:98` (memcached list), rendered for the OVS agent on computes too (`roles/neutron/tasks/config.yml:62-95`); `roles/fluentd/tasks/config.yml:70-131`, `roles/cron/tasks/config.yml:28-88` (`fluentd.conf` and the logrotate file from the global `enable_*` flags; **since 2026.1:** two roles instead of `common`) |
| **Why it matters** | Small central changes cause fleet-wide restarts, now limited to the containers whose files changed ([F1](#f1)) |

<a id="f7"></a>

### F7 — `--list-tasks` cannot show what a tag runs

**Still holds in 2026.2** [CODE], re-read in ansible-core 2.21.7 and seen in its own listing.

| | |
|---|---|
| **Finding** | **`--list-tasks` cannot show what a tag runs**, and `--list-hosts` shows 0 hosts for `&enable_*` plays. **Corrected in 2026.1:** the 2025.1 study said the listings cannot be produced through the `kolla-ansible` CLI. `--list-tags` cannot, but `-lt`/`--list-tasks` is passed to `ansible-playbook`, although its help says it has no effect (`kolla_ansible/ansible.py:88-94`, `:240-241`). The study's listings come from `ansible-playbook` directly ([Ansible listings](listings/index.md)) |
| **Evidence** | [CODE] ansible-core 2.21.7 `lib/ansible/cli/playbook.py:176` (host patterns are resolved before any task runs), `:210-215` (the listing walks the statically compiled play, where a dynamic include is one task), `lib/ansible/inventory/manager.py:461-463` (an `&` pattern intersects with a group that does not exist yet); `site.yml:16-70` (the `enable_*` groups are created by `group_by` at run time); [list-tasks-nova.txt](listings/list-tasks-nova.txt) (ansible-core 2.21.7 output on the 22.2.0 tree: one `include_tasks` line per nova play, and `Could not match supplied host pattern` warnings for the groups created at run time) |
| **Why it matters** | Operators need `genconfig` or staging to predict a run ([Predict and inspect a run](../operations/predict-a-run.md)) |

<a id="f8"></a>

### F8 — `--limit` does not confine actions

**Still holds in 2026.2** [CODE], with more delegated steps.

| | |
|---|---|
| **Finding** | **`--limit` does not confine actions.** `delegate_to: groups[x][0]` runs work on hosts outside the limit. With `deploy --limit` set to a compute host, `control01` (the first `neutron-server` and `nova-conductor` host of the `multinode` inventory) runs the Neutron DB create/grant and the `bootstrap_neutron` container, plus cell discovery (`nova_list_cells`, `openstack compute service list`, `nova-manage cell_v2 discover_hosts`). **Since 2025.1:** `control01` also runs the hypervisor list for every limited compute ([F20](#f20)), and the libvirt version check runs its one-shot containers and its image read on the **first compute of the inventory**, even when that compute is outside the limit (`delegate_to: groups[service.group] \| first`). The nova-cell RabbitMQ user/vhost creation is delegated too (to the first RabbitMQ host), but it runs only when the first nova-conductor is inside the limit |
| **Evidence** | [CODE] `site.yml:685-705` and `nova.yml:125-147` (both plays include `compute`); `roles/neutron/tasks/bootstrap.yml:14-15,35-36`, `roles/neutron/tasks/bootstrap_service.yml:20-21`; `roles/nova-cell/tasks/deploy.yml:31-50`, `wait_discover_computes.yml:26-61,95-98`, `discover_computes.yml:4-24`, `get_cell_settings.yml:2-21`; `roles/nova-cell/tasks/config.yml:63-78`; `roles/nova-cell/tasks/version-check.yml:26-27`, `roles/service-image-info/defaults/main.yml:3`; `roles/nova-cell/tasks/rabbitmq.yml:15-17`; `inventory/multinode:3-6,89-90,210-211,259-260` ([Add a compute node §2](../operations/add-a-compute-node.md#2-add-a-compute-node)) |
| **Why it matters** | "Only the new compute" still executes DB-sync containers on a controller, and now also starts containers on another compute |

<a id="f9"></a>

### F9 — With `--limit`, all hosts' facts are gathered sequentially

**Still holds in 2026.2 by default** [CODE], re-read in ansible-core 2.21.7; the list can now be narrowed.

| | |
|---|---|
| **Finding** | **With `--limit`, all hosts' facts are gathered sequentially** by the limited hosts (delegated loop). **Since 2025.1:** the hosts gathered are those of `kolla_ansible_delegate_facts_hosts`, `groups['all']` by default, which an operator can set to a shorter list |
| **Evidence** | [CODE] `gather-facts.yml:34-62` (each limited host loops over its share of the list, `:47`; skipped for hosts in the limit and for hosts that already have facts, `:59-61`); `group_vars/all/common.yml:22`; `doc/source/user/ansible-tuning.rst:164-203`; loop items run one after another in the same worker (ansible-core 2.21.7 `lib/ansible/executor/task_executor.py:213`, each item through `_execute` at `:223`) ([R23](../risk/risk-register.md#r23); [Compute scaling §6](../concepts/compute-scaling-and-performance.md#6-scaling-at-3-10-and-30-computes-read-from-the-code)) |
| **Why it matters** | O(total hosts) serial latency on every limited run without fact caching, unless the list is narrowed |

<a id="f10"></a>

### F10 — `kolla_serial` makes `run_once` steps repeat per batch

**Still holds in 2026.2** [CODE], re-read in ansible-core 2.21.7, for the commands that accept `kolla_serial`
([F19](#f19)).

| | |
|---|---|
| **Finding** | **`kolla_serial` makes `run_once` steps repeat per batch** (API DB sync ×3 with serial 1 and the three controllers of the `multinode` inventory; in 2026.1 also the libvirt version check's one-shot containers, once per batch of the nova-cell play) and orders a play's restarts by host-pattern order (computes before conductors in the nova-cell play) |
| **Evidence** | [CODE] ansible-core 2.21.7 `lib/ansible/executor/playbook_executor.py:174-182` (one strategy run per batch, with the inventory restricted to the batch), `:267` (batches follow the play's host order), `lib/ansible/plugins/strategy/linear.py:182,226-227` (a `run_once` task is queued for the first host left, then the host loop stops), `lib/ansible/inventory/manager.py:423-425` (restriction to the batch); `roles/nova/tasks/bootstrap_service.yml:2-21`; `roles/nova-cell/tasks/version-check.yml:26,39`; `nova.yml:29-55,125-147`; `inventory/multinode:3-6,89-90,207-208` ([Tags §2.5](../risk/tags.md#25-run_once-with-serial-code)) |
| **Why it matters** | Batching reduces blast radius but multiplies bootstrap work, and exposes ordering within a play |

<a id="f11"></a>

### F11 — The `openvswitch_agent.ini` merge includes the operator's `ml2_conf.ini` overrides

**Still no longer holds in 2026.2** [CODE], as in 2023.1 to 2025.1. `ml2_conf.ini` is rendered only for `neutron-server` and its RPC, periodic and OVN maintenance workers; `openvswitch_agent.ini` has its own template and override files
([R5](../risk/risk-register.md#r5)).

| | |
|---|---|
| **Finding** | **Ussuri:** the `openvswitch_agent.ini` merge included the operator's `ml2_conf.ini` overrides. **2023.1 to 2026.1:** `openvswitch_agent.ini` merges `templates/openvswitch_agent.ini.j2` with `neutron/openvswitch_agent.ini` and `neutron/<host>/openvswitch_agent.ini` only |
| **Evidence** | [CODE] `roles/neutron/tasks/config.yml:129-147` (`services_need_ml2_conf_ini`), `:149-161` (`openvswitch_agent.ini`); `roles/neutron/tasks/deploy.yml:15-31` (config, then `check-containers.yml`, then `Flush Handlers`); `roles/neutron/tasks/check-containers.yml:2-4` |
| **Why it matters** | Server-side ML2 changes do not restart any OVS agent; **since 2025.1**, they restart `neutron_server` alone, not the other neutron containers of its host ([F1](#f1), [R5](../risk/risk-register.md#r5)). OVS agent options belong in `neutron/openvswitch_agent.ini` |

<a id="f12"></a>

### F12 — The L3 agent wrapper runs `neutron-netns-cleanup --force --agent-type l3` at start when `enable_neutron_agent_ha: yes`

**Still holds in 2026.2, off by default** [CODE]: the agent wrappers, on by default since 2026.1, skip the cleanup.

| | |
|---|---|
| **Finding** | **The L3 agent wrapper runs `neutron-netns-cleanup --force --agent-type l3` at start** when `enable_neutron_agent_ha: yes` (default `no`); its comment says this removes all L3 namespaces (what the command does is neutron code: [NOT AVAILABLE]). **Since 2025.1:** the cleanup is skipped when `neutron_agents_wrappers` is on; **since 2026.1**, that is the default (`"yes"`; 2025.1 `"no"`), so the cleanup runs only when an operator turns the wrappers off |
| **Evidence** | [CODE] `roles/neutron/templates/neutron-l3-agent-wrapper.sh.j2:5-16`; `group_vars/all/neutron.yml:10`; `roles/neutron/defaults/main.yml:723` |
| **Why it matters** | [NOT AVAILABLE] Whether an L3 agent restart interrupts router traffic on that node ([Q4](../troubleshooting/open-questions.md#q4)). `neutron_l3_agent_failover_delay` (default `0`, `roles/neutron/defaults/main.yml:703`) spaces the restarts of running L3 agents across hosts when set above `0`; with the default they are not spaced (`roles/neutron/handlers/main.yml:112-179`) ([R6](../risk/risk-register.md#r6)) |

<a id="f13"></a>

### F13 — The Nova deploy order puts nova-compute before OVS and the Neutron agents on new computes

**Partly no longer holds, since 2025.1 and in 2026.1** [CODE]: Open vSwitch comes before nova-compute; the Neutron
agents still come after it.

| | |
|---|---|
| **Finding** | **2024.1:** the nova-cell play ran before the `openvswitch` and `neutron` plays. **Since 2025.1, unchanged in 2026.2:** the `openvswitch`, `ovs-dpdk`, `ovn-controller` and `ovn-db` plays run before the `nova.yml` import, and the `neutron` play right after it. On a new compute, `nova_compute` therefore starts after Open vSwitch and before `neutron_openvswitch_agent` |
| **Evidence** | [CODE] `site.yml:626-638` (`Apply role openvswitch`), `:626-678` (the four network plays), `site.yml:682-683` (`import_playbook: nova.yml`, whose `Apply role nova-cell` play is `nova.yml:125-147`), `site.yml:685-705` (`Apply role neutron`) |
| **Why it matters** | [NOT AVAILABLE] Whether instances can be scheduled on such a compute before the neutron play finishes ([Execution flow §2.4](../concepts/deployment-execution-flow.md#24-compute-node-deployment-what-one-compute-host-experiences)); relevant when adding computes one by one |

<a id="f14"></a>

### F14 — `kolla_set_configs --check` has blind spots

**Since 2025.1** [CODE]: kolla's `kolla/docker/base/set_configs.py` now compares the command and the list of files.

| | |
|---|---|
| **Finding** | **`kolla_set_configs --check` has blind spots, fewer than in 2024.1.** It compares the `config_files` entries of `config.json` (content, mode, owner). **Since 2025.1:** it also reports a difference when the running command, saved in `/run_command` at start, differs from the `command` of `config.json` (so memcached's settings, all in its command, are now detected), and when a file recorded in the defaults state is no longer in `config.json`. **Still blind:** a change confined to the `permissions` section of `config.json`. A newly added optional file reports drift (exit 1), like any missing destination. `preserve_properties` entries (prometheus extras) and directory sources with subdirectories report drift on every run. With `kolla_container_engine: podman`, a container that is not `running` counts as drift before any check, and an exit code other than 0 or 1 (137 included) fails the task, where the Docker worker treats 137 as drift |
| **Evidence** | [CODE] kolla `kolla/docker/base/set_configs.py:179-212` (`_cmp_file`), `:192-198,219-224` (prometheus extras), `:233-255` (`check`), `:331-337` (`/run_command` written), `:367` (`handle_permissions`, not on the check path, `:677-679`), `:602-608` (`ConfigFileCommandDiffers`), `:611-658` (`StateMismatch`); `module_utils/kolla_docker_worker.py:147-186`; `module_utils/kolla_podman_worker.py:523-559`; `roles/memcached/templates/memcached.json.j2:1-23` ([Kolla images §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)) |
| **Why it matters** | "`genconfig` + `--check`" ([Predict and inspect a run](../operations/predict-a-run.md)) is more reliable than in 2024.1, but a permissions-only change is still not reported. Since restarts now come only from the check ([F1](#f1)), a `config.json` change that the check misses is not applied by any run until the container restarts for another reason. The new dropped-entry test has the opposite problem: it never stops firing ([F21](#f21)) |

<a id="f15"></a>

### F15 — What the bootstrap containers run differs per image

**Still holds in 2026.2** [CODE]: the five kolla start scripts are unchanged from 2024.1.

| | |
|---|---|
| **Finding** | **What the bootstrap containers run differs per image.** Nova's bootstrap containers run with `KOLLA_UPGRADE` (schema sync, no online data migrations outside `upgrade`). Placement's `KOLLA_BOOTSTRAP` container also runs `online_data_migrations`, on every deploy/reconfigure. Heat's does not re-apply a changed `heat_domain_admin_password` to Keystone (it creates the domain user only when `heat_user_domain` is missing). neutron-server's migrates neutron and each enabled subproject; the bootstrap and the rolling `upgrade` use the same list, the enabled `neutron_subprojects` |
| **Evidence** | [CODE] kolla `kolla/docker/nova/nova-api/extend_start.sh:9-30`, `kolla/docker/nova/nova-conductor/extend_start.sh:3-17`, `kolla/docker/placement/placement-api/extend_start.sh:5-9`, `kolla/docker/heat/heat-api/extend_start.sh:5-17`, `kolla/docker/neutron/neutron-server/extend_start.sh:5-13,17-34`; `roles/nova/tasks/bootstrap_service.yml:11`, `roles/nova-cell/tasks/bootstrap_service.yml:11`, `roles/placement/tasks/bootstrap_service.yml:11`, `roles/heat/tasks/bootstrap_service.yml:11,22`, `roles/neutron/defaults/main.yml:728-738,777,782` |
| **Why it matters** | What a "reconfigure" or a tag-changing "deploy" does to databases depends on the image, not only on kolla-ansible ([Kolla images §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run)) |

<a id="f16"></a>
<a id="f16--the-first-20241-check-restarts-a-container-whose-unit-20231-wrote"></a>

### F16 — The first 2025.1 check restarts a container whose unit 2024.1 wrote

**Still holds in 2026.2, for units that 2024.1 code wrote** [CODE]. 2026.1 brings no new unit text:
`module_utils/kolla_systemd_worker.py` is unchanged from 2025.1, so a unit that a 2025.1 run wrote is not flagged by
2026.1.

| | |
|---|---|
| **Finding** | **The systemd unit template changed again, and the unit text is part of the container check.** The 2025.1 template adds `PartOf=kolla.target`. `compare_container` reports a change when `check_unit_change` finds that the unit file on disk differs from the rendered template, whole text compared. So the first 2025.1 (or later) check of a container whose unit was written by 2024.1 code reports it as changed, even when nothing else differs, and `service-check-containers` notifies its restart handler, which rewrites the unit, reloads systemd and enables it. **Also since 2025.1:** the default container dimensions set a `nofile` ulimit on every host with Docker (2024.1 set it only on Red Hat family hosts), and `compare_container` compares ulimits, so with Docker on Debian or Ubuntu such a container differs in its options and is **recreated**. A container that a 2025.1 run creates, recreates or restarts gets the new unit and is not flagged again. One-shot containers have no unit |
| **Evidence** | [CODE] `module_utils/kolla_systemd_worker.py:20-40` (template, `PartOf` at `:27`), `:161-174` (`check_unit_change`: whole text), `:179-192` (`create_unit_file`: write, reload, enable); `module_utils/kolla_container_worker.py:63-87` (`compare_container`), `:454-483,507-517` (ulimits compared); **since 2026.1** the Podman worker has no `compare_container` of its own and uses the same one, `module_utils/kolla_podman_worker.py:227-236,483-499` (Podman filters the two limits out); `group_vars/all/common.yml:101-124` (default dimensions); `module_utils/kolla_docker_worker.py:358` (`recreate_or_restart_container`), `:456-476` (`restart_container`); collection `roles/baremetal/tasks/post-install.yml:47-52` (`kolla.target`, **since 2026.1:** written by `bootstrap-servers`) ([Repository architecture §6](../concepts/repository-architecture.md#6-custom-modules--container-lifecycle-via-kolla_container)) |
| **Why it matters** | On a cloud that went from 2024.1 through 2025.1 to 2026.1, only a container that no 2025.1 run touched still has a 2024.1 unit. After an upgrade from 2024.1, a `deploy`/`reconfigure` that the operator expects to be a no-op restarts every checked container whose unit no 2025.1 run has rewritten yet (for example a role left out of a tagged or `--limit` upgrade), and recreates it with Docker on Debian or Ubuntu. Run that first apply as its own controlled step ([Controlled batches §1.1](../operations/controlled-batches.md#11-compute-changes-in-controlled-batches-recommended-pattern)). Which containers restart on a real platform is left for the community to confirm |

<a id="f17"></a>

### F17 — RabbitMQ quorum queues are on by default

**Since 2025.1, the only choice; unchanged in 2026.2** [CODE].

| | |
|---|---|
| **Finding** | **2024.1:** `om_enable_rabbitmq_quorum_queues` defaulted to `true`, and classic mirrored queues could be kept with `om_enable_rabbitmq_high_availability`. **Since 2025.1:** both variables are gone. Every service renders `rabbit_quorum_queue = true` and `rabbit_transient_quorum_queue = true` unconditionally, and `rabbit_stream_fanout = true` while `om_enable_rabbitmq_stream_fanout` stays `true` (its default). When a `rabbitmq` container exists, `prechecks` lists the queues and fails on any non-quorum queue (except `reply_` and `_fanout` ones), on non-quorum `reply_` queues, and on `_fanout` queues that are not streams while stream fanout is on |
| **Evidence** | [CODE] `group_vars/all/common.yml:293,298`; `roles/nova-cell/templates/nova.conf.j2:222-227`, `roles/nova/templates/nova.conf.j2:151-156`, `roles/neutron/templates/neutron.conf.j2:116-121`; `roles/rabbitmq/tasks/precheck.yml:111-165` (`:124-135` quorum, `:137-149` transient, `:151-165` streams, `:113-114` only when the container exists); `site.yml:73-82` (the prechecks play runs only for `kolla_action` `precheck`) |
| **Why it matters** | A cloud that still has classic queues cannot keep them: the precheck message calls the migration manual and says it may take several hours on larger systems (`roles/rabbitmq/tasks/precheck.yml:127-131`). [NOT AVAILABLE] What oslo.messaging does with existing classic queues when the services restart with these options |

<a id="f18"></a>

### F18 — `-t <service>` no longer restarts HAProxy

**Since 2025.1** [CODE], confirmed by ansible-core's own listing; to be confirmed by the community.

| | |
|---|---|
| **Finding** | **A service tag rewrites the service's HAProxy frontend without applying it.** The `haproxy-config` task that writes `services.d/<service>.cfg` no longer notifies `Restart haproxy container` (2024.1 notified it twice). The restart is decided by one `check-containers` include of the `loadbalancer` role at the end of the loadbalancer play, after its 35 service includes (38 in 2025.1). That include has no tags of its own, so it carries only the play tags `haproxy`, `keepalived` and `loadbalancer`. Under `-t keystone` (or any service tag) the service include runs, because it is tagged with the service, and the final check is skipped: the file is written, the running HAProxy keeps the old frontend |
| **Evidence** | [CODE] `roles/haproxy-config/tasks/main.yml:2-14` (writes `services.d/<service>.cfg`, no `notify`); `site.yml:157-160` (play tags), `:385-391` (final `check-containers` include, skipped for `kolla_action == 'config'`), `:164-173` (block `when`); `roles/loadbalancer/templates/haproxy/haproxy.json.j2:16-21` (`services.d` copied at start); [list-tasks-nova.txt](listings/list-tasks-nova.txt) lines 85-88 (under `-t nova` the loadbalancer play lists the `nova-api` and `nova-cell` includes only) ([Tags §2.2](../risk/tags.md#22-handlers-ignore-tags-code)) |
| **Why it matters** | A frontend change made with a service tag stays pending until a run that includes the final check: `-t haproxy`, `-t loadbalancer` or a run without tags. That later run applies every pending frontend at once. Check for the community: change a frontend option, run `deploy -t keystone`, check the HAProxy config in use, then run `deploy -t haproxy` |

<a id="f19"></a>

### F19 — `reconfigure` and `upgrade` cannot be batched

**Since 2025.1** [CODE]; to be confirmed by the community.

| | |
|---|---|
| **Finding** | **`kolla-ansible reconfigure` and `kolla-ansible upgrade` always run with `kolla_serial=0`.** The value is a module constant of the new Python CLI (2024.1 read `ANSIBLE_SERIAL` from the environment). The command's own extra vars are added after the user's `-e` options, and ansible-core keeps the later value, so `reconfigure -e kolla_serial=1` runs every play on all its hosts at once. `deploy`, `deploy-containers` and `bootstrap-servers` set no `kolla_serial` and accept the user's value |
| **Evidence** | [CODE] `kolla_ansible/cli/commands.py:20-22` (`ANSIBLE_SERIAL = 0`), `:151` (Reconfigure), `:300` (Upgrade); `kolla_ansible/ansible.py:261-266` (user `-e`, then the command's extra vars); ansible-core 2.21.7 `lib/ansible/utils/vars.py:78-89,184-206` (`-e` options merged in order, the later value replaces the earlier) ([Controlled batches §1.2](../operations/controlled-batches.md#12-rolling-runs-with-kolla_serial-not-with-reconfigure)) |
| **Why it matters** | A rolling reconfigure is `deploy -e kolla_serial=N`, which runs the same tasks ([F5](#f5)). A rolling upgrade with `kolla_serial` is not possible through the CLI. Check for the community: `upgrade -e kolla_serial=30%` and check the batches in the output |

<a id="f20"></a>

### F20 — Every compute lists all hypervisors through the first conductor

**Since 2025.1** [CODE]; to be confirmed by the community.

| | |
|---|---|
| **Finding** | **The nova-cell `config.yml` writes a `compute_id` file for every compute from a Nova API answer.** For each compute it runs `openstack.cloud.resources` (type `hypervisor`) through `kolla_toolbox`, delegated to the first conductor, without `run_once` and without `failed_when`; then it matches the compute's node name and writes the hypervisor id, or a UUID derived from the node name when no hypervisor matches. A run on C computes makes C such calls on one controller, each listing every hypervisor. It runs in `deploy`, `reconfigure` and `genconfig`, since `genconfig` runs `config.yml` too. `nova-compute.json.j2` copies the file to `/var/lib/nova/compute_id` |
| **Evidence** | [CODE] `roles/nova-cell/tasks/config.yml:51-115` (`:63-78` the list, delegated at `:78`; `:98-106` matched id; `:109-115` generated UUID); `roles/nova-cell/tasks/main.yml:2-3`; `library/kolla_toolbox.py:371-435` (**since 2026.1:** an `ansible-runner` run inside the container, [F23](#f23)); `roles/nova-cell/templates/nova-compute.json.j2:10-15` ([Compute scaling §3](../concepts/compute-scaling-and-performance.md#3-expensive-tasks-and-their-scaling-factors)) |
| **Why it matters** | A no-change `reconfigure -t nova` now depends on the Nova API being up, and loads the first conductor and the API in proportion to C², read from the code. A failed call fails that compute. The 2025.1 upgrade restarted `nova_compute` everywhere because its `config.json` gained the entry; `nova-compute.json.j2` keeps it unchanged in 2026.2. Check for the community: time and load of a `-t nova` run with many computes, and `genconfig` with the Nova API down |

<a id="f21"></a>

### F21 — A dropped `config.json` entry restarts the container on every run until it is recreated

**Since 2025.1** [CODE]; the state logic was also run outside a container, not yet on a lab.

| | |
|---|---|
| **Finding** | **`kolla_set_configs --check` raises `StateMismatch` (exit 1) when a destination recorded in the container's defaults state is no longer a destination of `config.json`, and nothing ever removes a recorded destination from that state.** The state file is in the container layer and survives a restart; only a recreate starts a new one. So once an entry is dropped (for example `libvirt_enable_sasl` or `kolla_copy_ca_into_containers` turned off), every `deploy`, `reconfigure` and `deploy-containers` reports the container as changed and restarts it, until a new image or changed parameters recreate it. The same state code (unchanged since 2024.1) also swaps each saved entry in place, so from the third start the "original" kept for a destination that existed in the image is an earlier rendered file |
| **Evidence** | [CODE] kolla `kolla/docker/base/set_configs.py:678-731` (`execute_config_check`, `:648-658` `StateMismatch`), `:496-518` (`remove_or_restore_configs`: no key removed, entry swapped at `:516`), `:521-557` (`backup_configs`: keys only added), `:560-576` (`handle_defaults`, state rewritten at `:576`), `:38,473-478` (state in `/etc/kolla/defaults`); `module_utils/kolla_docker_worker.py:173-176` (exit 1 is a change). A run of these functions outside a container, with one image file and one dropped entry, gave `StateMismatch` after the restart and an earlier rendered file in place of the image's ([Kolla images §2.3](../concepts/kolla-images.md#23-kolla_set_configs-copy-and-permissions), [§6](../concepts/kolla-images.md#6-day-2-consequences) item 4) |
| **Why it matters** | A cloud where an option was turned off sees the same containers restart on every run, which looks like drift that never settles; for `nova_libvirt` that is a restart of the hypervisor's libvirt on every run. Check for the community: turn off `libvirt_enable_sasl` on one compute, run `reconfigure` twice, watch the restarts and the check output, then check whether removing the container and running `deploy-containers` ends the loop |

<a id="f22"></a>

### F22 — `ovs_wrapper` does not stop the Open vSwitch daemons cleanly

**Since 2025.1** [CODE]; the handler pattern was run in bash, not yet on a lab.

| | |
|---|---|
| **Finding** | **Both Open vSwitch containers now run under kolla's `ovs_wrapper`, whose stop handler cannot reach the daemon.** On TERM or QUIT the wrapper runs `ovs-appctl -T1 -t /run/openvswitch/$1.$child.ctl exit`, then exits 0. Inside the handler function `$1` is the function's own first argument, and `trap` passes none, so the path is `/run/openvswitch/.<pid>.ctl`, not the daemon's control socket. The daemon is not asked to exit; the wrapper, which is the container's main process, exits at once |
| **Evidence** | [CODE] kolla `kolla/docker/openvswitch/openvswitch-base/ovs_wrapper.sh:3-19`; `roles/openvswitch/templates/openvswitch-vswitchd.json.j2:2`, `roles/openvswitch/templates/openvswitch-db-server.json.j2:2`. A bash run of the same handler pattern printed `/run/openvswitch/.<pid>.ctl` ([Kolla images §2.6](../concepts/kolla-images.md#26-signals-and-pid-1)) |
| **Why it matters** | `ovs-vswitchd` and `ovsdb-server` then end when the container's processes are killed, without their own shutdown. [NOT AVAILABLE] Whether that changes anything for flows and `conf.db` compared with a clean exit. Check for the community: stop `openvswitch_vswitchd` and read the end of `ovs-vswitchd.log` |

<a id="f23"></a>

### F23 — The `kolla_toolbox` module needs the 2026.1 toolbox image

**Since 2026.1** [CODE]; to be confirmed by the community.

| | |
|---|---|
| **Finding** | **The `kolla_toolbox` module now runs `ansible-runner` inside the `kolla_toolbox` container, and fails when the running container has none.** 2025.1 ran `ansible localhost -m <module> -a <args>` in the container. 2026.1 checks for `/opt/ansible/bin/ansible-runner` first, then pushes a private data directory (inventory and a one-task playbook) as a tar archive, runs `ansible-runner run`, reads the result from the runner events and removes the directory: five container execs and one archive upload per call. Only the 2026.1 toolbox image has `ansible-runner`. Every task that uses the module (Keystone registration, Keystone bootstrap, the OVS post-config items, the hypervisor list of [F20](#f20), …) fails until the `kolla_toolbox` container runs the 2026.1 image. A run without tags updates it in the second play of `site.yml`; a tagged run that does not include `kolla_toolbox` or `common`, a `--limit` that leaves out the toolbox host, or an inventory that still has the 2025.1 group name `kolla-toolbox`, does not |
| **Evidence** | [CODE] `library/kolla_toolbox.py:371-435` (`main`), `:385-392` (the check and its message), `:306`, `:323-326`, `:339`, `:408`, `:429` (the execs and the upload); kolla `kolla/docker/kolla-toolbox/Dockerfile.j2:88` (`ansible-runner` in the 2026.1 image; the 2025.1 file has none); `site.yml:98-111` (the `kolla_toolbox` play, second after `logs`); `inventory/multinode:192` (`[kolla_toolbox:children]`, 2025.1 `kolla-toolbox`); upstream commit `976d2d8` ("kolla_toolbox: fix secrets leaking", Closes-Bug #2131197) |
| **Why it matters** | Secrets no longer appear in the process list or the syslog "Invoked with" lines, which is the reason for the change. The cost is an ordering constraint at the upgrade: update the toolbox first (`kolla-ansible upgrade -t kolla_toolbox`, or a run without tags), and rename the inventory groups before that. Each call is also heavier on the host that runs it ([Compute scaling §3](../concepts/compute-scaling-and-performance.md#3-expensive-tasks-and-their-scaling-factors)); the added time is [NOT AVAILABLE]. Check for the community: after pulling the 2026.1 images, run `deploy -t keystone` before the toolbox is updated, and read the error |

<a id="f24"></a>

### F24 — `genconfig` can restart containers

**Since 2026.1, as cases** [CODE]; to be confirmed by the community.

| | |
|---|---|
| **Finding** | **`kolla-ansible genconfig`, documented as "No container changes!", runs the `config.yml` of every role with `kolla_action: config`, and three config tasks still notify a restart handler that has no `kolla_action` guard.** When the file changes, the handler runs at the end of the play and recreates or restarts the container: `cinder_volume` when Huawei XML files are configured, `neutron_ovn_vpn_agent` when its ini file changes, and `prometheus_node_exporter` with `prometheus_cadvisor` when either `config.json` changes (both, because the task is looped, [F1](#f1)). In 2025.1 the cases were the Cinder Huawei files and Placement's WSGI file. Twenty other handlers, in etcd, loadbalancer, nova-cell and opensearch, are guarded and do not run under `genconfig` |
| **Evidence** | [CODE] `kolla_ansible/cli/commands.py:128-140` (`GenConfig`, docstring and `kolla_action`); `roles/cinder/tasks/config.yml:12-16`, `roles/cinder/tasks/external_huawei.yml:2-11`, `roles/cinder/handlers/main.yml:30`; `roles/neutron/tasks/config.yml:298-311`, `roles/neutron/handlers/main.yml:317-336`; `roles/prometheus-node-exporters/tasks/config.yml:20-31`, `roles/prometheus-node-exporters/handlers/main.yml:2-27` ([Controlled batches](../operations/controlled-batches.md)) |
| **Why it matters** | "`genconfig` then inspect" is the study's safe way to preview a run ([Predict and inspect a run](../operations/predict-a-run.md)). On a cloud with one of these services, it is not free of restarts: a node exporter restart is harmless, a `cinder_volume` restart interrupts volume operations on that host. Check for the community: change a node exporter option, run `genconfig`, and look for the restart in the output |

<a id="f25"></a>

### F25 — `kolla-ansible check` reports no unhealthy container and skips the node exporters

**New in 22.2.0, still in 23.0.0** [CODE]; the first part is fixed on `stable/2026.1` after 22.2.0 and on
`stable/2026.2` after 23.0.0 (commit `6a25bc9`).

| | |
|---|---|
| **Finding** | **In 22.2.0 and 23.0.0, `kolla-ansible check` still reports missing and stopped containers, but never an unhealthy one.** The unhealthy test looks for `value.Status` in the container facts, which hold the engine's inspect data, where the health is under `State.Health.Status`; the filter finds nothing, so the task never fails. 2025.1 read `value.State.Health.Status`; the 2026.1 lint rework changed it, and commit `15ce366` on `stable/2026.1` restores it after the tag. Separately, the new `prometheus-node-exporters` role has an empty `check.yml`, so `check` says nothing about `prometheus_node_exporter` and `prometheus_cadvisor` |
| **Evidence** | [CODE] `roles/service-check/tasks/main.yml:12-24` (missing or not running), `:26-40` (unhealthy, filter at `:31-32`); `library/kolla_container_facts.py:168-179` (inspect data per container); `roles/prometheus-node-exporters/tasks/check.yml` (only `---`); `kolla_ansible/cli/commands.py:526-537` (`Check`) ([Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md)) |
| **Why it matters** | A monitoring job or a post-change step that relies on `kolla-ansible check` passes on 23.0.0 while a container reports unhealthy. Until a release after 23.0.0, read the health with `docker ps` (or `podman ps`) and the `(unhealthy)` status. Check for the community: make one container's health check fail and run `kolla-ansible check` on 23.0.0 and on a later tag |

<a id="f26"></a>

### F26 — `prechecks` fails with the default image registry

**Since 2026.1** [CODE].

| | |
|---|---|
| **Finding** | **`kolla-ansible prechecks` fails when the images come from `quay.io/openstack.kolla`, which is the default**, unless `--use-test-images` is given. The message says those images are meant only for testing. `deploy` and `upgrade` do not run this check. The prechecks also require ansible-core 2.20 or 2.21 and, **since 2026.2**, refuse Debian bookworm and CentOS hosts |
| **Evidence** | [CODE] `roles/prechecks/tasks/registry_checks.yml:2-8`, imported by `roles/prechecks/tasks/main.yml:31-32`; `group_vars/all/common.yml:28-29` (`docker_registry: "quay.io"`, `docker_namespace: "openstack.kolla"`); `kolla_ansible/cli/commands.py:109`, `:121` (`--use-test-images` sets `kolla_test_images`); `roles/prechecks/vars/main.yml:4-5` (ansible-core) |
| **Why it matters** | A cloud that never set its own registry fails its first 2026.1 `prechecks`. The fix is a decision, not a flag: run your own registry or mirror, or accept test images explicitly with `--use-test-images` |

<a id="f27"></a>

### F27 — Operator override templates render with `lstrip_blocks`

**Since 2026.1** [CODE]; which overrides are affected is left for the community to confirm.

| | |
|---|---|
| **Finding** | **`merge_configs` and `merge_yaml` now render each source file, the operator's overrides in `/etc/kolla/config/` included, with Jinja's `lstrip_blocks=True`**, and mark it as a trusted template for the ansible-core 2.19 templating engine. An override that uses indented `{% if %}` or `{% for %}` lines renders without the spaces before those tags. When the merged file differs from the one 2025.1 rendered, `kolla_set_configs --check` reports a change and the first 2026.1 run restarts the container |
| **Evidence** | [CODE] `action_plugins/merge_configs.py:23` (`trust_as_template`; since 2026.2 imported without fallback), `:156`, `:164-169` (`lstrip_blocks=True`); `action_plugins/merge_yaml.py:25`, `:95`, `:103-108`; `requirements.txt:14` (ansible-core 2.20 to 2.21) |
| **Why it matters** | A restart at the first 2026.1 run with no change made by the operator can come from this. Run `genconfig` and compare the rendered files with the 2025.1 ones before the upgrade ([Predict and inspect a run](../operations/predict-a-run.md)) |

<a id="f28"></a>

### F28 — `iscsid` is no longer enabled for iSCSI backends without LVM

**Since 2026.1** [CODE]; the two cases were evaluated with ansible-core 2.21.7 on a dummy local inventory, not on a
cloud; to be confirmed by the community.

| | |
|---|---|
| **Finding** | **The new `enable_iscsid_for_cinder` expression puts two `... if enable_cinder_backend_lvm` conditions without `else` inside one condition, and Jinja reads the whole line as one conditional expression.** With LVM off, the expression is undefined, and `enabled: "{{ enable_iscsid_for_cinder or enable_iscsid_for_ironic }}"` gives `false`: a cloud with `enable_cinder_backend_iscsi: true` and no LVM backend no longer runs `iscsid` on its compute hosts, which 2025.1 did. With LVM on, the computes and the backup group get `iscsid`, but a host that is only in the `cinder-volume-lvm` group does not |
| **Evidence** | [CODE] `roles/iscsi/defaults/main.yml:6` (`enabled`), `:58-71` (groups and expression; commit `df63282b3`); 2025.1 `roles/iscsi/defaults/main.yml:60` (the 2025.1 expression, `:60-65`, without conditions); `inventory/multinode:280-301` (the new cinder groups). Not fixed on `stable/2026.1` when the tree was read ([iSCSI](../components/iscsi.md)) |
| **Why it matters** | nova-compute attaches iSCSI volumes through the host's iSCSI initiator, which `iscsid` provides in a Kolla cloud. After the upgrade, the 2025.1 `iscsid` container is neither checked nor restarted on the computes and stays on the 2025.1 image; whether attachments keep working is [NOT AVAILABLE]. Check for the community: with an iSCSI backend and no LVM, run `kolla-ansible deploy -t iscsi --check` on 22.2.0 and look for the computes in the `iscsid` tasks |

<a id="f29"></a>

### F29 — `enable_letsencrypt: true` drops the ACME routes in HAProxy

**New in 22.2.0; no longer holds in 2026.2** [CODE]: 23.0.0 tests `enable_letsencrypt | bool` in the redirect
template (`roles/haproxy-config/templates/haproxy_single_service_split.cfg.j2:53`) and in the Horizon frontends
(`roles/horizon/defaults/main.yml:37,49,58,71`). Known upstream as bug 2164956. The 22.2.0 analysis is kept below.

| | |
|---|---|
| **Finding** | **22.2.0 tests `enable_letsencrypt == 'yes'` in the HAProxy redirect template and in the Horizon frontends, while the default is now the boolean `false`.** An operator who sets the boolean `true` (`true` or unquoted `yes` in YAML) gets no ACME exemption on the HTTP redirect frontends and no `acme_client_back` routing in the Horizon frontends, so HTTP-01 challenges do not reach the ACME client. The quoted string `"yes"` still matches, and the other tests of the variable use `| bool`, for which `"yes"` is true |
| **Evidence** | [CODE] 22.2.0 `roles/haproxy-config/templates/haproxy_single_service_split.cfg.j2:53` and `roles/horizon/defaults/main.yml:37,49,58,71`, which 23.0.0 changes; `group_vars/all/letsencrypt.yml:2` (default `false`), `:8`, `:13` (`| bool`); commit `bbca0928b` introduced the string test after 2025.1, commit `9c408e5af` on `stable/2026.1` replaces it ([Horizon](../components/horizon.md)) |
| **Why it matters** | Certificates issued through Let's Encrypt are not renewed, and the failure shows only when they expire. On 22.2.0, set `enable_letsencrypt: "yes"` (quoted) or take a later tag; 23.0.0 is not affected |

<a id="f30"></a>

### F30 — Galera no longer flushes the InnoDB log at each commit

**Since 2026.1** [CODE]; its effect on durability is left for the community to confirm.

| | |
|---|---|
| **Finding** | **`galera.cnf` now sets `innodb_flush_log_at_trx_commit = 0` and `innodb_autoinc_lock_mode = 2`**, which the template comment calls the performance options recommended by the Galera documentation. No release note mentions it. The first 2026.1 run that renders `galera.cnf` restarts every MariaDB node, in the `serial: "33%"` batches of the restart play |
| **Evidence** | [CODE] `roles/mariadb/templates/galera.cnf.j2:62-65` (commit `a12bfa800`, "MariaDB: Improve recovery"); `mariadb.yml:19-36` (restart play) ([MariaDB](../components/mariadb.md)) |
| **Why it matters** | The setting trades write durability on each node for speed. What it means for the last transactions when all Galera nodes stop at once (a power cut, `kolla-ansible stop`) is [NOT AVAILABLE: MariaDB semantics]. An operator who wants the previous behaviour can set `innodb_flush_log_at_trx_commit` in an override `galera.cnf`, which `merge_configs` applies over the template (`roles/mariadb/tasks/config.yml:79-91`) |

<a id="f31"></a>

### F31 — The `rsync` SST switch of the MariaDB upgrade is undone before any node restarts

**Since 2026.1, read from the code** [CODE]; to be confirmed by the community.

| | |
|---|---|
| **Finding** | **`upgrade.yml` sets `wsrep_sst_method` to `rsync` on the running nodes, imports `deploy.yml` with `mariadb_wsrep_sst_method: rsync`, sets it back to `mariabackup`, then imports `deploy.yml` again with the default `mariabackup`, all in the role play.** The handlers only sort hosts into restart groups, and the restart plays run after the role play, so when the nodes restart on the new image their `galera.cnf` already says `mariabackup` and the running value is back to `mariabackup` too. The change that added the switch cites MariaDB issue MDEV-27437 |
| **Evidence** | [CODE] `roles/mariadb/tasks/upgrade.yml:2-26` (commit `d40adf5f0`, first in 21.0.0); `roles/mariadb/templates/galera.cnf.j2:43`; `roles/mariadb/handlers/main.yml:59-74` (group_by only); `mariadb.yml:3-17`, `:19-55` (role play, then restart plays) |
| **Why it matters** | The 2025.1 → 2026.1 upgrade moves MariaDB from 10.11 to 11.4. If a node needs a full state transfer while it rejoins, it asks for it with `mariabackup`, not `rsync`. Whether that matters for 10.11 → 11.4, and whether a rejoin after a rolling restart needs a full transfer at all, is [NOT AVAILABLE] |

<a id="f32"></a>

### F32 — Nova cell mappings are never updated

**New since 2025.2, present in 2026.2** [CODE]; the condition was evaluated with ansible-core 2.21.7 on a dummy local
inventory, not on a cloud; what `nova-manage` does is left for the community to confirm.

| | |
|---|---|
| **Finding** | **The cell tasks test `nova_cell_settings \| bool`, but `nova_cell_settings` is the dict that `extract_cell` returns for an existing cell, or `None`.** The `bool` filter of ansible-core 2.21 turns any value that is not a known boolean string or integer into `false`, with a deprecation warning. So `Create cell` (`not nova_cell_settings \| bool`) runs on every deploy and reconfigure, and `Update cell` and the cell0 update (`nova_cell_settings \| bool`) never run. A change of a cell's transport URL (RabbitMQ hosts, user, password, port) or database URL (address, password, the per-cell user `nova_<cell name>` of 2026.1) is no longer written to the cell mapping. 2025.1 tested `\| length` |
| **Evidence** | [CODE] `roles/nova-cell/tasks/create_cells.yml:31-33`, `:60-63`; `roles/nova/tasks/map_cell0.yml:79-81`; `roles/nova-cell/tasks/get_cell_settings.yml:23-27`; `kolla_ansible/nova_filters.py:21-58` (`extract_cell` returns a dict or `None`); ansible-core 2.21.7 `lib/ansible/plugins/filter/core.py:101-134` (`to_bool`); commit `3380770ae` ("Bump ansible-core to 2.18/2.19", first in 21.0.0); 2025.1 `roles/nova-cell/tasks/create_cells.yml:29`. Unchanged on `stable/2026.1` and `master` when the tree was read. A local playbook with ansible-core 2.21.7 printed `False` for a cell dict and for `None`, ran the create branch and skipped the update branch |
| **Why it matters** | After a RabbitMQ or database change, the API services, the scheduler and the super conductor keep the old URL of the cell from the mapping, while the cell's own services use the new one from `nova.conf`. `create_cell` with an URL that no cell has may add a second mapping with the same name; the next run then fails in `extract_cell` with "has duplicates. Manual cleanup required." (`kolla_ansible/nova_filters.py:55-58`). What `nova-manage cell_v2 create_cell` does in each case is [NOT AVAILABLE]. Check for the community: after a deploy, compare `nova-manage cell_v2 list_cells --verbose` with the `transport_url` and `[database] connection` of the conductors; a workaround is to run `nova-manage cell_v2 update_cell` by hand ([Nova deep dive §7](../components/nova-deep-dive.md#7-upgrade-path-specifics)) |

<a id="f33"></a>

### F33 — With LVM and another backend, Cinder hosts outside `cinder-volume` get no Ceph or Huawei files

**Since 2026.1** [CODE]; read from the tasks and templates, not run; left for the community to confirm.

| | |
|---|---|
| **Finding** | **With the LVM backend and another backend enabled, `cinder-volume` and `cinder-backup` run on the hosts of `cinder-volume-multiple` and `cinder-backup-multiple`, but the Ceph and Huawei config steps still select the hosts of `cinder-volume` and `cinder-backup`.** A host of the `-multiple` groups that is in neither plain group (the `storage` hosts of the example inventory) gets no `ceph/` directory and no Huawei XML files, while the `config.json` of its `cinder_volume` and `cinder_backup` lists them as required sources. `kolla_set_configs` stops on a required source that is missing, so these containers would not start |
| **Evidence** | [CODE] `roles/cinder/defaults/main.yml:44-47`, `:58-61` (the computed groups); `roles/cinder/tasks/config.yml:12-23` (the Huawei and Ceph includes, gated on `groups['cinder-volume']` and `groups['cinder-backup']`); `roles/cinder/tasks/external_ceph.yml:2-15` (the `ceph/` directories); `roles/cinder/templates/cinder-volume.json.j2:9-22` (the Huawei entries, `optional` false when Huawei is on, and the `ceph` entry without `optional`); `inventory/multinode:283-301` (the new groups); kolla `kolla/docker/base/set_configs.py:154-155`, `:237-238` (`MissingRequiredSource`); commit `df63282b3` ("cinder: Change default destination for cinder-volume/backup containers", the same change as [F28](#f28)). Unchanged on `stable/2026.1` when the tree was read |
| **Why it matters** | The documented way to combine LVM with Ceph or Huawei (the `-multiple` groups) leaves the LVM storage hosts without the files of the other backend. An inventory where every host of the `-multiple` groups is also in `cinder-volume` and `cinder-backup` is not affected. Check for the community: with LVM and Ceph on and the example inventory, whether `cinder_volume` on a `storage` host starts, and what `/etc/kolla/cinder-volume/ceph/` holds there ([Cinder](../components/cinder.md)) |

<a id="f34"></a>

### F34 — The upgrade removes the `keystone` container on every Keystone host before `keystone_api` starts

**Since 2026.2** [CODE]; the length of the outage is left for the community to confirm.

| | |
|---|---|
| **Finding** | **The Keystone API container is renamed `keystone_api` (service `keystone-api`, image `keystone-api`, config directory `/etc/kolla/keystone-api/`, log file `keystone-api.log`), and `upgrade` starts by removing the old `keystone` container.** The removal is the first task of `upgrade.yml`; `upgrade` always runs with `kolla_serial=0`, so every Keystone host removes its `keystone` container at the same time, then renders the config and starts `keystone_api` through the handlers. Between the two, no Keystone API answers. Only `upgrade` removes the old container: a `deploy` with the 2026.2 code leaves `keystone` running, and the precheck skips its port test when either container exists |
| **Evidence** | [CODE] `roles/keystone/tasks/upgrade.yml:2-8` (remove `keystone`, `ignore_missing`), `:10-14` (config, check-containers); `roles/keystone/defaults/main.yml:3-11` (`keystone-api`, `keystone_api`); `roles/keystone/templates/keystone.conf.j2:7` (log file); `roles/keystone/tasks/precheck.yml:22-33`; `roles/keystone/tasks/loadbalancer.yml:3-7` (old HAProxy file removed); `kolla_ansible/cli/commands.py:300` (`kolla_serial`) |
| **Why it matters** | Every OpenStack API call that needs a token fails during that window, cloud-wide. Plan the Keystone step of the upgrade as an outage. Scripts, monitoring checks and log collection that name the `keystone` container or `keystone.log` must follow the new names. Check for the community: time the window on a three-node Keystone, and see what a `deploy` (not `upgrade`) does when `keystone` still holds the port ([R36](../risk/risk-register.md#r36), [Q26](../troubleshooting/open-questions.md#q26)) |

<a id="f35"></a>

### F35 — Every container is recreated at the first 2026.2 run

**Since 2026.2** [CODE]; which containers, and how long it takes per host, is left for the community to confirm.

| | |
|---|---|
| **Finding** | **No role mounts `/etc/localtime` into its containers any more, and `kolla_container` adds a `TZ` variable to every container**, read on the host from `/etc/timezone` or the `/etc/localtime` link, `UTC` otherwise. A container created by 2026.1 has the mount and no `TZ`, so `compare_container` finds both its volumes and its environment changed, and the container is recreated. After an upgrade the new images restart the containers anyway; the point matters for containers the upgrade does not reach (a service not upgraded, a `--limit` that left hosts out), which the next `deploy` or `reconfigure` recreates |
| **Evidence** | [CODE] `module_utils/kolla_container_worker.py:726-740` (`_get_host_timezone`), `:742-749` (`TZ` injected unless set), `:484-495` (`compare_environment`); `module_utils/kolla_docker_worker.py:125-128` (`compare_volumes`); no `/etc/localtime` mount in `ansible/roles/` (54 files mounted it in 2026.1) |
| **Why it matters** | A run believed to change nothing restarts every container of the hosts it reaches, nova-compute and the Open vSwitch and OVN containers included. Run the first 2026.2 `deploy` or `reconfigure` as a full restart, host by host ([R26](../risk/risk-register.md#r26)) |

<a id="f36"></a>

### F36 — A service password changed in `passwords.yml` no longer reaches the Keystone user

**Since 2026.2** [CODE].

| | |
|---|---|
| **Finding** | **`update_keystone_service_user_passwords` now defaults to `false`**, so the Keystone registration of each service sets the user's password only when it creates the user. A password changed in `passwords.yml` is written into the service's configuration by the next `reconfigure`, but the Keystone user keeps its old password |
| **Evidence** | [CODE] `group_vars/all/keystone.yml:19`; `roles/service-ks-register/tasks/main.yml:81-85` (`update_password: always` only when the variable is true, else `on_create`); `roles/magnum/tasks/register.yml:35` (same rule) |
| **Why it matters** | The 2026.1 default updated every service password at each run, which invalidated tokens; the new default avoids that, but a password rotation now breaks the service's authentication unless the operator sets `update_keystone_service_user_passwords: true` for the run that applies it |

<a id="f37"></a>

### F37 — An availability zone set in the inventory makes every run purge hosts from all AZ aggregates

**Since 2026.2** [CODE]; the effect on a real cloud is left for the community to confirm.

| | |
|---|---|
| **Finding** | **`nova-cell` now manages host aggregates from the inventory** (`nova_compute_availability_zone`, `nova_compute_aggregates`), on every `deploy` and `reconfigure`. As soon as one compute has an AZ, a task loops over every Nova aggregate that has an AZ and sets its hosts to those the current cell's inventory places in it, with `purge_hosts: true`: hosts added by hand, and hosts of another cell, are removed. Aggregates named in `nova_compute_aggregates` are also purged of hosts the inventory does not list. Nothing runs while both variables are unset |
| **Evidence** | [CODE] `roles/nova-cell/tasks/aggregate.yml:2-5` (map from the cell's compute hosts), `:23-51` (purge of every AZ aggregate), `:53-71`, `:78-95` (`purge_hosts: true`); `kolla_ansible/nova_filters.py:138-169`; `roles/nova-cell/tasks/deploy.yml:52-53`; `roles/nova-cell/tasks/reconfigure.yml:2-3`; `roles/nova-cell/defaults/main.yml:537,542` |
| **Why it matters** | On a cloud whose aggregates were made by hand, or with several cells, the first run with one AZ in the inventory can take hosts out of their zones, which changes where the scheduler places new instances. Put every AZ host in the inventory before setting the first one ([R37](../risk/risk-register.md#r37), [Q27](../troubleshooting/open-questions.md#q27)) |

<a id="f38"></a>

### F38 — Internal TLS with ProxySQL needs `proxysql-ca.pem`

**Since 2026.2** [CODE].

| | |
|---|---|
| **Finding** | **When database internal TLS is on (`kolla_enable_tls_internal` with ProxySQL) and certificates are not externally managed, the loadbalancer precheck fails unless `proxysql-ca.pem` exists in `kolla_certificates_dir`, and the config step always copies that file.** In 2026.1 the file was optional. With intermediate certificates it must hold the intermediate CA |
| **Evidence** | [CODE] `roles/loadbalancer/tasks/precheck.yml:99-121`; `roles/loadbalancer/tasks/copy-certs.yml:34-45`; `group_vars/all/database.yml:11` (`database_enable_tls_internal`) |
| **Why it matters** | A 2026.1 cloud with internal TLS must create the file before the upgrade, or the prechecks fail, and a run without prechecks fails at the copy |

## Related

- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md) — implementation limitations and bugs
  found in `23.0.0`
- [Open questions](../troubleshooting/open-questions.md) — among them
  [Q4](../troubleshooting/open-questions.md#q4), which F12 refers to
- [What is not known](../troubleshooting/what-is-not-known.md) — everything marked [NOT AVAILABLE], by topic
- [Risk register](../risk/risk-register.md) — the risks, from [R1](../risk/risk-register.md#r1)
- [Kolla images](../concepts/kolla-images.md) — the image side of F14, F15 and F23
- [Repository architecture](../concepts/repository-architecture.md) — `kolla_container`, the systemd unit and the
  plays that replace the `common` role (F2, F3, F16)
- [Ansible listings](listings/index.md) — the ansible-core 2.21.7 listings behind F7 and F18
- [Per-role fact sheets](factsheets/index.md) — errata with their evidence
