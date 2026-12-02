---
title: Pre-execution checklist
description: In 2024.2, the eight checks to make before every production run of kolla-ansible, and what to add on the first 2024.2 run after 2024.1.
tags: [genconfig, kolla-set-configs, loop-notify, serial, max-fail-percentage, pull, limit, mariadb-backup, prechecks, quorum-queues, systemd, risk]
remember:
  - "Before every production run: know the diff, the restart set and the batch size; pull first; health gates and workload gates; scope; rollback material."
  - "Run <code>kolla-ansible genconfig</code> with the same tags and <code>--limit</code>: it writes config and restarts no container, but an untagged or <code>-t common</code> run can pull the fluentd image. Then diff <code>/etc/kolla/&lt;service&gt;/</code> against the previous version. <span class=\"ev ev-code\">CODE</span>"
  - "Loop-notify: if one container of a role changes on a host, every container of that role on that host restarts. <span class=\"ev ev-code\">CODE</span>"
  - "In 2024.2 <code>reconfigure</code>/<code>upgrade</code> always run with <code>kolla_serial=0</code>; <code>deploy -e kolla_serial=N</code> batches; mariadb and rabbitmq restart with a fixed <code>serial: \"33%\"</code>, etcd has no <code>serial</code>, and with the default <code>max_fail_percentage</code> of 100 a failed host only drops out, unless every host of a batch fails: then the playbook stops. <span class=\"ev ev-code\">CODE</span>"
  - "First 2024.2 run after 2024.1: the ProxySQL default, new Open vSwitch and fluentd <code>config.json</code> files, HAProxy's run script and the neutron-server command restart containers; a <code>deploy</code> or <code>reconfigure</code> moves every service that <code>kolla-ansible upgrade</code> has not reached to its 2024.2 image. Decide on ProxySQL, run untagged <code>prechecks</code> and upgrade first. <span class=\"ev ev-code\">CODE</span>"
impact: [writes-config, critical]
scenarios:
  - title: "Live migrations still running on the target hosts"
    situation: "You are about to run a <code>reconfigure</code> on a batch of 10 computes in a cloud with 40 computes. Just before starting, <code>openstack server list --all-projects --status MIGRATING</code> shows two live migrations in flight on hosts of your batch. Your colleague says the run will not take long and suggests starting anyway."
    ask: "What would you do?"
    choices:
      - text: "Start the run now on the whole batch: the migrations will finish on their own during the run."
        verdict: "avoid"
        why: "This breaks the workload gate of step 6: no live migrations, resizes, image uploads or volume migrations in flight on the targeted hosts."
      - text: "Start the run now, but without <code>--limit</code>, so that the whole cloud is done in one pass."
        verdict: "avoid"
        why: "It still targets the hosts with migrations in flight (step 6), and step 7 says the opposite: prefer <code>--limit</code> and the narrowest tag."
      - text: "Wait until <code>openstack server list --all-projects --host &lt;host&gt; --status MIGRATING</code> (and the same with <code>RESIZE</code> and <code>VERIFY_RESIZE</code>) and the volume and image checks of step 6 show nothing in flight on the targeted hosts, check the health gates, then run on the batch with <code>--limit</code>."
        verdict: "best"
        why: "This is steps 5 to 7 of the checklist: no live migrations, resizes, image uploads or volume migrations in flight on the targeted hosts; health gates (Galera, RabbitMQ, compute services and network agents, HAProxy backends) before the run and after each batch; prefer <code>--limit</code> and the narrowest tag."
    see: "1-the-checklist"
  - title: "Free disk space before an upgrade"
    situation: "You have pulled the new images with <code>kolla-ansible pull</code> before tonight's <code>upgrade</code>, and some hosts are short of disk space. Your colleague suggests running <code>kolla-ansible prune-images</code> now to free space, then starting the upgrade."
    ask: "What would you do?"
    choices:
      - text: "Keep the previous images, but skip the MariaDB backup: the old images are enough to go back."
        verdict: "risky"
        why: "Keeping the previous image tags is right, but step 8 lists more rollback material: the previous <code>/etc/kolla/config</code>, <code>globals.yml</code>, <code>passwords.yml</code> and inventory under git, and a MariaDB backup (<code>kolla-ansible mariadb-backup</code>, which needs <code>enable_mariabackup: \"yes\"</code> applied beforehand)."
      - text: "Keep the previous image tags until you are done, and gather all the rollback material before the run: config, <code>globals.yml</code>, <code>passwords.yml</code> and inventory under git, plus a MariaDB backup with <code>kolla-ansible mariadb-backup</code>, checking that a backup file was produced."
        verdict: "best"
        why: "Step 8, rollback material: previous image tags still present locally (do not <code>prune-images</code> before you are done), the previous configuration and inventory under git, and a MariaDB backup. <code>mariadb_backup</code> does nothing unless <code>enable_mariabackup</code> is <code>\"yes\"</code> (default <code>\"no\"</code>) <span class=\"ev ev-code\">CODE</span>."
      - text: "Run <code>kolla-ansible prune-images</code> now, then start the upgrade."
        verdict: "avoid"
        why: "Step 8 says it directly: do not <code>prune-images</code> before you are done. It prunes Kolla images by their <code>kolla_version</code> label; which ones it removes depends on the prune defaults of Docker or Podman <span class=\"ev ev-na\">NOT AVAILABLE</span>."
    see: "1-the-checklist"
  - title: "Prechecks fail on the first 2024.2 run"
    situation: "You moved the deployment host to Kolla-Ansible 2024.2. Your cloud has three <code>cinder-volume</code> hosts and no <code>cinder_cluster_name</code>. <code>kolla-ansible prechecks -i multinode</code> fails on \"Check if cinder_cluster_name is configured for HA configurations\". A colleague proposes to run the tagged prechecks of the other services and go on."
    ask: "What would you do?"
    choices:
      - text: "Use a tagged run that skips cinder: it passes, so the platform is ready."
        verdict: "avoid"
        why: "A tagged run skips the checks it does not select; the cinder condition is still there and the next untagged run fails on it again <span class=\"ev ev-code\">CODE</span>."
      - text: "Decide before any other run: either set <code>cinder_cluster_name</code>, knowing it adds <code>cluster =</code> to the <code>cinder.conf</code> of every cinder-volume and restarts them, or set <code>cinder_cluster_skip_precheck: true</code> deliberately, and record the choice."
        verdict: "best"
        why: "The precheck is new in 2024.2 and fails with more than one <code>cinder-volume</code> host and an empty cluster name unless skipped <span class=\"ev ev-code\">CODE</span>. What Cinder does with existing volumes when a cluster name is set later is <span class=\"ev ev-na\">NOT AVAILABLE</span>, so it is a decision, not a formality."
      - text: "Set a cluster name in the same <code>reconfigure</code> as the upgrade, without telling anyone."
        verdict: "risky"
        why: "It mixes a behaviour change of Cinder with the upgrade, and <code>reconfigure</code> restarts every cinder-volume at once in 2024.2 (F18)."
    see: "2-first-20242-run-on-a-cloud-deployed-by-20241"
quiz:
  - q: "What should you run before <code>upgrade</code> or <code>deploy</code>, so that restart windows do not include downloads?"
    options: ["<code>kolla-ansible pull</code>, with the same tags", "<code>kolla-ansible prechecks</code>", "Nothing: there is no way to avoid downloads during restarts"]
    answer: 0
    explain: "Step 4 of the checklist: pull first."
    see: "1-the-checklist"
  - q: "Do <code>mariadb</code> and <code>rabbitmq</code> follow <code>-e kolla_serial=N</code> on <code>deploy</code>?"
    options: ["Yes, like every other role", "No, they ignore it"]
    answer: 1
    explain: "Their role plays have no <code>serial</code>, and their restart plays use a fixed <code>serial: \"33%\"</code> (step 3). In 2024.2 the etcd play has no <code>serial</code> either."
    see: "1-the-checklist"
  - q: "What does <code>-t common</code> do in 2024.2?"
    options: ["Nothing: it is a no-op", "It runs the common role (fluentd, kolla-toolbox, cron) in its own play"]
    answer: 1
    explain: "As in 2024.1, <code>common</code> is its own play, tagged <code>common</code>, and service tags do not run it (step 7). Since 2024.1, its config step can pull the fluentd image."
    see: "1-the-checklist"
  - q: "Your 2024.1 cloud never set <code>enable_proxysql</code>. What does the first 2024.2 <code>deploy</code> do to database access?"
    options: ["Nothing: the 2024.1 setting is kept", "It deploys ProxySQL on the loadbalancer hosts and removes the HAProxy database frontend, because the default is now yes"]
    answer: 1
    explain: "<code>enable_proxysql</code> defaults to <code>yes</code> in 2024.2; the run deploys ProxySQL, removes <code>services.d/mariadb.cfg</code> and leaves the old clustercheck containers running (R33) <span class=\"ev ev-code\">CODE</span>."
    see: "2-first-20242-run-on-a-cloud-deployed-by-20241"
---

# Pre-execution checklist

What to check before running `kolla-ansible` against a production cloud, read in Kolla-Ansible `2024.2-eol`. The
checklist of [§1](#1-the-checklist) applies to every production run;
[§2](#2-first-20242-run-on-a-cloud-deployed-by-20241)
adds what the first 2024.2 run on a cloud deployed by 2024.1 needs.

> [!NOTE]
> **Key answers**
>
> - **Before every production run:** the pre-execution checklist. Know the diff, the restart set and the batch size;
>   pull first; health gates and workload gates; scope; rollback material (steps 1 to 8 of [§1](#1-the-checklist)).
> - **First 2024.2 run after 2024.1:** the ProxySQL default, the new Open vSwitch and fluentd `config.json`, HAProxy's
>   run script, the neutron-server command and a few role changes restart containers whose operator config did not
>   change; a `deploy` or `reconfigure` moves every service that `kolla-ansible upgrade` has not reached to its 2024.2
>   image. Decide on ProxySQL, run untagged `prechecks`, upgrade first, take a full backup after it, and batch with
>   `--limit` or `deploy -e kolla_serial=N` [CODE] ([§2](#2-first-20242-run-on-a-cloud-deployed-by-20241)).

## 1. The checklist

1. **Know the diff before you run.**
   - Run `kolla-ansible genconfig` with the same tags and `--limit`. This writes config but does not restart any
     container: every container restart handler has `when: kolla_action != "config"`, and the handlers without that
     guard are no-ops, steps chained to guarded handlers, or bootstrap, check-containers or upgrade steps that
     genconfig never notifies (`kolla_ansible/cli/commands.py:103-115`; e.g. `roles/nova-cell/handlers/main.yml:89-90, :114-115,
     :167-168`; `roles/swift/handlers/main.yml:2-4`; [Execution
     flow §4](../concepts/deployment-execution-flow.md#4-action-matrix-what-each-kolla_action-does)).
   - **Since 2024.1:** when the common play runs (no tag, or `-t common`), `genconfig` runs `kolla_container`
     `ensure_image` on the fluentd image, which pulls it when that tag is not on the host
     (`roles/common/tasks/config.yml:42-51`; `module_utils/kolla_docker_worker.py:501-503`). Pull first (step 4) or
     expect `genconfig` to need the registry.
   - `genconfig` also re-renders `/etc/kolla/haproxy/services.d/` for the tagged services (`site.yml:324-326`,
     `roles/haproxy-config/tasks/main.yml:2-23`), while every loadbalancer handler is skipped under `config`
     (`roles/loadbalancer/handlers/main.yml:16-17`). A later `-t <svc>` reconfigure then finds the file unchanged and
     does not restart HAProxy: a frontend change written by `genconfig` reaches HAProxy only through `-t haproxy
     reconfigure` or an untagged run, and that restart is staged, backups first and the VIP holder last
     (`roles/loadbalancer/handlers/main.yml:9-34`). Copy `services.d` before `genconfig` to diff it.
   - Then diff `/etc/kolla/<service>/` against the previous version. Keep `/etc/kolla` under version control on
     every host, or snapshot it before the run.
   - On each container, `docker exec -u root <c> /usr/local/bin/kolla_set_configs --check` (Podman: `podman exec -u
     root`) tells you whether its config files *will* make it restart (exit 1 = a listed file differs or is missing
     from the container, a new `optional` file included, a required source is missing or `config.json` is invalid;
     exit 2 = unexpected error, such as a `config.json` that cannot be opened, which fails the check task on that host
     instead of restarting, when the comparison reaches the config check: it is skipped when the container is missing or
     its parameters already differ, `module_utils/kolla_container_worker.py:58-65`; with Podman, 137 fails the task
     too, where Docker treats it as drift). The check does not
     see a changed image, volume or systemd unit, which restart the container as well
     (`module_utils/kolla_container_worker.py:58-65`). See [Predict and inspect a run](predict-a-run.md) and [Kolla
     images §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes).
2. **Know the restart set.** Remember loop-notify: if one container of a role changes on a host, every container of that
   role on that host restarts ([Tags
   §2.4](../risk/tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code)).
3. **Know the batch size.**
   - **New in 2024.2:** `reconfigure`/`upgrade` always run with `kolla_serial=0`, after your `-e`
     (`kolla_ansible/cli/commands.py:18-20, :118-130, :257-269`; [F18](../reference/findings.md#f18)); batch them with
     `--limit`. `-e kolla_serial=N` covers `deploy` and the other commands (the plays read
     `serial: '{{ kolla_serial|default("0") }}'`, e.g. `site.yml:95`).
   - mariadb and rabbitmq ignore it: their role plays have no `serial` and their restart plays use a fixed
     `serial: "33%"` (`mariadb.yml:24, :42`; `rabbitmq.yml:36`).
   - **Since 2024.1:** the etcd play has no `serial` any more (`site.yml:470-481`); its handlers stage the
     restarts themselves ([Controlled batches §1.2](controlled-batches.md#12-rolling-runs-with-kolla_serial-not-with-reconfigure)).
   - cyborg uses the wrong variable (`serial: '{{ serial|default("0") }}'`, `site.yml:876`).
   - **Since 2024.1:** every play sets `max_fail_percentage`, from `<service>_max_fail_percentage`, then
     `kolla_max_fail_percentage`, then 100 (e.g. `site.yml:96-99`). With 100 a failed host only drops out and the next
     batches run, unless every host of a batch fails: ansible-core then stops the playbook (ansible-core 2.17.14
     `lib/ansible/executor/playbook_executor.py:202-206`), so with `deploy -e kolla_serial=1`, or in the 33% restart plays of
     a three-node mariadb or rabbitmq, one failed host ends the run. To stop a rolling run at the first bad batch, set
     `kolla_max_fail_percentage` lower ([Controlled
     batches §1.3](controlled-batches.md#13-stop-a-rolling-run-on-failures-max_fail_percentage)).
4. **Pull first.** `kolla-ansible pull` (with the same tags, `kolla_ansible/cli/commands.py:162-173`) before `upgrade`/`deploy`,
   so that restart windows do not include downloads.
5. **Health gates.** Before the run, check:
   - Galera: `wsrep_cluster_size`, `wsrep_local_state_comment=Synced`;
   - RabbitMQ: cluster status, no partitions;
   - `openstack compute service list` and `openstack network agent list` all up;
   - HAProxy backends all UP.

   Repeat after each batch.
6. **Workload gates.** No live migrations, resizes, image uploads or volume migrations in flight on the targeted
   hosts. `--status` takes one exact status, so run one command per status, for example `openstack server list
   --all-projects --host <host> --status MIGRATING`, then `RESIZE` and `VERIFY_RESIZE`; `openstack volume list
   --all-projects --status <status>` for each in-progress volume status; `openstack image list --status <status>` for
   uploads. Do not write `MIGRATING|RESIZE` or `*ing`: the shell reads them as a pipe and a file pattern. This gate is
   operator practice, not something the Kolla code checks.
7. **Scope.**
   - Prefer `--limit` and the narrowest tag.
   - Add `--skip-tags haproxy` when the frontends are not meant to change: every task of the loadbalancer play
     inherits its play tags `haproxy`, `keepalived` and `loadbalancer` (`site.yml:115-118`; [Tags
     §4](../risk/tags.md#4-practical-consequences)).
   - `-t common` runs the common role (fluentd, kolla-toolbox, cron) in its own play, as in 2024.1. Service tags do
     not run common: no 2024.2 role has a `meta` dependency on it (`site.yml:88-103`, `roles/common/tasks/main.yml:2`).
8. **Rollback material.**
   - Previous `/etc/kolla/config`, `globals.yml`, `passwords.yml` and inventory under git.
   - Previous image tags still present locally: do not run `prune-images` before you are done. It runs
     `docker_prune` (or `podman image prune`) filtered on the `kolla_version` label
     (`roles/prune-images/tasks/prune_images.yml:2-16`); [NOT AVAILABLE] which images that removes, dangling only or
     tagged ones too: it depends on the prune defaults of Docker or Podman.
   - A MariaDB backup (`kolla-ansible mariadb-backup`, `kolla_ansible/cli/commands.py:416-446`). It works only with
     `enable_mariabackup: "yes"` set and applied to mariadb beforehand: the playbook applies the role only when that
     flag is true (`mariadb_backup.yml:8-11`), the default is `"no"` (`group_vars/all.yml:923`), and the mariabackup
     config is rendered only with it (`roles/mariadb/tasks/config.yml:14-58`). Otherwise the command skips silently:
     check that a backup file was produced.

## 2. First 2024.2 run on a cloud deployed by 2024.1

On the first `deploy`, `reconfigure`, `deploy-containers` or `upgrade` that the 2024.2 code runs, several template and
default changes restart containers even when the operator changed nothing, and the image tag changes for every service
not yet upgraded. Add these checks to §1 [CODE]:

1. **Decide on ProxySQL before the run** ([R33](../risk/risk-register.md#r33)). `enable_proxysql` now defaults to
   `"yes"` (`group_vars/all.yml:958`), so a cloud that relied on the 2024.1 default gets a `proxysql` container on the
   loadbalancer hosts, loses the HAProxy database frontend (HAProxy restarts), and every service's database connection
   goes through ProxySQL. No 2024.2 task removes the `mariadb_clustercheck` containers, which keep running unmanaged.
   Set `enable_proxysql` explicitly in `globals.yml` either way ([MariaDB](../components/mariadb.md)).
2. **Expect Open vSwitch and fluentd to restart on every host** ([R32](../risk/risk-register.md#r32),
   [F19](../reference/findings.md#f19)). Both Open vSwitch containers get a new command, `ovs_wrapper …`
   (`roles/openvswitch/templates/openvswitch-db-server.json.j2:2`,
   `roles/openvswitch/templates/openvswitch-vswitchd.json.j2:2`), and fluentd a renamed configuration file
   (`roles/common/templates/fluentd.json.j2:2-7`): the `config.json` tasks report a change and notify the restart
   handlers on every network node, compute and `common` host. With `reconfigure` all hosts of the play restart at once
   ([F18](../reference/findings.md#f18)); batch with `deploy -e kolla_serial=N` or `--limit`.
3. **Expect a few more restarts** [CODE]: HAProxy on every loadbalancer host (its run script now `exec`s HAProxy,
   `roles/loadbalancer/templates/haproxy/haproxy_run.sh.j2:38`); `neutron_server` (its command spacing changed,
   `roles/neutron/templates/neutron-server.json.j2:2`); every Heat container (`[volumes] backups_enabled`,
   `roles/heat/templates/heat.conf.j2:120-121`); `cinder_backup`, recreated with `ipc_mode: host`
   (`roles/cinder/defaults/main.yml:52`). With several bridges in `neutron_bridge_name`, `ml2_conf.ini` changes too
   ([Reconfigure Neutron](reconfigure-neutron.md)).
4. **Upgrade every service before any `deploy` or `reconfigure`.** `openstack_release` defaults to `2024.2`
   (`group_vars/all.yml:798-800`) and every image tag follows it (e.g. `roles/keystone/defaults/main.yml:96-100`). The
   check task compares the image (`module_utils/kolla_container_worker.py:75`), and the restart handler recreates a
   container whose image differs, pulling the image first when it is absent
   (`module_utils/kolla_docker_worker.py:353-361`). So a `deploy` or `reconfigure` moves every service that
   `kolla-ansible upgrade` has not yet reached (all of them before the upgrade, the services outside the tags after
   `upgrade -t <svc>`) to its 2024.2 image through the deploy path, without the role's upgrade tasks (e.g. keystone's
   database upgrade handlers, `roles/keystone/tasks/upgrade.yml:23-31`). `kolla_set_configs --check` does not show
   it. Run `kolla-ansible upgrade` for those services first.
5. **Take a full MariaDB backup after the upgrade.** The 2024.2 backup scripts keep full backups in `full-<date>`
   directories and record the last one in `last_full_file`; an incremental backup fails while no such full backup
   exists ([Database operations](database-operations.md)).
6. **Run untagged `prechecks`.** The `prechecks` role is an untagged play (`site.yml:77-86`); it now also fails on a
   multi-host `cinder-volume` without `cinder_cluster_name` (`roles/cinder/tasks/precheck.yml:71-93`) and, as since
   2024.1, when the two RabbitMQ queue options are equal (`roles/prechecks/tasks/service_checks.yml:67-72`).

A cloud still on 2023.1 must first move to 2024.1: 2024.2 upgrades from `openstack_previous_release_name: "2024.1"`
(`group_vars/all.yml:807`). The 2024.1 first-run causes (unit text [F16](../reference/findings.md#f16), `hostnqn`,
quorum queues [F17](../reference/findings.md#f17)) are described in the 2024.1 study.

[NOT AVAILABLE] The effect of these restarts on running VMs and volumes: the sources do not establish it. How to see
each cause before the run: [Predict and inspect a run
§2](predict-a-run.md#2-the-first-20242-run-on-a-cloud-deployed-by-20241).

## Related

- [Risk register](../risk/risk-register.md) — the risks, each with its precautions
- [Predict and inspect a run](predict-a-run.md) — the commands of step 1, with the exit codes of the check
- [Write config first, apply in controlled batches](controlled-batches.md) — `genconfig`, then
  `deploy-containers --limit` batch by batch, and `max_fail_percentage`
- [Tags §2.4](../risk/tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code) — loop-notify,
  the mechanism of step 2
- [Execution flow §5](../concepts/deployment-execution-flow.md#5-batching-serial-and-its-interaction-with-order) —
  batching with `serial`, and the plays that are not batched (step 3)
- [Update container images](update-container-images.md) — `pull` before `upgrade` (step 4)
- [Database operations](database-operations.md) — the `mariadb-backup` command of step 8
- [Technical findings F18, F19](../reference/findings.md#f18) — no batching of `reconfigure`/`upgrade` and the command
  check behind §2
- [Risk register R32, R33](../risk/risk-register.md#r32) — the Open vSwitch/fluentd restarts and the ProxySQL default
