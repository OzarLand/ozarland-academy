---
title: Reconfigure a single service
description: What a single-service reconfigure such as -t keystone runs in 2026.2, what the tag also touches, what restarts on drift, the risks and the verification.
tags: [keystone, glance, placement, cinder, heat, haproxy, reconfigure, tags, one-shot, limit, genconfig, serial]
remember:
  - "Since 2025.1: a service tag no longer restarts HAProxy. <code>-t &lt;svc&gt;</code> rewrites <code>services.d/&lt;svc&gt;*.cfg</code>, but only a run with <code>-t haproxy</code> (or no tag) applies it, with a staged HAProxy restart. <span class=\"ev ev-code\">CODE</span>"
  - "Since 2025.1: only the containers that drifted restart, not all the service's containers on the host; and <code>reconfigure</code> always runs every host at once (<code>kolla_serial=0</code>), so a change common to all hosts restarts the service on all its hosts together. <span class=\"ev ev-code\">CODE</span>"
  - "A service that <code>kolla-ansible upgrade</code> has not reached drifts on every host on its first 2026.2 reconfigure: its image tag changes (and the reconfigure skips the role's upgrade tasks), and its containers lose the <code>/etc/localtime</code> mount and gain a <code>TZ</code> variable. Upgrade it first. <span class=\"ev ev-code\">CODE</span>"
  - "The service API is unavailable while its containers restart, with up to <code>docker_graceful_timeout</code> (60 s by default) between SIGTERM and SIGKILL."
  - "To stage a service change host by host, use <code>deploy -e kolla_serial=1</code> or <code>--limit</code>: <code>reconfigure -e kolla_serial=1</code> is overridden. <span class=\"ev ev-code\">CODE</span>"
impact: [restarts-on-drift]
scenarios:
  - title: "A glance change during business hours"
    situation: "You changed an option in <code>glance-api.conf</code> that applies to every glance host. A user team is transferring large images to glance all afternoon. Your colleague suggests running <code>kolla-ansible reconfigure -i multinode -t glance -e kolla_serial=1</code> right now, since only one service is concerned and the batches keep glance up."
    ask: "What would you do?"
    choices:
      - text: "Run it now: <code>-e kolla_serial=1</code> restarts one glance host at a time."
        verdict: "avoid"
        why: "<code>reconfigure</code> always adds <code>kolla_serial=0</code> after your <code>-e</code>, and the later value wins, so every drifted glance host restarts at once <span class=\"ev ev-code\">CODE</span>. In-flight transfers are SIGKILLed if glance has not exited <code>docker_graceful_timeout</code> (60 s by default) after SIGTERM (R24)."
      - text: "Run it now with <code>--skip-tags haproxy</code>, so that the API stays up."
        verdict: "risky"
        why: "<code>--skip-tags haproxy</code> only drops the loadbalancer play (the frontend file); in 2026.1 a service tag does not restart HAProxy anyway. The glance containers still restart on every drifted host, all at once."
      - text: "Copy <code>/etc/kolla/haproxy/services.d/glance*.cfg</code>, run <code>kolla-ansible genconfig -i multinode -t glance</code>, check each glance container with <code>docker exec -u root &lt;c&gt; /usr/local/bin/kolla_set_configs --check; echo $?</code>, diff the frontend against the copy, then apply in a window with no transfers in flight, with <code>kolla-ansible deploy -t glance -e kolla_serial=1</code> if glance must stay up on some hosts."
        verdict: "best"
        why: "This is the \"before\" verification of §3 (a copy of the frontend, genconfig, the check as root in each container, a diff). <code>deploy</code> runs the same tasks as <code>reconfigure</code> and honours <code>kolla_serial</code>, and the window avoids R24."
    see: "3-sequence-impact-risks-and-verification-of--t-svc-reconfigure"
  - title: "The first keystone reconfigure after moving the deploy host to 2026.1"
    situation: "Your cloud was deployed with 2026.1 on Ubuntu hosts with Docker, and the deploy host now runs 2026.2; <code>kolla-ansible upgrade</code> has not been run yet. You want to change one keystone option and plan <code>kolla-ansible reconfigure -i multinode -t keystone</code>, expecting nothing else to change because no other keystone setting moved."
    ask: "What would you do?"
    choices:
      - text: "Run it at any time: with no other change, only the keystone container restarts."
        verdict: "avoid"
        why: "The first 2026.2 check reports drift on every keystone container: its image (the 2026.2 tag), the <code>/etc/localtime</code> mount that 2026.2 no longer renders and the missing <code>TZ</code> variable. The 2026.2 code would also start <code>keystone_api</code> beside the old <code>keystone</code> container, on the 2026.2 image and without the upgrade tasks, which alone remove <code>keystone</code> <span class=\"ev ev-code\">CODE</span>."
      - text: "Run <code>kolla-ansible upgrade</code> (keystone included) first, in its own window; then plan the reconfigure, check the <code>services.d/keystone.cfg</code> diff, and apply a frontend change with <code>-t haproxy</code> afterwards."
        verdict: "best"
        why: "A <code>reconfigure</code> compares the image too, so it would move keystone to the 2026.2 image through the deploy path, without the database upgrade handlers of <code>roles/keystone/tasks/upgrade.yml</code> <span class=\"ev ev-code\">CODE</span>. The upgrade also replaces <code>keystone</code> with <code>keystone_api</code>, with Keystone down meanwhile (R36). A changed frontend is not applied by <code>-t keystone</code> in 2026.2, so it needs its own <code>-t haproxy</code> run (§3)."
      - text: "Add <code>--limit control01</code> to restart only one host."
        verdict: "risky"
        why: "<code>--limit</code> narrows every play to <code>control01</code>: the other keystone hosts keep the old configuration until a later run, and the loadbalancer hosts are not in the limit, so the frontend file waits too. It does not avoid the image change; it only splits the restarts over several runs."
    see: "11-reconfigure-a-single-service"
quiz:
  - q: "During <code>-t keystone reconfigure</code>, only the <code>keystone_fernet</code> container drifted on a host. What restarts on that host?"
    options: ["Only <code>keystone_fernet</code>", "All the keystone containers of that host"]
    answer: 0
    explain: "Since 2025.1: the shared check step notifies the restart handler of each changed container only; loop-notify is gone <span class=\"ev ev-code\">CODE</span>."
    see: "11-reconfigure-a-single-service"
  - q: "Can you restart keystone one host at a time with <code>kolla-ansible reconfigure -t keystone -e kolla_serial=1</code>?"
    options: ["Yes", "No: <code>reconfigure</code> always passes <code>kolla_serial=0</code> after your <code>-e</code>; use <code>deploy -e kolla_serial=1</code>"]
    answer: 1
    explain: "The 2025.1 CLI adds <code>kolla_serial=0</code> to <code>reconfigure</code> and <code>upgrade</code> after the user's extra vars, and the last value wins <span class=\"ev ev-code\">CODE</span>."
    see: "11-reconfigure-a-single-service"
  - q: "You changed a keystone frontend setting and ran <code>-t keystone reconfigure</code>. Does HAProxy now serve the new frontend?"
    options: ["Yes, handlers ignore tags", "No: the file is rewritten, but only a run with <code>-t haproxy</code> or no tag restarts HAProxy"]
    answer: 1
    explain: "The step that compares the HAProxy container carries only the loadbalancer play's tags, so it is skipped under <code>-t keystone</code>, and nothing notifies the HAProxy handlers <span class=\"ev ev-code\">CODE</span>."
    see: "3-sequence-impact-risks-and-verification-of--t-svc-reconfigure"
---

# Reconfigure a single service

What `kolla-ansible reconfigure -t <svc>` does in 2026.1 for one API service, with keystone as the command example:
after the gather-facts and group_by plays, which run on all hosts, the loadbalancer play runs on the loadbalancer hosts
(it rewrites the service's frontend file, and, **since 2025.1**, restarts nothing) and the service play on the
service hosts (the service's containers that drifted restart). **Since 2026.1:** the `common` role is gone; the
`logs`, `kolla_toolbox`, `cron` and `fluentd` plays that replace it carry their own tags, so a service tag runs none of
them. The page also says what a narrow tag touches besides the service, and what changes on the first 2026.1 run of a
cloud deployed by 2025.1.

The scenario sections are written for the [assumed deployment](index.md#assumed-deployment); the page uses the
[conventions of the command sections](index.md#conventions-used-by-the-command-sections), the definition of
[drift](index.md#drift) and the notion of [code guarantees and environment
dependence](index.md#code-guarantees-and-environment-dependence).

> [!NOTE]
> **Key answers**
>
> - **What restarts ([§1.1](#11-reconfigure-a-single-service)):** the service's containers that drifted, on every host
>   at once: **since 2025.1**, there is no loop-notify any more, and `reconfigure` always runs with
>   `kolla_serial=0`. To go host by host, use `deploy -e kolla_serial=N` or `--limit`.
> - **HAProxy ([§3](#3-sequence-impact-risks-and-verification-of--t-svc-reconfigure)):** since 2025.1, a service
>   tag rewrites the frontend file but never restarts HAProxy; the new frontend is applied by the next run with
>   `-t haproxy` (or no tag), backups first and the VIP holder last.
> - **First 2026.2 run on a 2026.1 cloud:** a service that `kolla-ansible upgrade` has not reached drifts on every
>   host: its image tag changes, and the reconfigure skips the role's upgrade tasks; its containers lose the
>   `/etc/localtime` mount and gain a `TZ` variable ([F35](../reference/findings.md#f35)). Upgrade it first ([§3](#3-sequence-impact-risks-and-verification-of--t-svc-reconfigure)).
> - **Keep the frontend file untouched:** `--skip-tags haproxy` ([§1.2](#12-avoid-touching-haproxy-during-a-service-run)).

> [!WARNING]
> [R8](../risk/risk-register.md#r8): a changed `services.d/<svc>*.cfg` restarts HAProxy on every loadbalancer host
> (backups together, then the VIP holder) at the next `-t haproxy` or untagged run, not during the `-t <svc>` run that
> wrote it — see [§1.2](#12-avoid-touching-haproxy-during-a-service-run) and
> [§3](#3-sequence-impact-risks-and-verification-of--t-svc-reconfigure).

## 1. Commands

### 1.1 Reconfigure a single service

```bash
kolla-ansible reconfigure -i multinode -t keystone
```

`reconfigure` sets `kolla_action=reconfigure` and `kolla_serial=0` (`kolla_ansible/cli/commands.py:143-155`).

- **Scope:**
  - loadbalancer play: keystone frontend only, on the loadbalancer hosts (`site.yml:147-162`; keystone include
    `site.yml:259-264`, inside a block that runs only when `enable_haproxy` is set and `kolla_action` is `deploy`,
    `reconfigure`, `upgrade` or `config`, `site.yml:164-173`); the final loadbalancer check step is skipped under a
    service tag (`site.yml:385-391`);
  - keystone play (`site.yml:536-547`): config, check-containers, bootstrap (db sync), a handler flush (restarts happen
    here), Fernet key distribution, Keystone registration, and identity-provider registration when
    `enable_keystone_federation` is true (`roles/keystone/tasks/deploy.yml:2-28`; `reconfigure.yml` only imports
    `deploy.yml`). **Since 2025.1:** the role has a `check.yml`, used only by the new `kolla-ansible check` command.
    None of the plays that replace `common` runs: they carry the tags `common`, `logs`, `kolla_toolbox`, `cron` and
    `fluentd` (`site.yml:84-140`; [F2](../reference/findings.md#f2)). Unlike glance, placement,
    cinder, heat and neutron, which register first (e.g. `roles/glance/tasks/deploy.yml:2-3`), keystone registers last.
- **Restarts:**
  - not haproxy: since 2025.1 ([§3](#3-sequence-impact-risks-and-verification-of--t-svc-reconfigure));
  - per container: **since 2025.1**, the shared check step (`roles/keystone/tasks/check-containers.yml:2-4`,
    `roles/service-check-containers/tasks/main.yml:4-42`) notifies the restart handler of each keystone container that
    drifted, and only of those (`keystone`, `keystone_fernet` and `keystone_ssh`, all three `enabled: true`
    unconditionally, `roles/keystone/defaults/main.yml:6,39,58`; **since 2026.1**, `keystone_httpd` too when
    `enable_keystone_federation` is true, `:49-51`). Hosts without drift do not restart. Drifted
    hosts restart in parallel: the keystone play reads `serial: '{{ kolla_serial|default("0") }}'` (`site.yml:541`),
    and `reconfigure` always passes `kolla_serial=0` after the user's `-e` (`kolla_ansible/cli/commands.py:20-22,
    :136`; [F19](../reference/findings.md#f19)), so a change common to all hosts (globals, `keystone.conf`, a new
    image) restarts the changed keystone containers on all keystone hosts at once. To stage it, run `kolla-ansible
    deploy -t keystone -e kolla_serial=1`, which runs the same tasks, or split the hosts with `--limit`.
- **One-shot:** the `bootstrap_keystone` db sync container, once (`run_once`,
  `roles/keystone/tasks/bootstrap_service.yml:34-52`); the Fernet bootstrap container only when no host runs
  `keystone_fernet` (`:53-76`). Fernet keys are re-distributed (`roles/keystone/tasks/deploy.yml:19-20`).
- **Impact:** if restarted, keystone restarts on all drifted hosts at once; [NOT AVAILABLE] whether authentication fails
  meanwhile, and for how long ([Risk register R19](../risk/risk-register.md#r19)).

### 1.2 Avoid touching HAProxy during a service run

```bash
kolla-ansible reconfigure -i multinode -t nova --skip-tags haproxy
```

- `--skip-tags haproxy` drops the whole loadbalancer play, including the per-service frontend includes: `haproxy` is
  a play tag (`site.yml:157-160`), inherited by every task of the play ([Tags
  §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code)).
- **Since 2025.1:** a service tag no longer restarts HAProxy in any case ([Tags
  §2.2](../risk/tags.md#22-handlers-ignore-tags-code)), so `--skip-tags haproxy` now only keeps the frontend file as
  it is. Use it when frontends are not meant to change, so that a later `-t haproxy` run does not pick up a frontend
  change you did not intend.

## 2. Execute a service-specific tag: implicit effects

Even with a narrow tag, the code guarantees that the run also touches:

| Implicit effect | Mechanism | Evidence |
|---|---|---|
| **HAProxy frontend files of the service, on all loadbalancer hosts**; **no** HAProxy restart (since 2025.1) | loadbalancer play includes `<svc>/loadbalancer.yml` under the same tag; that file imports `loadbalancer-config` with `tags: always`, which imports `haproxy-config` (and `proxysql-config` when `enable_proxysql`). With `haproxy_single_external_frontend` (default `false`), the service's block of `external-frontend-map` is also written. **Since 2025.1:** these tasks notify no handler; the restart comes from the loadbalancer `check-containers` step at the end of the play, which carries only the play tags | `site.yml:147-391`, `roles/keystone/tasks/loadbalancer.yml:9-14`, `roles/loadbalancer-config/tasks/main.yml:2-10`, `roles/haproxy-config/tasks/main.yml:2-21,23-49`, `site.yml:385-391`; [fact sheet A §1.9](../reference/factsheets/a-infra-lb-ovn.md#19-what-exactly-happens-in-the-haproxy-play-for--t-service-and--t-haproxy); [Tags §2.2–2.3](../risk/tags.md#22-handlers-ignore-tags-code) |
| **The `logs`, `kolla_toolbox`, `cron` and `fluentd` plays on every host of the service play**: **still not in 2026.1** | No role has a `meta/` directory (no meta dependency on them). **Since 2026.1:** the `common` role is gone; four plays on the `kolla_logs`, `kolla_toolbox`, `cron` and `fluentd` groups replace it, tagged `common` and `logs`, `common` and `kolla_toolbox`, `cron`, and `fluentd`, so they run only under those tags or a run without tags ([F2](../reference/findings.md#f2)) | `site.yml:84-140`, `roles/cron/tasks/main.yml:2-3`; [Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code) |
| **Keystone registration** (services, endpoints, projects, users, roles of those users, grants) | `register.yml` imports `service-ks-register` from `deploy.yml`, which `reconfigure.yml` imports | `roles/glance/tasks/register.yml:2-8`, `roles/service-ks-register/tasks/main.yml:3-139` |
| **DB creation/grants and DB schema sync** for most services, Neutron included (its `bootstrap_neutron` container has no `when`, [Reconfigure Neutron §2](reconfigure-neutron.md#2-execution-and-targets)) | `bootstrap.yml` imported by `deploy.yml` | [CODE] 14 one-shot container runs on a no-change redeploy of this service set (cell0 mapped; MariaDB, RabbitMQ and Fernet keys already bootstrapped): 8 DB-sync bootstraps (keystone, glance, placement, nova API, nova cell, neutron, cinder, heat) + map_cell0 + list_cells for cell0 (`roles/nova/tasks/map_cell0.yml:35-42`) + 2× list_cells, counted from each role's `bootstrap_service.yml` (`roles/keystone/tasks/bootstrap_service.yml:34-52`, `roles/glance/tasks/bootstrap_service.yml:20-38`, `roles/placement/tasks/bootstrap_service.yml:2-20`, `roles/neutron/tasks/bootstrap_service.yml:2-21`, `roles/cinder/tasks/bootstrap_service.yml:2-20`, `roles/heat/tasks/bootstrap_service.yml:2-30`; nova: [Reconfigure Nova §1.1](reconfigure-nova.md#11-reconfigure-nova-control-plane-and-computes), [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table)), + **since 2025.1**, the libvirt image check of nova-cell, `libvirt_version_check`, on the first compute (`roles/nova-cell/tasks/version-check.yml:9-27`; the second, `nova_libvirt_script_check`, is gone since 2026.2; run from `roles/nova-cell/tasks/deploy.yml:6-7` when `enable_nova_libvirt_container`) |
| **RabbitMQ user/vhost** (nova-cell only) | `service-rabbitmq`, imported from `nova-cell/tasks/bootstrap.yml` | `roles/nova-cell/tasks/bootstrap.yml:39-40`, `roles/nova-cell/tasks/rabbitmq.yml:3-31` |
| **Global MariaDB variable toggle** (`-t glance`) | `log_bin_trust_function_creators` 1→0 around the glance DB sync, unless `use_preconfigured_databases` | `roles/glance/tasks/bootstrap_service.yml:2-18,40-56`; [fact sheet C §1](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#1-glance) |
| **Fernet key redistribution** (`-t keystone`) | `distribute_fernet.yml` | `roles/keystone/tasks/deploy.yml:19-20`; [fact sheet B §3.6](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#36-fernet-key-lifecycle-fact-unless-marked) (re-run on reconfigure: [§3.7](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#37-bootstrap-db-and-registration-what-re-runs-on-reconfigure)) |
| **Actions on hosts outside `--limit`** | `delegate_to` to `groups[...][0]`: Neutron DB bootstrap on neutron-server[0], cell discovery on conductor[0], RabbitMQ user creation on the first host of the cell's RPC (and notify) group, the libvirt image checks on the first compute | `roles/neutron/tasks/bootstrap.yml:14-15`, `bootstrap_service.yml:20-21`; `roles/nova-cell/tasks/discover_computes.yml:5-6`, `wait_discover_computes.yml:61`; `roles/nova-cell/tasks/rabbitmq.yml:17,28`, `roles/service-rabbitmq/tasks/main.yml:4`; `roles/nova-cell/tasks/version-check.yml:27,34`; [Add a compute node §2](add-a-compute-node.md#2-add-a-compute-node) |
| **SIGHUP to every nova-scheduler** (`-t nova`/`nova-api`) | refresh play, on `deploy` and `reconfigure` | `nova.yml:152-173` |

What a service tag does **not** do: it never touches MariaDB, RabbitMQ or memcached *containers* (other plays), never
the HAProxy, keepalived or ProxySQL containers (since 2025.1), and never OVS (unless `-t openvswitch`), nor the
fluentd, kolla_toolbox and cron containers. Under `-t haproxy` or a no-tag run, the loadbalancer role's
containers (HAProxy, keepalived, ProxySQL when enabled and `haproxy_ssh` when `enable_letsencrypt` is set,
`roles/loadbalancer/defaults/main.yml:2-36`) are checked, and that check also covers every frontend file written by
earlier service runs.

[CODE] `-t haproxy reconfigure` on an unchanged cloud: the loadbalancer role on the 2 loadbalancer hosts
(`site.yml:147-162`, `inventory/multinode:74-75`); the `logs`, `kolla_toolbox`, `cron` and `fluentd` plays do not
run (`site.yml:84-140`). **Since 2026.1:** the play holds 35 frontend `include_role` tasks, not 38 (the
influxdb, venus and zun frontends are gone with their roles). All 35 are evaluated; 12 run (placement's, which has no
`when`, and the 11 whose condition is true for this service set: cinder, glance, heat, horizon, keystone, mariadb,
memcached, neutron, nova, nova-cell, rabbitmq) and the other 23 are skipped by their `when` (`site.yml:170-384`;
defaults in `group_vars/all/`); then the loadbalancer
`check-containers` step runs (`site.yml:385-391`). Restarts follow only a container that the check reports changed
([Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code)); [NOT AVAILABLE] whether any does on an unchanged
cloud.

## 3. Sequence, impact, risks and verification of `-t <svc> reconfigure`

For an API service such as keystone, glance, cinder, heat or placement:

1. The gather-facts and group_by plays run on all hosts (`tags: always`, `site.yml:2-71`).
2. loadbalancer play, on the loadbalancer hosts: only the `<svc>` include runs and renders `services.d/<svc>*.cfg`.
   The loadbalancer role's own tasks and the final `check-containers` step carry only the play tags (`haproxy`,
   `keepalived`, `loadbalancer`), not the `<svc>` tag, so they are skipped [CODE] (`site.yml:157-162,385-391`;
   [Tags §2.3](../risk/tags.md#23-include_role--tags-always-inside-the-haproxy-play-code)). **Since 2025.1:**
   nothing in this run restarts HAProxy, even if the file changed; the next `-t haproxy` (or untagged) run finds the
   difference through `kolla_set_configs --check` (`services.d/` is copied into the container,
   `roles/loadbalancer/templates/haproxy/haproxy.json.j2:17-18`) and restarts HAProxy on every loadbalancer host,
   staged [CODE]: the hosts are grouped by whether they hold the VIP (`roles/loadbalancer/handlers/main.yml:9-34`);
   HAProxy stops and starts on all backups together and the play waits for `haproxy_monitor_port`
   (`:54-68`, `:90-119`); then it stops and starts on the VIP holder and waits again (`:181-195`, `:226-254`)
   ([R8](../risk/risk-register.md#r8); [HAProxy + Keepalived](../components/haproxy-keepalived.md#before-and-after-a-run)).
   Whether the VIP moves meanwhile is [NOT AVAILABLE].
3. Service play, on the service hosts: Keystone registration (`run_once`) → config → check-containers →
   DB/user creation and the DB-sync container on the first host → flush (e.g. `roles/glance/tasks/deploy.yml:2-20`;
   placement runs its clone step before config, `roles/placement/tasks/deploy.yml:2-19`). Every drifted container
   restarts, on all hosts at once (`kolla_serial=0`). Keystone is the exception in order: it registers last
   ([§1.1](#11-reconfigure-a-single-service)).

**First 2026.1 run on a cloud deployed by 2025.1** [CODE]:

- If `kolla-ansible upgrade` has not reached the service, its image changes: `openstack_release` defaults to `2026.1`
  (`group_vars/all/common.yml:309-312`), the check compares the image (`module_utils/kolla_container_worker.py:89-132`),
  and the handler recreates the container on the 2026.1 image (`module_utils/kolla_docker_worker.py:358-378`), through
  the deploy path, without the role's upgrade tasks (e.g. `roles/keystone/tasks/upgrade.yml:35-48`). Upgrade it first.
- On Debian and Ubuntu hosts, every container that a 2025.1 run created still has the `/etc/timezone` volume, which
  2026.1 no longer renders (commit `536f4ae1a`; e.g. `roles/memcached/defaults/main.yml:33-34`): it differs and is
  recreated ([Predict and inspect a run §2](predict-a-run.md#2-the-first-20262-run-on-a-cloud-deployed-by-20261)). The
  unit template is unchanged since 2025.1 (`module_utils/kolla_systemd_worker.py:20-40`), so a unit that a 2025.1 run
  wrote does not drift.
- Config changes made by the 2026.1 templates restart the service even when the operator changed nothing, for example
  `rabbit_qos_prefetch_count = 50` in the services that use RabbitMQ ([RabbitMQ](../components/rabbitmq.md)) and the
  `lstrip_blocks` rendering of operator overrides ([F27](../reference/findings.md#f27)). So the first run on a service
  not yet upgraded restarts or recreates it on all its hosts at once.
- Whether the frontend files of the services render differently under 2026.1 is [NOT AVAILABLE] (not rendered here);
  the diff of the verification below shows it.

- **Interruption:** the service API is unavailable while its drifted containers restart on all drifted hosts at once.
  A config drift goes through a systemd `RestartUnit` of the container's unit, a container drift (image, volumes,
  dimensions) through a stop, remove and start (`module_utils/kolla_docker_worker.py:358-380`, `:432-448`,
  `:455-475`; `module_utils/kolla_systemd_worker.py:107-126`). Either way the stop is the unit's
  `ExecStop=/usr/bin/<engine> stop <name> -t <graceful_timeout>` (`module_utils/kolla_systemd_worker.py:33`), with
  `docker_graceful_timeout`, 60 s by default, passed through `docker_common_options` (`group_vars/all/common.yml:55,67`):
  up to 60 s between SIGTERM and SIGKILL, then the start.
- **VM impact:** these services restart none of the containers that [Tags
  §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites) traces to running VMs
  [CODE]; any other effect on VMs is [NOT AVAILABLE]. In-flight glance or cinder transfers are SIGKILLed if still
  running `docker_graceful_timeout` (60 s by default) after SIGTERM ([R24](../risk/risk-register.md#r24)). Of the tags
  in Tags §3.1, the ones that can restart those containers are `nova`, `nova-cell`, `neutron`, `openvswitch`, `ovn`
  (with `ovn-controller` and `ovn-db`), `iscsi` and `baremetal` (run by `bootstrap-servers` through
  `openstack.kolla.baremetal`, `kolla-host.yml:5-15`, not `reconfigure`; Docker restart,
  [R14](../risk/risk-register.md#r14)) [CODE]; what those restarts do to running VMs is [NOT AVAILABLE]. Running on
  computes is not the test: the `logs`, `kolla_toolbox`, `cron` and `fluentd` plays run on every compute
  (`inventory/multinode:49-54`, `:183-193`) but restart only fluentd, kolla_toolbox and cron. `chrony` still has no role or play.
- **Risks:** [R8](../risk/risk-register.md#r8) (HAProxy restart at the next `-t haproxy` run),
  [R19](../risk/risk-register.md#r19) (Keystone), [R20](../risk/risk-register.md#r20) (glance file backend),
  [R23](../risk/risk-register.md#r23) (`--limit` on a large inventory), [R24](../risk/risk-register.md#r24) (SIGKILL
  after `docker_graceful_timeout`).
- **Verification:**
  - before: copy `/etc/kolla/haproxy/services.d/<svc>*.cfg` from a loadbalancer host, run
    `kolla-ansible genconfig -i multinode -t <svc>`, then `docker exec -u root <c> /usr/local/bin/kolla_set_configs
    --check; echo $?` in each `<svc>` container (without `-u root` it exits 2 in images that run as a service user,
    e.g. glance-api; [Kolla images §3.4](../concepts/kolla-images.md#34-running-it-by-hand-needs-root)) and diff the
    frontend against the copy;
  - **`genconfig` and the frontend** [CODE]: `genconfig` runs with `kolla_action=config`
    (`kolla_ansible/cli/commands.py:128-140`), for which the loadbalancer block also runs (`site.yml:164-173`) and
    writes `services.d/<svc>*.cfg` (`roles/haproxy-config/tasks/main.yml:2-21`), while the loadbalancer check step is
    skipped (`site.yml:385-391`). In 2026.2 a `-t <svc> reconfigure` does not apply the frontend either, with or
    without `genconfig` first: the new frontend reaches HAProxy only through a `-t haproxy reconfigure` (or a run
    without tags). The service containers are not affected: their check step does run;
  - after: `openstack endpoint list --service <name>` is unchanged for each Keystone service the role registers (each
    `name` in `<svc>_ks_services`, e.g. `cinder` (type `block-storage`, since 2025.1) and `cinderv3` for cinder (`roles/cinder/defaults/main.yml:319-325`), `heat`
    and `heat-cfn` for heat (`roles/heat/defaults/main.yml:235-247`)), the API answers through the VIP, and the
    container start times show which hosts restarted (`kolla_container_engine` defaults to `docker`,
    `group_vars/all/common.yml:221`; with Podman, use `podman`).

## Related

- [Risk register](../risk/risk-register.md) — the risks this page names: [R8](../risk/risk-register.md#r8) (HAProxy
  restart), [R19](../risk/risk-register.md#r19) (Keystone), [R20](../risk/risk-register.md#r20) (glance file backend),
  [R23](../risk/risk-register.md#r23) (`--limit` on a large inventory), [R24](../risk/risk-register.md#r24) (SIGKILL
  after `docker_graceful_timeout`) and [R14](../risk/risk-register.md#r14) (Docker restart by `bootstrap-servers`)
- [Technical findings](../reference/findings.md) — [F2](../reference/findings.md#f2) (the plays that replace
  `common`) and [F19](../reference/findings.md#f19) (`reconfigure` cannot be batched)
- [Keystone](../components/keystone.md) — service card and where to look for the service of the §1.1 example
- [HAProxy + Keepalived](../components/haproxy-keepalived.md) — service card and where to look for HAProxy, including
  the staged restart order and the loadbalancer play under a service tag
- [Pre-execution checklist](pre-execution-checklist.md) — the checks before every production run
- [Predict and inspect a run](predict-a-run.md) — `genconfig` and the exit codes of `kolla_set_configs --check`, used
  in the verification of §3
- [Tags §2](../risk/tags.md#2-ansible-29-semantics-that-kolla-relies-on) — the semantics behind the implicit effects:
  tag inheritance, handlers that ignore tags, the haproxy play, the end of loop-notify
- [Command quick lookup by tag](command-quick-lookup.md) — hosts touched, possible restarts and one-shot containers
  per tag
- [2026.1 reconfigure a single service](../../2026.1/operations/reconfigure-a-service/) — the same page for 2026.1
