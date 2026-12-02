---
title: Predict and inspect a run
description: In 2026.2, the commands that show what a kolla-ansible run would target, render and restart, from genconfig to kolla_set_configs --check and prechecks.
tags: [genconfig, kolla-set-configs, check-mode, prechecks, tags, podman]
remember:
  - "Predict a run with <code>genconfig</code>, then <code>kolla_set_configs --check</code> in each container; <code>--list-tasks</code> is not useful. <span class=\"ev ev-code\">CODE</span>"
  - "<code>genconfig</code> writes <code>/etc/kolla/&lt;svc&gt;/</code> and the haproxy <code>services.d</code> files of the tagged services, and restarts nothing apart from two narrow cases; since 2025.1, it no longer pulls the fluentd image. <span class=\"ev ev-code\">CODE</span>"
  - "Since 2025.1: the check also compares the container's command with <code>config.json</code>, and flags a recorded file that <code>config.json</code> no longer lists. With Docker, exit 1 (or 137) means drift; with Podman, only 1 does. Keep <code>-u root</code>. <span class=\"ev ev-code\">CODE</span>"
  - "The check sees config files and the command only: a changed image, volume, environment, dimension or systemd unit text also restarts the container. On the first 2026.2 run on a cloud deployed by 2026.1, every container loses its <code>/etc/localtime</code> mount, gains a <code>TZ</code> variable and is recreated, and every service that <code>upgrade</code> has not reached changes image. <span class=\"ev ev-code\">CODE</span>"
  - "Whether a <code>--check --diff</code> run fails or gives partial results is unknown, and the tasks marked <code>check_mode: false</code> (83) still run, five of which start one-shot containers: staging only. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
impact: [read-only, writes-config]
scenarios:
  - title: "The check returns 2"
    situation: "You changed a glance option and ran <code>kolla-ansible genconfig -i multinode -t glance</code>. On a controller, you run <code>docker exec glance_api /usr/local/bin/kolla_set_configs --check; echo $?</code> (without <code>-u root</code>) and it prints 2. Your colleague concludes that the check is broken and proposes to go ahead with the production <code>reconfigure</code>."
    ask: "What would you do?"
    choices:
      - text: "Read 2 as \"no drift\" and run the <code>reconfigure</code>."
        verdict: "avoid"
        why: "0 is the code for \"no drift\". 2 = an unexpected exception, such as a <code>config.json</code> the user cannot open; when Kolla gets 2, the check task fails instead of restarting, if the comparison reaches the config check (it is skipped when the container is missing or its parameters already differ) <span class=\"ev ev-code\">CODE</span>."
      - text: "Re-run the same check with <code>docker exec -u root</code>, as Kolla does, and read the exit code then."
        verdict: "best"
        why: "Kolla runs the check as root, and containers that run as a service user cannot read the root-owned 0660 files in <code>/var/lib/kolla/config_files</code> <span class=\"ev ev-code\">CODE</span>. Then 0 = no config drift, 1 = drift, restart on the next run."
      - text: "Skip the check and preview the run with <code>--check --diff</code> on production instead."
        verdict: "risky"
        why: "<code>kolla_container</code> does not declare check-mode support, so Ansible skips it under <code>--check</code>, while tasks marked <code>check_mode: false</code> still run, and five of them start one-shot containers (<code>nova_list_cells</code>, <code>nova_upgrade_checks</code>, the two libvirt image checks, <code>rabbitmq_version_check</code>) <span class=\"ev ev-code\">CODE</span>. Whether such a run fails or gives partial results is not known <span class=\"ev ev-na\">NOT AVAILABLE</span>: staging only."
    see: "1-commands-and-what-they-show"
  - title: "Every check returns 0 after the upgrade"
    situation: "Last week you upgraded from 2026.1 to 2026.2 with <code>kolla-ansible upgrade -t nova,neutron,glance</code>. Today you plan a <code>reconfigure</code> without tags for a small keystone change, on Ubuntu hosts with Docker. After <code>genconfig</code>, <code>docker exec -u root memcached /usr/local/bin/kolla_set_configs --check</code> and the same check in the other containers outside those three services print 0. Your colleague says only keystone will restart."
    ask: "What would you do?"
    choices:
      - text: "Trust the checks: 0 everywhere means only keystone restarts."
        verdict: "avoid"
        why: "<code>kolla_set_configs --check</code> compares only the command and the files of <code>config.json</code>. <code>compare_container</code> also compares the image, the volumes, the dimensions and the whole systemd unit text: the services outside the three upgraded ones still run 2026.1 images, still mount <code>/etc/localtime</code>, which 2026.2 no longer renders, and have no <code>TZ</code> variable <span class=\"ev ev-code\">CODE</span>."
      - text: "First run <code>kolla-ansible upgrade</code> for the services the partial upgrade left out; then list the containers without a <code>TZ</code> variable with <code>docker inspect</code>: each one will be recreated on the run."
        verdict: "best"
        why: "An untagged <code>reconfigure</code> would move every service not yet upgraded to its 2026.2 image through the deploy path, without the role's upgrade tasks, since the image is compared too; for Keystone it would start <code>keystone_api</code> beside the old <code>keystone</code> container. A container that still mounts <code>/etc/localtime</code> and has no <code>TZ</code> cannot match the 2026.2 volumes and environment, so its check reports drift and its handler recreates it <span class=\"ev ev-code\">CODE</span>. The run also goes to every host at once: <code>reconfigure</code> always uses <code>kolla_serial=0</code>."
      - text: "Run the <code>reconfigure</code> with <code>--check</code> first to see the restarts."
        verdict: "risky"
        why: "<code>kolla_container</code>, which runs the comparison, is skipped under <code>--check</code>, so the restarts are not shown, and whether such a run is usable is not known <span class=\"ev ev-na\">NOT AVAILABLE</span>."
    see: "2-the-first-20262-run-on-a-cloud-deployed-by-20261"
quiz:
  - q: "Is <code>--list-tasks</code> useful to predict a Kolla-Ansible run?"
    options: ["Yes, it lists every task that will run", "No: only <code>include_tasks</code> placeholders are shown"]
    answer: 1
    explain: "Row \"List tasks\" of the table: only <code>include_tasks</code> placeholders are shown, because the service roles are reached through dynamic includes."
    see: "1-commands-and-what-they-show"
  - q: "How can you see, on a host, whether a container's configuration will make it restart?"
    options: ["Run <code>kolla_set_configs --check</code> inside the container, as root, after <code>genconfig</code>", "Run <code>docker ps</code>"]
    answer: 0
    explain: "<code>docker exec -u root &lt;container&gt; /usr/local/bin/kolla_set_configs --check</code> (or <code>podman exec -u root</code>); the exit codes are in the table <span class=\"ev ev-code\">CODE</span>. It covers the command and the config files only, not image, volume, dimension or unit changes."
    see: "1-commands-and-what-they-show"
  - q: "In 2026.2, does a memcached setting change show in <code>kolla_set_configs --check</code>?"
    options: ["No: memcached lists no config files, so the check always returns 0", "Yes: the setting is in the command of <code>config.json</code>, which the check now compares"]
    answer: 1
    explain: "Since 2025.1, the check compares the <code>command</code> of <code>config.json</code> with <code>/run_command</code>, written at the last start; a changed command exits 1 <span class=\"ev ev-code\">CODE</span>."
    see: "1-commands-and-what-they-show"
  - q: "The checks run with <code>kolla_container_engine: podman</code>. What does Kolla do when <code>kolla_set_configs --check</code> exits 137?"
    options: ["It treats it as drift and restarts the container, as with Docker", "It fails the check task"]
    answer: 1
    explain: "The Podman worker treats only 1 as drift; any other non-zero code, 137 included, raises \"Failed to compare container configuration\" <span class=\"ev ev-code\">CODE</span>."
    see: "1-commands-and-what-they-show"
---

# Predict and inspect a run

The commands that show what a run would target, render and restart before it runs, read in Kolla-Ansible `23.0.0`.
Each row of the table gives one command, what it shows and its limits.
[§2](#2-the-first-20262-run-on-a-cloud-deployed-by-20261) adds what the first 2026.2 run on a cloud deployed by 2026.1
restarts, and how to see it beforehand.

> [!NOTE]
> **Key answers**
>
> - **Predict a run:** `genconfig`, then `kolla_set_configs --check` in each container; the meaning of exit codes 0, 1,
>   2 and 137, with Docker and with Podman, is in the same table [CODE]. `--list-tasks` is not useful (table below).
> - **Since 2025.1, the check sees more:** it also compares the container's command with `config.json`, and
>   flags a file that an earlier start recorded and that `config.json` no longer lists [CODE].
> - **What the check does not show:** a container also restarts when its image, volumes, dimensions or other
>   parameters differ, or when its systemd unit text differs [CODE]. After an upgrade from 2026.1, every container
>   created by 2026.1 is recreated (`/etc/localtime` mount gone, `TZ` added), and every service the upgrade has not
>   reached changes image on the next run ([§2](#2-the-first-20262-run-on-a-cloud-deployed-by-20261)).
> - **Since 2025.1, `genconfig`:** it no longer pulls the fluentd image, and apart from two narrow cases no config
>   task notifies a restart any more [CODE]. The CLI options follow the sub-command (`kolla-ansible genconfig -i
>   multinode -t glance`).

## 1. Commands and what they show

| Goal | Command | Notes |
|---|---|---|
| List tags as Ansible sees them | `ansible-playbook -i multinode --list-tags <share>/kolla-ansible/ansible/site.yml` | **Since 2025.1:** the CLI has no way to pass `--list-tags` or `--list-hosts` (the `EXTRA_OPTS` environment variable of 2024.1 is gone; [Repository architecture §2](../concepts/repository-architecture.md#2-from-cli-to-ansible-playbook)), so run `ansible-playbook` on the installed playbook directly; `<share>` is the data directory of the installed package. Shows the play tags and the tags inherited by the tasks of each play. **Since 2026.1:** `common` is tagged on the four plays that replace the `common` role, logs, kolla_toolbox, cron and fluentd (`site.yml:84-140`); no role has a `meta` dependency on them. [list-tags-site.txt](../reference/listings/list-tags-site.txt) is the ansible-core 2.21.7 parse of the 22.2.0 tree, where `common` appears on plays #5 to #8. Tags set inside dynamic includes, such as `rabbitmq-ha-precheck` (`roles/rabbitmq/tasks/precheck.yml:115-121`), are not listed ([Ansible listings](../reference/listings/index.md)) |
| List hosts a run would target | `ansible-playbook -i multinode -t nova --list-hosts <share>/kolla-ansible/ansible/site.yml` | Not available through the CLI (row above). Plays with `&enable_<svc>_True` patterns show **0 hosts**: the groups are created at run time by `group_by` (`site.yml:7-70`; [Tags §2.6](../risk/tags.md#26---list-tasks-is-not-usable-for-kolla-code)) |
| List tasks | `kolla-ansible deploy -i multinode --list-tasks` | The one listing option the CLI kept (`kolla_ansible/ansible.py:88-94,240-241`). **Not useful**: only `include_tasks` placeholders are shown ([Tags §2.6](../risk/tags.md#26---list-tasks-is-not-usable-for-kolla-code)) |
| Render configs without restarting | `kolla-ansible genconfig -i multinode [-t <svc>] [--limit <hosts>]` | Sets `kolla_action=config` (`kolla_ansible/cli/commands.py:128-140`). Writes `/etc/kolla/<svc>/` on the targets. **Since 2025.1:** the config tasks no longer notify the restart handlers, apart from two that still can, for `placement-api` with `placement_wsgi_provider: apache` and for `cinder-volume` with Huawei XML files ([Execution flow §4](../concepts/deployment-execution-flow.md#4-action-matrix-what-each-kolla_action-does)); restarts come from the shared check step, which `genconfig` does not run. Also re-renders haproxy `services.d` (and, with the single external frontend, `external-frontend-map`) for the tagged services: the service includes of the loadbalancer play run for `config` (`site.yml:164-173`), and the loadbalancer's own `check-containers` step is skipped under `config` (`site.yml:385-391`), so HAProxy keeps its old frontends. A later `-t <svc>` reconfigure does not apply them either: in 2026.2 only `-t haproxy` (or `keepalived`, `loadbalancer`) or an untagged run reaches that check step, whose comparison covers `services.d` (`roles/loadbalancer/templates/haproxy/haproxy.json.j2:17-18`, `roles/loadbalancer/tasks/check-containers.yml:2-4`); that restart is staged, backups first and the VIP holder last (`roles/loadbalancer/handlers/main.yml:9-34`) ([Tags §2.2](../risk/tags.md#22-handlers-ignore-tags-code)). To diff the frontends, copy `/etc/kolla/haproxy/services.d/` before `genconfig` ([Controlled batches §2](controlled-batches.md#2-separate-write-config-from-apply-recommended-pattern)). **Since 2025.1:** the fluentd `ensure_image` of 2024.1 is gone (`roles/common/tasks/config.yml` has no `kolla_container` task), so `genconfig` no longer needs the registry |
| See what will restart | on each host: `docker exec -u root <container> /usr/local/bin/kolla_set_configs --check; echo $?` (Podman: `podman exec -u root …`) | 0 = the command matches, no recorded file was dropped and every file listed in `config.json`'s `config_files` matches its live copy (content, mode, owner). **Since 2025.1:** 1 when the `command` of `config.json` differs from `/run_command`, written at the last start, so a memcached setting change now shows; and 1 when a destination recorded in the container's defaults state is no longer listed in `config.json`, which repeats on every run until the container is recreated. `permissions`, unrecorded removed entries and optional entries whose source is absent are still **not** compared. 1 = also a listed file that differs or is missing from the container, `optional` files included (a newly rendered `optional` file is drift) → restart on the next `deploy`/`reconfigure`/`deploy-containers`. 1 is also returned for a required source missing from `/var/lib/kolla/config_files` or an invalid `config.json`; the restarted container then fails `kolla_set_configs` at start. `preserve_properties` entries (no `perm`, so the mode check never matches) and directory sources with subdirectories return 1 on every run. 2 = an unexpected exception, such as a `config.json` that cannot be opened or a missing `/run_command` (kolla `kolla/docker/base/set_configs.py:669-675,678-731,734-755`; [Kolla images §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)) [CODE]. **What Kolla does with the code depends on the engine:** with Docker, 0 = no drift, 1 and 137 = drift, a client error from the exec (container stopped or restarting) = drift, any other code fails the check task (`module_utils/kolla_docker_worker.py:147-186`, `library/kolla_container.py:430-432`); with Podman, a container that is not `running` is drift before any exec, a client error from the exec = drift, 0 = no drift, 1 = drift, and any other code, 137 included, fails the task (`module_utils/kolla_podman_worker.py:523-559`). The config check runs whenever the container exists: since 2026.1 `compare_container` runs every comparison and lists each failure (`module_utils/kolla_container_worker.py:63-87`), so a code that fails the task fails it even when the image or parameters already differ. Keep `-u root`: both workers run the check as root (`module_utils/kolla_docker_worker.py:149-153`, `module_utils/kolla_podman_worker.py:531-532`), and containers that run as a service user cannot read the root-owned 0660 files in `/var/lib/kolla/config_files` ([Kolla images §3.4](../concepts/kolla-images.md#34-running-it-by-hand-needs-root)). The check runs the `set_configs.py` of the image the container runs: a container still on a 2024.1 image runs the 2024.1 check, without the command and state checks |
| See what else will restart | compare the image, volumes, dimensions and other parameters of each container with the service definition; read `/etc/systemd/system/kolla-<container>-container.service` | The check task (`compare_container`) also reports drift when the container is missing, when one of its compared parameters differs (image, volumes, environment, dimensions, healthcheck, …), or when the unit file on disk differs from the rendered template, whole text compared (`module_utils/kolla_container_worker.py:63-132`; `module_utils/kolla_systemd_worker.py:20-40,161-174`). `kolla_set_configs --check` sees none of these. A changed `docker_graceful_timeout`, `docker_client_timeout`, `docker_restart_policy` or `docker_restart_policy_retry` changes the unit text of every long-running container ([F16](../reference/findings.md#f16)) |
| Check-mode run | `kolla-ansible reconfigure -i multinode --check --diff` | [CODE] `kolla_container` and `kolla_container_facts` do not declare check-mode support (no `supports_check_mode` in `library/kolla_container.py:358-362` or in `library/kolla_container_facts.py`), so Ansible skips them under `--check` (ansible-core 2.21.7 `lib/ansible/module_utils/basic.py:452-453`) unless the task sets `check_mode: false`, and many tasks register outputs used later. **Since 2025.1:** `kolla_toolbox` now declares check-mode support and passes `--check` to the `ansible` command it runs inside the `kolla_toolbox` container **Since 2026.1:** it now runs a one-task playbook through ansible-runner and sets `check_mode: true` on that play (`library/kolla_toolbox.py:164-181, :267`, `:501`); what the inner modules (MySQL, RabbitMQ, OpenStack) then report is [NOT AVAILABLE]. 83 tasks set `check_mode: false` (or `no`) and run for real even under `--check` (a YAML walk of `roles/*/tasks`, `roles/*/handlers` and the playbooks; 86 in 2025.1): 43 are `kolla_container_facts` calls, 21 `command` or `shell` tasks (for example the RabbitMQ queue listing of the precheck, `roles/rabbitmq/tasks/precheck.yml:117-122`, and the hacluster authkey generation, `roles/hacluster/tasks/bootstrap.yml:29-43`), 7 `kolla_toolbox` calls and 5 `kolla_container` tasks that start one-shot containers: `nova_list_cells` (`roles/nova-cell/tasks/get_cell_settings.yml:2-21`), `nova_upgrade_checks` (`roles/nova/tasks/upgrade.yml:6-27`), `libvirt_version_check` (`roles/nova-cell/tasks/version-check.yml:9-27`) and `rabbitmq_version_check` (`roles/rabbitmq/tasks/version-check.yml:28-47`). The last is not reached under `--check`: its block runs only when the preceding `kolla_container_facts` task found a `rabbitmq` container, and that task is skipped (`roles/rabbitmq/tasks/version-check.yml:10-16,19-26`). [NOT AVAILABLE] Whether such a run fails or gives partial results, and which of those tasks it reaches; staging only |
| Pre-deployment checks | `kolla-ansible prechecks -i multinode [-t <svc>]` | Sets `kolla_action=precheck` (`kolla_ansible/cli/commands.py:102-125`). Read-only ([fact sheet E §5](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#5-ansiblerolesprechecks-kolla-ansible-prechecks)), apart from the commands it runs inside existing containers, e.g. `rabbitmqctl list_queues` (`roles/rabbitmq/tasks/precheck.yml:117-122`). `-t <svc>` skips the `prechecks` role (untagged play, `site.yml:73-82`) but runs `<svc>/precheck.yml`. **Since 2025.1:** the two RabbitMQ variable checks of the `prechecks` role are gone; the rabbitmq precheck fails when the queues of the running broker are not of the type the configuration expects, under the tag `rabbitmq-ha-precheck` (`roles/rabbitmq/tasks/precheck.yml:111-165`; [F17](../reference/findings.md#f17)). **Since 2026.1:** the default `quay.io/openstack.kolla` images fail the `prechecks` role unless `--use-test-images` is given ([F26](../reference/findings.md#f26)). **Since 2026.2:** Debian bookworm and CentOS hosts and ansible-core outside 2.20–2.21 fail it, and the `inventory_checks` and `enable_ceph` checks are gone ([fact sheet E §5](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#5-ansiblerolesprechecks-kolla-ansible-prechecks)) |

## 2. The first 2026.2 run on a cloud deployed by 2026.1

The first `deploy`, `reconfigure`, `upgrade` or `deploy-containers` that the 2026.2 code runs on a host recreates
containers whose operator config did not change. One cause comes from the code and can be seen before the run [CODE].
The image tag of every service that `kolla-ansible upgrade` has not reached yet is a second, below the table:

| Cause | Containers | How to see it before the run |
|---|---|---|
| **No more `/etc/localtime` mount, and a new `TZ` variable** ([F35](../reference/findings.md#f35)). 2026.1 mounted `/etc/localtime:/etc/localtime:ro` into almost every container; 2026.2 mounts it nowhere (for example `roles/memcached/defaults/main.yml:33-34`), and `kolla_container` adds `TZ` to the environment of every container, read on the host from `/etc/timezone` or the `/etc/localtime` link, `UTC` otherwise (`module_utils/kolla_container_worker.py:726-749`). Both the volumes (`module_utils/kolla_docker_worker.py:125-145`; Podman: `module_utils/kolla_podman_worker.py:379-448`) and the environment (`module_utils/kolla_container_worker.py:484-495`, shared by both engines) are compared | every container that a 2026.1 run created, on every host and OS family: it differs and is **recreated**. The three containers that still mount `/etc/timezone` on Debian-family hosts (`roles/prometheus/defaults/main.yml:483,487`, `roles/neutron/defaults/main.yml:671`) are recreated too, for `TZ` | `docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' <container> \| grep '^TZ='` prints nothing for each container that will be recreated. `kolla_set_configs --check` does not show it |
| **Unit text** ([F16](../reference/findings.md#f16)). The template is unchanged since 2025.1 (`module_utils/kolla_systemd_worker.py:20-40`, `PartOf=kolla.target` at `:27`), and `check_unit_change` compares the whole file (`:161-174`). **Since 2026.2:** removing a container also removes its `multi-user.target.wants` link (`:155-159`, `:194-209`) | none from the 2026.1 → 2026.2 step itself; a container that no 2025.1 or 2026.1 run created or restarted would still have a unit written by 2024.1 | `grep -L PartOf=kolla.target /etc/systemd/system/kolla-*-container.service`: each file listed differs from the template and its container reports drift |

**Image tag.** `openstack_release` defaults to `2026.2` (`group_vars/all/common.yml:309-312`) and every image tag
follows it (e.g. `roles/keystone/defaults/main.yml:108-111`). The check step compares the image
(`module_utils/kolla_container_worker.py:89-132`), and the restart handler recreates a container whose image
differs, pulling it first when absent (`module_utils/kolla_docker_worker.py:358-378`). So a `deploy`, `reconfigure` or
`deploy-containers` moves every service that `kolla-ansible upgrade` has not reached (the whole cloud before the
upgrade, the services outside the tags after `upgrade -t <svc>`) to its 2026.2 image through the deploy path, without
the role's upgrade tasks (e.g. `roles/keystone/tasks/upgrade.yml:35-48`). For Keystone that also leaves the 2026.1
`keystone` container running beside the new `keystone_api`, since only `upgrade` removes it
(`roles/keystone/tasks/upgrade.yml:2-9`; [F34](../reference/findings.md#f34)). `kolla_set_configs --check` does not
show it; compare the image tag of each running container (`docker ps`) with the 2026.2 tag. Run `kolla-ansible upgrade`
for those services first.

Other 2026.2 changes that make one service's containers differ once, such as `glance_api` turning privileged with
`/dev` when an iSCSI, Ceph or VAST Cinder backend is on, and the log directories now declared in `config.json`, are on
the component pages ([Glance](../components/glance.md), [Kolla images](../concepts/kolla-images.md)). A container
recreated or restarted by 2026.2 code gets the current unit, volume list and environment, so each cause appears once.
[NOT AVAILABLE] What these recreations do to the running VMs: the sources do not establish it. The checklist for that
run is in [Pre-execution checklist §2](pre-execution-checklist.md#2-first-20262-run-on-a-cloud-deployed-by-20261).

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
- [Repository architecture §6](../concepts/repository-architecture.md#6-custom-modules--container-lifecycle-via-kolla_container)
  — the unit template and the default ulimits behind §2
- [Technical findings F14, F16, F17](../reference/findings.md#f14) — the blind spots of the check, the unit-text
  drift and the RabbitMQ queue checks
- [Fact sheet E
  §5](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#5-ansiblerolesprechecks-kolla-ansible-prechecks) —
  what `prechecks` checks
- [Open questions Q9](../troubleshooting/open-questions.md#q9) — check mode (`--check --diff`) usability:
  [NOT AVAILABLE]
- [2026.1 predict and inspect a run](../../2026.1/operations/predict-a-run/) — the same page for 2026.1
