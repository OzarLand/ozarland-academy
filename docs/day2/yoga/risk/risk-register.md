---
title: Risk register
description: 25 potentially dangerous operations on a running Kolla-Ansible Yoga platform, with impact, likelihood, severity, precautions and evidence.
tags: [risk, nova, libvirt, neutron, openvswitch, haproxy, mariadb, rabbitmq, memcached, keystone, glance, swift, deploy, reconfigure, upgrade, pull, stop, destroy, bootstrap-servers, mariadb-recovery, loop-notify, limit, images, inventory]
remember:
  - "Rated Critical: <code>openvswitch_vswitchd</code> restart or recreate (R7), image tag change run with <code>deploy</code> instead of <code>upgrade</code> (R12), <code>bootstrap-servers</code> re-run (R14), <code>stop</code> (R15), <code>destroy</code> (R16)."
  - "A config change touching nova-compute, then <code>deploy</code>/<code>reconfigure</code>, restarts <code>nova_compute</code>, <code>nova_libvirt</code> and <code>nova_ssh</code> on every affected compute, all at once with the default serial 0. <span class=\"ev ev-code\">CODE</span>"
  - "Whether running VMs keep running, and whether live migrations in flight fail, during that restart is <span class=\"ev ev-na\">NOT AVAILABLE</span>"
  - "Before a nova-compute change: <code>genconfig</code> + <code>diff</code>, then <code>deploy-containers --limit</code> in batches; drain live migrations first; validate libvirt restart behaviour in staging."
  - "Changing the image tag and running <code>deploy</code> instead of <code>upgrade</code> recreates every container fleet-wide and skips the upgrade-specific steps; use <code>pull</code> then <code>upgrade</code> (Yoga docs). <span class=\"ev ev-code\">CODE</span>"
scenarios:
  - title: "A new image tag on a running cloud"
    situation: "You must move your production cloud to a new <code>openstack_tag</code>. A colleague has already changed the tag in <code>globals.yml</code> and proposes to run <code>kolla-ansible deploy</code>, \"since deploy is idempotent anyway\"."
    ask: "What would you do?"
    choices:
      - text: "Run <code>kolla-ansible deploy</code> with the new tag, as proposed."
        verdict: "avoid"
        why: "This is R12, rated Critical <span class=\"ev ev-code\">CODE</span>: every container is recreated (fleet-wide), and upgrade-specific steps (RPC pin removal, nova-status check, online migrations, except Placement's) do not run. For Neutron, <code>bootstrap_neutron</code> runs <code>neutron-db-manage … upgrade head</code> with the new image before the handlers restart the old <code>neutron_server</code> containers."
      - text: "Run <code>kolla-ansible upgrade</code> on the whole cloud at once, with no tag and no serial, and let each host fetch its images."
        verdict: "risky"
        why: "<code>upgrade</code> is the right action, but this skips the precautions the register gives for R12: use <code>pull</code> then <code>upgrade</code>, per-service tags, <code>ANSIBLE_SERIAL</code>."
      - text: "Run <code>kolla-ansible pull</code> first, then <code>upgrade</code> with per-service tags and <code>ANSIBLE_SERIAL</code>."
        verdict: "best"
        why: "These are exactly the precautions for R12 (Image tag change run with <code>deploy</code> instead of <code>upgrade</code>): use <code>pull</code> then <code>upgrade</code> (Yoga docs); per-service tags; <code>ANSIBLE_SERIAL</code>."
    see: "r12"
  - title: "Re-running bootstrap-servers for a new compute"
    situation: "You are adding one compute to a cloud with 40 live computes. To prepare the new host, a colleague wants to run <code>kolla-ansible bootstrap-servers</code> against the whole inventory, \"to keep every host consistent\"."
    ask: "What would you do?"
    choices:
      - text: "Run <code>bootstrap-servers</code> on every host with <code>-e kolla_serial=1</code>."
        verdict: "risky"
        why: "Serial is one of the R14 precautions, but the live hosts are still re-bootstrapped: the run can restart the Docker daemon if <code>daemon.json</code> changes, disables firewalld/ufw, sets SELinux permissive and removes host packages <span class=\"ev ev-code\">CODE</span>."
      - text: "Diff <code>daemon.json</code> first, then run <code>bootstrap-servers --limit</code> on the new host only."
        verdict: "best"
        why: "The precautions for R14 are: run only with <code>--limit</code> on new hosts, or <code>-e kolla_serial=1</code>; diff <code>daemon.json</code> first."
      - text: "Run <code>bootstrap-servers</code> on the whole inventory, as suggested."
        verdict: "avoid"
        why: "This is R14, rated Critical <span class=\"ev ev-code\">CODE</span>: it can restart the Docker daemon (if <code>daemon.json</code> changes), on all hosts at once by default. Whether every container on the host stops and whether Docker's <code>unless-stopped</code> restart policy brings them back is <span class=\"ev ev-na\">NOT AVAILABLE</span>."
    see: "r14"
quiz:
  - q: "Which of these operations is rated Critical?"
    options: ["<code>kolla-ansible stop</code> (R15)", "<code>kolla-ansible genconfig</code>"]
    answer: 0
    explain: "The risks rated Critical are R7, R12, R14, R15 and R16."
    see: "r15"
  - q: "A nova-compute config change is applied by <code>reconfigure</code> with the default serial 0. What restarts?"
    options: ["<code>nova_compute</code>, <code>nova_libvirt</code> and <code>nova_ssh</code> on every affected compute, all at once", "One compute at a time"]
    answer: 0
    explain: "This is risk R1."
    see: "r1"
  - q: "Is it known whether running VMs keep running during that restart?"
    options: ["Yes, they always keep running", "No: the sources do not establish it"]
    answer: 1
    explain: "Whether live migrations in flight fail and whether running VMs keep running are <span class=\"ev ev-na\">NOT AVAILABLE</span> (R1)."
    see: "r1"
---

# Risk register

Potentially dangerous operations on a running Kolla-Ansible Yoga platform: their impact and the precautions to take
before running them. Ratings are relative to a production cloud with running VMs. The risk IDs are those of the Ussuri
study; each entry says whether the risk still applies to Yoga, with the code that shows it.

> [!NOTE]
> **Key answers**
>
> - **25 risks (R1–R25)**, each with what actually happens, its blast radius, VM and API impact, likelihood, severity,
>   precautions and evidence ([Matrix](#matrix)).
> - **Rated Critical:** [R7](#r7) (`openvswitch_vswitchd` restart or recreate), [R12](#r12) (changing the image tag and
>   running `deploy` instead of `upgrade`), [R14](#r14) (`bootstrap-servers` re-run on a live host), [R15](#r15)
>   (`kolla-ansible stop`) and [R16](#r16) (`kolla-ansible destroy`).
> - **Computes and VMs:** [R1](#r1). Any config change touching nova-compute, followed by a `deploy`/`reconfigure` with
>   a nova tag or no tag, restarts `nova_compute`, `nova_libvirt` and `nova_ssh` on every affected compute, all at once
>   with the default serial 0; whether live migrations in flight fail and whether running VMs keep running are
>   [NOT AVAILABLE].
> - **Network data plane:** [R6](#r6) (with `enable_neutron_agent_ha: yes`, the L3 agent wrapper runs
>   `neutron-netns-cleanup --force --agent-type l3` before the agent starts) and [R7](#r7); whether VM traffic is
>   interrupted is [NOT AVAILABLE]. [R5](#r5) is narrower in Yoga: an `ml2_conf.ini` override no longer reaches
>   `openvswitch_agent.ini`.
> - **Changed since Ussuri:** HAProxy restarts backups first, then the VIP holder ([R8](#r8)); the Docker API stop uses
>   `docker_graceful_timeout` (60 s), so [R24](#r24) no longer holds as written; `common` is its own play with the
>   `common` tag, so [R25](#r25) no longer applies.
> - **Likelihood × severity at a glance:** the [heat map](#heat-map-likelihood--severity).

- **Likelihood** = how likely the operation is to cause the impact *when the triggering condition is present*.
- **Severity** = worst realistic outcome.
- **Evidence** cites the source lines, or the study section that cites them. Nothing was run. [NOT AVAILABLE] marks
  outcomes that the sources do not establish.

## Matrix

| # | Risk | Likelihood | Severity |
|---|---|---|---|
| [R1](#r1) | Config change touching nova-compute | High | High |
| [R2](#r2) | Enabling or disabling a service with a logrotate or fluentd entry | High | Medium–High |
| [R3](#r3) | Changing RabbitMQ membership, password or port | Certain | High |
| [R4](#r4) | Changing memcached membership | Certain | High |
| [R5](#r5) | `ml2_conf.ini` override meant for neutron-server | Certain (neutron-server hosts only) | Medium (High where agents share the neutron-server host) |
| [R6](#r6) | `neutron_l3_agent` restart with `enable_neutron_agent_ha: yes` | Certain (if HA flag) | High |
| [R7](#r7) | `openvswitch_vswitchd` restart or recreate | Certain on image change | Critical |
| [R8](#r8) | HAProxy config change | Certain if changed | High |
| [R9](#r9) | MariaDB config change or image change | Certain if changed | High |
| [R10](#r10) | RabbitMQ image change (`upgrade`) | Certain on upgrade | High |
| [R11](#r11) | `kolla-ansible pull` | – | Low (bandwidth) |
| [R12](#r12) | Image tag change run with `deploy` instead of `upgrade` | Certain | Critical |
| [R13](#r13) | Rebuilt image under the same tag, then `deploy`/`reconfigure` without `pull` | – | Medium (drift) |
| [R14](#r14) | `bootstrap-servers` re-run on a live host | Medium | Critical |
| [R15](#r15) | `kolla-ansible stop` | Certain | Critical |
| [R16](#r16) | `kolla-ansible destroy` | Certain | Critical |
| [R17](#r17) | `prune-images` | Low | Low |
| [R18](#r18) | `mariadb_recovery` | Certain | High |
| [R19](#r19) | Keystone `reconfigure` | Certain if changed | Medium–High |
| [R20](#r20) | Glance reconfigure / deploy | Certain | Medium |
| [R21](#r21) | Enabling Swift (or `glance_backend_ceph`) on a running cloud | High | High |
| [R22](#r22) | Inventory reordering | Medium | High |
| [R23](#r23) | Any run with `--limit` on a large inventory | Certain | Low (time), Medium (drift) |
| [R24](#r24) | Effective container stop timeout is 10 s (60 s in Yoga) | Certain | Medium |
| [R25](#r25) | `-t common` believed to reconfigure fluentd/cron | Does not apply in Yoga | – |

<a id="r1"></a>

### R1 — Config change touching nova-compute

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | Any config change touching **nova-compute** (override, global flag, password, RabbitMQ list) followed by `deploy`/`reconfigure` with a nova tag or no tag |
| **What actually happens** | `nova_compute` **and `nova_libvirt` and `nova_ssh`** restart on every affected compute, **all at once** (serial 0). The cause is the loop-notify behaviour: `Check nova-cell containers` loops over `nova_cell_services` with `notify: "Restart {{ item.key }} container"`, and ansible-core notifies every item's handler when the task as a whole is changed. `nova_libvirt` is a container only when `enable_nova_libvirt_container` is true, which is the default for `nova_compute_virt_type` `kvm`/`qemu`; with a host libvirt (other virt types) there is no `nova_libvirt` restart |
| **Blast radius** | all computes |
| **VM impact** | libvirtd restart (container `nova_libvirt`, retried up to 5 times: "when guests running, nova_libvirt will raise error even though it is removed"); [NOT AVAILABLE] whether live migrations in flight fail and whether running VMs keep running |
| **API impact** | nova-compute restarts on each host; [NOT AVAILABLE] how long it is down |
| **Likelihood** | High |
| **Severity** | High |
| **Precautions** | `genconfig` + `diff`, then `deploy-containers --limit` in batches, or `ANSIBLE_SERIAL`; drain live migrations first; validate libvirt restart behaviour in staging |
| **Evidence** | `roles/nova-cell/tasks/check-containers.yml:2-21`, `roles/nova-cell/defaults/main.yml:3-63`, `roles/nova-cell/handlers/main.yml:74-168`, `group_vars/all.yml:724,1062`, `nova.yml:117-136` (`serial: '{{ kolla_serial\|default("0") }}'`); ansible-core 2.12.10 `lib/ansible/executor/playbook_executor.py:300-302` (serial 0 = one batch), `lib/ansible/executor/task_executor.py:129` and `lib/ansible/plugins/strategy/__init__.py:625-632` (one changed item marks the loop changed, then every item's `_ansible_notify` is processed); [Tags §2.4](tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code); [Nova deep dive §5](../components/nova-deep-dive.md#5-nova-libvirt-why-its-restart-is-special) |

<a id="r2"></a>

### R2 — Enabling or disabling a service with a logrotate or fluentd entry

**Still applies to Yoga, with a different reach** [CODE]: `common` is no longer pulled in by every service play. It is
its own play, tagged `common` only, on the `cron`, `fluentd`, `kolla-logs` and `kolla-toolbox` groups.

| | |
|---|---|
| **Operation / trigger** | Enabling or disabling a service that has a fluentd input entry (`fluentd_input_openstack_services`, e.g. barbican) or a logrotate entry (`enable_X` for most services) in `globals.yml`, then running the `common` play (an untagged run, or `-t common`) |
| **What actually happens** | `td-agent.conf` (its `00-global` input lists the enabled OpenStack services) and `logrotate.conf` render differently on **every host of the `common` play** → `Restart fluentd container` / `Restart cron container`; then `Check common containers` (`compare_container` runs `kolla_set_configs --check` in each container) reports changed and loop-notify also notifies **`kolla_toolbox`**. With the `multinode` inventory these are the `control`, `network`, `compute`, `storage` and `monitoring` hosts. A tagged service run (`-t nova`) does **not** run the `common` play: the files keep the old content until a later untagged or `-t common` run. Nova/Cinder/Glance configs gain sections (e.g. `[barbican]`) → those services restart when their play runs. Flags in neither list (e.g. `enable_ovn`, `enable_memcached`, `enable_redis`) leave both files unchanged; unlike Ussuri, `enable_prometheus`, `enable_openvswitch` and `enable_placement` now have logrotate entries, and `enable_prometheus_fluentd_integration` adds a fluentd input |
| **Blast radius** | fleet-wide (untagged run or `-t common`); none for fluentd/cron on a tagged service run |
| **VM impact** | fluentd, cron and kolla_toolbox are none of the containers that [Tags §3.1](tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites) traces to running VMs [CODE]; [NOT AVAILABLE] whether their restart affects VMs another way ([Apply `common` changes (fluentd, cron, kolla_toolbox) §3](../operations/apply-common-changes.md#3-how-common-actually-reaches-hosts)); Nova restarts as R1 |
| **API impact** | the services whose configs changed restart (stop with the `docker_graceful_timeout` of 60 s, then start; [R24](#r24)); [NOT AVAILABLE] how long their APIs are unavailable, and whether the fluentd, cron and kolla_toolbox restarts affect APIs ([Apply `common` changes (fluentd, cron, kolla_toolbox) §3](../operations/apply-common-changes.md#3-how-common-actually-reaches-hosts)) |
| **Likelihood** | High |
| **Severity** | Medium–High |
| **Precautions** | Treat `enable_*` changes as fleet-wide changes. Roll out with `--limit` batches; apply the `common` side deliberately with `-t common` |
| **Evidence** | `site.yml:92-103` (`Apply role common`, hosts `cron`/`fluentd`/`kolla-logs`/`kolla-toolbox`, `tags: common`); `inventory/multinode:48-53,245-255`; `roles/common/tasks/config.yml:77-147` (td-agent.conf), `:149-224` (logrotate.conf), `roles/common/defaults/main.yml:139-205` (fluentd service list), `roles/common/tasks/check-containers.yml:2-17`, `roles/common/tasks/deploy.yml`; `module_utils/kolla_docker_worker.py:26,113-119`, `module_utils/kolla_docker_worker.py:386-422` (config check); loop-notify ([Tags §2.4](tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code)); `roles/nova-cell/templates/nova.conf.j2:238-243`, `nova.yml:117-136` |

<a id="r3"></a>

### R3 — Changing RabbitMQ membership, password or port

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | Changing RabbitMQ group membership (adding/removing a controller), RabbitMQ password or port |
| **What actually happens** | `rpc_transport_url` and `notify_transport_url` (one entry per host of the `rabbitmq` group, with user, password and port) change in **every** messaging service on every host → all nova, neutron (and any compute-side agent) containers restart; `Update cell` rewrites the cell's MQ URL when it differs |
| **Blast radius** | all hosts |
| **VM impact** | as R1 plus neutron agent restart; [NOT AVAILABLE] its effect on flows |
| **API impact** | yes |
| **Likelihood** | Certain |
| **Severity** | High |
| **Precautions** | Plan as a maintenance; batch with `--limit`; verify RabbitMQ cluster health first |
| **Evidence** | `group_vars/all.yml:215-223,233`; `roles/nova-cell/tasks/create_cells.yml:31-55`; loop-notify ([Tags §2.4](tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code)) |

<a id="r4"></a>

### R4 — Changing memcached membership

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | Changing memcached membership |
| **What actually happens** | 35 roles reference `groups['memcached']` in their templates or defaults, 32 of them through a template loop (grep of `groups['memcached']` in `roles/*/templates` and `roles/*/defaults`; [fact sheet B §3.10](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#310-runtime-dependency-of-other-services-on-keystone-grep-across-ansiblerolestemplates) and [Per-role fact sheets](../reference/factsheets/index.md) give the Ussuri counts), so their services restart when their plays run; [NOT AVAILABLE] whether cached tokens are lost. Not only the control plane: `neutron.conf` is rendered for every neutron agent, so `neutron_openvswitch_agent` restarts on every compute and network node, and the dhcp, l3 and metadata agents, which get the same file, restart on network nodes; `cinder.conf` reaches every cinder service (cinder-volume/backup included) and `ceilometer.conf` every ceilometer service (ceilometer-compute included). Compute `nova.conf` (nova-cell) has no memcached list |
| **Blast radius** | controllers + network nodes + all computes (+ storage) |
| **VM impact** | OVS agent restart; [NOT AVAILABLE] its effect on flows, and whether router/DHCP traffic is interrupted on network nodes; with `enable_neutron_agent_ha`, the R6 netns cleanup |
| **API impact** | memcached server list changes; [NOT AVAILABLE] effect on auth latency and Horizon sessions |
| **Likelihood** | Certain |
| **Severity** | High |
| **Precautions** | Plan as a dataplane change, like R3: batch with `--limit` or `ANSIBLE_SERIAL`, network nodes one at a time; low-traffic window |
| **Evidence** | [fact sheet B §3.9](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#39-operationally-notable-behaviour-risks-and-oddities) item 2, [§3.10](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#310-runtime-dependency-of-other-services-on-keystone-grep-across-ansiblerolestemplates); `roles/neutron/templates/neutron.conf.j2:126`, `roles/neutron/tasks/config.yml:87-121`; `roles/cinder/tasks/config.yml:75-93`, `roles/cinder/templates/cinder.conf.j2:127`; `roles/ceilometer/tasks/config.yml:196-214`, `roles/ceilometer/templates/ceilometer.conf.j2:56` |

<a id="r5"></a>

### R5 — `ml2_conf.ini` override meant for neutron-server

**Narrower in Yoga** [CODE]: `ml2_conf.ini` is rendered only for `neutron-server` and `neutron-infoblox-ipam-agent`;
`openvswitch_agent.ini` has its own template and its own override files, so an `ml2_conf.ini` override no longer
reaches the OVS agents.

| | |
|---|---|
| **Operation / trigger** | `/etc/kolla/config/neutron/ml2_conf.ini` override (meant for neutron-server) |
| **What actually happens** | `neutron_server` (and `neutron_infoblox_ipam_agent` if enabled) restarts. On a host that also runs neutron agents (e.g. control and network roles on the same host), loop-notify in `Check neutron containers` also restarts every neutron container of that host, the OVS, dhcp, l3 and metadata agents included. OVS agents on hosts without neutron-server are not touched by this override. The OVS agent override is now `neutron/openvswitch_agent.ini` |
| **Blast radius** | neutron-server hosts (and the agents that share them) |
| **VM impact** | none on hosts without neutron-server; where agents share the host: OVS agent restart, [NOT AVAILABLE] its effect on flows, and whether router/DHCP traffic is interrupted |
| **API impact** | neutron-server restart |
| **Likelihood** | Certain (neutron-server hosts only) |
| **Severity** | Medium (High where agents share the neutron-server host) |
| **Precautions** | Put server-only options in `neutron/neutron-server.conf` or `neutron/ml2_conf.ini`; agent options in `neutron/openvswitch_agent.ini`; check the rendered diff |
| **Evidence** | `roles/neutron/tasks/config.yml:157-177` (`services_need_ml2_conf_ini`), `:196-211` (`openvswitch_agent.ini`), `roles/neutron/tasks/check-containers.yml:2-19` (loop-notify, [Tags §2.4](tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code)) |

<a id="r6"></a>

### R6 — `neutron_l3_agent` restart with `enable_neutron_agent_ha: yes`

**Still applies to Yoga** [CODE]. Yoga has no `neutron_l3_agent_failover_delay`, and the L3 agents of all notified network nodes restart at once (`roles/neutron/handlers/main.yml:90-106`).

| | |
|---|---|
| **Operation / trigger** | Any restart of `neutron_l3_agent` with `enable_neutron_agent_ha: yes` (default `no`) |
| **What actually happens** | the wrapper runs `neutron-netns-cleanup --force --agent-type l3` **before** the agent starts (the wrapper's comment: "Remove all l3 related netns in case of multiple active routers in l3 high available mode"), then `neutron-l3-agent` starts [CODE]. The single handler "Restart neutron-l3-agent container" restarts the agent on every notified network node at once; Yoga has no running/stopped split and no `neutron_l3_agent_failover_delay` [CODE]. [NOT AVAILABLE] What the command deletes: it is neutron code, which is not in these sources ([F12](../reference/findings.md#f12)) |
| **Blast radius** | network nodes (and computes with `enable_neutron_dvr`) |
| **VM impact** | [NOT AVAILABLE] whether north-south and floating-IP traffic of the routers on that node stops, whether and when `neutron-l3-agent` rebuilds the namespaces, and whether HA routers fail over |
| **API impact** | none |
| **Likelihood** | Certain (if HA flag) |
| **Severity** | High |
| **Precautions** | Restart network nodes one at a time (`--limit` or `ANSIBLE_SERIAL`); fail routers over first |
| **Evidence** | `roles/neutron/templates/neutron-l3-agent-wrapper.sh.j2:5-16`; `group_vars/all.yml:714`; `roles/neutron/handlers/main.yml:90-106`, `roles/neutron/defaults/main.yml:78-89` |

<a id="r7"></a>

### R7 — `openvswitch_vswitchd` restart or recreate

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | `openvswitch_vswitchd` restart or recreate (image change, `start-ovs` change, `-t openvswitch` with a changed image; also any `openvswitch_db`-only drift, e.g. a `start-ovsdb-server` change or a db image, volume or dimension change: `check-containers` loops over both OVS services, so loop-notify ([Tags §2.4](tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code)) also notifies the vswitchd handler, which runs after the db restart and wait) |
| **What actually happens** | `ovs-vswitchd` (the userspace daemon) restarts. The image only runs `modprobe openvswitch` (the kernel module is loaded, never unloaded or reloaded), and `start-ovs` launches `ovs-vswitchd` with no flow save/restore. Bridges and ports persist in `conf.db` on the `openvswitch_db` volume. [NOT AVAILABLE] Whether the OpenFlow tables held by the old daemon are lost, and whether `neutron-openvswitch-agent` (or `ovn-controller` with OVN) reprograms them |
| **Blast radius** | per host (all OVS hosts at once with serial 0) |
| **VM impact** | [NOT AVAILABLE] whether **all VM network traffic on the host** is interrupted until flows are restored, and for how long |
| **API impact** | none |
| **Likelihood** | Certain on image change |
| **Severity** | Critical |
| **Precautions** | Upgrade or recreate OVS host by host with evacuation or acceptance; never fleet-wide with serial 0 |
| **Evidence** | `roles/openvswitch/handlers/main.yml:2-44`, `roles/openvswitch/tasks/check-containers.yml:2-18`, `roles/openvswitch/templates/start-ovs.j2:2`, `roles/openvswitch/defaults/main.yml:87`; kolla `docker/openvswitch/openvswitch-vswitchd/extend_start.sh:3`; [Kolla images §5](../concepts/kolla-images.md#5-per-image-start-behaviour) |

<a id="r8"></a>

### R8 — HAProxy config change

**Still applies to Yoga, with a staged restart** [CODE]: the `loadbalancer` role replaces the Ussuri `haproxy`
role, and its handlers restart the backups before the node that holds the VIP.

| | |
|---|---|
| **Operation / trigger** | HAProxy config change (any service frontend via `haproxy-config`, certs, `haproxy.cfg`) |
| **What actually happens** | `haproxy` is **stopped and started** (never reloaded). The handlers first find which host holds `kolla_internal_vip_address`; every backup host restarts `haproxy` (`recreate_or_restart_container`, all backups at once) and waits for `haproxy_monitor_port`; then the VIP holder restarts `haproxy` and waits for the port. On a haproxy-only change keepalived is not stopped, so the VIP stays on a node whose haproxy is down until it is back; keepalived always runs a `check_alive` track script (interval 2, fall 2; Yoga has no switch to turn it off). [NOT AVAILABLE] whether that script moves the VIP during the master restart, and for how long the APIs are unreachable |
| **Blast radius** | all APIs + **all DB traffic** (`database_address` is `kolla_internal_fqdn`; Yoga has no ProxySQL) |
| **VM impact** | none directly; [NOT AVAILABLE] whether nova/neutron get DB errors while haproxy restarts |
| **API impact** | yes |
| **Likelihood** | Certain if changed |
| **Severity** | High |
| **Precautions** | `ANSIBLE_SERIAL=1` for haproxy changes; `--skip-tags haproxy` when you don't intend to change frontends |
| **Evidence** | `roles/loadbalancer/handlers/main.yml:1-32` (VIP lookup), `:49-76` (backups), `:128-155` (master), `:102-126` (master haproxy and keepalived stopped only on `Restart keepalived container`); `roles/haproxy-config/tasks/main.yml:14-23`; `site.yml:105-117`; `roles/loadbalancer/templates/keepalived/keepalived.conf.j2:1-5,43-45`; `group_vars/all.yml:92,615-617`; [fact sheet A §1.8](../reference/factsheets/a-infra-lb-ovn.md#18-operationally-notable-behaviour) |

<a id="r9"></a>

### R9 — MariaDB config change or image change

**Still applies to Yoga** [CODE]: the handlers restart the nodes in four waves, by position modulo 4, as in Ussuri; the
`group_by` handlers and the `serial: "33%"` restart plays only arrive in 2023.1.

| | |
|---|---|
| **Operation / trigger** | MariaDB config change or image change |
| **What actually happens** | `restart mariadb` runs "Restart MariaDB on existing cluster members", then "Start MariaDB on new nodes": each includes `restart_services.yml` for loop items 0 to 3, and a host joins the wave whose item equals its position in the `_port_alive_True` (or `_False`) group modulo 4 (one node at a time up to 4 nodes). Each node waits up to 10 × 6 s for its port and for WSREP `Synced`. A failed node is marked failed and the later waves **still run**. HAProxy's single active backend is the first host of the default shard (the others are `backup`). [NOT AVAILABLE] In which order `group_by` places the hosts, hence whether the active backend restarts first |
| **Blast radius** | DB cluster |
| **VM impact** | none directly |
| **API impact** | DB connection resets |
| **Likelihood** | Certain if changed |
| **Severity** | High |
| **Precautions** | Check `wsrep_cluster_size` and `Synced` on all nodes before; take a backup (`mariadb_backup`); watch each wave, and stop the run yourself if a node fails |
| **Evidence** | `roles/mariadb/handlers/main.yml:51-78`, `roles/mariadb/tasks/restart_services.yml:2-46`, `roles/mariadb/defaults/main.yml:58`, `group_vars/all.yml:402`; ansible-core 2.12.10 `lib/ansible/plugins/strategy/__init__.py:1025-1028,1051-1075` (one included file per loop item, run in turn; a failed host does not stop the next wave); [fact sheet B §1.2](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#12-mariadb_services-ansiblerolesmariadbdefaultsmainyml2-47), [§1.5](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#15-handlers-ansiblerolesmariadbhandlersmainyml-in-definition-order), [§1.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#18-operationally-notable-behaviour-risks-and-oddities) |

<a id="r10"></a>

### R10 — RabbitMQ image change (`upgrade`)

**Still applies to Yoga, as in Ussuri** [CODE]: when the image changed, `upgrade` stops every broker (all but the
first, then the first) before the handlers start them again, first host first. The drained, batched restart only
arrives in 2023.1.

| | |
|---|---|
| **Operation / trigger** | RabbitMQ image change (`upgrade`) |
| **What actually happens** | `upgrade.yml` compares the running image with the new one, removes the `ha-all` policy (without `om_enable_rabbitmq_high_availability`), renders the config and runs `check-containers`; then, if the image differs, it stops every broker but the first and then the first. At the handler flush "Restart first rabbitmq container" recreates the first host's broker and waits with `rabbitmqctl wait` on the pid file, with no timeout, then "Restart remaining rabbitmq containers" does the others one at a time. **The message bus is down from the first stop until the first broker is back.** [NOT AVAILABLE] how long clients take to reconnect |
| **Blast radius** | all RPC |
| **VM impact** | [NOT AVAILABLE] whether nova-compute heartbeats are lost and services are reported down |
| **API impact** | [NOT AVAILABLE] whether API calls fail while a broker restarts |
| **Likelihood** | Certain on upgrade |
| **Severity** | High |
| **Precautions** | Maintenance window; expect a full RPC outage; watch for agent and compute services reported down |
| **Evidence** | `roles/rabbitmq/tasks/upgrade.yml:5-48`, `roles/rabbitmq/handlers/main.yml:6-26`, `roles/rabbitmq/tasks/restart_services.yml:2-22`; [fact sheet B §2.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#28-operationally-notable-behaviour-risks-and-oddities) (Ussuri) |

<a id="r11"></a>

### R11 — `kolla-ansible pull`

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | `kolla-ansible pull` |
| **What actually happens** | downloads images on every host: one `pull_image` per enabled container mapped to the host (retried `service_images_pull_retries` times) |
| **Blast radius** | registry + network |
| **VM impact** | none |
| **API impact** | none |
| **Likelihood** | – |
| **Severity** | Low (bandwidth) |
| **Precautions** | Run ahead of maintenance; rate-limit with `--forks`; local registry mirror |
| **Evidence** | `roles/service-images-pull/tasks/main.yml:2-16`; `module_utils/kolla_docker_worker.py:442-476` |

<a id="r12"></a>

### R12 — Image tag change run with `deploy` instead of `upgrade`

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | Changing `openstack_tag` / `*_tag` and running `deploy` instead of `upgrade` |
| **What actually happens** | every container is **recreated** (fleet-wide); upgrade-specific steps (RPC pin removal, nova-status check, online migrations except Placement's, which run inside `bootstrap_placement`, and, with the non-default `ironic_enable_rolling_upgrade: no`, Ironic's inside `bootstrap_ironic`) do **not** run. Neutron: instead of the rolling expand → restart → contract (default `neutron_enable_rolling_upgrade: yes`), `bootstrap_neutron` runs `neutron-db-manage … upgrade head` for neutron and for each enabled subproject (`networking-sfc`, `neutron-dynamic-routing`, `neutron-vpnaas`, `vmware-nsx`) with the new image **before** the handlers restart the old `neutron_server` containers; [NOT AVAILABLE] whether `upgrade head` applies the expand and contract branches together, which would run contract migrations under live old-version servers |
| **Blast radius** | fleet-wide |
| **VM impact** | as R1 + R7 + R8 together |
| **API impact** | yes |
| **Likelihood** | Certain |
| **Severity** | Critical |
| **Precautions** | Use `pull` then `upgrade` (Yoga docs); per-service tags; `ANSIBLE_SERIAL` |
| **Evidence** | `module_utils/kolla_docker_worker.py:113-140`, `module_utils/kolla_docker_worker.py:208-224,648-670` (new image → recreate); `doc/source/user/operating-kolla.rst:163-200`; `roles/neutron/tasks/deploy.yml:20-23`, `roles/neutron/tasks/bootstrap_service.yml:2-21`, `roles/neutron/defaults/main.yml:580-588,629,634`, `roles/neutron/tasks/upgrade.yml`, `roles/neutron/tasks/rolling_upgrade.yml:13-88`; kolla `docker/neutron/neutron-server/extend_start.sh:5-13`, `docker/placement/placement-api/extend_start.sh:5-9`, `docker/ironic/ironic-api/extend_start.sh:5-8`; `roles/ironic/tasks/bootstrap_service.yml:16`, `roles/ironic/defaults/main.yml:265`; [Kolla images §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run) |

<a id="r13"></a>

### R13 — Rebuilt image under the same tag, then `deploy`/`reconfigure` without `pull`

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | Rebuilt image pushed under the **same tag**, then `deploy`/`reconfigure` without `pull` |
| **What actually happens** | nothing changes (only absent images are pulled; the comparison uses the local image of that tag). After `pull`: recreate, plus loop-notify restarts |
| **Blast radius** | – / role-wide |
| **VM impact** | as R1 |
| **API impact** | – |
| **Likelihood** | – |
| **Severity** | Medium (drift) |
| **Precautions** | Use immutable tags; always `pull` deliberately |
| **Evidence** | `module_utils/kolla_docker_worker.py:86-94` (local image lookup), `:208-223` (image id compare), `:648-674` (pull only if absent); loop-notify ([Tags §2.4](tags.md#24-loop-notify-one-changed-item-notifies-the-handlers-of-all-items-code)) |

<a id="r14"></a>

### R14 — `bootstrap-servers` re-run on a live host

**Still applies to Yoga** [CODE]; the work comes from ansible-collection-kolla (`openstack.kolla.baremetal`, whose
`pre-install.yml` writes `/etc/hosts` and the Docker repository, `install.yml` installs and removes packages, and
`post-install.yml` imports `kolla_user` and `docker_sdk`, writes `daemon.json` and restarts Docker).

| | |
|---|---|
| **Operation / trigger** | `bootstrap-servers` re-run on a live host |
| **What actually happens** | can **restart the Docker daemon** (when the `daemon.json` write reports changed; a change of the systemd drop-in alone restarts nothing) → [NOT AVAILABLE] whether every container on the host stops and whether Docker's `unless-stopped` restart policy brings them back; **all hosts at once** by default. Also disables firewalld/ufw (`disable_firewall: True`), sets SELinux permissive, and removes host packages: on Debian `lxd`, `lxc`, `open-iscsi` and, with the libvirt container, `libvirt-bin`; on RedHat, with the libvirt container, `libvirt`, `libvirt-daemon`, `iscsi-initiator-utils`. `chrony` is not removed |
| **Blast radius** | per host / fleet |
| **VM impact** | a Docker restart affects `nova_libvirt` and OVS → see R1/R7 |
| **API impact** | yes |
| **Likelihood** | Medium |
| **Severity** | Critical |
| **Precautions** | Run only with `--limit` on new hosts, or `-e kolla_serial=1`; diff `daemon.json` first |
| **Evidence** | `kolla-host.yml:4-10`; `tools/kolla-ansible:477-481`; ansible-collection-kolla `roles/baremetal/tasks/main.yml:2-16`, `roles/baremetal/tasks/install.yml:9-38` (firewall), `:159-171` (package removals), `roles/baremetal/tasks/post-install.yml:104-110,188-194` (daemon.json, restart), `:203-210` (SELinux), `roles/baremetal/defaults/main.yml:47-52,85-94`; `group_vars/all.yml:122`, `module_utils/kolla_docker_worker.py:585-595`; [fact sheet E §1–2](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#1-ansiblekolla-hostyml-the-bootstrap-servers-command) |

<a id="r15"></a>

### R15 — `kolla-ansible stop`

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | `kolla-ansible stop --yes-i-really-really-mean-it` |
| **What actually happens** | stops all Kolla containers (incl. nova_libvirt, OVS, MariaDB) on targeted hosts, except those named in `skip_stop_containers`; each stop is a Docker API stop with `docker_graceful_timeout` |
| **Blast radius** | targeted hosts |
| **VM impact** | `nova_libvirt` and OVS containers stopped; [NOT AVAILABLE] whether VM network traffic stops (see R7) |
| **API impact** | yes |
| **Likelihood** | Certain |
| **Severity** | Critical |
| **Precautions** | Use `--limit` + tags + `skip_stop_containers`; MariaDB then needs `mariadb_recovery` |
| **Evidence** | `tools/kolla-ansible:525-537`; `roles/service-stop/tasks/main.yml:2-12`; `module_utils/kolla_docker_worker.py:803-816`; [fact sheet B §1.3](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#13-task-flow-per-kolla_action) (stop), [§1.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#18-operationally-notable-behaviour-risks-and-oddities) item 4 |

<a id="r16"></a>

### R16 — `kolla-ansible destroy`

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | `kolla-ansible destroy --yes-i-really-really-mean-it` |
| **What actually happens** | stops and removes containers, volumes, `/etc/kolla/*` (except a few files), **all network namespaces and tap/brq/vxlan links** (`tools/cleanup-host`) |
| **Blast radius** | targeted hosts incl. deploy host (`hosts: all`) |
| **VM impact** | total |
| **API impact** | total |
| **Likelihood** | Certain |
| **Severity** | Critical |
| **Precautions** | Never on production; there is no `--limit` safety net beyond what you pass |
| **Evidence** | `destroy.yml:2-5`; `tools/kolla-ansible:458-476`; `roles/destroy/tasks/cleanup_containers.yml:2-3`, `roles/destroy/tasks/cleanup_host.yml`; `tools/cleanup-containers:33,36,44`, `tools/cleanup-host:5-22,81-98`; [fact sheet E §6](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#6-destroy-ansibledestroyyml-role-destroy-toolscleanup-) |

<a id="r17"></a>

### R17 — `prune-images`

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | `prune-images --yes-i-really-really-mean-it` |
| **What actually happens** | runs `docker_prune` with `images: yes` and the filter `label: kolla_version` on the `baremetal` hosts. [NOT AVAILABLE] Whether only *dangling* images are removed: that is the default of the `docker_prune` module (community.docker), which is not in these sources |
| **Blast radius** | per host |
| **VM impact** | none |
| **API impact** | none |
| **Likelihood** | Low |
| **Severity** | Low |
| **Precautions** | – |
| **Evidence** | `tools/kolla-ansible:550-561`; `prune-images.yml:4-9`; `roles/prune-images/tasks/prune_images.yml:2-8`; [fact sheet E §7](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#7-prune-images-ansibleprune-imagesyml-role-prune-images) |

<a id="r18"></a>

### R18 — `mariadb_recovery`

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | `mariadb_recovery` |
| **What actually happens** | **stops every MariaDB node**, even healthy ones, runs a wsrep recovery container on each, and bootstraps from the host with the highest seqno |
| **Blast radius** | DB cluster |
| **VM impact** | none directly |
| **API impact** | full DB outage |
| **Likelihood** | Certain |
| **Severity** | High |
| **Precautions** | Only when the cluster is fully down; identify the node with the highest seqno manually first |
| **Evidence** | `mariadb_recovery.yml:2-9`; `roles/mariadb/tasks/recover_cluster.yml:17-92`; [fact sheet B §1.3](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#13-task-flow-per-kolla_action) (Recovery step 3), [§1.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#18-operationally-notable-behaviour-risks-and-oddities) item 5 |

<a id="r19"></a>

### R19 — Keystone `reconfigure`

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | Keystone `reconfigure` (any keystone change, including memcached/RabbitMQ membership) |
| **What actually happens** | all keystone containers restart on all hosts at once (serial 0); fernet keys are pushed with `rsync --delete` from the first host where `keystone_fernet` runs (else the first keystone host), deleting others' keys; the bootstrap container (db sync) runs once |
| **Blast radius** | identity |
| **VM impact** | none |
| **API impact** | [NOT AVAILABLE] whether authentication fails while keystone restarts |
| **Likelihood** | Certain if changed |
| **Severity** | Medium–High |
| **Precautions** | `ANSIBLE_SERIAL`; verify fernet key consistency before and after |
| **Evidence** | `site.yml:543-552`; `roles/keystone/tasks/deploy.yml`, `roles/keystone/tasks/bootstrap_service.yml:31-48`, `roles/keystone/tasks/distribute_fernet.yml:12-19`, `roles/keystone/templates/fernet-push.sh.j2:20`, `roles/keystone/handlers/main.yml:2-96`; [fact sheet B §3.5](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#35-handlers-ansibleroleskeystonehandlersmainyml-order-is-load-bearing-comment-2-3), [§3.6](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#36-fernet-key-lifecycle-fact-unless-marked), [§3.7](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#37-bootstrap-db-and-registration-what-re-runs-on-reconfigure), [§3.9](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#39-operationally-notable-behaviour-risks-and-oddities) items 1–2 |

<a id="r20"></a>

### R20 — Glance reconfigure / deploy

**Still applies to Yoga** [CODE].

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
| **Evidence** | `roles/glance/tasks/bootstrap_service.yml:2-52`; `group_vars/all.yml:943,948,952`; `roles/glance/defaults/main.yml:6,71`; [fact sheet C §1](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#1-glance) |

<a id="r21"></a>

### R21 — Enabling Swift (or `glance_backend_ceph`) on a running cloud

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | Enabling Swift (or `glance_backend_ceph`) on a running cloud |
| **What actually happens** | silently switches Glance's backend (`glance_backend_swift` follows `enable_swift`, and `glance_backend_file` becomes false); [NOT AVAILABLE] whether existing file-store images stay readable |
| **Blast radius** | glance |
| **VM impact** | [NOT AVAILABLE] whether boots from existing images fail |
| **API impact** | yes |
| **Likelihood** | High |
| **Severity** | High |
| **Precautions** | Set `glance_backend_*` explicitly before enabling Swift |
| **Evidence** | `group_vars/all.yml:943-947`; [fact sheet C §1.8](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#18-operational-notes) |

<a id="r22"></a>

### R22 — Inventory reordering

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | Inventory reordering (loadbalancer, mariadb, glance, nova-conductor, keystone groups) |
| **What actually happens** | keepalived priorities change (priority = position in `loadbalancer` + 1); the MariaDB active HAProxy backend moves (first host of the default shard); glance moves (file backend: first `glance-api` host); bootstrap/discovery targets (`groups[...][0]`, e.g. cell creation on the first nova-conductor host, fernet push fallback to the first keystone host) change |
| **Blast radius** | per group |
| **VM impact** | indirect |
| **API impact** | possible |
| **Likelihood** | Medium |
| **Severity** | High |
| **Precautions** | Treat inventory order as configuration; never reorder casually |
| **Evidence** | `roles/loadbalancer/templates/keepalived/keepalived.conf.j2:13`; `roles/mariadb/defaults/main.yml:58`, `group_vars/all.yml:402,952`; `roles/nova-cell/tasks/create_cells.yml:4,28`; `roles/keystone/tasks/distribute_fernet.yml:16-19`; fact sheets [A §1.8](../reference/factsheets/a-infra-lb-ovn.md#18-operationally-notable-behaviour), [B §1.2](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#12-mariadb_services-ansiblerolesmariadbdefaultsmainyml2-47), [§1.5](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#15-handlers-ansiblerolesmariadbhandlersmainyml-in-definition-order), [C §1](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#1-glance) |

<a id="r23"></a>

### R23 — Any run with `--limit` on a large inventory

**Still applies to Yoga** [CODE].

| | |
|---|---|
| **Operation / trigger** | Any run **with `--limit`** on a large inventory |
| **What actually happens** | fact gathering for **all** hosts is executed **sequentially** by the limited hosts (delegated loop) → long runtime; cross-host files are not updated on non-limited hosts |
| **Blast radius** | – |
| **VM impact** | none |
| **API impact** | none |
| **Likelihood** | Certain |
| **Severity** | Low (time), Medium (drift) |
| **Precautions** | Enable fact caching (`ansible-tuning.rst`); follow up with a full run when cross-host config changed |
| **Evidence** | `gather-facts.yml:29-50` (each limited host loops over its share of `groups['all']`: one delegated `setup` per host without facts); ansible-core 2.12.10 `lib/ansible/executor/task_executor.py:305-400` (loop items run one after another) |

<a id="r24"></a>

### R24 — Effective container stop timeout is 10 s

**No longer holds as written in Yoga** [CODE]: `kolla_docker` stops a container through the Docker API with
`graceful_timeout`, which comes from `docker_common_options`, i.e. `docker_graceful_timeout` (60 s); there are no
systemd units in Yoga. The 10 s value remains only as the module
default when no `graceful_timeout` is passed, which plays using `docker_common_options` do not hit.

| | |
|---|---|
| **Operation / trigger** | Any container restart or stop (`recreate_or_restart_container`, `restart_container`, `stop_container`) |
| **What actually happens** | a restart is a Docker API `stop` with a 60 s timeout followed by a `start`; a recreate stops, removes and creates the container. Docker sends SIGTERM and kills a service still running after 60 s (heat-engine, cinder-volume copies, glance uploads) [NOT AVAILABLE: Docker semantics, not in these sources]. The Docker client times out after `client_timeout` (`docker_client_timeout`: 120 s). [NOT AVAILABLE] Whether services started by a shell wrapper that does not `exec` them (e.g. `neutron-l3-agent`, `haproxy`, `ovs-vswitchd`, `ovsdb-server`) receive SIGTERM at all ([Kolla images §2.6](../concepts/kolla-images.md#26-signals-and-pid-1)) |
| **Blast radius** | all restarts |
| **VM impact** | in-flight operations killed after 60 s |
| **API impact** | – |
| **Likelihood** | Certain |
| **Severity** | Medium |
| **Precautions** | Drain long operations before restarts; raise `docker_graceful_timeout` if needed (it applies to the next stop) |
| **Evidence** | `module_utils/kolla_docker_worker.py:47,648-670,803-836`; `library/kolla_docker.py:349-380`; `group_vars/all.yml:110,144-158`; [Repository architecture §6](../concepts/repository-architecture.md#6-custom-modules--container-lifecycle-via-kolla_docker); kolla `docker/base/Dockerfile.j2:428`, `docker/base/start.sh:24`; `roles/neutron/templates/neutron-l3-agent-wrapper.sh.j2:13`, `roles/openvswitch/templates/start-ovs.j2:2` |

<a id="r25"></a>

### R25 — `-t common` believed to reconfigure fluentd/cron

**Does not apply to Yoga** [CODE]: `common` is no longer a role dependency reached through a dynamic include; it is
the `Apply role common` play in `site.yml`, with play-level `tags: common`, so `-t common` runs its tasks on the
`cron`, `fluentd`, `kolla-logs` and `kolla-toolbox` hosts. The `chrony` role (the Ussuri workaround `-t chrony`) does
not exist in Yoga.

| | |
|---|---|
| **Operation / trigger** | `-t common` believed to reconfigure fluentd/cron |
| **What actually happens** | `-t common` does reconfigure fluentd, cron and kolla_toolbox (config → check-containers → handlers). The reverse surprise exists instead: a tagged service run (e.g. `-t nova`) does not run the `common` play, so a fluentd/logrotate change waits for an untagged or `-t common` run ([R2](#r2)) |
| **Blast radius** | the `common` hosts |
| **VM impact** | – |
| **API impact** | – |
| **Likelihood** | Does not apply in Yoga |
| **Severity** | – |
| **Precautions** | Use `-t common` to apply fluentd/cron changes; verify with `docker exec … kolla_set_configs --check` |
| **Evidence** | `site.yml:92-103`; `roles/common/tasks/main.yml:1-2`, `roles/common/tasks/deploy.yml`; [Tags §2.1](tags.md#21-dynamic-include_tasks-and-tag-inheritance-code) |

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
  R1 nova compute change: [0.85, 0.75]
  R3 RabbitMQ membership: [0.9, 0.8]
  R5 ml2 override: [0.8, 0.45]
  R7 OVS restart: [0.6, 0.95]
  R8 HAProxy restart: [0.75, 0.65]
  R12 tag change via deploy: [0.55, 0.93]
  R14 bootstrap servers rerun: [0.4, 0.88]
  R16 destroy: [0.05, 0.98]
  R11 pull: [0.9, 0.15]
  R24 60s stop timeout: [0.95, 0.45]
```

R25 is left out of the heat map: it does not apply to Yoga.

## Related

- [Operations](../operations/index.md) — the scenario walk-throughs and the commands
- [Pre-execution checklist](../operations/pre-execution-checklist.md) — what to check before a run
- [Open questions](../troubleshooting/open-questions.md) — the open questions behind the [NOT AVAILABLE] cells
- [Tag index](tag-index.md) — from a tag to its component page, which lists the risks of the tag
- [What a tag really executes](tags.md) — loop-notify and the other tag semantics that the evidence cells cite
