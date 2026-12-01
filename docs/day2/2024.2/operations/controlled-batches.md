---
title: Write config first, apply in controlled batches
description: "In 2024.2, write config with genconfig, apply it in batches with deploy-containers --limit, or roll a deploy with kolla_serial; reconfigure cannot be batched."
tags: [nova, genconfig, deploy-containers, reconfigure, serial, limit, loop-notify, kolla-set-configs, max-fail-percentage]
remember:
  - "<code>genconfig</code> (zero restarts), a review of the diff, then <code>deploy-containers --limit &lt;batch&gt;</code>: each batch restarts only its hosts. <code>genconfig -t nova-cell</code> also renders the conductor and console config on controllers: give them a batch too. <span class=\"ev ev-code\">CODE</span>"
  - "Until all batches are applied, any untagged, <code>-t nova</code> or <code>-t nova-cell</code> run, a container restart or a reboot applies the pending drift: keep the window short. <span class=\"ev ev-code\">CODE</span>"
  - "Changed in 2024.2: a change of <code>command</code> in <code>config.json</code> is now detected by <code>kolla_set_configs --check</code> (2024.2 images); a change of <code>permissions</code> still is not. <span class=\"ev ev-code\">CODE</span>"
  - "Changed in 2024.2: <code>reconfigure</code> and <code>upgrade</code> always run with <code>kolla_serial=0</code>, and <code>ANSIBLE_SERIAL</code> is gone. For a rolling run, use <code>deploy -e kolla_serial=N</code>, which runs the same tasks as <code>reconfigure</code>. mariadb and rabbitmq restart with a fixed <code>serial: \"33%\"</code>, etcd has no <code>serial</code>, and cyborg ignores <code>kolla_serial</code>. <span class=\"ev ev-code\">CODE</span>"
  - "Every play has <code>max_fail_percentage</code>, default 100, which never stops a play early: set <code>kolla_max_fail_percentage</code> (or <code>&lt;service&gt;_max_fail_percentage</code>) lower to stop a rolling run when a batch has failures. <span class=\"ev ev-code\">CODE</span>"
impact: [writes-config, restarts-on-drift]
scenarios:
  - title: "Half-way through the batches"
    situation: "On a cloud with 40 computes, you ran <code>kolla-ansible genconfig -t nova-cell</code> on Monday and applied the first two batches with <code>deploy-containers --limit</code>. On Wednesday, before the remaining batches, a colleague wants to run <code>kolla-ansible reconfigure -t nova</code> for an unrelated nova fix, and another wants to reboot the remaining computes for a kernel update."
    ask: "What would you do?"
    choices:
      - text: "Let the colleague run <code>reconfigure -t nova</code> now: it only applies the nova fix."
        verdict: "avoid"
        why: "Between <code>genconfig</code> and the last batch, any other Kolla run that reaches the nova-cell check on those hosts applies the pending drift: an untagged run, <code>-t nova</code> or <code>-t nova-cell</code> <span class=\"ev ev-code\">CODE</span>. The remaining computes would restart outside your batches, all at once, since <code>reconfigure</code> cannot be batched in 2024.2."
      - text: "Reboot the remaining computes first and run the batches afterwards."
        verdict: "risky"
        why: "A container that starts again for any reason also picks up the new config, because <code>COPY_ALWAYS</code> copies the files and rewrites <code>/run_command</code> at container start <span class=\"ev ev-code\">CODE</span>. The new config would be applied by the reboots, not by your controlled batches."
      - text: "Finish the remaining <code>deploy-containers --limit</code> batches first, including a batch for the controllers, and only then allow other runs."
        verdict: "best"
        why: "The page says to keep the window between writing and applying short, and to apply controllers with their own <code>--limit</code> batch: <code>genconfig -t nova-cell</code> also renders the conductor and console config on controllers, or the drift stays pending there <span class=\"ev ev-code\">CODE</span>."
    see: "2-separate-write-config-from-apply-recommended-pattern"
  - title: "A rolling change that should stop on the first bad batch"
    situation: "You plan to roll a Nova change over 40 computes, 10 at a time, and your notes from 2024.1 say <code>ANSIBLE_SERIAL=10 kolla-ansible -i multinode -t nova reconfigure</code>. Your change manager also asks that the run stop as soon as a compute of a batch fails."
    ask: "What would you do?"
    choices:
      - text: "Run the 2024.1 command unchanged: <code>ANSIBLE_SERIAL=10 kolla-ansible reconfigure -t nova</code>."
        verdict: "avoid"
        why: "The 2024.2 CLI does not read <code>ANSIBLE_SERIAL</code>; <code>reconfigure</code> always adds <code>kolla_serial=0</code>, so every compute is handled in one batch, and with the default <code>max_fail_percentage</code> of 100 the run does not stop on a failed host <span class=\"ev ev-code\">CODE</span>."
      - text: "Run <code>kolla-ansible deploy -t nova -e kolla_serial=10 -e kolla_max_fail_percentage=0</code>."
        verdict: "best"
        why: "For Nova, <code>deploy</code> runs the same tasks as <code>reconfigure</code> and adds no <code>kolla_serial</code>, so your value batches the plays. With <code>kolla_max_fail_percentage</code> 0, one failed host of the current batch breaks the play and the run stops before the next batch <span class=\"ev ev-code\">CODE</span>."
      - text: "Run <code>kolla-ansible reconfigure -t nova -e kolla_serial=10</code>."
        verdict: "risky"
        why: "The command's own <code>-e kolla_serial=0</code> is passed after yours and the later value wins, so the plays run with 0: no batching <span class=\"ev ev-code\">CODE</span>. To be confirmed by the community."
    see: "12-rolling-runs-with-kolla_serial-not-with-reconfigure"
quiz:
  - q: "What does <code>deploy-containers</code> run?"
    options: ["Everything a <code>deploy</code> runs", "Only <code>check-containers.yml</code> and the handlers it notifies"]
    answer: 1
    explain: "It restarts each container with drift written by <code>genconfig</code> and, by loop-notify, the other containers of that role on the same host; no bootstrap and no Keystone registration run."
    see: "11-compute-changes-in-controlled-batches-recommended-pattern"
  - q: "With <code>genconfig</code>, then <code>deploy-containers --limit &lt;batch&gt;</code>, which hosts restart?"
    options: ["Only the hosts of the batch", "Every compute at once"]
    answer: 0
    explain: "Each batch restarts only its hosts: the containers whose check finds drift and, by loop-notify, the other containers of the same role on those hosts."
    see: "11-compute-changes-in-controlled-batches-recommended-pattern"
  - q: "In 2024.2, does <code>kolla-ansible reconfigure -e kolla_serial=10</code> reconfigure 10 hosts at a time?"
    options: ["Yes", "No: the command passes its own <code>kolla_serial=0</code> after yours"]
    answer: 1
    explain: "<code>reconfigure</code> and <code>upgrade</code> add <code>kolla_serial=0</code> after the user's <code>-e</code>, and the later value wins. Use <code>deploy -e kolla_serial=10</code>, which runs the same tasks for Nova."
    see: "12-rolling-runs-with-kolla_serial-not-with-reconfigure"
  - q: "With <code>-e kolla_serial=10</code> and the default settings, one compute of the first batch fails. What happens?"
    options: ["The run stops before the second batch", "The failed compute drops out and the next batches run"]
    answer: 1
    explain: "<code>max_fail_percentage</code> defaults to 100, which never stops a play early; only a batch in which every host failed ends the run."
    see: "13-stop-a-rolling-run-on-failures-max_fail_percentage"
  - q: "You change <code>memcached_max_memory</code>, run <code>genconfig</code>, then <code>deploy-containers --limit</code> on the memcached hosts. What happens in 2024.2?"
    options: ["Nothing: a <code>command</code> change in <code>config.json</code> is never detected", "memcached restarts with the new size: <code>--check</code> now compares the command"]
    answer: 1
    explain: "With the 2024.2 images, <code>kolla_set_configs --check</code> fails with <code>ConfigFileCommandDiffers</code> when the <code>command</code> of <code>config.json</code> differs from the one the container started with. In 2024.1 this change was never detected."
    see: "2-separate-write-config-from-apply-recommended-pattern"
---

# Write config first, apply in controlled batches

How to write the configuration first and apply it batch by batch, with Nova as the example. `genconfig`, a review of the
diff, then `deploy-containers --limit <batch>` is the only built-in way to separate "write the config" from "apply it"
([Execution flow §4](../concepts/deployment-execution-flow.md#4-action-matrix-what-each-kolla_action-does)). The page
also covers a rolling run with `-e kolla_serial`, which in 2024.2 works only with `deploy` and the other commands that
do not set `kolla_serial`, and how to make it stop on failures with `max_fail_percentage`.

The page uses the definition of [drift](index.md#drift) of the Operations hub.

> [!NOTE]
> **Key answers**
>
> - **Compute changes in controlled batches:** `genconfig -t nova-cell`, then `deploy-containers --limit` batch by batch
>   ([§1.1](#11-compute-changes-in-controlled-batches-recommended-pattern)).
> - **Changed in 2024.2: a rolling `reconfigure` is no longer possible.** `ANSIBLE_SERIAL` is gone, and `reconfigure`
>   and `upgrade` always pass `kolla_serial=0` after your `-e`. Use `deploy -e kolla_serial=N`, which runs the same
>   tasks for Nova ([§1.2](#12-rolling-runs-with-kolla_serial-not-with-reconfigure)).
> - **Stop a rolling run on failures:** lower `kolla_max_fail_percentage` (or `<service>_max_fail_percentage`); the
>   default 100 never stops a play early ([§1.3](#13-stop-a-rolling-run-on-failures-max_fail_percentage)).
> - **What else changed since 2024.1:** a change of `command` in `config.json` is now detected (2024.2 images), and
>   `genconfig` no longer pulls the fluentd image. The pattern itself and loop-notify still hold.

## 1. Commands

### 1.1 Compute changes in controlled batches (recommended pattern)

```bash
# 1. write the config everywhere, restart nothing
kolla-ansible genconfig -i multinode -t nova-cell
# 2. review: diff /etc/kolla/nova-compute/nova.conf on a sample of hosts
# 3. apply batch by batch (only check-containers + handlers run)
kolla-ansible deploy-containers -i multinode -t nova-cell --limit 'compute[0:9]'
kolla-ansible deploy-containers -i multinode -t nova-cell --limit 'compute[10:19]'
```

The action now comes first (`kolla-ansible <action> <options>`); see [Repository architecture
§2](../concepts/repository-architecture.md#2-from-cli-to-ansible-playbook).

- `genconfig` runs the playbooks with `kolla_action=config` (`kolla_ansible/cli/commands.py:103-115`), and `deploy-containers`
  with `kolla_action=deploy-containers` (`kolla_ansible/cli/commands.py:232-243`). Neither sets `kolla_serial`.
- `deploy-containers` runs only `check-containers.yml` and the handlers it notifies [CODE
  `roles/nova-cell/tasks/deploy-containers.yml:2`]. These restart each container with drift written by `genconfig`
  and, by loop-notify, the other containers of that role on the same host: the nova-cell check is one looped task whose
  `notify` names `Restart {{ item.key }} container` (`roles/nova-cell/tasks/check-containers.yml:2-19`), and
  ansible-core 2.17.14 saves the notifications of every item of a looped task once the task as a whole is changed
  (`lib/ansible/plugins/strategy/__init__.py:640-653`) [CODE; [Tags
  §2.4](../risk/tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code)].

  Drift is found by `compare_container`: the container is missing, its parameters differ, `kolla_set_configs --check`
  reports a change, or the systemd unit text differs (`module_utils/kolla_container_worker.py:58-65`). Through
  `kolla_set_configs --check` it sees drift in the files listed in `config.json`'s `config_files` (existence,
  content, perm, owner) [CODE kolla `docker/base/set_configs.py:170-203`, `docker/base/set_configs.py:225-247`,
  `docker/base/set_configs.py:581-584`] and, **new in 2024.2**, a `command` of `config.json` that differs from the one
  the container started with, saved in `/run_command` (`ConfigFileCommandDiffers`, kolla
  `docker/base/set_configs.py:63-64, :572-578, :597-599`). So a memcached setting change, which lives in that
  `command` (`roles/memcached/templates/memcached.json.j2:1-4`), is now applied by `deploy-containers`. This needs the
  2024.2 `kolla_set_configs` in the running container, so a 2024.2 image. A change confined to the `permissions` list
  of `config.json` is still not seen: the check path does not run `handle_permissions` (`set_configs.py:339`,
  `:597-599`); it takes effect at the next restart for another reason ([Kolla images
  §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).

  A newly rendered `optional` file whose destination is not yet in the container (e.g. nova-compute's `release`) counts
  as drift: `--check` exits 1 and the restart copies the new file (kolla `docker/base/set_configs.py:170-176`,
  `roles/nova-cell/templates/nova-compute.json.j2:52-58`). Exit 1 means "changed" for both container engines
  (Docker `module_utils/kolla_docker_worker.py:164-172`, Podman `module_utils/kolla_podman_worker.py:540-547`).
- Each batch restarts only its hosts. No bootstrap containers and no Keystone registration run: the two bootstrap
  plays of `nova.yml` act only for `deploy` and `reconfigure` (`nova.yml:53-55`, `nova.yml:89-91`), and the role
  runs `deploy-containers.yml` instead of `deploy.yml` (`roles/nova-cell/tasks/main.yml:2`). The service includes of the
  `loadbalancer` play are skipped too
  (`site.yml:324-326`).
- **Caveat:** `genconfig -t nova-cell` also renders the conductor and console config on controllers, because the
  nova-cell play targets `nova-conductor`, `nova-novncproxy`, `nova-serialproxy` and `nova-spicehtml5proxy` as well
  as `compute` (`nova.yml:125-134`). Include them in a batch too, or the drift stays pending there.
- **New in 2024.2, first run after the code update:** whatever you changed, the first check after the upgrade from
  2024.1 can report drift on containers whose `config.json` `command` changed in 2024.2 (for example the two Open vSwitch
  containers and neutron-server, [Kolla images
  §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)). Run that first
  apply as its own controlled batch sequence, or after the upgrade itself, not together with a config change. The
  2024.1 note on the nova-compute `hostnqn` file (`roles/nova-cell/tasks/config.yml:186-197`) describes the first run
  after 2023.1 and no longer applies.
- The `compute[0:9]` slice syntax is standard Ansible host-pattern slicing.

### 1.2 Rolling runs with `kolla_serial` (not with `reconfigure`)

```bash
# batches of 10 hosts per play; for Nova, deploy runs the same tasks as reconfigure
kolla-ansible deploy -i multinode -t nova -e kolla_serial=10
```

- **Changed in 2024.2:** `ANSIBLE_SERIAL` is no longer read. `ANSIBLE_SERIAL = 0` is a constant of the CLI
  (`kolla_ansible/cli/commands.py:18-20`), and `reconfigure` and `upgrade` always add `kolla_serial=0`
  (`kolla_ansible/cli/commands.py:126`, `kolla_ansible/cli/commands.py:265`). That value comes after your own `-e`
  options (`kolla_ansible/ansible.py:261-266`), and ansible-core keeps the last value of a repeated extra var
  (ansible-core 2.17.14 `lib/ansible/utils/vars.py:93-104, :183-213`), so `reconfigure -e kolla_serial=10` runs with 0
  [CODE; to be confirmed by the community]. `deploy`, `deploy-containers`, `pull`, `genconfig` and `stop` set no
  `kolla_serial`, so your `-e kolla_serial=10` reaches their plays.
- **`deploy` instead of `reconfigure`.** For Nova both run the same tasks: the nova and nova-cell `reconfigure.yml`
  only import `deploy.yml` ([Repository architecture §4.2](../concepts/repository-architecture.md#42-reconfigure-is-deploy)),
  the nova bootstrap plays act for both (`nova.yml:53-55`, `nova.yml:89-91`), and no task under `ansible/` tests
  `kolla_action == "deploy"` or `== "reconfigure"` on its own [CODE]. Swift and bifrost are the roles whose
  `reconfigure.yml` differs.
- Plays that set `serial: '{{ kolla_serial|default("0") }}'` run in batches of 10 hosts: gather-facts, common, the `loadbalancer`
  play, all nova plays and almost every service play (`gather-facts.yml:11`, `gather-facts.yml:40`, `site.yml:95`,
  `site.yml:110`, `nova.yml:140`).
- **Not batched by it:**
  - **mariadb and rabbitmq**, separate playbooks (imported at `site.yml:400` and `site.yml:468`) whose role plays have
    no
    `serial` (`mariadb.yml:3-16`, `rabbitmq.yml:3-28`). Their handlers only add hosts to restart groups, and the
    restart plays use a fixed `serial: "33%"` (`mariadb.yml:24`, `mariadb.yml:42`, `rabbitmq.yml:36`). ansible-core
    rounds the percentage down with a minimum of one host (`lib/ansible/utils/helpers.py:28-30`): with three nodes,
    one node per batch. **Since 2024.1:** outward RabbitMQ and its plays are gone; `rabbitmq.yml` has a single
    restart play.
  - **etcd (since 2024.1).** In 2023.1 its play used `kolla_serial`; in 2024.2 it has no `serial` key
    (`site.yml:470-481`). Its handlers stage the restarts instead: look up the leader, restart the non-leaders (outside
    `upgrade` and `config`, looping over the four values of `groups.etcd.index(host) % 4`), then the leader, whose
    handler is defined last (`roles/etcd/handlers/main.yml:9-17`, `roles/etcd/handlers/main.yml:40-55`,
    `roles/etcd/handlers/main.yml:57-65`). On `upgrade` a separate handler loops over `groups.etcd` for the non-leaders
    (`roles/etcd/handlers/main.yml:29-36`). Each restart waits for the client port and for `etcdctl endpoint health`
    (`roles/etcd/tasks/restart_services.yml:16-41`). [NOT AVAILABLE] How ansible-core orders, across hosts, the files
    included by one looped handler, so whether the `% 4` groups really restart one after another ([Execution flow
    §7](../concepts/deployment-execution-flow.md#7-dependencies-introduced-by-handlers)).
  - **cyborg**, whose play reads `serial` instead of `kolla_serial` and so ignores it (`site.yml:876`). **Still holds
    in 2024.2.**
  - the helper plays (group-by, prechecks), which change nothing (`site.yml:7-75`, `site.yml:77-86`).
- A `run_once` task runs once per batch of its own play: the linear strategy sends it to the first host of the current
  batch only (`lib/ansible/plugins/strategy/linear.py:178`, `lib/ansible/plugins/strategy/linear.py:204-206`). For
  `-t nova`, the API DB sync (`nova_api_bootstrap`, `roles/nova/tasks/bootstrap_service.yml:21`), `map_cell0`
  (`roles/nova/tasks/map_cell0.yml:63-64`) and the Keystone registration
  (`roles/service-ks-register/tasks/main.yml:126`) are `run_once` in plays that target only controller groups
  (nova-api, nova-scheduler, nova-super-conductor: `nova.yml:29-39`, `nova.yml:103-115`), so they repeat only if those
  groups are larger than the batch. The cell DB sync (`nova_cell_bootstrap`) is not `run_once`: it is gated on the
  first nova-conductor and runs once at any serial value (`roles/nova-cell/tasks/bootstrap_service.yml:21`). Compute
  discovery runs on the first compute of each nova-cell batch, so it repeats once per batch that contains computes
  (`roles/nova-cell/tasks/deploy.yml:19-37`, `roles/nova-cell/tasks/wait_discover_computes.yml:87-90`). With
  `kolla_serial=1` and the three `multinode` controllers (`ansible/inventory/multinode:3-7`, `nova-api` and
  `nova-conductor` are children of `nova`, `ansible/inventory/multinode:226-230`): `nova_api_bootstrap` ×3,
  `nova_cell_bootstrap` ×1, discovery once per compute
  [CODE, [Tags §2.5](../risk/tags.md#25-run_once-with-serial-code)].
- Batches apply per play: the whole fleet passes the nova-cell play before the next play starts. ansible-core 2.17.14
  loops over the plays (`lib/ansible/executor/playbook_executor.py:124`) and, inside each play, over its batches,
  restricting the inventory to one batch per run (`lib/ansible/executor/playbook_executor.py:179-188`) [CODE;
  [Execution flow §5](../concepts/deployment-execution-flow.md#5-batching-serial-and-its-interaction-with-order)].

### 1.3 Stop a rolling run on failures (`max_fail_percentage`)

```bash
# stop the run as soon as one host of a batch fails
kolla-ansible deploy -i multinode -t nova -e kolla_serial=10 -e kolla_max_fail_percentage=0
```

Since 2024.1 [CODE]:

- Every play of `site.yml`, `gather-facts.yml`, `mariadb.yml` and `rabbitmq.yml`, and the nova plays except the cell
  bootstrap and the two online-migration plays, set `max_fail_percentage` from `<service>_max_fail_percentage`, then
  `kolla_max_fail_percentage`, then 100 (e.g. `site.yml:96-99`, `gather-facts.yml:7-10`, `mariadb.yml:25-28`,
  `nova.yml:141-144`). The nova-cell plays read `nova_cell_max_fail_percentage`, the nova API plays
  `nova_max_fail_percentage` (`nova.yml:40-43`). The cell bootstrap play keeps `any_errors_fatal: true` instead
  (`nova.yml:78-79`). `kolla_max_fail_percentage` is unset by default, and `globals.yml` says that 100 is equivalent
  to not setting it (`etc/kolla/globals.yml:27-31`).
- ansible-core 2.17.14 compares the hosts failed **in the current batch** with the batch size: the play breaks when
  `failed / batch_size` is greater than the percentage (`lib/ansible/plugins/strategy/linear.py:335-347`), and the
  failed-host list is cleared at the start of each batch (`lib/ansible/executor/task_queue_manager.py:328-334`). With
  100 that never happens. A broken play stops the whole run (`lib/ansible/executor/playbook_executor.py:194-196`,
  `lib/ansible/executor/playbook_executor.py:217-218`). The value may be a string such as `"0"` or `"10%"`: it is
  converted to a number (`lib/ansible/playbook/base.py:448-453`).
- Whatever the value, a batch in which every host failed ends the run
  (`lib/ansible/executor/playbook_executor.py:202-207`). Hosts that failed in an earlier batch or play are marked
  failed again at the start of each later run of the task queue, so they drop out of the rest of the run
  (`lib/ansible/executor/task_queue_manager.py:328-330`).
- So, with the default 100 and `kolla_serial=10`, a failed compute drops out and the next batches carry on. With
  `0`, the first failed host of a batch stops the run before the next batch; hosts of the current batch that had not
  failed are marked failed too and stop where they are (`lib/ansible/plugins/strategy/linear.py:340-345`), so check
  their state before you resume.
- The restart plays of mariadb and rabbitmq read the same variables (`mariadb.yml:25-28`, `rabbitmq.yml:37-40`): with
  one node per batch, any value below 100 stops the run when that node fails.

## 2. Separate "write config" from "apply" (recommended pattern)

[CODE]

1. `kolla-ansible genconfig -t nova` writes the new `nova.conf` on all hosts. **Zero restarts**: every container restart
   handler has `when: kolla_action != "config"` (e.g. `roles/nova-cell/handlers/main.yml:89-90`,
   `roles/nova-cell/handlers/main.yml:114-115`, `roles/nova-cell/handlers/main.yml:167-168`). The handlers without
   that condition are waits, checks, `group_by` steps and bootstrap steps chained from other handlers, handlers gated
   on `kolla_action == "upgrade"` (e.g. `roles/etcd/handlers/main.yml:29-36`), plus swift's no-op `debug` handler
   (`roles/swift/handlers/main.yml:2-4`). The etcd handlers that restart outside `upgrade` carry the condition too
   (`roles/etcd/handlers/main.yml:40-65`), and so do the mariadb and rabbitmq handlers that fill the restart groups
   (`roles/mariadb/handlers/main.yml:56-73`, `roles/rabbitmq/handlers/main.yml:2-6`). **Still holds in 2024.2**, from a
   scan of every `roles/*/handlers/main.yml`.

   An untagged `genconfig` also runs the common play. **No longer holds in 2024.2:** in 2024.1 that play pulled the
   fluentd image when it was absent; its config step now only finds and templates files
   (`roles/common/tasks/config.yml:42-91`), so `genconfig` pulls no image.
2. `kolla-ansible deploy-containers -t nova --limit compute001` restarts only compute001's nova containers. Drift is
   detected by `kolla_set_configs --check` inside `compare_container` (`module_utils/kolla_container_worker.py:20`,
   `module_utils/kolla_container_worker.py:58-65`). On compute001, with the default `nova_compute_virt_type: "kvm"`
   (`group_vars/all.yml:1237`, `group_vars/all.yml:946`), its tasks make 4
   remote module invocations (`setup` and 3 `compare_container`: nova-libvirt, nova-ssh, nova-compute) plus the
   delegated fact loop (`gather-facts.yml:19-25`, `gather-facts.yml:49-61`;
   `roles/nova-cell/tasks/check-containers.yml:2-19`). **Still holds in 2024.2:** roles have no `meta` dependency and
   common runs only in its own play, tagged `common` (`site.yml:88-103`) ([Compute scaling
   §2](../concepts/compute-scaling-and-performance.md#2-work-per-compute-host-read-from-the-task-files)). No
   bootstrap, no Keystone registration and no haproxy work run (`roles/nova-cell/tasks/deploy-containers.yml:2`,
   `nova.yml:53-55`, `site.yml:324-326`).
3. Repeat per batch. Controllers (API, scheduler, conductor) are applied with their own `--limit` batch.

Caveats:

- **HAProxy frontends are not applied by this pattern.** `genconfig` also re-renders
  `/etc/kolla/haproxy/services.d/` (the loadbalancer block runs for `config`, `site.yml:324-326`), while every
  loadbalancer
  handler is skipped under `config` (`roles/loadbalancer/handlers/main.yml:17`), and `deploy-containers` runs no
  haproxy work. A frontend change written this way reaches HAProxy only through `reconfigure -t haproxy` or a run
  without tags [CODE]; copy `services.d` before `genconfig` if you want to diff it.
- Between steps 1 and 3, **any other Kolla run that reaches the nova-cell check on those hosts applies the pending
  drift**: an untagged run, `-t nova` or `-t nova-cell` (the tags of the nova-cell
  play, `nova.yml:135-139`). Unrelated tags do not do it through common: common runs only for an untagged run or
  `-t common` (`site.yml:100-101`).
- **Changed in 2024.2:** drift in `config.json`'s `command` (e.g. memcached's `-m`/`-c`, whose `config_files` is
  empty, `roles/memcached/templates/memcached.json.j2:1-4`) is now detected by step 2 with 2024.2 images
  (`ConfigFileCommandDiffers`, kolla `docker/base/set_configs.py:572-578`). Drift confined to the `permissions` list
  is still never detected: `kolla_set_configs --check` does not compare it ([Kolla images
  §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)), and the template
  task is already unchanged. It takes effect only at the next restart for another reason.
- Containers that start again for any other reason (a container engine restart, a reboot) also pick up the new
  config, because `COPY_ALWAYS` copies the files and rewrites `/run_command` at container start (kolla
  `docker/base/set_configs.py:307-321`, `docker/base/set_configs.py:551-557`). Keep the window short.

## Related

- [Execution flow §4](../concepts/deployment-execution-flow.md#4-action-matrix-what-each-kolla_action-does) — the action
  matrix: what `genconfig` and `deploy-containers` run and skip
- [Execution flow §5](../concepts/deployment-execution-flow.md#5-batching-serial-and-its-interaction-with-order) —
  batching with `serial`, and `max_fail_percentage`: a batch runs the complete play before the next batch starts
- [Execution flow §7](../concepts/deployment-execution-flow.md#7-dependencies-introduced-by-handlers) — the staged
  etcd handlers
- [Tags §2.5](../risk/tags.md#25-run_once-with-serial-code) — what `run_once` tasks repeat when `serial` is set
- [Kolla images §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes) — what
  `kolla_set_configs --check` compares and what it never compares
- [Predict and inspect a run](predict-a-run.md) — the `kolla_set_configs --check` command, to see what will restart
  after `genconfig`
- [Reconfigure Nova](reconfigure-nova.md) — what `reconfigure -t nova` runs and restarts
- [R1](../risk/risk-register.md#r1) — the risk whose precautions name this pattern and batching
