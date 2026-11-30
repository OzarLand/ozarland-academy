---
title: Pre-execution checklist
description: In 2026.1, the eight checks to make before every production run of kolla-ansible, and what to add on the first 2026.1 run on a cloud deployed by 2025.1.
tags: [genconfig, kolla-set-configs, serial, max-fail-percentage, pull, limit, mariadb-backup, prechecks, kolla-toolbox, timezone, risk]
remember:
  - "Before every production run: know the diff, the restart set and the batch size; pull first; health gates and workload gates; scope; rollback material."
  - "Run <code>kolla-ansible genconfig</code> with the same tags and <code>--limit</code>: it writes config and, apart from three narrow cases, restarts no container. Then diff <code>/etc/kolla/&lt;service&gt;/</code> against the previous version. <span class=\"ev ev-code\">CODE</span>"
  - "Since 2025.1: only the containers that drifted restart, and a service tag no longer restarts HAProxy. <span class=\"ev ev-code\">CODE</span>"
  - "Since 2025.1: <code>reconfigure</code> and <code>upgrade</code> always run every host at once (<code>kolla_serial=0</code>); batch with <code>deploy -e kolla_serial=N</code> or <code>--limit</code>. mariadb and rabbitmq restart with a fixed <code>serial: \"33%\"</code>, etcd has no <code>serial</code>, and with the default <code>max_fail_percentage</code> of 100 a failed host only drops out, unless every host of a batch fails. <span class=\"ev ev-code\">CODE</span>"
  - "First 2026.1 run on a cloud deployed by 2025.1: run untagged <code>prechecks</code> (they now refuse the default registry and EL9 hosts), update <code>kolla_toolbox</code> first, expect recreations on Debian and Ubuntu hosts for the removed <code>/etc/timezone</code> volume, and upgrade every service before any <code>deploy</code> or <code>reconfigure</code>, which would otherwise move it to its 2026.1 image. <span class=\"ev ev-code\">CODE</span>"
impact: [writes-config]
scenarios:
  - title: "Live migrations still running on the target hosts"
    situation: "You are about to run a <code>deploy -e kolla_serial=10</code> on a batch of 10 computes in a cloud with 40 computes. Just before starting, <code>openstack server list --all-projects --status MIGRATING</code> shows two live migrations in flight on hosts of your batch. Your colleague says the run will not take long and suggests starting anyway."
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
        why: "Keeping the previous image tags is right, but step 8 lists more rollback material: the previous <code>/etc/kolla/config</code>, <code>globals.yml</code>, <code>passwords.yml</code> and inventory under git, and a MariaDB backup (<code>kolla-ansible mariadb-backup</code>, which needs <code>enable_mariabackup: true</code> applied beforehand)."
      - text: "Keep the previous image tags until you are done, and gather all the rollback material before the run: config, <code>globals.yml</code>, <code>passwords.yml</code> and inventory under git, plus a MariaDB backup with <code>kolla-ansible mariadb-backup</code>, checking that a backup file was produced."
        verdict: "best"
        why: "Step 8, rollback material: previous image tags still present locally (do not <code>prune-images</code> before you are done), the previous configuration and inventory under git, and a MariaDB backup. <code>mariadb-backup</code> does nothing unless <code>enable_mariabackup</code> is true (default <code>false</code>) <span class=\"ev ev-code\">CODE</span>."
      - text: "Run <code>kolla-ansible prune-images</code> now, then start the upgrade."
        verdict: "avoid"
        why: "Step 8 says it directly: do not <code>prune-images</code> before you are done. It prunes Kolla images by their <code>kolla_version</code> label; which ones it removes depends on the prune defaults of Docker or Podman <span class=\"ev ev-na\">NOT AVAILABLE</span>."
    see: "1-the-checklist"
  - title: "Prechecks fail on the first 2026.1 run"
    situation: "You moved the deployment host to Kolla-Ansible 2026.1. Your 2025.1 cloud has always pulled its images from the defaults, <code>quay.io/openstack.kolla</code>. <code>kolla-ansible prechecks -i multinode</code> fails on the registry check, with a message that says those images are meant for testing. A colleague proposes to skip <code>prechecks</code> this time, since <code>upgrade</code> does not run that check, and to go ahead."
    ask: "What would you do?"
    choices:
      - text: "Skip <code>prechecks</code> and run the upgrade: the check is new and the images worked in 2025.1."
        verdict: "avoid"
        why: "Skipping <code>prechecks</code> also skips the other checks that changed in 2026.1, such as the host OS list, which no longer accepts EL9 hosts, and the RabbitMQ queue checks <span class=\"ev ev-code\">CODE</span>."
      - text: "Decide where the images come from: point <code>docker_registry</code> and <code>docker_namespace</code> at your own registry or mirror, or accept the test images explicitly with <code>--use-test-images</code>; then run untagged <code>prechecks</code> again until they pass."
        verdict: "best"
        why: "The registry check fails with the default <code>quay.io</code> and <code>openstack.kolla</code> unless <code>--use-test-images</code> is given; <code>deploy</code> and <code>upgrade</code> do not run it ([F26](../reference/findings.md#f26)). The fix is a decision, and the untagged run keeps every other precheck <span class=\"ev ev-code\">CODE</span>."
      - text: "Run <code>prechecks -t rabbitmq</code> instead, so that only the checks that matter for the upgrade run."
        verdict: "avoid"
        why: "The <code>prechecks</code> role is an untagged play: a tagged run skips the host and registry checks <span class=\"ev ev-code\">CODE</span>."
    see: "2-first-20261-run-on-a-cloud-deployed-by-20251"
quiz:
  - q: "What should you run before <code>upgrade</code> or <code>deploy</code>, so that restart windows do not include downloads?"
    options: ["<code>kolla-ansible pull</code>, with the same tags", "<code>kolla-ansible prechecks</code>", "Nothing: there is no way to avoid downloads during restarts"]
    answer: 0
    explain: "Step 4 of the checklist: pull first."
    see: "1-the-checklist"
  - q: "Can you batch a <code>reconfigure</code> with <code>-e kolla_serial=5</code> in 2026.1?"
    options: ["Yes, like every other command", "No: <code>reconfigure</code> always passes <code>kolla_serial=0</code> after your <code>-e</code>; use <code>deploy -e kolla_serial=5</code> or <code>--limit</code>"]
    answer: 1
    explain: "Step 3: since 2025.1 the CLI adds <code>kolla_serial=0</code> for <code>reconfigure</code> and <code>upgrade</code>, after the user's extra vars <span class=\"ev ev-code\">CODE</span>."
    see: "1-the-checklist"
  - q: "Do <code>mariadb</code> and <code>rabbitmq</code> follow <code>kolla_serial</code>?"
    options: ["Yes, like every other role", "No, they ignore it"]
    answer: 1
    explain: "Their role plays have no <code>serial</code>, and their restart plays use a fixed <code>serial: \"33%\"</code> (step 3). The etcd play has no <code>serial</code> either."
    see: "1-the-checklist"
  - q: "On Ubuntu hosts with Docker, after <code>genconfig</code> on 2026.1, <code>kolla_set_configs --check</code> exits 0 in <code>memcached</code>, which a 2025.1 run created. Can the next <code>reconfigure</code> still recreate it?"
    options: ["No: 0 means the container will not change", "Yes: its volume list still holds the <code>/etc/timezone</code> mount that 2026.1 no longer renders, and the volumes are compared"]
    answer: 1
    explain: "The check step also compares the volumes; 2026.1 dropped the <code>/etc/timezone</code> volume on Debian-family hosts, so the container differs and is recreated <span class=\"ev ev-code\">CODE</span>."
    see: "2-first-20261-run-on-a-cloud-deployed-by-20251"
---

# Pre-execution checklist

What to check before running `kolla-ansible` against a production cloud, read in Kolla-Ansible `22.2.0`. The
checklist of [§1](#1-the-checklist) applies to every production run;
[§2](#2-first-20261-run-on-a-cloud-deployed-by-20251) adds what the first 2026.1 run on a cloud deployed by 2025.1
needs.

> [!NOTE]
> **Key answers**
>
> - **Before every production run:** the pre-execution checklist. Know the diff, the restart set and the batch size;
>   pull first; health gates and workload gates; scope; rollback material (steps 1 to 8 of [§1](#1-the-checklist)).
> - **Since 2025.1:** only drifted containers restart; a service tag no longer restarts HAProxy; `reconfigure` and
>   `upgrade` cannot be batched with `kolla_serial` ([F19](../reference/findings.md#f19)) [CODE].
> - **Changed in 2026.1:** `genconfig` can restart three kinds of containers ([F24](../reference/findings.md#f24));
>   `kolla-ansible check` in 22.2.0 does not report unhealthy containers ([F25](../reference/findings.md#f25));
>   `-t common` no longer reaches cron and fluentd ([F2](../reference/findings.md#f2)) [CODE].
> - **First 2026.1 run on a cloud deployed by 2025.1:** run untagged `prechecks`, which now fail on the default
>   registry and on EL9 hosts; update `kolla_toolbox` before anything else; expect recreations on Debian and Ubuntu
>   hosts and config restarts with no operator change; upgrade every service before any `deploy` or `reconfigure`
>   [CODE] ([§2](#2-first-20261-run-on-a-cloud-deployed-by-20251)).

## 1. The checklist

1. **Know the diff before you run.**
   - Run `kolla-ansible genconfig` with the same tags and `--limit`. **Since 2025.1:** this writes config and, apart
     from a few narrow cases, restarts no container: the config tasks no longer notify the restart handlers, which come
     from the shared check step that `genconfig` does not run (`kolla_ansible/cli/commands.py:128-140`; [Execution
     flow §4](../concepts/deployment-execution-flow.md#4-action-matrix-what-each-kolla_action-does)). **Changed in
     2026.1:** the config tasks that still notify can restart `cinder_volume` (with Huawei XML files),
     `neutron_ovn_vpn_agent` (when its ini file changes) and `prometheus_node_exporter` with `prometheus_cadvisor`
     (when either `config.json` changes); the Placement case of 2025.1 is gone ([F24](../reference/findings.md#f24)).
   - `genconfig` also re-renders `/etc/kolla/haproxy/services.d/` for the tagged services (`site.yml:159-168`,
     `roles/haproxy-config/tasks/main.yml:2-21`), while the loadbalancer check step is skipped under `config`
     (`site.yml:380-386`). In 2026.1 a frontend change reaches HAProxy only through `-t haproxy reconfigure` or an
     untagged run, and that restart is staged, backups first and the VIP holder last
     (`roles/loadbalancer/handlers/main.yml:9-34`). Copy `services.d` before `genconfig` to diff it.
   - Then diff `/etc/kolla/<service>/` against the previous version. Keep `/etc/kolla` under version control on
     every host, or snapshot it before the run.
   - On each container, `docker exec -u root <c> /usr/local/bin/kolla_set_configs --check` (Podman: `podman exec -u
     root`) tells you whether its configuration *will* make it restart (exit 1 = the command of `config.json` differs
     from the running one, a recorded file is no longer listed (both since 2025.1), a listed file differs or is missing
     from the container, a new `optional` file included, a required source is missing or `config.json` is invalid;
     exit 2 = unexpected error, such as a `config.json` that cannot be opened, which fails the check task on that host
     instead of restarting, whenever the container exists: **changed in 2026.1**, the config check runs even when the
     container's parameters already differ, `module_utils/kolla_container_worker.py:61-85`; with Podman, 137 fails the
     task too, where Docker treats it as drift). The check does not see a changed image, volume, dimension or systemd unit,
     which restart the container as well (`module_utils/kolla_container_worker.py:61-129`). See [Predict and inspect a
     run](predict-a-run.md) and [Kolla
     images §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes).
2. **Know the restart set.** **Since 2025.1:** only the containers that the check step found changed restart; the
   loop-notify of earlier releases, which restarted every container of the role on that host, is gone
   (`roles/service-check-containers/tasks/main.yml:4-42`; [Tags
   §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code)). A service tag never restarts HAProxy
   ([Reconfigure a single service](reconfigure-a-service.md)).
3. **Know the batch size.**
   - **Since 2025.1:** `reconfigure` and `upgrade` always pass `kolla_serial=0` after the user's `-e`, so they run
     every host of a play at once (`kolla_ansible/cli/commands.py:20-22,151,300`;
     [F19](../reference/findings.md#f19)). `-e kolla_serial=N` covers `deploy`, `deploy-containers`, `stop`, `pull` and
     `bootstrap-servers` (the plays read `serial: '{{ kolla_serial|default("0") }}'`, e.g. `site.yml:147`). To batch a
     configuration change, run `deploy` (the same tasks as `reconfigure`) with `-e kolla_serial=N`, or split the hosts
     with `--limit`.
   - mariadb and rabbitmq ignore it: their role plays have no `serial` and their restart plays use a fixed
     `serial: "33%"` (`mariadb.yml:25,44`; `rabbitmq.yml:37`).
   - The etcd play has no `serial` (`site.yml:524-534`); its handlers stage the restarts themselves ([Controlled batches
     §1.2](controlled-batches.md#12-rolling-runs-with-kolla_serial-not-with-reconfigure)).
   - cyborg uses the wrong variable (`serial: '{{ serial|default("0") }}'`, `site.yml:865`).
   - Every play sets `max_fail_percentage`, from `<service>_max_fail_percentage`, then `kolla_max_fail_percentage`,
     then 100 (e.g. `site.yml:103-106`). With 100 a failed host only drops out and the next batches run, unless every
     host of a batch fails: ansible-core then stops the playbook (ansible-core 2.20.12
     `lib/ansible/executor/playbook_executor.py:190-194`), so with `-e kolla_serial=1`, or in the 33% restart plays of
     a three-node mariadb or rabbitmq, one failed host ends the run. To stop a rolling run at the first bad batch, set
     `kolla_max_fail_percentage` lower ([Controlled
     batches §1.3](controlled-batches.md#13-stop-a-rolling-run-on-failures-max_fail_percentage)).
4. **Pull first.** `kolla-ansible pull` (with the same tags, `kolla_ansible/cli/commands.py:188-199`) before
   `upgrade`/`deploy`, so that restart windows do not include downloads.
5. **Health gates.** Before the run, check:
   - Galera: `wsrep_cluster_size`, `wsrep_local_state_comment=Synced`;
   - RabbitMQ: cluster status, no partitions;
   - `openstack compute service list` and `openstack network agent list` all up;
   - HAProxy backends all UP.

   Repeat after each batch. `kolla-ansible check` fails a host when one of its Kolla containers is missing or not
   running, but **in 22.2.0 it never reports an unhealthy one**, and it says nothing about the node exporters
   ([F25](../reference/findings.md#f25)): read the health with `docker ps` (or `podman ps`) and the `(unhealthy)`
   status. How `check` behaves on a real cloud is [NOT AVAILABLE].
6. **Workload gates.** No live migrations, resizes, image uploads or volume migrations in flight on the targeted
   hosts. `--status` takes one exact status, so run one command per status, for example `openstack server list
   --all-projects --host <host> --status MIGRATING`, then `RESIZE` and `VERIFY_RESIZE`; `openstack volume list
   --all-projects --status <status>` for each in-progress volume status; `openstack image list --status <status>` for
   uploads. Do not write `MIGRATING|RESIZE` or `*ing`: the shell reads them as a pipe and a file pattern. This gate is
   operator practice, not something the Kolla code checks.
7. **Scope.**
   - Prefer `--limit` and the narrowest tag.
   - Add `--skip-tags haproxy` when the frontends are not meant to change: every task of the loadbalancer play
     inherits its play tags `haproxy`, `keepalived` and `loadbalancer` (`site.yml:152-155`; [Tags
     §4](../risk/tags.md#4-practical-consequences)).
   - **Changed in 2026.1:** the `common` role is gone, and four plays replace it. `-t common` reaches only `logs` and
     `kolla_toolbox`; `cron` and `fluentd` need their own tags (`site.yml:84-140`, tags at `:92-94`, `:107-109`,
     `:122-123`, `:137-138`; [F2](../reference/findings.md#f2)). Service tags run none of the four
     (`roles/cron/tasks/main.yml:2-3`).
8. **Rollback material.**
   - Previous `/etc/kolla/config`, `globals.yml`, `passwords.yml` and inventory under git.
   - Previous image tags still present locally: do not run `prune-images` before you are done. It runs
     `docker_prune` (or `podman image prune`) filtered on the `kolla_version` label
     (`roles/prune-images/tasks/prune_images.yml:2-17`); [NOT AVAILABLE] which images that removes, dangling only or
     tagged ones too: it depends on the prune defaults of Docker or Podman.
   - A MariaDB backup (`kolla-ansible mariadb-backup`, `kolla_ansible/cli/commands.py:465-495`; [Database
     operations](database-operations.md)). **Changed in 2026.1:** the playbook file is now `mariadb-backup.yml`
     (2025.1 `mariadb_backup.yml`). It works only with `enable_mariabackup: true` set and applied to mariadb
     beforehand: the playbook applies the role only when that flag is true (`mariadb-backup.yml:8-11`), the default is
     `false` (`group_vars/all/mariadb.yml:3`; 2025.1 `"no"`), and the mariabackup config is rendered only with it
     (`roles/mariadb/tasks/config.yml:12-77`). Otherwise the command skips silently: check that a backup file was
     produced.

## 2. First 2026.1 run on a cloud deployed by 2025.1

On the first `deploy`, `reconfigure`, `deploy-containers` or `upgrade` that the 2026.1 code runs, changes in the code
restart or recreate containers even when the operator changed nothing, and the image tag changes for every service not
yet upgraded. Add these checks to §1 [CODE]:

1. **Run untagged `prechecks` first, and decide on the registry** ([F26](../reference/findings.md#f26)).
   - The `prechecks` role is an untagged play (`site.yml:73-82`), so a tagged run skips its checks.
   - **New in 2026.1:** it fails when the images come from the defaults `quay.io` and `openstack.kolla`
     (`group_vars/all/common.yml:28-29`), unless `--use-test-images` is given (`roles/prechecks/tasks/registry_checks.yml:2-8`;
     `kolla_ansible/cli/commands.py:107-121`). `deploy` and `upgrade` do not run this check.
   - **Changed in 2026.1:** the host OS list no longer has CentOS Stream 9 or Rocky 9 (`roles/prechecks/vars/main.yml:12-21`),
     and an `enable_redis` left on fails (`roles/prechecks/tasks/service_checks.yml:67-72`). The full list is in [Fact
     sheet E §5](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#5-ansiblerolesprechecks-kolla-ansible-prechecks).
   - The RabbitMQ queue checks are unchanged: when a `rabbitmq` container exists, they fail on any queue that is not a
     quorum queue (`roles/rabbitmq/tasks/precheck.yml:109-163`). A 2025.1 cloud already rendered quorum queues;
     **changed in 2026.1**, the CI upgrade job no longer skips these checks (`roles/kolla-ansible-upgrade/tasks/main.yml:23-32`).
2. **Run `bootstrap-servers` before the upgrade, in a window.** The CI upgrade job does it on the 2025.1 cloud first
   (`roles/kolla-ansible-upgrade/tasks/main.yml:12-21`). **Changed in 2026.1:** a change of the Docker proxy drop-in
   now restarts Docker, and with it every container of the host ([Fact sheet E
   §2.2](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#22-what-restarts-docker-in-20261), blast radius in
   [§2.4](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#24-blast-radius-of-a-restart)). Plan it per host,
   like a maintenance.
3. **Update `kolla_toolbox` before any other service** ([F23](../reference/findings.md#f23)). The 2026.1
   `kolla_toolbox` module needs `ansible-runner` in the container, which only the 2026.1 toolbox image has
   (`library/kolla_toolbox.py:369-376`). Rename the inventory group `kolla-toolbox` to `kolla_toolbox`
   (`inventory/multinode:196`), then run `kolla-ansible upgrade -t kolla_toolbox` or a run without tags.
4. **Expect recreations on Debian and Ubuntu hosts.** 2026.1 no longer renders the `/etc/timezone` volume (commit
   `536f4ae1a`; for example `roles/memcached/defaults/main.yml:33-35`), so every container that a 2025.1 run created on
   such a host differs and is recreated at its first check. Red Hat family hosts are not affected. How to list them:
   [Predict and inspect a run §2](predict-a-run.md#2-the-first-20261-run-on-a-cloud-deployed-by-20251).
5. **Expect config restarts with no operator change.** The services that use RabbitMQ render
   `rabbit_qos_prefetch_count = 50` instead of `1` while stream fanout is on (`roles/nova/templates/nova.conf.j2:153-156`;
   [RabbitMQ](../components/rabbitmq.md)); `galera.cnf` gains two InnoDB options, which restarts every MariaDB node
   ([F30](../reference/findings.md#f30)); operator overrides now render with `lstrip_blocks`
   ([F27](../reference/findings.md#f27)). Run `genconfig` and diff `/etc/kolla` against the 2025.1 files (step 1).
6. **Upgrade every service before any `deploy` or `reconfigure`.** `openstack_release` defaults to `2026.1`
   (`group_vars/all/common.yml:310-313`) and every image tag follows it (e.g. `roles/keystone/defaults/main.yml:110-112`).
   The check step compares the image (`module_utils/kolla_container_worker.py:87-129`), and the restart handler
   recreates a container whose image differs, pulling the image first when it is absent
   (`module_utils/kolla_docker_worker.py:357-377`). So a `deploy` or `reconfigure` moves every service that
   `kolla-ansible upgrade` has not yet reached (all of them before the upgrade, the services outside the tags after
   `upgrade -t <svc>`) to its 2026.1 image through the deploy path, without the role's upgrade tasks (e.g. keystone's
   database upgrade handlers, `roles/keystone/tasks/upgrade.yml:26-39`). `kolla_set_configs --check` does not show it.
   Run `kolla-ansible upgrade` for those services first.

[NOT AVAILABLE] The effect of these restarts and recreations on running VMs and volumes: the sources do not establish
it. How to see each cause before the run: [Predict and inspect a run
§2](predict-a-run.md#2-the-first-20261-run-on-a-cloud-deployed-by-20251).

## Related

- [Risk register](../risk/risk-register.md) — the risks, each with its precautions
- [Predict and inspect a run](predict-a-run.md) — the commands of step 1, with the exit codes of the check, and the
  causes of §2
- [Write config first, apply in controlled batches](controlled-batches.md) — `genconfig`, then
  `deploy-containers --limit` batch by batch, and `max_fail_percentage`
- [Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code) — why only the drifted container restarts (step 2)
- [Execution flow §5](../concepts/deployment-execution-flow.md#5-batching-serial-and-its-interaction-with-order) —
  batching with `serial`, and the plays that are not batched (step 3)
- [Update container images](update-container-images.md) — `pull` before `upgrade` (step 4)
- [Database operations](database-operations.md) — the `mariadb-backup` command of step 8
- [Technical findings F2, F19, F23 to F27, F30](../reference/findings.md#f23) — `-t common`, the unbatchable
  `reconfigure`, and the 2026.1 findings behind §1 and §2
- [RabbitMQ](../components/rabbitmq.md) — the prefetch change and the version check
- [Fact sheet E](../reference/factsheets/e-host-bootstrap-ops-playbooks.md) — `bootstrap-servers` and `prechecks`
- [2025.1 pre-execution checklist](../../2025.1/operations/pre-execution-checklist/) — the same page for 2025.1
