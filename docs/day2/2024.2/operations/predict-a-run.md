---
title: Predict and inspect a run
description: In 2024.2, the commands that show what a kolla-ansible run would target, render and restart, from genconfig to kolla_set_configs --check and prechecks.
tags: [genconfig, kolla-set-configs, check-mode, prechecks, tags, podman]
remember:
  - "Predict a run with <code>genconfig</code>, then <code>kolla_set_configs --check</code> in each container; <code>--list-tasks</code> is not useful. <span class=\"ev ev-code\">CODE</span>"
  - "<code>genconfig</code> writes <code>/etc/kolla/&lt;svc&gt;/</code>, skips every container restart and re-renders haproxy <code>services.d</code> for the tagged services; in 2024.2 no role's config step pulls an image any more. <span class=\"ev ev-code\">CODE</span>"
  - "With Docker, exit 1 (or 137) means drift; with Podman, only 1 does, and 137 fails the task. Any other code fails the check task instead of restarting. Keep <code>-u root</code>. <span class=\"ev ev-code\">CODE</span>"
  - "The check sees the config files and, since 2024.2, the command of <code>config.json</code>; a changed image, volume or systemd unit text also restarts the container. On the first 2024.2 run, every service that <code>kolla-ansible upgrade</code> has not reached gets its 2024.2 image. <span class=\"ev ev-code\">CODE</span>"
  - "Whether a <code>--check --diff</code> run fails or gives partial results is unknown, and the tasks marked <code>check_mode: false</code> (about 80) still run, two of which start one-shot containers: staging only. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
impact: [read-only, writes-config]
scenarios:
  - title: "The check returns 2"
    situation: "You changed a glance option and ran <code>kolla-ansible genconfig -i multinode -t glance</code>. On a controller, you run <code>docker exec glance_api /usr/local/bin/kolla_set_configs --check; echo $?</code> (without <code>-u root</code>) and it prints 2. Your colleague concludes that the check is broken and proposes to go ahead with the production <code>reconfigure</code>."
    ask: "What would you do?"
    choices:
      - text: "Read 2 as \"no drift\" and run the <code>reconfigure</code>."
        verdict: "avoid"
        why: "0 is the code for \"every listed file matches\". 2 = an unexpected exception, such as a <code>config.json</code> the user cannot open; when Kolla gets 2, the check task fails instead of restarting, if the comparison reaches the config check (it is skipped when the container is missing or its parameters already differ) <span class=\"ev ev-code\">CODE</span>."
      - text: "Re-run the same check with <code>docker exec -u root</code>, as Kolla does, and read the exit code then."
        verdict: "best"
        why: "Kolla runs the check as root, and containers that run as a service user cannot read the root-owned 0660 files in <code>/var/lib/kolla/config_files</code> <span class=\"ev ev-code\">CODE</span>. Then 0 = no config drift, 1 = drift, restart on the next run."
      - text: "Skip the check and preview the run with <code>kolla-ansible reconfigure --check --diff</code> on production instead."
        verdict: "risky"
        why: "<code>kolla_container</code> does not declare check-mode support, so Ansible skips it under <code>--check</code>, while tasks marked <code>check_mode: false</code> still run, and two of them start one-shot containers (<code>nova_list_cells</code>, <code>nova_upgrade_checks</code>) <span class=\"ev ev-code\">CODE</span>. Whether such a run fails or gives partial results is not known <span class=\"ev ev-na\">NOT AVAILABLE</span>: staging only."
    see: "1-commands-and-what-they-show"
  - title: "Every check returns 0 after a partial upgrade"
    situation: "Last week you upgraded from 2024.1 to 2024.2 with <code>upgrade -t nova,neutron,glance</code>. Today you plan an untagged <code>reconfigure</code> for a small keystone change. After <code>genconfig</code>, <code>docker exec -u root memcached /usr/local/bin/kolla_set_configs --check</code> and the same check in the other containers outside those three services print 0. Your colleague says only keystone will restart."
    ask: "What would you do?"
    choices:
      - text: "Trust the checks: 0 everywhere means only keystone restarts."
        verdict: "avoid"
        why: "The containers outside the three upgraded services still run 2024.1 images, whose <code>kolla_set_configs</code> does not compare the command. <code>compare_container</code> also compares the image, so an untagged run recreates them with 2024.2 images, and the new Open vSwitch and fluentd <code>config.json</code> files restart those containers on every host (R32) <span class=\"ev ev-code\">CODE</span>."
      - text: "First run <code>kolla-ansible upgrade</code> for the services the partial upgrade left out; then plan the keystone change with <code>-t keystone</code>, in <code>--limit</code> batches or with <code>deploy -e kolla_serial=N</code>."
        verdict: "best"
        why: "An untagged <code>reconfigure</code> would move every service not yet upgraded to its 2024.2 image through the deploy path, without the role's upgrade tasks, since the image is compared too; and in 2024.2 <code>reconfigure</code> runs every play on all its hosts at once (F18) <span class=\"ev ev-code\">CODE</span>."
      - text: "Run the <code>reconfigure</code> with <code>--check</code> first to see the restarts."
        verdict: "risky"
        why: "<code>kolla_container</code>, which runs the comparison, is skipped under <code>--check</code>, so the restarts are not shown, and whether such a run is usable is not known <span class=\"ev ev-na\">NOT AVAILABLE</span>."
    see: "2-the-first-20242-run-on-a-cloud-deployed-by-20241"
quiz:
  - q: "Is <code>--list-tasks</code> useful to predict a Kolla-Ansible run?"
    options: ["Yes, it lists every task that will run", "No: only <code>include_tasks</code> placeholders are shown"]
    answer: 1
    explain: "Row \"List tasks\" of the table: only <code>include_tasks</code> placeholders are shown, because the service roles are reached through dynamic includes."
    see: "1-commands-and-what-they-show"
  - q: "How can you see, on a host, whether a container's configuration will make it restart?"
    options: ["Run <code>kolla_set_configs --check</code> inside the container, as root, after <code>genconfig</code>", "Run <code>docker ps</code>"]
    answer: 0
    explain: "<code>docker exec -u root &lt;container&gt; /usr/local/bin/kolla_set_configs --check</code> (or <code>podman exec -u root</code>); the exit codes are in the table <span class=\"ev ev-code\">CODE</span>. It covers config files only, not image, volume or unit changes."
    see: "1-commands-and-what-they-show"
  - q: "In 2024.2, what does <code>kolla_set_configs --check</code> compare that it did not compare in 2024.1?"
    options: ["Nothing new", "The <code>command</code> of <code>config.json</code>, against <code>/run_command</code> written at container start"]
    answer: 1
    explain: "The 2024.2 base image writes the command to <code>/run_command</code> when the container starts and <code>--check</code> compares it first (F19); a container without that file, started from an older image of the same check script, exits 2 <span class=\"ev ev-code\">CODE</span>."
    see: "1-commands-and-what-they-show"
  - q: "The checks run with <code>kolla_container_engine: podman</code>. What does Kolla do when <code>kolla_set_configs --check</code> exits 137?"
    options: ["It treats it as drift and restarts the container, as with Docker", "It fails the check task"]
    answer: 1
    explain: "The Podman worker treats only 1 as drift; any other non-zero code, 137 included, raises \"Failed to compare container configuration\" <span class=\"ev ev-code\">CODE</span>."
    see: "1-commands-and-what-they-show"
---

# Predict and inspect a run

The commands that show what a run would target, render and restart before it runs, read in Kolla-Ansible `2024.2-eol`.
Each row of the table gives one command, what it shows and its limits.
[§2](#2-the-first-20242-run-on-a-cloud-deployed-by-20241)
adds what the first 2024.2 run on a cloud deployed by 2024.1 restarts, and how to see it beforehand.

<img src="../assets/images/S3-predict-a-run.webp" width="1536" height="1024" loading="lazy" alt="LUMO holds a parchment beside a small brass server model on a workbench while Jo, carrying a crate, waits before touching anything.">

> [!NOTE]
> **Key answers**
>
> - **Predict a run:** `genconfig`, then `kolla_set_configs --check` in each container; the meaning of exit codes 0, 1,
>   2 and 137, with Docker and with Podman, is in the same table [CODE]. `--list-tasks` is not useful (table below).
> - **What the check does not show:** a container also restarts when its image, volumes or other parameters differ,
>   or when its systemd unit text differs [CODE]. After a partial upgrade, look at the services the upgrade has not
>   reached, whose image changes on the next run
>   ([§2](#2-the-first-20242-run-on-a-cloud-deployed-by-20241)).
> - **Changed in 2024.2:** `kolla_set_configs --check` also compares the command ([F19](../reference/findings.md#f19));
>   the Python CLI has `--check`, `--diff` and `--list-tasks` options but no `EXTRA_OPTS`, `--list-tags` or
>   `--list-hosts`; `genconfig` no longer pulls the fluentd image. Since 2024.1, the container module is
>   `kolla_container`, with a Podman path that reads the exit codes differently [CODE].

## 1. Commands and what they show

| Goal | Command | Notes |
|---|---|---|
| List tags as Ansible sees them | `ansible-playbook … --list-tags <share>/ansible/site.yml` | the 2024.2 CLI has no option for it and no `EXTRA_OPTS` (`kolla_ansible/ansible.py:30-124`): run `ansible-playbook` with the arguments the CLI would build (`-i multinode -e @/etc/kolla/globals.yml -e @/etc/kolla/passwords.yml`, then the playbook, `kolla_ansible/ansible.py:232-282`) and add `--list-tags`. Works. Shows the play tags and the tags inherited by the tasks of each play. `common` is tagged only on the common play (`site.yml:88-103`): no role has a `meta` dependency on it. [list-tags-site.txt](../reference/listings/list-tags-site.txt) is the ansible-core 2.17.14 parse of the 2024.2 tree, where `common` appears on play #5 only. Tags set inside dynamic includes, such as `rabbitmq-ha-precheck` (`roles/rabbitmq/tasks/precheck.yml:130`), are not listed ([Ansible listings](../reference/listings/index.md)) |
| List hosts a run would target | `ansible-playbook … -e kolla_action=reconfigure -t nova --list-hosts <share>/ansible/site.yml` | As above, no CLI option.  Plays with `&enable_<svc>_True` patterns show **0 hosts**: the groups are created at run time by `group_by` (`site.yml:6-74`; [Tags §2.6](../risk/tags.md#26---list-tasks-is-not-usable-for-kolla-code)) |
| List tasks | `kolla-ansible deploy --list-tasks …` (`kolla_ansible/ansible.py:90-91, :240-241`) | **Not useful**: only `include_tasks` placeholders are shown ([Tags §2.6](../risk/tags.md#26---list-tasks-is-not-usable-for-kolla-code)) |
| Render configs without restarting | `kolla-ansible genconfig -i multinode [-t <svc>] [--limit <hosts>]` | Sets `kolla_action=config` (`kolla_ansible/cli/commands.py:103-115`). Writes `/etc/kolla/<svc>/` on the targets. Every container restart handler is skipped (`when: kolla_action != "config"`, e.g. `roles/nova-cell/handlers/main.yml:89-90`). Also re-renders haproxy `services.d` (and, with the single external frontend, `external-frontend-map`) for the tagged services: the service includes of the loadbalancer play run for `config`, and each service's `loadbalancer.yml` imports `loadbalancer-config` with `tags: always` (`site.yml:324-326`; `roles/nova/tasks/loadbalancer.yml:2-7`; `roles/loadbalancer-config/tasks/main.yml:2-4`; `roles/haproxy-config/tasks/main.yml:2-23, :25-53`). Those tasks notify `Restart haproxy container`, but every loadbalancer handler is skipped under `config` (e.g. `roles/loadbalancer/handlers/main.yml:16-17`), so HAProxy keeps its old frontends. A later `-t <svc>` reconfigure then finds the file unchanged and does not restart HAProxy, and `-t <svc> deploy-containers` runs no loadbalancer work: the change reaches HAProxy only through `reconfigure -t haproxy` or an untagged run, whose loadbalancer check compares `services.d` (`roles/loadbalancer/templates/haproxy/haproxy.json.j2:17`, `roles/loadbalancer/tasks/check-containers.yml:2-15`); that restart is staged, backups first and the VIP holder last (`roles/loadbalancer/handlers/main.yml:9-34`). To diff the frontends, copy `/etc/kolla/haproxy/services.d/` before `genconfig` ([Controlled batches §2](controlled-batches.md#2-separate-write-config-from-apply-recommended-pattern)). **Changed in 2024.2:** the common config step no longer runs `kolla_container` `ensure_image` on the fluentd image (no `kolla_container` task in any role's `config.yml`), so `genconfig` does not need the registry |
| See what will restart | on each host: `docker exec -u root <container> /usr/local/bin/kolla_set_configs --check; echo $?` (Podman: `podman exec -u root …`) | 0 = the `command` of `config.json` equals the command the container was started with (`/run_command`, **new in 2024.2**, [F19](../reference/findings.md#f19)) and every file listed in `config_files` matches its live copy (content, mode, owner). `permissions`, removed entries and optional entries whose source is absent are **not** compared. 1 = also a changed command, so memcached, whose settings are in its command, is no longer blind. 1 = a listed file differs or is missing from the container, `optional` files included (a newly rendered `optional` file is drift) → restart on the next `deploy`/`reconfigure`/`deploy-containers`. 1 is also returned for a required source missing from `/var/lib/kolla/config_files` or an invalid `config.json`; the restarted container then fails `kolla_set_configs` at start. `preserve_properties` entries (no `perm`, so the mode check never matches) and directory sources with subdirectories return 1 on every run ([Kolla images §3.1](../concepts/kolla-images.md#31-what-is-compared)). 2 = an unexpected exception, such as a `config.json` that cannot be opened. A missing `/run_command` (a container started before the 2024.2 image wrote it) raises an unexpected error: 2 [CODE kolla `docker/base/set_configs.py:37-65, :170-247, :316-321, :572-578, :587-608`, kolla `docker/base/start.sh:3, :11`]. **What Kolla does with the code depends on the engine (since 2024.1):** with Docker, 0 = no drift, 1 and 137 = drift, a client error from the exec (container stopped or restarting) = drift, any other code fails the check task (`module_utils/kolla_docker_worker.py:146-181`, `library/kolla_container.py:410-429`); with Podman, a container that is not `running` is drift before any exec, a client error from the exec = drift, 0 = no drift, 1 = drift, and any other code, 137 included, fails the task (`module_utils/kolla_podman_worker.py:523-551`). The config check is reached only when the container exists and its parameters match: `compare_container` stops at the first difference (`module_utils/kolla_container_worker.py:58-65`), so a code that would fail the task does not when the image or parameters already differ. Details: [Kolla images §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes). Keep `-u root`: both workers run the check as root (`module_utils/kolla_docker_worker.py:146-152`, `module_utils/kolla_podman_worker.py:530-531`), and containers that run as a service user cannot read the root-owned 0660 files in `/var/lib/kolla/config_files` ([Kolla images §3.4](../concepts/kolla-images.md#34-running-it-by-hand-needs-root)) |
| See what else will restart | compare the image, volumes and other parameters of each container with the service definition; read `/etc/systemd/system/kolla-<container>-container.service` | The check task (`compare_container`) also reports drift when the container is missing, when one of 16 container parameters differs (image, volumes, environment, dimensions, healthcheck, …), or when the unit file on disk differs from the rendered template, whole text compared (`module_utils/kolla_container_worker.py:58-65, :67-89`; `module_utils/kolla_systemd_worker.py:20-39, :71, :84, :154-167`). `kolla_set_configs --check` sees none of these. A changed `docker_graceful_timeout`, `docker_client_timeout`, `docker_restart_policy` or `docker_restart_policy_retry` changes the unit text of every long-running container ([F16](../reference/findings.md#f16)) |
| Check-mode run | `kolla-ansible reconfigure --check --diff …` (`kolla_ansible/ansible.py:263-266`) | [CODE] `kolla_container`, `kolla_container_facts` and `kolla_toolbox` do not declare check-mode support (`library/kolla_container.py:355-359`, `library/kolla_container_facts.py:151`, `library/kolla_toolbox.py:265`), so Ansible skips them under `--check` (ansible-core 2.17.14 `lib/ansible/module_utils/basic.py:447-448`) unless the task sets `check_mode: false`, and many tasks register outputs used later. About 80 tasks set `check_mode: false` and run for real even under `--check`: 42 of them are `kolla_container_facts` calls, mostly in the prechecks, and others run commands, such as the hacluster authkey generation (`roles/hacluster/tasks/bootstrap.yml:29-40`). Two are `kolla_container` tasks that start one-shot containers: `nova_list_cells` (`roles/nova-cell/tasks/get_cell_settings.yml:2-21`) and `nova_upgrade_checks` (`roles/nova/tasks/upgrade.yml:12-33`). A third, `rabbitmq_version_check` (`roles/rabbitmq/tasks/version-check.yml:19-37`), also sets it but is not reached under `--check`: its block runs only when the preceding `kolla_container_facts` task found a `rabbitmq` container, and that task is skipped (`roles/rabbitmq/tasks/version-check.yml:3-10, :76`). [NOT AVAILABLE] Whether such a run fails or gives partial results, and which of those tasks it reaches; staging only |
| Pre-deployment checks | `kolla-ansible prechecks -i multinode [-t <svc>]` | Sets `kolla_action=precheck` (`kolla_ansible/cli/commands.py:89-100`). Read-only ([fact sheet E](../reference/factsheets/e-host-bootstrap-ops-playbooks.md)), apart from the commands it runs inside existing containers, e.g. `rabbitmqctl list_queues` (`roles/rabbitmq/tasks/precheck.yml:132-138`). `-t <svc>` skips the `prechecks` role (untagged play, `site.yml:77-86`) but runs `<svc>/precheck.yml`. **Since 2024.1:** the `prechecks` role fails when `om_enable_rabbitmq_high_availability` and `om_enable_rabbitmq_quorum_queues` are equal (`roles/prechecks/tasks/service_checks.yml:67-72`), and the rabbitmq precheck asserts that the existing queues are quorum queues when quorum is on, the new default ([F17](../reference/findings.md#f17)); the Docker version check runs only with Docker (`roles/prechecks/tasks/service_checks.yml:9-19`) |

## 2. The first 2024.2 run on a cloud deployed by 2024.1

The first `deploy`, `reconfigure` or `deploy-containers` that the 2024.2 code runs on a host can restart containers
whose operator config did not change. The causes come from the code, and each can be seen before the run [CODE]:

| Cause | Containers | How to see it before the run |
|---|---|---|
| **Open vSwitch commands** ([R32](../risk/risk-register.md#r32)): `ovs_wrapper …`, no start script (`roles/openvswitch/templates/openvswitch-db-server.json.j2:2`, `roles/openvswitch/templates/openvswitch-vswitchd.json.j2:2`) | `openvswitch_db`, `openvswitch_vswitchd` on every network node and compute | after `genconfig -t openvswitch`, diff `/etc/kolla/openvswitch-*/config.json`; the `Copying over config.json files` task reports changed and notifies the handlers whatever the check says |
| **fluentd file name** (`roles/common/templates/fluentd.json.j2:2-7`): the host file is now `fluentd.conf` | `fluentd` on every host of the common play | diff `/etc/kolla/fluentd/` after `genconfig -t common` |
| **ProxySQL default** ([R33](../risk/risk-register.md#r33); `group_vars/all.yml:958`) | new `proxysql` containers on the loadbalancer hosts; HAProxy (the database frontend is removed) | `grep enable_proxysql /etc/kolla/globals.yml`; after `genconfig`, `/etc/kolla/proxysql/` exists |
| **HAProxy run script** (`roles/loadbalancer/templates/haproxy/haproxy_run.sh.j2:38`, now `exec`) | `haproxy` on every loadbalancer host | diff `/etc/kolla/haproxy/haproxy_run.sh` |
| **neutron-server command** (`roles/neutron/templates/neutron-server.json.j2:2`) | `neutron_server` | diff `/etc/kolla/neutron-server/config.json` |
| **Heat and Cinder** (`roles/heat/templates/heat.conf.j2:120-121`; `roles/cinder/defaults/main.yml:52`) | every Heat container; `cinder_backup` (recreated, `ipc_mode: host`) | diff `/etc/kolla/heat-*/heat.conf`; `docker inspect -f '{{.HostConfig.IpcMode}}' cinder_backup` |

**Image tag.** `openstack_release` defaults to `2024.2` (`group_vars/all.yml:798-800`) and every image tag follows it
(e.g. `roles/keystone/defaults/main.yml:96-100`). The check task compares the image
(`module_utils/kolla_container_worker.py:75`), and the restart handler recreates a container whose image differs,
pulling it first when absent (`module_utils/kolla_docker_worker.py:353-361`). So a `deploy`, `reconfigure` or
`deploy-containers` moves every service that `kolla-ansible upgrade` has not reached (the whole cloud before the
upgrade, the services outside the tags after `upgrade -t <svc>`) to its 2024.2 image through the deploy path, without
the role's upgrade tasks (e.g. `roles/keystone/tasks/upgrade.yml:23-31`). `kolla_set_configs --check` does not show it;
compare the image tag of each running container (`docker ps`) with the 2024.2 tag. Run `kolla-ansible upgrade` for those
services first.

The systemd unit template did not change between 2024.1 and 2024.2, so the unit cause of the 2024.1 study
([F16](../reference/findings.md#f16)) does not come back for a cloud already on 2024.1. [NOT AVAILABLE] What these
restarts do to the running VMs: the sources do not establish it. The checklist for that run is in [Pre-execution
checklist §2](pre-execution-checklist.md#2-first-20242-run-on-a-cloud-deployed-by-20241).

## Related

- [Kolla images §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes) — what
  `kolla_set_configs --check` compares, what it never compares, and its exit codes with Docker and Podman
- [Tags §2.6](../risk/tags.md#26---list-tasks-is-not-usable-for-kolla-code) — why `--list-tasks` shows only
  placeholders and why some plays list 0 hosts
- [Pre-execution checklist](pre-execution-checklist.md) — step 1 uses `genconfig` and the check before a production run
- [Write config first, apply in controlled batches](controlled-batches.md) — applying what `genconfig` wrote, batch by
  batch
- [Execution flow §4](../concepts/deployment-execution-flow.md#4-action-matrix-what-each-kolla_action-does) — the rows
  `genconfig` and `precheck` of the action matrix
- [Apply `common` changes](apply-common-changes.md) — the fluentd `ensure_image` step that `genconfig` now runs
- [Technical findings F14, F16, F17](../reference/findings.md#f14) — the blind spots of the check, the unit-text
  drift and the quorum-queue default
- [Fact sheet E
  §5](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#5-ansiblerolesprechecks-kolla-ansible-prechecks) —
  what `prechecks` checks
- [Open questions Q9](../troubleshooting/open-questions.md#q9) — check mode (`--check --diff`) usability:
  [NOT AVAILABLE]
