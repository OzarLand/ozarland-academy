---
title: Risk register
description: 35 potentially dangerous operations on a running Kolla-Ansible 2026.2 platform, with impact, likelihood, severity, precautions and evidence.
tags: [risk, nova, libvirt, neutron, openvswitch, ovn, haproxy, proxysql, mariadb, rabbitmq, memcached, keystone, glance, octavia, valkey, iscsi, kolla-toolbox, deploy, reconfigure, upgrade, pull, stop, destroy, bootstrap-servers, migrate-container-engine, mariadb-recovery, genconfig, prechecks, quorum-queues, systemd, serial, limit, images, inventory]
remember:
  - "Rated Critical: <code>openvswitch_vswitchd</code> restart or recreate (R7), image tag change run with <code>deploy</code> instead of <code>upgrade</code> (R12), <code>bootstrap-servers</code> re-run (R14), <code>stop</code> (R15), <code>destroy</code> (R16) and, since 2025.1, <code>migrate-container-engine</code> (R31)."
  - "Since 2025.1 (R1): a config change touching nova-compute restarts <code>nova_compute</code> only, on every affected compute, all at once with the default serial 0; loop-notify no longer restarts <code>nova_libvirt</code> and <code>nova_ssh</code> with it. <span class=\"ev ev-code\">CODE</span>"
  - "Since 2025.1 (R32): <code>reconfigure</code> and <code>upgrade</code> always run with <code>kolla_serial=0</code>, whatever you pass with <code>-e</code>; batch with <code>deploy -e kolla_serial=N</code> or <code>--limit</code>. <span class=\"ev ev-code\">CODE</span>"
  - "R26 in 2026.2: every container that 2026.1 created loses its <code>/etc/localtime</code> mount and gains a <code>TZ</code> variable, so the first 2026.2 run recreates the whole cloud, on every OS family. <span class=\"ev ev-code\">CODE</span>"
  - "Since 2026.2: R36, <code>upgrade</code> removes <code>keystone</code> on every Keystone host before <code>keystone_api</code> starts, so Keystone is down cloud-wide for a while; R37, one availability zone set in the inventory makes every <code>deploy</code> and <code>reconfigure</code> purge hosts from all AZ aggregates. <span class=\"ev ev-code\">CODE</span>"
scenarios:
  - title: "A new image tag on a running cloud"
    situation: "You must move your production cloud from 2026.1 to 2026.2. A colleague has already changed the release in <code>globals.yml</code> and proposes to run <code>kolla-ansible deploy</code>, \"since deploy is idempotent anyway\"."
    ask: "What would you do?"
    choices:
      - text: "Run <code>kolla-ansible deploy</code> with the new release, as proposed."
        verdict: "avoid"
        why: "This is R12, rated Critical <span class=\"ev ev-code\">CODE</span>: every container is recreated (fleet-wide), and the upgrade-only steps (the Nova reload plays and online data migrations, the Neutron rolling expand and contract) do not run. For Neutron, <code>bootstrap_neutron</code> runs <code>neutron-db-manage … upgrade head</code> with the new image before the handlers restart the old <code>neutron_server</code> containers."
      - text: "Run <code>kolla-ansible upgrade -e kolla_serial=1</code> to go one host at a time."
        verdict: "risky"
        why: "<code>upgrade</code> is the right action, but in 2026.2 the command adds its own <code>kolla_serial=0</code> after yours, so the run is not batched (R32, F19). It also skips the checks of <code>prechecks</code>, and every Keystone host still loses its <code>keystone</code> container at the same time (R36)."
      - text: "Run <code>kolla-ansible pull</code> and <code>prechecks</code> first, then <code>upgrade</code> with per-service tags or <code>--limit</code> batches, with the Keystone step announced as an outage."
        verdict: "best"
        why: "These are the precautions for R12 (<code>pull</code> then <code>upgrade</code>; per-service tags), with the batching that still works in 2026.2 (<code>--limit</code>, R32), plus <code>prechecks</code> for the queue checks (R27), the RabbitMQ version step (R28) and the new host OS and <code>proxysql-ca.pem</code> checks, and the Keystone outage planned (R36)."
    see: "r12"
  - title: "The first reconfigure after the upgrade"
    situation: "Your Docker cloud on Ubuntu was upgraded from 2026.1 to 2026.2 last week with <code>-t</code> limited runs, service by service; the Neutron and Open vSwitch roles were left out of it. Today you must change one Keystone option, and a colleague plans an untagged <code>kolla-ansible reconfigure</code> in business hours, \"since only keystone.conf changes\"."
    ask: "What would you do?"
    choices:
      - text: "Run the untagged <code>reconfigure</code> as planned."
        verdict: "avoid"
        why: "This is R26 <span class=\"ev ev-code\">CODE</span>: every container that the 2026.2 code has not recreated still mounts <code>/etc/localtime</code> and has no <code>TZ</code> variable, so the check recreates it, <code>openvswitch_vswitchd</code> included (R7); the Neutron and Open vSwitch images also still carry the 2026.1 tag, so they move to 2026.2 through the deploy path (R12)."
      - text: "Run <code>reconfigure -t keystone</code> only, and plan <code>upgrade -t neutron,openvswitch</code> for the roles left out, with <code>--limit</code> batches."
        verdict: "best"
        why: "A Keystone tag keeps the run to the Keystone play (R19); the roles the upgrade did not reach need their upgrade, planned like an image change: per role, in <code>--limit</code> batches, OVS hosts one at a time (R26, R7, R32)."
      - text: "Run the untagged <code>reconfigure</code> with <code>-e kolla_serial=1</code>."
        verdict: "risky"
        why: "In 2026.2 <code>reconfigure</code> ignores <code>kolla_serial</code> (R32), so the run is still one batch, and it still recreates every container that the 2026.2 code has not touched (R26)."
    see: "r26"
  - title: "Prechecks fail on the queues"
    situation: "Before the upgrade to 2026.2, <code>kolla-ansible prechecks</code> fails on the RabbitMQ queue check: some <code>reply_</code> and fanout queues of your cloud, first deployed before 2025.1, are still classic queues. A colleague wants to set <code>om_enable_rabbitmq_quorum_queues: false</code>, or else skip the tag <code>rabbitmq-ha-precheck</code>, and run <code>upgrade</code>."
    ask: "What would you do?"
    choices:
      - text: "Skip the precheck tag and upgrade."
        verdict: "avoid"
        why: "This is R27 <span class=\"ev ev-code\">CODE</span>: the services render quorum, transient quorum and stream fanout whatever the queues are, and the first 2026.2 run recreates them (R26); what oslo.messaging then does with the remaining classic queues is <span class=\"ev ev-na\">NOT AVAILABLE</span>."
      - text: "Migrate the queues first, as the precheck message asks (a manual procedure that it says may take several hours), then rerun <code>prechecks</code>."
        verdict: "best"
        why: "In 2026.2 quorum queues are the only choice: the precheck asserts the queue types with no switch, and its message calls the migration manual (R27)."
      - text: "Set <code>om_enable_rabbitmq_quorum_queues: false</code> and rerun <code>prechecks</code>."
        verdict: "avoid"
        why: "The variable has not existed since 2025.1 <span class=\"ev ev-code\">CODE</span>: nothing reads it, the templates always render quorum queues, and the precheck still fails (R27)."
    see: "r27"
quiz:
  - q: "Which of these operations is rated Critical?"
    options: ["<code>kolla-ansible migrate-container-engine</code> (R31)", "<code>kolla-ansible genconfig</code> (R29)"]
    answer: 0
    explain: "The risks rated Critical are R7, R12, R14, R15, R16 and R31. <code>migrate-container-engine</code> stops every container on every baremetal host and asks for no confirmation; <code>genconfig</code> restarts nothing, its risk (R29) is drift."
    see: "r31"
  - q: "A nova-compute config change is applied by <code>reconfigure</code> with the defaults. What restarts?"
    options: ["<code>nova_compute</code> on every affected compute, all at once", "<code>nova_compute</code>, <code>nova_libvirt</code> and <code>nova_ssh</code>, one compute at a time"]
    answer: 0
    explain: "This is risk R1: in 2026.1 only the container whose check reports a change restarts, and <code>reconfigure</code> always runs with serial 0, one batch."
    see: "r1"
  - q: "You run <code>kolla-ansible reconfigure -e kolla_serial=2</code>. How many hosts does each play take at once?"
    options: ["Two", "All of them: the command passes <code>kolla_serial=0</code> after your <code>-e</code>"]
    answer: 1
    explain: "This is R32 (F19): the CLI adds <code>kolla_serial=0</code> to <code>reconfigure</code> and <code>upgrade</code>, after the user's extra vars, and the later value wins. <code>deploy -e kolla_serial=2</code> runs the same tasks in batches."
    see: "r32"
  - q: "An <code>upgrade</code> fails the RabbitMQ version check. What has already happened?"
    options: ["Nothing: the check runs before any play", "The plays before the RabbitMQ play (logs, kolla_toolbox, cron, fluentd, loadbalancer, Valkey, MariaDB, memcached, …) have already run"]
    answer: 1
    explain: "The check is inside the RabbitMQ role, whose plays come after those in <code>site.yml</code>; a failed <code>run_once</code> assert fails every host of the play and ends the playbook (R28)."
    see: "r28"
---

# Risk register

Potentially dangerous operations on a running Kolla-Ansible 2026.2 platform: their impact and the precautions to take
before running them. Ratings are relative to a production cloud with running VMs. The risk IDs are those of the earlier
studies; each entry says whether the risk still applies to 2026.2, with the code that shows it. R31 to R33 came with the
2025.1 study, R34 and R35 with the 2026.1 study; R36 and R37 are new in this one.

> [!NOTE]
> **Key answers**
>
> - **37 risks (R1–R37)**, each with what actually happens, its blast radius, VM and API impact, likelihood, severity,
>   precautions and evidence ([Matrix](#matrix)).
> - **Rated Critical:** [R7](#r7) (`openvswitch_vswitchd` restart or recreate), [R12](#r12) (changing the image tag and
>   running `deploy` instead of `upgrade`), [R14](#r14) (`bootstrap-servers` re-run on a live host), [R15](#r15)
>   (`kolla-ansible stop`), [R16](#r16) (`kolla-ansible destroy`) and, new, [R31](#r31) (`kolla-ansible
>   migrate-container-engine`).
> - **Computes and VMs:** [R1](#r1). Since 2025.1: a config change touching nova-compute restarts `nova_compute`
>   only, on every affected compute, all at once with the default serial 0; `nova_libvirt` restarts only when its own
>   files, image or container definition change, as on the first 2026.2 run ([R26](#r26)). Whether live migrations in
>   flight fail and whether running VMs keep running are [NOT AVAILABLE].
> - **Network data plane:** [R6](#r6) (with `enable_neutron_agent_ha: yes` and, **since 2026.1**, only when
>   `neutron_agents_wrappers` is turned off, the L3 agent wrapper runs `neutron-netns-cleanup --force --agent-type l3`
>   before the agent starts), [R7](#r7) and [R33](#r33) (the OVN chassis move to the Southbound relays); whether VM
>   traffic is interrupted is [NOT AVAILABLE].
> - **Since 2026.1:** [R34](#r34) (an upgrade that reaches other services before `kolla_toolbox` runs its 2026.1
>   image, [F23](../reference/findings.md#f23)) and [R35](#r35) (no `iscsid` on the computes for an iSCSI backend
>   without LVM, [F28](../reference/findings.md#f28)).
> - **Since 2026.2:** [R36](#r36) (Keystone is down cloud-wide while `upgrade` replaces `keystone` with
>   `keystone_api`, [F34](../reference/findings.md#f34)) and [R37](#r37) (an availability zone in the inventory purges
>   hosts from every AZ aggregate, [F37](../reference/findings.md#f37)); the first 2026.2 run recreates every container
>   for the removed `/etc/localtime` mount and the new `TZ` variable ([R26](#r26), [F35](../reference/findings.md#f35));
>   the Neutron legacy upgrade path is gone ([R12](#r12)).
> - **Since 2026.1:** `-t common` reaches
>   only two of the four plays that replace the `common` role, so [R25](#r25) applies again in part; RabbitMQ moves to
>   4.2, a step the version check allows from 4.0 and 4.1 ([R10](#r10), [R28](#r28)); MariaDB moves to 11.4 and
>   `galera.cnf` changes ([R9](#r9)); Octavia's jobboard needs Valkey, since Redis is gone ([R30](#r30)); a RabbitMQ
>   change no longer reaches the Nova cell mappings ([R3](#r3), [F32](../reference/findings.md#f32)); a Docker proxy
>   change now restarts Docker ([R14](#r14)).
> - **Since 2025.1, and unchanged:** `migrate-container-engine` ([R31](#r31)); `reconfigure` and `upgrade` cannot be
>   batched with `kolla_serial` ([R32](#r32), [F19](../reference/findings.md#f19)); the OVN Southbound relays are on
>   by default ([R33](#r33)); loop-notify is gone, so [R1](#r1), [R5](#r5) and [R13](#r13) restart fewer containers;
>   a tagged service run no longer restarts HAProxy ([R8](#r8), [R29](#r29), [F18](../reference/findings.md#f18));
>   ProxySQL carries the database traffic ([R8](#r8), [R9](#r9)); quorum queues are the only choice ([R27](#r27));
>   Swift is removed ([R21](#r21)); `destroy` keeps the inventories by their absolute paths ([R16](#r16)).
>   [R24](#r24) still does not hold as written.
> - **Likelihood × severity at a glance:** the [heat map](#heat-map-likelihood--severity).

- **Likelihood** = how likely the operation is to cause the impact *when the triggering condition is present*.
- **Severity** = worst realistic outcome.
- **Evidence** cites the 23.0.0 source lines, or the study section that cites them. Nothing was run. [NOT AVAILABLE]
  marks outcomes that the sources do not establish; they are left for the community to confirm.

## Matrix

| # | Risk | Likelihood | Severity |
|---|---|---|---|
| [R1](#r1) | Config change touching nova-compute | High | Medium–High |
| [R2](#r2) | Enabling or disabling a service with a logrotate or fluentd entry | High | Medium |
| [R3](#r3) | Changing RabbitMQ membership, password or port | Certain | High |
| [R4](#r4) | Changing memcached membership | Certain | High |
| [R5](#r5) | `ml2_conf.ini` override meant for neutron-server | Certain (neutron-server hosts only) | Medium |
| [R6](#r6) | `neutron_l3_agent` restart with `enable_neutron_agent_ha: yes` | Certain (if HA flag and no wrappers) | High |
| [R7](#r7) | `openvswitch_vswitchd` restart or recreate | Certain on image change | Critical |
| [R8](#r8) | HAProxy, ProxySQL or keepalived config change | Certain if changed | High |
| [R9](#r9) | MariaDB config change or image change | Certain if changed | High |
| [R10](#r10) | RabbitMQ image change (`upgrade`) | Certain on upgrade | Medium–High |
| [R11](#r11) | `kolla-ansible pull` | – | Low (bandwidth) |
| [R12](#r12) | Image tag change run with `deploy` instead of `upgrade` | Certain | Critical |
| [R13](#r13) | Rebuilt image under the same tag, then `deploy`/`reconfigure` without `pull` | – | Medium (drift) |
| [R14](#r14) | `bootstrap-servers` re-run on a live host | Medium | Critical |
| [R15](#r15) | `kolla-ansible stop` | Certain | Critical |
| [R16](#r16) | `kolla-ansible destroy` | Certain | Critical |
| [R17](#r17) | `prune-images` | Low | Low |
| [R18](#r18) | `mariadb-recovery` | Certain | High |
| [R19](#r19) | Keystone `reconfigure` | Certain if changed | Medium–High |
| [R20](#r20) | Glance reconfigure / deploy | Certain | Medium |
| [R21](#r21) | Changing the Glance backend on a running cloud (Swift removed) | High | High |
| [R22](#r22) | Inventory reordering | Medium | High |
| [R23](#r23) | Any run with `--limit` on a large inventory | Certain | Low (time), Medium (drift) |
| [R24](#r24) | Effective container stop timeout is 10 s (60 s since 2023.1) | Certain | Medium |
| [R25](#r25) | `-t common` believed to reconfigure fluentd/cron | High (applies again in part in 2026.2) | Medium (drift) |
| [R26](#r26) | First 2026.2 run on containers that the 2026.2 code has not touched | Certain (such containers) | High |
| [R27](#r27) | Quorum queues only, on a cloud with classic queues | Low after 2025.1 | High |
| [R28](#r28) | RabbitMQ version step refused by the version check | Low on the default images | High |
| [R29](#r29) | HAProxy frontend change written by `genconfig` or a tagged run | High | Medium (drift) |
| [R30](#r30) | Octavia with the amphora provider and no Valkey | Certain (default) | Medium |
| [R31](#r31) | `kolla-ansible migrate-container-engine` | Certain | Critical |
| [R32](#r32) | `reconfigure` or `upgrade` expected to honour `kolla_serial` | High | High |
| [R33](#r33) | First run with the OVN Southbound relays on: chassis move to the relays | Certain (OVN, relays off before) | Medium–High |
| [R34](#r34) | Services upgraded before `kolla_toolbox` runs its 2026.1 image (does not arise from a 2026.1 cloud) | Certain (such an order) | High |
| [R35](#r35) | iSCSI backend without LVM: no `iscsid` on the computes | Certain (such a backend) | High |
| [R36](#r36) | Keystone outage while `upgrade` replaces `keystone` with `keystone_api` (new) | Certain (on the upgrade) | High |
| [R37](#r37) | An availability zone in the inventory purges hosts from Nova aggregates (new) | Certain (once an AZ is set) | High |

<a id="r1"></a>

### R1 — Config change touching nova-compute

**Still applies to 2026.2, with the smaller reach of 2025.1** [CODE]: loop-notify is gone
([Tags §2.4](tags.md#24-loop-notify-is-gone-since-20251-code), [F1](../reference/findings.md#f1)), so only the container
whose check reports a change restarts.

| | |
|---|---|
| **Operation / trigger** | Any config change touching **nova-compute** (override, global flag, password, RabbitMQ list, the messaging options of [R27](#r27)) followed by `deploy`/`reconfigure` with a nova tag or no tag |
| **What actually happens** | `nova_compute` restarts on every affected compute, **all at once** (serial 0; `reconfigure` cannot be batched, [R32](#r32)). The config tasks notify nothing; `service-check-containers` compares every nova-cell container in one loop and then notifies `Restart <key> container` for the changed ones only, so `nova_libvirt` and `nova_ssh` restart only when their own files, image or container definition changed. They do on the first 2026.1 run on Debian and Ubuntu hosts ([R26](#r26)). `nova_libvirt` is a container only when `enable_nova_libvirt_container` is true, the default for `nova_compute_virt_type` `kvm`/`qemu` |
| **Blast radius** | all computes |
| **VM impact** | none from the libvirt side when only `nova_compute` restarts; when `nova_libvirt` restarts (retried up to 5 times: "when guests running, nova_libvirt will raise error even though it is removed"), [NOT AVAILABLE] whether live migrations in flight fail and whether running VMs keep running |
| **API impact** | nova-compute restarts on each host; [NOT AVAILABLE] how long it is down |
| **Likelihood** | High |
| **Severity** | Medium–High (High when `nova_libvirt` restarts too) |
| **Precautions** | `genconfig` + `diff`, then `deploy-containers --limit` in batches, or `deploy -e kolla_serial=<n>` (not `reconfigure`, [R32](#r32)); drain live migrations first; before a change that also reaches `nova_libvirt`, plan as R26 |
| **Evidence** | `roles/nova-cell/tasks/check-containers.yml:2-4`; `roles/service-check-containers/tasks/main.yml:4-42` (one compare loop, then a notify built from the changed items, `:34-42`); `roles/nova-cell/tasks/config.yml:127-144`; `roles/nova-cell/defaults/main.yml:5-23`; `roles/nova-cell/handlers/main.yml:86-108` (libvirt restart and retries), `:144-159` (nova-compute); `group_vars/all/nova.yml:4,14`; `nova.yml:125-147` (`serial` at `:140`); `kolla_ansible/cli/commands.py:20-22,151`; ansible-core 2.21.7 `lib/ansible/executor/playbook_executor.py:285-287` (serial 0 = one batch); [Tags §2.4](tags.md#24-loop-notify-is-gone-since-20251-code); [Nova deep dive §5](../components/nova-deep-dive.md#5-nova-libvirt-why-its-restart-is-special) |

<a id="r2"></a>

### R2 — Enabling or disabling a service with a logrotate or fluentd entry

**Still applies to 2026.2** [CODE]. **Since 2026.1:** the `common` role is gone; `fluentd.conf` is written by the
`fluentd` play (tag `fluentd`) and `logrotate.conf` by the `cron` play (tag `cron`), which `-t common` does not reach
([F2](../reference/findings.md#f2), [R25](#r25)). **Since 2025.1:** loop-notify is gone, so a fluentd-only change
restarts `fluentd` alone.

| | |
|---|---|
| **Operation / trigger** | Enabling or disabling a service that has a fluentd input entry (`fluentd_input_openstack_services`, e.g. barbican) or a logrotate entry (`enable_X` for most services) in `globals.yml`, then running the `fluentd` and `cron` plays (an untagged run, or `-t fluentd,cron`) |
| **What actually happens** | `fluentd.conf` (its `00-global` input lists the enabled OpenStack services; `td-agent.conf` in 2024.1) and `logrotate.conf` render differently on **every host of the `fluentd` and `cron` plays**; the shared check then finds `fluentd` and `cron` changed and restarts those two, each in its own play. With the `multinode` inventory these are the `control`, `network`, `compute`, `storage` and `monitoring` hosts. A tagged service run (`-t nova`), and in 2026.1 a `-t common` run, does **not** run these plays: the files keep the old content until a later untagged or `-t fluentd,cron` run. Nova/Cinder/Glance configs gain sections (e.g. `[barbican]`), so those services restart when their play runs. Since 2025.1: `enable_valkey` adds a fluentd input, and a uWSGI input lists the services that run under uWSGI |
| **Blast radius** | fleet-wide (untagged run or `-t fluentd,cron`); none for fluentd/cron on a tagged service run |
| **VM impact** | fluentd and cron are none of the containers that [Tags §3.1](tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites) traces to running VMs [CODE]; [NOT AVAILABLE] whether their restart affects VMs another way ([Apply `common` changes (fluentd, cron, kolla_toolbox) §3](../operations/apply-common-changes.md#3-how-common-actually-reaches-hosts)); Nova restarts as R1 |
| **API impact** | the services whose configs changed restart (stop with the `docker_graceful_timeout` of 60 s, then start; [R24](#r24)); [NOT AVAILABLE] how long their APIs are unavailable, and for how long logs are not collected while fluentd restarts |
| **Likelihood** | High |
| **Severity** | Medium |
| **Precautions** | Treat `enable_*` changes as fleet-wide changes. Roll out with `--limit` batches or `deploy -e kolla_serial=N` ([R32](#r32)); apply the logging side deliberately with `-t fluentd,cron` |
| **Evidence** | `site.yml:113-140` (the `cron` and `fluentd` plays, tags at `:122-123` and `:137-138`); `inventory/multinode:49-54`, `:183-187`; `roles/fluentd/tasks/config.yml:30-131` (fluentd.conf), `roles/cron/tasks/config.yml:20-86` (logrotate.conf), `roles/fluentd/defaults/main.yml:76-124` (fluentd service list), `roles/fluentd/templates/conf/input/13-uwsgi.conf.j2:2-6`, `roles/cron/tasks/check-containers.yml:2-4`; `roles/service-check-containers/tasks/main.yml:34-42`; `roles/nova-cell/templates/nova.conf.j2:270-275`; [Apply `common` changes §3](../operations/apply-common-changes.md#3-how-common-actually-reaches-hosts) |

<a id="r3"></a>

### R3 — Changing RabbitMQ membership, password or port

**Still applies to 2026.2** [CODE].

| | |
|---|---|
| **Operation / trigger** | Changing RabbitMQ group membership (adding/removing a controller), RabbitMQ password or port |
| **What actually happens** | `rpc_transport_url` and `notify_transport_url` (one entry per host of the `rabbitmq` group, with user, password and port) change in **every** messaging service on every host, so every container that renders them restarts: nova, neutron and the compute-side agents included. **Since 2026.1:** `Update cell` never runs, so the cell mapping keeps the old MQ URL ([F32](../reference/findings.md#f32)). Since 2025.1: only the containers whose files changed restart, but every messaging container renders the URL, so the reach is the same |
| **Blast radius** | all hosts |
| **VM impact** | `nova_compute` and neutron agent restarts; [NOT AVAILABLE] their effect on flows |
| **API impact** | yes |
| **Likelihood** | Certain |
| **Severity** | High |
| **Precautions** | Plan as a maintenance; batch with `--limit` or `deploy -e kolla_serial=N` ([R32](#r32)); verify RabbitMQ cluster health first; afterwards compare `nova-manage cell_v2 list_cells --verbose` with the conductors' `transport_url` and update the cell by hand if needed ([F32](../reference/findings.md#f32)) |
| **Evidence** | `group_vars/all/common.yml:271-285`; `roles/nova-cell/defaults/main.yml:267-282`, `roles/nova-cell/templates/nova.conf.j2:53`; `roles/nova-cell/tasks/create_cells.yml:31-33`, `:60-63` ([F32](../reference/findings.md#f32)); `roles/service-check-containers/tasks/main.yml:34-42` |

<a id="r4"></a>

### R4 — Changing memcached membership

**Still applies to 2026.2** [CODE]; **since 2026.1**, 24 roles loop over the list (the telegraf, venus and zun
roles are gone).

| | |
|---|---|
| **Operation / trigger** | Changing memcached membership |
| **What actually happens** | 24 roles loop over `groups['memcached']` in their templates or defaults (grep of `groups['memcached']` in `roles/*/templates` and `roles/*/defaults`: aodh, barbican, blazar, ceilometer, cinder, cloudkitty, cyborg, designate, glance, gnocchi, heat, horizon, ironic, keystone, magnum, manila, masakari, mistral, neutron, nova, octavia, placement, tacker, watcher), so their services restart when their plays run; [NOT AVAILABLE] whether cached tokens are lost. Not only the control plane: `neutron.conf` is rendered for every neutron agent, so `neutron_openvswitch_agent` restarts on every compute and network node, and the dhcp, l3 and metadata agents, which get the same file, restart on network nodes; `cinder.conf` reaches every cinder service (cinder-volume/backup included) and `ceilometer.conf` every ceilometer service (ceilometer-compute included). Compute `nova.conf` (nova-cell) has no memcached list |
| **Blast radius** | controllers + network nodes + all computes (+ storage) |
| **VM impact** | OVS agent restart; [NOT AVAILABLE] its effect on flows, and whether router/DHCP traffic is interrupted on network nodes; with `enable_neutron_agent_ha`, the R6 netns cleanup |
| **API impact** | memcached server list changes; [NOT AVAILABLE] effect on auth latency and Horizon sessions |
| **Likelihood** | Certain |
| **Severity** | High |
| **Precautions** | Plan as a dataplane change, like R3: batch with `--limit` or `deploy -e kolla_serial=N`, network nodes one at a time; low-traffic window |
| **Evidence** | [fact sheet B §3.9](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#39-operationally-notable-behaviour-risks-and-oddities) item 2; [Memcached](../components/memcached.md); `roles/neutron/templates/neutron.conf.j2:98`, `roles/neutron/tasks/config.yml:62-95`; `roles/cinder/tasks/config.yml:75-88`, `roles/cinder/templates/cinder.conf.j2:147`; `roles/ceilometer/tasks/config.yml:173-186`, `roles/ceilometer/templates/ceilometer.conf.j2:45` |

<a id="r5"></a>

### R5 — `ml2_conf.ini` override meant for neutron-server

**Still applies to 2026.2, narrower** [CODE]: `ml2_conf.ini` is rendered only for `neutron-server` and its RPC, periodic and OVN maintenance workers, `openvswitch_agent.ini` has its own template and override files
([F11](../reference/findings.md#f11)), and, since 2025.1, an agent sharing the host is no longer restarted by
loop-notify.

| | |
|---|---|
| **Operation / trigger** | `/etc/kolla/config/neutron/ml2_conf.ini` override (meant for neutron-server) |
| **What actually happens** | `neutron_server` and the RPC, periodic and OVN maintenance worker containers restart (2026.1 also `neutron_infoblox_ipam_agent` if enabled). Since 2025.1: on a host that also runs neutron agents, the agents keep running, since their files did not change. The OVS agent override is `neutron/openvswitch_agent.ini` |
| **Blast radius** | neutron-server hosts |
| **VM impact** | none |
| **API impact** | neutron-server restart |
| **Likelihood** | Certain (neutron-server hosts only) |
| **Severity** | Medium |
| **Precautions** | Put server-only options in `neutron/neutron-server.conf` or `neutron/ml2_conf.ini`; agent options in `neutron/openvswitch_agent.ini`; check the rendered diff |
| **Evidence** | `roles/neutron/tasks/config.yml:129-147` (`ml2_conf.ini`), `:149-161` (`openvswitch_agent.ini`), `roles/neutron/tasks/check-containers.yml:2-4`; `roles/service-check-containers/tasks/main.yml:34-42`; [Reconfigure Neutron](../operations/reconfigure-neutron.md) |

<a id="r6"></a>

### R6 — `neutron_l3_agent` restart with `enable_neutron_agent_ha: yes`

**Still applies to 2026.2, off by default** [CODE]; `neutron_l3_agent_failover_delay` (default `0`) can stagger the
restarts ([F12](../reference/findings.md#f12)). **Since 2026.1:** `neutron_agents_wrappers`, which runs
keepalived, haproxy and dnsmasq in child containers, is on by default, and the wrapper skips the cleanup while it is on
([Neutron](../components/neutron.md)).

| | |
|---|---|
| **Operation / trigger** | Any restart of `neutron_l3_agent` with `enable_neutron_agent_ha: yes` (default `no`) and `neutron_agents_wrappers: "no"` (default `"yes"` in 2026.1) |
| **What actually happens** | the wrapper runs `neutron-netns-cleanup --force --agent-type l3` **before** the agent starts (the wrapper's comment: "Remove all l3 related netns in case of multiple active routers in l3 high available mode"), then `neutron-l3-agent` starts [CODE]. The handler first starts stopped agents, then restarts running agents in a loop over the hosts with a running L3 agent, pausing `neutron_l3_agent_failover_delay` seconds between items (default `0`: no spacing) [CODE]. [NOT AVAILABLE] What the command deletes: it is neutron code, which is not in these sources ([F12](../reference/findings.md#f12)) |
| **Blast radius** | network nodes (and computes with `enable_neutron_dvr`) |
| **VM impact** | [NOT AVAILABLE] whether north-south and floating-IP traffic of the routers on that node stops, whether and when `neutron-l3-agent` rebuilds the namespaces, and whether HA routers fail over |
| **API impact** | none |
| **Likelihood** | Certain (if HA flag and no wrappers) |
| **Severity** | High |
| **Precautions** | Restart network nodes one at a time; fail routers over first; set `neutron_l3_agent_failover_delay` to space the restarts |
| **Evidence** | `roles/neutron/templates/neutron-l3-agent-wrapper.sh.j2:5-22`; `group_vars/all/neutron.yml:7,10`; `roles/neutron/handlers/main.yml:112-179` (delay at `:151`, `:178`), `roles/neutron/defaults/main.yml:100-117`, `:703`, `:723` (`neutron_agents_wrappers`) |

<a id="r7"></a>

### R7 — `openvswitch_vswitchd` restart or recreate

**Still applies to 2026.2** [CODE]. **Since 2025.1:** both containers run the daemon directly under kolla's
`ovs_wrapper`, whose stop path does not reach the daemon ([F22](../reference/findings.md#f22)), and an
`openvswitch_db`-only change no longer restarts vswitchd. **Since 2026.1:** `openvswitch_vswitchd` runs with
`pid_mode: host`, a new container property, so the first 2026.1 check recreates it on every OVS host
([Open vSwitch](../components/openvswitch.md)).

| | |
|---|---|
| **Operation / trigger** | `openvswitch_vswitchd` restart or recreate: image change, change of its command or container definition, `-t openvswitch` with a changed image, the first 2026.1 run on every OVS host (`pid_mode: host`, and on Debian and Ubuntu the `/etc/timezone` volume, [R26](#r26)), or a change reported by the post-config step (`system-id`, `hostname`, `hw-offload`) |
| **What actually happens** | `ovs-vswitchd` (the userspace daemon) restarts. The image only runs `modprobe openvswitch` (the kernel module is loaded, never unloaded or reloaded), and the command starts `ovs-vswitchd` with no flow save/restore. Bridges and ports persist in `conf.db` on the `openvswitch_db` volume; the db image creates `conf.db` if absent and runs `ovsdb-tool convert` when a conversion is needed. On stop, `ovs_wrapper` builds a wrong control path, so the daemon ends when the container's processes are killed ([F22](../reference/findings.md#f22)). [NOT AVAILABLE] Whether the OpenFlow tables held by the old daemon are lost, and whether `neutron-openvswitch-agent` (or `ovn-controller` with OVN) reprograms them |
| **Blast radius** | per host (all OVS hosts at once with serial 0) |
| **VM impact** | [NOT AVAILABLE] whether **all VM network traffic on the host** is interrupted until flows are restored, and for how long |
| **API impact** | none |
| **Likelihood** | Certain on image change |
| **Severity** | Critical |
| **Precautions** | Upgrade or recreate OVS host by host (`--limit`) with evacuation or acceptance; never fleet-wide with serial 0 |
| **Evidence** | `roles/openvswitch/defaults/main.yml:24` (`pid_mode`); `roles/openvswitch/handlers/main.yml:2-41` (a db restart does not notify vswitchd, `:14-15`), `roles/openvswitch/tasks/check-containers.yml:2-4`, `roles/openvswitch/tasks/deploy.yml:2-15`, `roles/openvswitch/tasks/post-config.yml:22-23`; `roles/openvswitch/templates/openvswitch-vswitchd.json.j2:2`; kolla `kolla/docker/openvswitch/openvswitch-vswitchd/extend_start.sh:8`, `kolla/docker/openvswitch/openvswitch-db-server/extend_start.sh:3-10`, `kolla/docker/openvswitch/openvswitch-base/ovs_wrapper.sh:3-19`; [Open vSwitch](../components/openvswitch.md); [Kolla images §5](../concepts/kolla-images.md#5-per-image-start-behaviour) |

<a id="r8"></a>

### R8 — HAProxy, ProxySQL or keepalived config change

**Still applies to 2026.2, with the staged restart** [CODE]: the `loadbalancer` handlers restart the backups before the
node that holds the VIP. **Since 2025.1:** ProxySQL is on by default and carries the database traffic, and its
container is staged with HAProxy; **since 2026.1**, it is the only internal path to MariaDB (the HAProxy
alternative and `mariadb_clustercheck` are gone) and its image moves to ProxySQL 3; a tagged service run (`-t keystone`) rewrites the service frontend but no longer
restarts HAProxy ([F18](../reference/findings.md#f18), [R29](#r29)).

| | |
|---|---|
| **Operation / trigger** | HAProxy, ProxySQL or keepalived config change applied by a run that includes the loadbalancer play's final check (`-t haproxy`, `-t loadbalancer`, `-t keepalived` or no tag): any service frontend, certs, `haproxy.cfg`, ProxySQL users or backends; also the first 2026.1 run on a 2025.1 cloud: new images (ProxySQL 3), the `/etc/timezone` volume on Debian and Ubuntu ([R26](#r26)), and frontends that changed, such as Horizon's backend port 8080 ([Horizon](../components/horizon.md)) |
| **What actually happens** | the containers are **stopped and started** (never reloaded). The handlers first find which host holds `kolla_internal_vip_address`; every backup host stops and restarts its changed containers (all backups at once) and waits for `haproxy_monitor_port` and the ProxySQL admin port; then the VIP holder does the same. On a haproxy-only change keepalived is not stopped, so the VIP stays on a node whose haproxy is down until it is back. Every stop and start handler is skipped under `kolla_action` `config` ([R29](#r29)). Last, `Restart haproxy-ssh container` (Let's Encrypt only) runs on every host at once. [NOT AVAILABLE] Whether the keepalived track script moves the VIP during the master restart, and for how long the APIs and the database are unreachable |
| **Blast radius** | all APIs; **all DB traffic** when ProxySQL restarts (`enable_proxysql` follows `enable_mariadb`, and ProxySQL then serves `database_address`) |
| **VM impact** | none directly; [NOT AVAILABLE] whether nova/neutron get DB errors while ProxySQL restarts |
| **API impact** | yes |
| **Likelihood** | Certain if changed |
| **Severity** | High |
| **Precautions** | `--skip-tags haproxy` when you don't intend to change frontends; apply a frontend change deliberately with `-t haproxy` in a window; batch with `--limit` (one loadbalancer host at a time) |
| **Evidence** | `roles/loadbalancer/handlers/main.yml:9-34` (VIP lookup), `:54-68,90-118` (backup haproxy), `:70-88,121-153` (backup proxysql), `:181-195,226-254` (master haproxy), `:197-210` (master proxysql), `:212-224` (master keepalived only on `Restart keepalived container`), `:333-347` (haproxy-ssh); `site.yml:147-391` (final check at `:385-391`); `roles/haproxy-config/tasks/main.yml:2-22`; `group_vars/all/proxysql.yml:2`; `roles/loadbalancer-config/defaults/main.yml:2`; [HAProxy and keepalived](../components/haproxy-keepalived.md); [fact sheet A §1.8](../reference/factsheets/a-infra-lb-ovn.md#18-operationally-notable-behaviour) |

<a id="r9"></a>

### R9 — MariaDB config change or image change

**Still applies to 2026.2** [CODE]: the handlers only group hosts; the restart is a separate play with `serial: "33%"`.
**Since 2026.1:** MariaDB moves from 10.11 to 11.4, `galera.cnf` gains `innodb_flush_log_at_trx_commit = 0`, so
the first 2026.1 run restarts every node ([F30](../reference/findings.md#f30)), the `rsync` SST switch of `upgrade` is
undone before any node restarts ([F31](../reference/findings.md#f31)), and `upgrade` removes the `mariadb_clustercheck`
containers.

| | |
|---|---|
| **Operation / trigger** | MariaDB config change or image change; the first 2026.1 run on a 2025.1 cloud ([F30](../reference/findings.md#f30), [R26](#r26)) |
| **What actually happens** | `restart mariadb` puts running nodes in group `mariadb_restart` and new nodes in `mariadb_start`. The `Restart mariadb services` play then restarts them in batches of `int(33% × hosts)` or at least 1 (one node at a time for 3 nodes); each node waits for its port and for WSREP `Synced`. If every host of a batch fails, ansible-core stops the playbook, so later batches are not restarted. ProxySQL gives one writer per shard, weight 100 for the first host of the shard; with `enable_external_mariadb_load_balancer`, the single active backend of the external frontend is the first host of the default shard. [NOT AVAILABLE] In which order `group_by` places the hosts, hence whether the writer restarts first |
| **Blast radius** | DB cluster |
| **VM impact** | none directly |
| **API impact** | DB connection resets |
| **Likelihood** | Certain if changed |
| **Severity** | High |
| **Precautions** | Check `wsrep_cluster_size` and `Synced` on all nodes before; take a backup (`mariadb-backup`); watch between batches |
| **Evidence** | `roles/mariadb/handlers/main.yml:59-74`, `mariadb.yml:19-36` (`serial` at `:25`), `roles/mariadb/tasks/restart_services.yml:2-53`, `roles/mariadb/defaults/main.yml:11-23`, `:34-36`; `roles/mariadb/tasks/upgrade.yml:1-26` (since 2026.2 no clustercheck removal); `roles/mariadb/templates/galera.cnf.j2:62-65`; `roles/loadbalancer/templates/proxysql/proxysql.yaml.j2:80-115`; ansible-core 2.21.7 `lib/ansible/utils/helpers.py:25-32` (percentage → `int(...) or 1`), `lib/ansible/executor/playbook_executor.py:187-200` (a fully failed batch ends the playbook); [MariaDB](../components/mariadb.md); [fact sheet B §1.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#18-operationally-notable-behaviour-risks-and-oddities) |

<a id="r10"></a>

### R10 — RabbitMQ image change (`upgrade`)

**Still applies to 2026.2, with the rolling restart** [CODE]: `upgrade` does not stop all brokers; it restarts them in
`serial: "33%"` batches, draining each one first, and enables every stable feature flag first. **Since 2026.1:**
kolla builds a single `rabbitmq` image with RabbitMQ 4.2; the 2025.1 image ran 4.0 and the optional `rabbitmq-4-1`
image 4.1.

| | |
|---|---|
| **Operation / trigger** | RabbitMQ image change (`upgrade`), including the 2025.1 → 2026.1 step from 4.0 or 4.1 to 4.2 |
| **What actually happens** | `upgrade.yml` runs `version-check` ([R28](#r28)), `remove-ha-all-policy`, `config`, `feature-flags` (every stable feature flag enabled on the running brokers) and `check-containers`; the restart handler only adds the host to `rabbitmq_restart`. The `Restart rabbitmq services` play then, per batch of `int(33% × hosts)` or at least 1, puts the node into maintenance mode (`drain`), recreates the container and waits. [NOT AVAILABLE] whether clients reconnect without errors while a broker is drained, and what RabbitMQ 4.2 does with a mixed-version cluster during the roll |
| **Blast radius** | all RPC |
| **VM impact** | [NOT AVAILABLE] whether nova-compute heartbeats are lost and services are reported down |
| **API impact** | [NOT AVAILABLE] whether API calls fail while a broker restarts |
| **Likelihood** | Certain on upgrade |
| **Severity** | Medium–High |
| **Precautions** | Maintenance window; migrate the queues first ([R27](#r27)); check the running RabbitMQ version first ([R28](#r28)); watch for agent and compute services reported down |
| **Evidence** | `roles/rabbitmq/tasks/upgrade.yml:1-15`, `roles/rabbitmq/tasks/feature-flags.yml:2-5`, `roles/rabbitmq/tasks/remove-ha-all-policy.yml:2-32`, `roles/rabbitmq/handlers/main.yml:2-4`, `rabbitmq.yml:31-51`, `roles/rabbitmq/tasks/restart_services.yml:10-51`; `roles/rabbitmq/defaults/main.yml:35`; kolla `kolla/docker/rabbitmq/Dockerfile.j2:27-30`, `kolla/docker/rabbitmq/apt_preferences_rabbitmq.ubuntu:1-7`; [RabbitMQ](../components/rabbitmq.md); [fact sheet B §2.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#28-operationally-notable-behaviour-risks-and-oddities) |

<a id="r11"></a>

### R11 — `kolla-ansible pull`

**Still applies to 2026.2** [CODE]; the pull goes to Docker or Podman per `kolla_container_engine`.

| | |
|---|---|
| **Operation / trigger** | `kolla-ansible pull` |
| **What actually happens** | downloads images on every host: one `pull_image` per enabled container mapped to the host (retried `service_images_pull_retries` times, default 3). Since 2025.1: with ProxySQL on by default, network nodes that run the loadbalancer also pull the `proxysql` image. **Since 2026.1:** with the default `quay.io/openstack.kolla` registry, `prechecks` fails unless `--use-test-images` is given ([F26](../reference/findings.md#f26)) ([Update container images](../operations/update-container-images.md)) |
| **Blast radius** | registry + network |
| **VM impact** | none |
| **API impact** | none |
| **Likelihood** | – |
| **Severity** | Low (bandwidth) |
| **Precautions** | Run ahead of maintenance; limit parallelism with `ANSIBLE_FORKS` or `forks` in `ansible.cfg` (the Python CLI has no `--forks` option); local registry mirror |
| **Evidence** | `roles/service-images-pull/tasks/main.yml:2-18`, `roles/service-images-pull/defaults/main.yml:6`; `module_utils/kolla_docker_worker.py:202-236`; `module_utils/kolla_podman_worker.py:561-580`; `library/kolla_container.py:413-423` (engine dispatch) |

<a id="r12"></a>

### R12 — Image tag change run with `deploy` instead of `upgrade`

**Still applies to 2026.2** [CODE]. On a cloud deployed by 2025.1, the new `openstack_release` default makes every
`deploy` of a role that the upgrade has not reached yet such a tag change
([Predict and inspect a run §2](../operations/predict-a-run.md#2-the-first-20262-run-on-a-cloud-deployed-by-20261)).

| | |
|---|---|
| **Operation / trigger** | Changing `openstack_release`, `openstack_tag` or a `*_tag` and running `deploy` (or `reconfigure`, `deploy-containers`) instead of `upgrade` |
| **What actually happens** | every container is **recreated** (fleet-wide); upgrade-specific steps (the Nova reload plays and the online data migrations, except Placement's, which run inside `bootstrap_placement`) do **not** run. Neutron: instead of the rolling expand → restart → contract (the only `upgrade` path since 2026.2), `bootstrap_neutron` runs `neutron-db-manage … upgrade head` for neutron and each enabled subproject with the new image **before** the handlers restart the old `neutron_server` containers; [NOT AVAILABLE] whether `upgrade head` applies the expand and contract branches together, which would run contract migrations under live old-version servers |
| **Blast radius** | fleet-wide |
| **VM impact** | as R1 + R7 + R8 together |
| **API impact** | yes |
| **Likelihood** | Certain |
| **Severity** | Critical |
| **Precautions** | Use `prechecks`, `pull`, then `upgrade`, with `kolla_toolbox` first ([R34](#r34)); per-service tags or `--limit` batches (`upgrade` ignores `kolla_serial`, [R32](#r32)) |
| **Evidence** | `group_vars/all/common.yml:309-312`; `module_utils/kolla_container_worker.py:89-132`, `module_utils/kolla_docker_worker.py:358-378` (new image → recreate); `nova.yml:181-308` (reload and online-migration plays, `kolla_action == 'upgrade'` only); `roles/neutron/tasks/deploy.yml:18-31`, `roles/neutron/tasks/bootstrap_service.yml:2-21`, `roles/neutron/tasks/upgrade.yml:1-6` (the rolling path only), `roles/neutron/tasks/rolling_upgrade.yml:17-92`; kolla `kolla/docker/neutron/neutron-server/extend_start.sh:5-13`, `kolla/docker/placement/placement-api/extend_start.sh:5-9`; [Kolla images §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run); [F15](../reference/findings.md#f15) |

<a id="r13"></a>

### R13 — Rebuilt image under the same tag, then `deploy`/`reconfigure` without `pull`

**Still applies to 2026.2** [CODE], with Docker and with Podman ([F4](../reference/findings.md#f4)).

| | |
|---|---|
| **Operation / trigger** | Rebuilt image pushed under the **same tag**, then `deploy`/`reconfigure` without `pull` |
| **What actually happens** | nothing changes (only absent images are pulled; the comparison uses the local image of that tag). After `pull`: the containers of that image are recreated, and, since 2025.1, only those |
| **Blast radius** | – / the containers of the rebuilt image |
| **VM impact** | as R1 for a nova-compute image, R7 for an Open vSwitch image |
| **API impact** | – |
| **Likelihood** | – |
| **Severity** | Medium (drift) |
| **Precautions** | Use immutable tags; always `pull` deliberately |
| **Evidence** | `module_utils/kolla_docker_worker.py:71-80` (local image lookup), `:108-123` (image id compare), `:358-389` (pull only if absent); `module_utils/kolla_podman_worker.py:271-285`, `:617-637`; [F4](../reference/findings.md#f4) |

<a id="r14"></a>

### R14 — `bootstrap-servers` re-run on a live host

**Still applies to 2026.2** [CODE]; the work comes from ansible-collection-kolla. **Since 2025.1:** the Docker
handlers are flushed right after the `daemon.json` write, the role reads `docker system info`, and on hosts that use
the containerd image store it rewrites `/etc/containerd/config.toml` and restarts containerd. **Since 2026.1:** the
two Docker handlers are merged into one `Restart docker`, which the systemd drop-in tasks now notify too, so a proxy
change restarts Docker, and Docker can restart twice in one run ([Fact sheet E
§2.2](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#22-what-restarts-docker-in-20261)).

| | |
|---|---|
| **Operation / trigger** | `bootstrap-servers` re-run on a live host; also the CI pattern of re-running it before an upgrade to bring the Python libraries to the new versions |
| **What actually happens** | with Docker, can **restart the Docker daemon** (if `daemon.json`, the systemd drop-in, which carries the proxy settings, or the registry CA changes; `docker_systemd_reload: false` by default, so the handler restarts rather than reloads), right after the `daemon.json` write and again at the end of the Docker configuration, on every notified host of the batch at once → [NOT AVAILABLE] whether every container on the host stops and how the `kolla-<name>-container.service` units bring them back. With the containerd image store, containerd restarts too. Also disables firewalld/ufw (`disable_firewall: true`), sets SELinux permissive, and removes host packages: on Debian/Ubuntu `lxd`, `lxc`, `open-iscsi` and, with the libvirt container, `libvirt-bin`; on RedHat, with the libvirt container, `libvirt`, `libvirt-daemon`, `iscsi-initiator-utils`. The Docker SDK requirement is now `docker>=7.0.0` |
| **Blast radius** | per host / fleet (all hosts at once by default) |
| **VM impact** | a Docker restart affects `nova_libvirt` and OVS → see R1/R7 |
| **API impact** | yes |
| **Likelihood** | Medium |
| **Severity** | Critical |
| **Precautions** | Run only with `--limit` on new hosts, or `-e kolla_serial=1` (the command passes no serial of its own); diff `daemon.json` first; check whether the host uses the containerd image store |
| **Evidence** | `kolla-host.yml:5-15`; `kolla_ansible/cli/commands.py:173-185`; ansible-collection-kolla `roles/baremetal/tasks/install.yml:2-28`, `roles/baremetal/tasks/post-install.yml:24-31`, `roles/baremetal/defaults/main.yml:7-12`, `roles/packages/tasks/main.yml:14-22`, `roles/packages/defaults/main.yml:22-31`, `roles/docker/tasks/config.yml:9-55` (flush at `:57-58`), `:60-70` (`docker system info`), `:72-100` (containerd), `:102-136` (drop-in), `:166-167` (second flush), `roles/docker/handlers/main.yml:2-8`, `roles/docker/defaults/main.yml:67`, `roles/docker_sdk/defaults/main.yml:33-34`; kolla-ansible `roles/kolla-ansible-upgrade/tasks/main.yml:12-21`; [fact sheet E §0](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#0-most-important-findings) items 1 and 7 |

<a id="r15"></a>

### R15 — `kolla-ansible stop`

**Still applies to 2026.2** [CODE]. **Since 2025.1:** `--ignore-missing` skips containers that do not exist.

| | |
|---|---|
| **Operation / trigger** | `kolla-ansible stop --yes-i-really-really-mean-it` |
| **What actually happens** | stops all Kolla containers (incl. nova_libvirt, OVS, MariaDB) on targeted hosts, except those named in `skip_stop_containers`; each stop goes through the container's systemd unit when it exists, and the unit stays enabled |
| **Blast radius** | targeted hosts |
| **VM impact** | `nova_libvirt` and OVS containers stopped; [NOT AVAILABLE] whether VM network traffic stops (see R7) |
| **API impact** | yes |
| **Likelihood** | Certain |
| **Severity** | Critical |
| **Precautions** | Use `--limit` + tags + `skip_stop_containers`; MariaDB then needs `mariadb-recovery` |
| **Evidence** | `kolla_ansible/cli/commands.py:307-337`; `roles/service-stop/tasks/main.yml:2-14`; `module_utils/kolla_docker_worker.py:432-448`; [Stop and destroy](../operations/stop-and-destroy.md); [fact sheet B §1.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#18-operationally-notable-behaviour-risks-and-oddities) |

<a id="r16"></a>

### R16 — `kolla-ansible destroy`

**Still applies to 2026.2** [CODE]. **Since 2025.1:** the inventories kept under `/etc/kolla` are Ansible's
absolute `ansible_inventory_sources`, so an inventory in a subdirectory of `/etc/kolla` is removed.

| | |
|---|---|
| **Operation / trigger** | `kolla-ansible destroy --yes-i-really-really-mean-it` |
| **What actually happens** | disables, stops and removes containers and their `kolla-*-container.service` units, volumes, `/etc/kolla/*` (except `passwords.yml`, `globals.yml`, `globals.d`, `kolla-build.conf`, `config`, `certificates` and the entries equal to an inventory path), **all network namespaces and tap/brq/vxlan links** (`tools/cleanup-host`). `tools/cleanup-containers` stops before anything when qemu processes run next to `nova_libvirt` |
| **Blast radius** | targeted hosts incl. deploy host (`hosts: all`) |
| **VM impact** | total |
| **API impact** | total |
| **Likelihood** | Certain |
| **Severity** | Critical |
| **Precautions** | Never on production; there is no `--limit` safety net beyond what you pass |
| **Evidence** | `destroy.yml:2-9`; `kolla_ansible/cli/commands.py:340-381`; `roles/destroy/tasks/cleanup_containers.yml:2-3`, `roles/destroy/tasks/cleanup_host.yml:2-15`; `tools/cleanup-containers:16-22`, `:43-67`, `tools/cleanup-host:5-23`, `:60-92`; [Stop and destroy](../operations/stop-and-destroy.md); [fact sheet E §6](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#6-destroy-ansibledestroyyml-role-destroy-toolscleanup-) |

<a id="r17"></a>

### R17 — `prune-images`

**Still applies to 2026.2** [CODE]; the playbook and role are unchanged from 2024.1, apart from module names.

| | |
|---|---|
| **Operation / trigger** | `prune-images --yes-i-really-really-mean-it` |
| **What actually happens** | with Docker, runs `docker_prune` with `images: yes` and the filter `label: kolla_version` on the `baremetal` hosts; with Podman, `podman image prune --force --filter 'label=kolla_version'`. [NOT AVAILABLE] Whether only *dangling* images are removed: that is the behaviour of the `docker_prune` module (community.docker) and of Podman, neither of which is in these sources |
| **Blast radius** | per host |
| **VM impact** | none |
| **API impact** | none |
| **Likelihood** | Low |
| **Severity** | Low |
| **Precautions** | – |
| **Evidence** | `kolla_ansible/cli/commands.py:384-406`; `prune-images.yml:1-14`; `roles/prune-images/tasks/prune_images.yml:2-17`; [fact sheet E §7](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#7-prune-images-ansibleprune-imagesyml-role-prune-images) |

<a id="r18"></a>

### R18 — `mariadb-recovery`

**Still applies to 2026.2** [CODE]; the command is `mariadb-recovery` since 2025.1, and **in 2026.1** the playbook file is
`mariadb-recovery.yml` too ([Database operations](../operations/database-operations.md)).

| | |
|---|---|
| **Operation / trigger** | `kolla-ansible mariadb-recovery` |
| **What actually happens** | unless `mariadb_recover_inventory_name` is given, **stops every MariaDB node**, even healthy ones, runs a wsrep recovery container on each, and bootstraps from the host with the highest seqno |
| **Blast radius** | DB cluster |
| **VM impact** | none directly |
| **API impact** | full DB outage |
| **Likelihood** | Certain |
| **Severity** | High |
| **Precautions** | Only when the cluster is fully down; identify the node with the highest seqno manually first |
| **Evidence** | `kolla_ansible/cli/commands.py:498-509`; `pyproject.toml:51-52`; `mariadb-recovery.yml:12-13`; `roles/mariadb/tasks/recover_cluster.yml:7-99`, `:101-103`; [Database operations](../operations/database-operations.md); [fact sheet B §1.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#18-operationally-notable-behaviour-risks-and-oddities) |

<a id="r19"></a>

### R19 — Keystone `reconfigure`

**Still applies to 2026.2** [CODE].

| | |
|---|---|
| **Operation / trigger** | Keystone `reconfigure` (any keystone change, including memcached/RabbitMQ membership) |
| **What actually happens** | the changed keystone containers restart in the handler order `keystone_ssh`, `keystone_fernet`, `keystone` and, **since 2026.1** with federation, `keystone_httpd`, each on all keystone hosts at once (serial 0, which `reconfigure` always uses, [R32](#r32)); Fernet keys are pushed with `rsync --delete` from the first host where a `keystone_fernet` container was listed (else the first keystone host), deleting others' keys; the bootstrap container (db sync) runs once. On the first 2026.1 run, the messaging prefetch changes ([R26](#r26)), so every keystone container that renders it restarts |
| **Blast radius** | identity |
| **VM impact** | none |
| **API impact** | [NOT AVAILABLE] whether authentication fails while keystone restarts |
| **Likelihood** | Certain if changed |
| **Severity** | Medium–High |
| **Precautions** | Batch with `deploy -t keystone -e kolla_serial=N`; verify Fernet key consistency before and after |
| **Evidence** | `site.yml:536-547`; `roles/keystone/tasks/deploy.yml:2-28`, `roles/keystone/tasks/bootstrap_service.yml:2-31`, `roles/keystone/tasks/distribute_fernet.yml:12-17`, `roles/keystone/templates/fernet-push.sh.j2:17-22`, `roles/keystone/handlers/main.yml:29-83`; [Keystone](../components/keystone.md); [fact sheet B §3.9](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#39-operationally-notable-behaviour-risks-and-oddities) |

<a id="r20"></a>

### R20 — Glance reconfigure / deploy

**Still applies to 2026.2** [CODE].

| | |
|---|---|
| **Operation / trigger** | Glance reconfigure / deploy |
| **What actually happens** | toggles **global** MariaDB `log_bin_trust_function_creators` 1→0 around db sync (unless `use_preconfigured_databases`); with the file backend on the default named volume (`glance_file_datadir_volume: "glance"`) only the first `glance-api` host runs glance-api → any restart is a full Image API outage |
| **Blast radius** | DB + glance |
| **VM impact** | [NOT AVAILABLE] whether snapshots in progress fail |
| **API impact** | Image API outage |
| **Likelihood** | Certain |
| **Severity** | Medium |
| **Precautions** | Avoid during image-heavy operations |
| **Evidence** | `roles/glance/tasks/bootstrap_service.yml:2-56`; `group_vars/all/glance.yml:9`, `:13`, `:17`, `group_vars/all/mariadb.yml:12`; `roles/glance/defaults/main.yml:6`, `:60-65`; [Glance](../components/glance.md); [fact sheet C §1](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#1-glance) |

<a id="r21"></a>

### R21 — Changing the Glance backend on a running cloud (Swift removed)

**Still applies to 2026.2, without Swift** [CODE]: since 2025.1, the swift role and `glance_backend_swift` are gone, so
a cloud whose only store was Swift fell back to the file store at its first 2025.1 run, with no check
([Swift](../components/swift.md)).

| | |
|---|---|
| **Operation / trigger** | Setting `glance_backend_ceph`, `glance_backend_s3` or `glance_backend_vmware` on a running cloud |
| **What actually happens** | silently switches Glance's backend: `glance_backend_file` becomes false as soon as any other backend is on, and true again when none is, which was the case of a former Swift-only cloud in 2025.1. With the file store on the default named volume, only the first `glance-api` host runs glance-api ([R20](#r20)). [NOT AVAILABLE] whether existing images of the old store stay readable |
| **Blast radius** | glance |
| **VM impact** | [NOT AVAILABLE] whether boots from existing images fail |
| **API impact** | yes |
| **Likelihood** | High |
| **Severity** | High |
| **Precautions** | Set `glance_backend_*` explicitly before the change; a former Swift cloud may still carry Swift containers and frontends ([Swift](../components/swift.md)) |
| **Evidence** | `group_vars/all/glance.yml:9-11`, `:17`; `roles/glance/defaults/main.yml:221`; [Glance](../components/glance.md); [fact sheet C §1.8](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#18-operational-notes) |

<a id="r22"></a>

### R22 — Inventory reordering

**Still applies to 2026.2** [CODE].

| | |
|---|---|
| **Operation / trigger** | Inventory reordering (loadbalancer, mariadb, glance, nova-conductor, keystone groups) |
| **What actually happens** | keepalived priorities change (priority = position in `loadbalancer` + 1); the MariaDB preferred writer moves (first host of the shard: weight 100 in ProxySQL, the only active backend of the external HAProxy frontend); glance moves (file backend: first `glance-api` host); bootstrap/discovery targets (`groups[...][0]`, e.g. cell creation on the first nova-conductor host, Fernet push fallback to the first keystone host, the Fernet rotation schedule of each keystone host) change |
| **Blast radius** | per group |
| **VM impact** | indirect |
| **API impact** | possible |
| **Likelihood** | Medium |
| **Severity** | High |
| **Precautions** | Treat inventory order as configuration; never reorder casually |
| **Evidence** | `roles/loadbalancer/templates/keepalived/keepalived.conf.j2:15`; `roles/loadbalancer/templates/proxysql/proxysql.yaml.j2:80-94`, `roles/mariadb/defaults/main.yml:34-36`; `group_vars/all/glance.yml:17`; `roles/nova-cell/tasks/create_cells.yml:5`, `:32`; `roles/keystone/tasks/distribute_fernet.yml:17`, `roles/keystone/tasks/config.yml:189-200`; fact sheets [A §1.8](../reference/factsheets/a-infra-lb-ovn.md#18-operationally-notable-behaviour), [B §1.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#18-operationally-notable-behaviour-risks-and-oddities), [C §1](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#1-glance) |

<a id="r23"></a>

### R23 — Any run with `--limit` on a large inventory

**Still applies to 2026.2** [CODE] ([F9](../reference/findings.md#f9)); **since 2025.1**,
`kolla_ansible_delegate_facts_hosts` can narrow the hosts whose facts are gathered.

| | |
|---|---|
| **Operation / trigger** | Any run **with `--limit`** on a large inventory |
| **What actually happens** | fact gathering for the hosts of `kolla_ansible_delegate_facts_hosts` (default every host) is executed **sequentially** by the limited hosts (delegated loop) → long runtime; cross-host files are not updated on non-limited hosts |
| **Blast radius** | – |
| **VM impact** | none |
| **API impact** | none |
| **Likelihood** | Certain |
| **Severity** | Low (time), Medium (drift) |
| **Precautions** | Enable fact caching (`ansible-tuning.rst`, section "Fact caching"), or narrow `kolla_ansible_delegate_facts_hosts` to the hosts whose facts the run needs (section "Delegated fact gathering"); follow up with a full run when cross-host config changed |
| **Evidence** | `gather-facts.yml:34-62` (`:47`: each limited host loops over its share of `kolla_ansible_delegate_facts_hosts`), `group_vars/all/common.yml:22`; ansible-core 2.21.7 `lib/ansible/executor/task_executor.py:213,223` (loop items run one after another); `doc/source/user/ansible-tuning.rst:36-85`, `:164-203`; [fact sheet E §4](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#4-ansiblegather-factsyml-confirmed-and-its-cost-model) |

<a id="r24"></a>

### R24 — Effective container stop timeout is 10 s

**No longer holds as written in 2026.1** [CODE], as since 2023.1: containers (except one-shot ones) run under a systemd
unit `kolla-<name>-container.service` whose `ExecStop` is `/usr/bin/<engine> stop <name> -t <graceful_timeout>`
(`docker` or `podman`), and `graceful_timeout` comes from `docker_common_options`, i.e. `docker_graceful_timeout`
(60 s). The 10 s value remains only as the module default when no `graceful_timeout` is passed, which plays using
`docker_common_options` do not hit ([F3](../reference/findings.md#f3)).

| | |
|---|---|
| **Operation / trigger** | Any container restart or stop (`recreate_or_restart_container`, `restart_container`, `stop_container`) |
| **What actually happens** | the restart goes through systemd `RestartUnit`/`StopUnit`; `<engine> stop -t 60` sends SIGTERM and kills a service still running after 60 s (heat-engine, cinder-volume copies, glance uploads); the module waits up to `client_timeout` (`docker_client_timeout`: 120 s) for the unit state and fails with "Container timed out" otherwise. A stop uses the timeout written in the existing unit file; a restart rewrites the unit first. Changing `docker_graceful_timeout` changes the unit text, so the next check restarts every long-running container whose role runs the check step ([R26](#r26)). [NOT AVAILABLE] systemd's own stop timeout for these units (the unit sets none, and systemd defaults are not in these sources). [NOT AVAILABLE] Whether services started by a shell wrapper that does not `exec` them (e.g. `neutron-l3-agent`) receive SIGTERM at all, and how the Open vSwitch daemons end under `ovs_wrapper` ([F22](../reference/findings.md#f22), [Kolla images §2.6](../concepts/kolla-images.md#26-signals-and-pid-1)). Since 2025.1: `haproxy_run.sh` now `exec`s HAProxy |
| **Blast radius** | all restarts |
| **VM impact** | in-flight operations killed after 60 s |
| **API impact** | – |
| **Likelihood** | Certain |
| **Severity** | Medium |
| **Precautions** | Drain long operations before restarts; raise `docker_graceful_timeout` if needed (it reaches the unit on the next restart, and restarts every container whose unit it changes) |
| **Evidence** | `module_utils/kolla_systemd_worker.py:20-40` (template, `ExecStop` at `:33`), `:98-126`, `:150-192`; `module_utils/kolla_docker_worker.py:358-380`, `:432-476`; `library/kolla_container.py:364-376`; `group_vars/all/common.yml:37,55,58-69`; [Repository architecture §6](../concepts/repository-architecture.md#6-custom-modules--container-lifecycle-via-kolla_container); kolla `kolla/docker/base/Dockerfile.j2:312`, `kolla/docker/base/start.sh:27`; `roles/neutron/templates/neutron-l3-agent-wrapper.sh.j2:18-22` |

<a id="r25"></a>

### R25 — `-t common` believed to reconfigure fluentd/cron

**Applies again in part in 2026.2** [CODE] ([F2](../reference/findings.md#f2)). From 2023.1 to 2025.1, `common` was a
play of its own with play-level `tags: common`, so `-t common` reconfigured fluentd, cron and kolla_toolbox. **Changed in
2026.1:** the `common` role is gone, and of the four plays that replace it only `logs` and `kolla_toolbox` carry the tag
`common`. There is still no `chrony` role (the Ussuri workaround `-t chrony`).

| | |
|---|---|
| **Operation / trigger** | `-t common` run after a fluentd or logrotate change, as 2025.1 procedures say |
| **What actually happens** | `-t common` runs the `logs` play (the `kolla_logs` volume and the `/var/log/kolla` link) and the `kolla_toolbox` play, and reports success; the `cron` and `fluentd` plays do not run, so `logrotate.conf` and `fluentd.conf` keep their old content and fluentd and cron are not restarted. As before, a tagged service run (e.g. `-t nova`) runs none of the four plays ([R2](#r2)) |
| **Blast radius** | none (the change waits) |
| **VM impact** | – |
| **API impact** | – |
| **Likelihood** | High (procedures written for 2025.1) |
| **Severity** | Medium (drift) |
| **Precautions** | Use `-t fluentd,cron` (or `-t common,cron,fluentd` for all four plays); verify with `docker exec -u root fluentd /usr/local/bin/kolla_set_configs --check` and the same in `cron` |
| **Evidence** | `site.yml:84-140` (tags at `:92-94`, `:107-109`, `:122-123`, `:137-138`); `roles/logs/tasks/main.yml:2-17`; `roles/cron/tasks/main.yml:2-3`, `roles/fluentd/tasks/main.yml:2-3`; [Apply `common` changes §1.1](../operations/apply-common-changes.md#11-apply-common-changes-fluentd-cron-kolla_toolbox); [Tags §2.1](tags.md#21-dynamic-include_tasks-and-tag-inheritance-code) |

<a id="r26"></a>

### R26 — First 2026.2 run on containers that the 2026.2 code has not touched

**Still applies to 2026.2, with a new cause** [CODE]. In the 2026.1 study the causes were the removed `/etc/timezone`
volume on Debian-family hosts and the new RabbitMQ prefetch; a cloud that 2026.1 deployed has both already. **Since
2026.2:** the `/etc/localtime` mount is gone from every role and `kolla_container` adds `TZ` to every container
([F35](../reference/findings.md#f35)), on every OS family. In the 2025.1 study the entry covered the unit text and the
Docker ulimits.

| | |
|---|---|
| **Operation / trigger** | The first 2026.2 run that checks a container that no 2026.2 run has created, recreated or restarted yet: e.g. a service left out of a tagged or `--limit` upgrade, then any `deploy`, `reconfigure`, `deploy-containers` or `upgrade` that reaches its role. Later, any change of `docker_graceful_timeout`, `docker_client_timeout`, `docker_restart_policy_retry`, or of `docker_restart_policy` to a value that renders differently, has a similar effect through the unit text (`unless-stopped` and `always` both render `Restart=always`) |
| **What actually happens** | 2026.1 mounted `/etc/localtime:/etc/localtime:ro` into almost every container and gave it no `TZ`; 2026.2 mounts it nowhere and sets `TZ` from the host. The volume and environment comparisons then differ, so those containers are **recreated**, not only restarted, on Debian, Ubuntu and Rocky hosts alike. The shared check notifies the restart handler of each such container. A container that the 2026.2 code creates, recreates or restarts is not flagged again for the same cause. A service that `upgrade` has not reached also moves to its 2026.2 image ([R12](#r12)); for Keystone, a `deploy` then leaves the old `keystone` container running beside `keystone_api` ([R36](#r36)) |
| **Blast radius** | every host of the run, role by role; on computes `nova_libvirt` and, through the `openvswitch` role, `openvswitch_vswitchd` ([R7](#r7)) |
| **VM impact** | as R1 (with `nova_libvirt`) and R7 for the containers concerned; [NOT AVAILABLE] whether running VMs or their traffic are affected |
| **API impact** | the recreated services; [NOT AVAILABLE] for how long |
| **Likelihood** | Certain (such containers) |
| **Severity** | High |
| **Precautions** | Before the run, list the containers that have no `TZ` variable ([Predict and inspect a run §2](../operations/predict-a-run.md#2-the-first-20262-run-on-a-cloud-deployed-by-20261)); upgrade every role before any `deploy`/`reconfigure`; treat the first run of a role the upgrade did not reach as a restart of that role: per role (`-t`), in `--limit` batches or with `deploy -e kolla_serial=N` ([R32](#r32)), OVS hosts one at a time. Treat a change of the `docker_*` timeouts or restart policy the same way |
| **Evidence** | `roles/memcached/defaults/main.yml:33-34` (no `/etc/localtime`); `module_utils/kolla_container_worker.py:726-749` (`TZ`), `:484-495` (`compare_environment`), `:105-131` (the comparisons, `volumes` and `environment` included); `module_utils/kolla_docker_worker.py:125-145` (volumes compared as a set); `module_utils/kolla_container_worker.py:63-87` (`compare_container`); `module_utils/kolla_systemd_worker.py:20-40` (template, unchanged), `:161-174` (`check_unit_change`: whole text); ansible-collection-kolla `roles/baremetal/tasks/post-install.yml:47-52` (`kolla.target`); `roles/service-check-containers/tasks/main.yml:4-42`; [Repository architecture §6](../concepts/repository-architecture.md#6-custom-modules--container-lifecycle-via-kolla_container); [Pre-execution checklist §2](../operations/pre-execution-checklist.md#2-first-20262-run-on-a-cloud-deployed-by-20261) |

<a id="r27"></a>

### R27 — Quorum queues only, on a cloud with classic queues

**Since 2025.1, unchanged** [CODE] ([F17](../reference/findings.md#f17)): the `om_enable_rabbitmq_high_availability`,
`om_enable_rabbitmq_quorum_queues` and `om_enable_rabbitmq_transient_quorum_queue` variables are gone; every service
renders quorum queues, transient quorum queues and, by default, stream fanout. A cloud that ran 2025.1 already renders
them, so classic queues remain only where the 2025.1 migration was not finished.

| | |
|---|---|
| **Operation / trigger** | `kolla-ansible prechecks` on a cloud that still has classic queues; the first 2026.1 `upgrade`, `deploy` or `reconfigure` on such a cloud |
| **What actually happens** | every service template that renders `[oslo_messaging_rabbit]` writes `rabbit_quorum_queue`, `rabbit_transient_quorum_queue` and, while `om_enable_rabbitmq_stream_fanout` keeps its default, `rabbit_stream_fanout` with no switch. When a `rabbitmq` container exists, `prechecks` asserts that every non-`reply_`, non-fanout queue and every `reply_` queue is a quorum queue, and that fanout queues are streams; it fails while classic queues exist, and its message calls the migration manual and says it may take several hours. `upgrade`, `deploy` and `reconfigure` do not run these checks. **Since 2026.1:** the CI upgrade job no longer skips them. [NOT AVAILABLE] What oslo.messaging does with the remaining classic queues when the services restart |
| **Blast radius** | all hosts that run a messaging service |
| **VM impact** | `nova_compute` and neutron agent restarts; [NOT AVAILABLE] their effect on VMs |
| **API impact** | [NOT AVAILABLE] whether RPC fails while queues are redeclared |
| **Likelihood** | Low after 2025.1 |
| **Severity** | High |
| **Precautions** | Run `prechecks` before the upgrade; migrate the remaining classic queues first, as the precheck message asks. Setting the removed `om_enable_rabbitmq_*` variables does nothing |
| **Evidence** | `group_vars/all/common.yml:298`; `roles/nova-cell/templates/nova.conf.j2:222-227`, `roles/neutron/templates/neutron.conf.j2:116-122`; `roles/rabbitmq/tasks/precheck.yml:111-165` (message at `:127-131`, tag at `:115`); `site.yml:73-82` (the prechecks play runs only for `kolla_action` `precheck`), `kolla_ansible/cli/commands.py:102-125`; `roles/kolla-ansible-upgrade/tasks/main.yml:23-32`; [RabbitMQ](../components/rabbitmq.md) |

<a id="r28"></a>

### R28 — RabbitMQ version step refused by the version check

**Still applies to 2026.2** [CODE]: `deploy`, `reconfigure` and `upgrade` run the version check. **Since 2026.1:**
the check reads the allowed jumps from `rabbitmq_allowed_upgrades`, which lets 4.0 and 4.1 go to 4.2, and its failure
message lists them instead of naming the removed `rabbitmq-upgrade` command.

| | |
|---|---|
| **Operation / trigger** | `kolla-ansible upgrade` (or `deploy`/`reconfigure`) while the running RabbitMQ is neither one minor version behind the target image, nor the same version, nor a jump of `rabbitmq_allowed_upgrades`, or is newer than the target |
| **What actually happens** | when a `rabbitmq` container exists, once on the first host of the group (`run_once`), the check reads the running version with `rabbitmqctl --version` and the new one from a one-shot `rabbitmq_version_check` container of the target image, splits both into major and minor, and asserts that the step is one minor version within the same major, a listed jump (3.13 → 4.0, 4.1 or 4.2; 4.0 → 4.1 or 4.2), or no step; otherwise it fails with "Invalid upgrade path detected!". A second assert refuses a downgrade. Under `--check` none of this runs: the `Get container facts` task that gates the block has no `check_mode: false`, and `kolla_container_facts` declares no check-mode support, so it is skipped. A failed `run_once` task fails every host of the play, so the whole batch fails and ansible-core ends the playbook. The RabbitMQ plays come after the logs, kolla_toolbox, cron, fluentd, loadbalancer, Valkey, MariaDB, memcached and other plays of `site.yml`, which an untagged run has already applied. [NOT AVAILABLE] Which version a given cloud runs |
| **Blast radius** | the run: every play after the RabbitMQ play is not applied |
| **VM impact** | none directly; [NOT AVAILABLE] the effect of a cloud left half-upgraded |
| **API impact** | [NOT AVAILABLE] |
| **Likelihood** | Low on the default images |
| **Severity** | High |
| **Precautions** | Before the upgrade, read the running RabbitMQ version (`rabbitmqctl --version`). Running the upgrade with `-t rabbitmq` first runs the same check, but before any other play. `--skip-tags rabbitmq-version-check` skips the check entirely |
| **Evidence** | `roles/rabbitmq/tasks/deploy.yml:2-3`, `roles/rabbitmq/tasks/upgrade.yml:2-3`, `roles/rabbitmq/tasks/version-check.yml:2-102` (`run_once` and tag `:4-5`, facts task `:10-17`, condition `:19-20`, one-shot `:28-47`, split `:49-64`, asserts `:66-95` and `:97-102`); `roles/rabbitmq/defaults/main.yml:131-138` (`rabbitmq_allowed_upgrades`); `library/kolla_container_facts.py:277-281` (no `supports_check_mode`); ansible-core 2.21.7 `lib/ansible/module_utils/basic.py:452-453` (such a module is skipped under `--check`), `lib/ansible/plugins/strategy/__init__.py:563-567` (`run_once` failure marks every host failed), `lib/ansible/executor/playbook_executor.py:193-195`; `site.yml:522`, `site.yml:84-519` (earlier plays); kolla `kolla/docker/rabbitmq/Dockerfile.j2:27-30`; [RabbitMQ](../components/rabbitmq.md) |

<a id="r29"></a>

### R29 — HAProxy frontend change written by `genconfig` or a tagged run

**Since 2025.1** [CODE] ([F18](../reference/findings.md#f18)): besides `genconfig`, any tagged service run now writes
a frontend without restarting HAProxy.

| | |
|---|---|
| **Operation / trigger** | A change that alters a service's HAProxy frontend (port, TLS, external FQDN, single external frontend, health check), written by `genconfig` (`kolla_action=config`) or by a run tagged with the service (`-t keystone`) |
| **What actually happens** | each service's `loadbalancer.yml` imports `loadbalancer-config` with `tags: always`, so `/etc/kolla/haproxy/services.d/<svc>.cfg` is rewritten. The `haproxy-config` tasks no longer notify; the restart comes only from the final `check-containers` include of the loadbalancer play, which carries only the play tags (`haproxy`, `keepalived`, `loadbalancer`) and is skipped under `config`. HAProxy keeps the old frontend until a run with `-t haproxy`, `-t loadbalancer` or no tag, whose check compares `services.d` and restarts HAProxy (staged, [R8](#r8)). On the first 2026.1 run, the frontends whose template changed, such as Horizon's backend port 8080, change this way |
| **Blast radius** | the service's API (old frontend) |
| **VM impact** | none |
| **API impact** | the old frontend stays live; [NOT AVAILABLE] whether clients fail against it |
| **Likelihood** | High |
| **Severity** | Medium (drift) |
| **Precautions** | Copy `/etc/kolla/haproxy/services.d/` before the run and diff after; apply a frontend change deliberately with `-t haproxy` (staged restart, R8) |
| **Evidence** | `kolla_ansible/cli/commands.py:128-140`; `site.yml:147-391` (final check at `:385-391`); e.g. `site.yml:259-264`; `roles/loadbalancer-config/tasks/main.yml:2-10`; `roles/haproxy-config/tasks/main.yml:2-22`; `roles/loadbalancer/handlers/main.yml:9-34` (`kolla_action != "config"` at `:16-17`); `roles/loadbalancer/templates/haproxy/haproxy.json.j2:17-18`; `roles/service-check-containers/tasks/main.yml:34-42`; [Predict and inspect a run](../operations/predict-a-run.md); [Reconfigure a single service](../operations/reconfigure-a-service.md) |

<a id="r30"></a>

### R30 — Octavia with the amphora provider and no Valkey

**Still applies to 2026.2** [CODE]. **Since 2026.1:** the redis role is gone, so the jobboard runs on Valkey only;
the sentinel name follows `valkey_sentinel_monitor_name`; `upgrade` still does not create the persistence database.

| | |
|---|---|
| **Operation / trigger** | `prechecks`, `deploy`, `reconfigure` or `upgrade` with `enable_octavia: yes`, the default amphora provider, and `enable_valkey` left at `no`; also an `enable_redis: yes` kept from 2025.1 |
| **What actually happens** | `enable_octavia_jobboard` is on by default with the amphora provider, so `octavia.conf` gets a `[task_flow]` section whose jobboard lists the `valkey` hosts, and a `persistence_connection` to the `octavia_persistence` database, which `deploy` and `reconfigure` create. `prechecks` fails until `enable_valkey` is on, and fails while `enable_redis` is still set; `deploy`, `reconfigure` and `upgrade` do not run those asserts and render the section whether or not the Valkey play runs. [NOT AVAILABLE] How Octavia behaves when the jobboard points at hosts with no Valkey, and whether running flows survive a move from Redis to Valkey |
| **Blast radius** | Octavia (load balancer create/update) |
| **VM impact** | [NOT AVAILABLE] for amphora instances |
| **API impact** | [NOT AVAILABLE] |
| **Likelihood** | Certain (default) |
| **Severity** | Medium |
| **Precautions** | Before the upgrade, choose: `enable_valkey: yes` (deployed by its own play, before Octavia), or `enable_octavia_jobboard: no`; set `enable_redis: no`; make sure `passwords.yml` has `octavia_persistence_database_password`; run `prechecks` |
| **Evidence** | `group_vars/all/octavia.yml:4`, `group_vars/all/valkey.yml:2`, `:23`; `roles/octavia/templates/octavia.conf.j2:175-186` (sentinel name at `:184`); `roles/octavia/tasks/precheck.yml:69-75`; `roles/prechecks/tasks/service_checks.yml:60-65` (`enable_redis`); `roles/octavia/tasks/upgrade.yml:1-12`; `site.yml:432`, `:962` (the Valkey play before Octavia); `etc/kolla/passwords.yml:121`; [Octavia](../components/octavia.md) |

<a id="r31"></a>

### R31 — `kolla-ansible migrate-container-engine`

**Since 2025.1** [CODE].

| | |
|---|---|
| **Operation / trigger** | `kolla-ansible migrate-container-engine` after changing `kolla_container_engine` (Docker to Podman or back) |
| **What actually happens** | on every `baremetal` host in one play (no `serial`): fails if the target engine's package is already installed, installs the target engine and SDK, cleans the OVS bridges when Open vSwitch runs, **stops every container** of the current engine, moves the volumes, removes the RabbitMQ Mnesia tables, removes all containers and images and uninstalls the old engine; then redeploys everything with `site.yml` (`kolla_action: deploy`) and runs `post-deploy`. The CLI asks for no confirmation. [NOT AVAILABLE] What happens to running guests while `nova_libvirt` is stopped, and how long the cloud is down |
| **Blast radius** | the whole cloud |
| **VM impact** | `nova_libvirt` and OVS stopped on every compute at once; [NOT AVAILABLE] the effect on guests |
| **API impact** | total, until the redeploy ends |
| **Likelihood** | Certain |
| **Severity** | Critical |
| **Precautions** | Treat as a full outage; take a database backup first; there is no batching and no confirmation guard |
| **Evidence** | `kolla_ansible/cli/commands.py:540-553`; `migrate-container-engine.yml:1-22`; `roles/container-engine-migration/defaults/main.yml:15-17`; [fact sheet E §6.1](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#61-migrate-container-engine-since-20251); [Database operations](../operations/database-operations.md) |

<a id="r32"></a>

### R32 — `reconfigure` or `upgrade` expected to honour `kolla_serial`

**Since 2025.1** [CODE] ([F19](../reference/findings.md#f19)).

| | |
|---|---|
| **Operation / trigger** | `kolla-ansible reconfigure` or `upgrade` run with `-e kolla_serial=N`, or with `ANSIBLE_SERIAL` set in the environment as in 2024.1, to roll the change host by host |
| **What actually happens** | `ANSIBLE_SERIAL` is now a constant `0` in the Python CLI; `reconfigure` and `upgrade` put it in their own extra vars as `kolla_serial`, after the user's `-e`, and the later value wins. Every play then runs all its hosts in one batch. The environment variable is not read. `deploy`, which runs the same tasks as `reconfigure`, passes no serial of its own, so `-e kolla_serial=N` still batches it |
| **Blast radius** | every host of each play, at once |
| **VM impact** | as the restarts of the run (R1, R7) |
| **API impact** | as the restarts of the run |
| **Likelihood** | High (procedures written for 2024.1 and earlier) |
| **Severity** | High |
| **Precautions** | Batch with `deploy -e kolla_serial=N` instead of `reconfigure`, or with `--limit`; for `upgrade`, use per-service tags and `--limit` |
| **Evidence** | `kolla_ansible/cli/commands.py:20-22`, `:149-151`, `:298-300`; [fact sheet E §11](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#11-kolla-ansible-cli); [Write config first, apply in controlled batches §1.2](../operations/controlled-batches.md#12-rolling-runs-with-kolla_serial-not-with-reconfigure) |

<a id="r33"></a>

### R33 — First run with the OVN Southbound relays on: chassis move to the relays

**Since 2025.1** [CODE]. On a cloud that ran 2025.1 with the default `enable_ovn_sb_db_relay`, the move has already
happened; it applies to a cloud that turned the relays off and turns them on later. **Since 2026.1:** the OVN
containers get a new `/run/ovn` volume, so the first 2026.1 check recreates them ([OVN](../components/ovn.md)).

| | |
|---|---|
| **Operation / trigger** | The first `upgrade` or `deploy` with `enable_ovn: yes` and `enable_ovn_sb_db_relay` on, on a cloud that ran without relays |
| **What actually happens** | the `ovn-controller` play sets `ovn-remote` of every chassis to a relay, picked per host, before the `ovn-db` play has created the relay containers, which start on the `ovn-sb-db-relay` hosts, one per 50 `ovn-controller` hosts. The Neutron OVN metadata and OVN agents also move to a relay; `ovn-northd`, neutron-server and Octavia stay on the Southbound cluster. `ovn_controller` itself is not restarted by the move. [NOT AVAILABLE] How long each chassis stays without a Southbound connection, and what that does to the data plane |
| **Blast radius** | every OVN chassis |
| **VM impact** | [NOT AVAILABLE] |
| **API impact** | [NOT AVAILABLE] whether port bindings are delayed meanwhile |
| **Likelihood** | Certain (OVN, relays off before) |
| **Severity** | Medium–High |
| **Precautions** | Decide on the relays before the run; to keep the layout without relays, set `enable_ovn_sb_db_relay: no`; otherwise plan the first run as a network change |
| **Evidence** | `group_vars/all/ovn.yml:3`, `:8-10`; `roles/ovn-controller/tasks/setup-ovs.yml:50`; `site.yml:652`, `:665-678`; `roles/ovn-db/defaults/main.yml:31-41`; [OVN](../components/ovn.md) |

<a id="r34"></a>

### R34 — Services upgraded before `kolla_toolbox` runs its 2026.1 image

**Since 2026.1; does not arise on a cloud that 2026.1 deployed** [CODE] ([F23](../reference/findings.md#f23)): its
toolbox image already has `ansible-runner`, which the 2026.2 module still requires (`library/kolla_toolbox.py:385-392`).
The entry is kept for a cloud still on a 2025.1 toolbox image; to be confirmed by the community.

| | |
|---|---|
| **Operation / trigger** | A tagged `upgrade`, `deploy` or `reconfigure` (e.g. `upgrade -t keystone`), or a `--limit` that leaves out the toolbox host, run after the 2026.1 images are pulled but before the `kolla_toolbox` container runs the 2026.1 image; also an inventory that still names the 2025.1 group `kolla-toolbox` |
| **What actually happens** | the 2026.1 `kolla_toolbox` module first tests for `/opt/ansible/bin/ansible-runner` in the running `kolla_toolbox` container and fails when it is missing, which is the case of the 2025.1 image. Every task that goes through the module fails: the Keystone registration of the services, the Keystone bootstrap, database creation, the OVS post-config items and the hypervisor list. The role play stops on that host after its earlier tasks have run. An untagged run updates the toolbox in the second play of `site.yml`, before the services |
| **Blast radius** | the services of the run |
| **VM impact** | none directly; [NOT AVAILABLE] the effect of a service left half-upgraded |
| **API impact** | [NOT AVAILABLE] |
| **Likelihood** | Certain (such an order) |
| **Severity** | High |
| **Precautions** | Rename the inventory groups (`kolla_toolbox`, `kolla_logs`) first; run `kolla-ansible upgrade -t kolla_toolbox` (or an untagged run) before any tagged service upgrade |
| **Evidence** | `library/kolla_toolbox.py:371-435` (`main`), `:385-392` (the check and its message); kolla `kolla/docker/kolla-toolbox/Dockerfile.j2:88` (`ansible-runner`, not in the 2025.1 image); `site.yml:98-111` (the `kolla_toolbox` play, second after `logs`); `inventory/multinode:192`; [Kolla images](../concepts/kolla-images.md) |

<a id="r35"></a>

### R35 — iSCSI backend without LVM: no `iscsid` on the computes

**Since 2026.1** [CODE] ([F28](../reference/findings.md#f28)); the condition was evaluated with ansible-core 2.21.7 on a
dummy inventory, not on a cloud; to be confirmed by the community.

| | |
|---|---|
| **Operation / trigger** | The 2026.1 `upgrade` or `deploy` of a cloud with `enable_cinder_backend_iscsi: true` and no LVM backend (`enable_cinder_backend_lvm: false`) |
| **What actually happens** | the new `enable_iscsid_for_cinder` expression puts two conditions without `else` inside one condition, so with LVM off it is undefined and the `iscsid` service's `enabled` becomes `false`. The compute hosts, which ran `iscsid` in 2025.1, are no longer in the `iscsid` tasks: their 2025.1 `iscsid` container is neither checked nor restarted, and stays on the 2025.1 image. With LVM on, a host that is only in `cinder-volume-lvm` gets no `iscsid` either |
| **Blast radius** | the computes (iSCSI attachments) |
| **VM impact** | [NOT AVAILABLE] whether iSCSI volume attachments keep working |
| **API impact** | none |
| **Likelihood** | Certain (such a backend) |
| **Severity** | High |
| **Precautions** | Check with `kolla-ansible deploy -t iscsi --check` whether the computes appear in the `iscsid` tasks; until a fix, keep the 2025.1 container in mind on the computes and plan its replacement |
| **Evidence** | `roles/iscsi/defaults/main.yml:6` (`enabled`), `:58-71` (groups and expression); 2025.1 `roles/iscsi/defaults/main.yml:60`; [iSCSI](../components/iscsi.md) |

<a id="r36"></a>

### R36 — Keystone outage while `upgrade` replaces `keystone` with `keystone_api`

**Since 2026.2** [CODE] ([F34](../reference/findings.md#f34)); the length of the outage is left for the community to
confirm ([Q26](../troubleshooting/open-questions.md#q26)).

| | |
|---|---|
| **Operation / trigger** | The first `kolla-ansible upgrade` that reaches the `keystone` role on a 2026.1 cloud (untagged, or `-t keystone`); also a `deploy` or `reconfigure` with the 2026.2 code before that upgrade |
| **What actually happens** | `upgrade` removes the `keystone` container on every Keystone host first (`ignore_missing`), and runs every host at once (`kolla_serial=0`); then it renders `/etc/kolla/keystone-api/`, and the handlers start `keystone_api`. Between the two, no Keystone API answers and every token request of the cloud fails. A `deploy` or `reconfigure` does not remove `keystone`: it starts `keystone_api` beside it, and the port precheck is skipped when either container exists; what happens on the shared port is [NOT AVAILABLE]. The HAProxy file of the old service name is removed and rewritten |
| **Blast radius** | cloud-wide (every API call that needs a token) |
| **VM impact** | none on running VMs; [NOT AVAILABLE] for operations in flight that need a token (live migrations, volume attachments) |
| **API impact** | every API, for the length of the window [NOT AVAILABLE] |
| **Likelihood** | Certain (on the upgrade to 2026.2) |
| **Severity** | High |
| **Precautions** | Announce the Keystone step as an outage; upgrade Keystone in its own tagged run (`upgrade -t keystone`) after `pull`, so the window is not lengthened by downloads; do not run `deploy` or `reconfigure` with the 2026.2 code before that upgrade; move scripts, monitoring checks and log collection to `keystone_api` and `keystone-api.log` |
| **Evidence** | `roles/keystone/tasks/upgrade.yml:2-9` (remove `keystone`), `:11-15` (config, check-containers); `roles/keystone/defaults/main.yml:3-11`; `roles/keystone/tasks/precheck.yml:22-33`; `roles/keystone/tasks/loadbalancer.yml:3-7`; `kolla_ansible/cli/commands.py:300` (`kolla_serial`); [Keystone](../components/keystone.md) |

<a id="r37"></a>

### R37 — An availability zone in the inventory purges hosts from Nova aggregates

**Since 2026.2** [CODE] ([F37](../reference/findings.md#f37)); which hosts are removed on a real cloud is left for the
community to confirm ([Q27](../troubleshooting/open-questions.md#q27)).

| | |
|---|---|
| **Operation / trigger** | Any `deploy` or `reconfigure` that reaches `nova-cell` once `nova_compute_availability_zone` is set for one compute, or `nova_compute_aggregates` names an aggregate |
| **What actually happens** | the new `aggregate.yml` creates the aggregates the inventory names and sets their hosts with `purge_hosts: true`. With one AZ set, every Nova aggregate that has an AZ is reconciled with the hosts the current cell's inventory places in it: hosts added by hand, and the hosts of other cells, are removed from it. Aggregates named in `nova_compute_aggregates` lose the hosts the inventory does not list. Nothing runs while both variables are unset |
| **Blast radius** | every AZ aggregate of the cloud (all cells) |
| **VM impact** | none on running VMs; new instances, migrations and evacuations may be placed differently [NOT AVAILABLE] |
| **API impact** | scheduling only |
| **Likelihood** | Certain (once one AZ is set in the inventory) |
| **Severity** | High |
| **Precautions** | Before setting the first AZ, list `openstack aggregate list --long` and every aggregate's hosts; put every AZ host of every cell in the inventory, or keep the variables unset and manage aggregates by hand; with several cells, check what each cell's run does to the other cell's aggregates |
| **Evidence** | `roles/nova-cell/tasks/aggregate.yml:2-5`, `:23-51`, `:53-71`, `:78-95`; `kolla_ansible/nova_filters.py:138-169`; `roles/nova-cell/tasks/deploy.yml:52-53`; `roles/nova-cell/tasks/reconfigure.yml:2-3`; `roles/nova-cell/defaults/main.yml:537,542`; [Nova](../components/nova.md) |

## Heat map (likelihood × severity)

```mermaid
quadrantChart
  title Risk heat map (relative)
  x-axis Low likelihood --> High likelihood
  y-axis Low severity --> High severity
  quadrant-1 Prevent or control strictly
  quadrant-2 Prepare contingency
  quadrant-3 Accept
  quadrant-4 Standardise procedure
  R1 nova compute change: [0.85, 0.6]
  R3 RabbitMQ membership: [0.9, 0.8]
  R7 OVS restart: [0.6, 0.95]
  R8 HAProxy ProxySQL restart: [0.75, 0.7]
  R12 tag change via deploy: [0.55, 0.93]
  R14 bootstrap servers rerun: [0.4, 0.88]
  R16 destroy: [0.05, 0.98]
  R11 pull: [0.9, 0.15]
  R24 60s stop timeout: [0.95, 0.45]
  R26 first run drift: [0.85, 0.72]
  R27 quorum only: [0.2, 0.72]
  R28 RabbitMQ version gate: [0.25, 0.66]
  R29 frontend drift: [0.75, 0.4]
  R30 Octavia without Valkey: [0.65, 0.5]
  R31 container engine migration: [0.1, 0.97]
  R32 serial ignored: [0.7, 0.75]
  R33 OVN relays: [0.3, 0.6]
  R25 common tag drift: [0.75, 0.35]
  R34 toolbox upgraded late: [0.5, 0.7]
  R35 iscsid missing: [0.3, 0.75]
  R36 Keystone rename outage: [0.9, 0.7]
  R37 aggregate purge: [0.35, 0.72]
```

## Related

- [Operations](../operations/index.md) — the scenario walk-throughs and the commands
- [Pre-execution checklist](../operations/pre-execution-checklist.md) — what to check before a run
- [Technical findings](../reference/findings.md) — F17 to F19 behind R27, R29 and R32, F2 behind R25, F23 behind R34,
  F28 behind R35, F34 behind R36, F35 behind R26, F37 behind R37, F30 and F31 behind R9, F32 behind R3
- [Open questions](../troubleshooting/open-questions.md) — the open questions behind the [NOT AVAILABLE] cells
- [Tag index](tag-index.md) — from a tag to its component page, which lists the risks of the tag
- [What a tag really executes](tags.md) — the shared check that replaced loop-notify, and the other tag semantics
  that the evidence cells cite
- [2026.1 risk register](../../2026.1/risk/risk-register/) — the same page for 2026.1
