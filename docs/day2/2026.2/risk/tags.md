---
title: What a tag really executes
description: "How tags select work in Kolla-Ansible 2026.2 and what each important tag executes: target hosts, containers that can restart, per-tag answers."
tags: [tags, handlers, loop-notify, serial, limit, nova, neutron, openvswitch, ovn, haproxy, loadbalancer, letsencrypt, etcd, keystone, iscsi, valkey, logs, cron, fluentd, kolla-toolbox, prometheus, reconfigure]
remember:
  - "Handlers are still never filtered by tags, but in 2026.1 a service tag no longer restarts HAProxy: the step that compares the HAProxy container carries only the <code>haproxy</code>, <code>keepalived</code> and <code>loadbalancer</code> tags, so <code>-t keystone</code> rewrites the Keystone frontend file and leaves HAProxy on the old configuration. <span class=\"ev ev-code\">CODE</span>"
  - "Loop-notify is gone: a nova-compute-only override restarts <code>nova_compute</code> only, but still on every compute host the play reaches. <span class=\"ev ev-code\">CODE</span>"
  - "A tag never restricts which hosts a play targets; use <code>--limit</code> for that."
  - "Since 2026.1: <code>-t common</code> runs only the <code>logs</code> and <code>kolla_toolbox</code> plays; cron and fluentd changes need <code>-t cron</code>, <code>-t fluentd</code> or an untagged run. <span class=\"ev ev-code\">CODE</span>"
  - "<code>--list-tasks</code> is not usable for Kolla; to predict restarts, use <code>genconfig</code> plus <code>kolla_set_configs --check</code>. <span class=\"ev ev-code\">CODE</span>"
scenarios:
  - title: "Try a nova-compute change on a few computes first"
    situation: "Your cloud has 40 computes. You changed an override in <code>/etc/kolla/config/nova/nova-compute.conf</code> and want it applied to 4 computes only, as a first step. A colleague says: \"Just run <code>reconfigure -t nova-cell</code>: the tag only picks the hosts that need it.\""
    ask: "What would you do?"
    choices:
      - text: "Run <code>kolla-ansible reconfigure -t nova-cell</code> as suggested, without <code>--limit</code>."
        verdict: "avoid"
        why: "A tag never restricts which hosts a play targets; use <code>--limit</code> for that. <code>nova-cell</code> touches every compute, and the override restarts <code>nova_compute</code> on every compute host at once (<code>reconfigure</code> always runs with <code>kolla_serial=0</code>) <span class=\"ev ev-code\">CODE</span>."
      - text: "Run <code>kolla-ansible reconfigure -t nova --limit</code> on the 4 computes, straight away."
        verdict: "risky"
        why: "<code>--limit</code> does restrict the hosts, and in 2026.1 only <code>nova_compute</code> restarts there, since loop-notify is gone <span class=\"ev ev-code\">CODE</span>. But the run also takes the Nova API, scheduler and conductor hosts out of the limit, and whether live migrations in progress fail is <span class=\"ev ev-na\">NOT AVAILABLE</span>. The page says: only with batching and a window; prefer <code>genconfig</code> + <code>deploy-containers --limit</code>."
      - text: "Run <code>genconfig</code>, predict the restarts with <code>kolla_set_configs --check</code>, then apply with <code>deploy-containers --limit</code> on the 4 computes, in a window."
        verdict: "best"
        why: "To predict restarts, use <code>genconfig</code> plus <code>kolla_set_configs --check</code>: <code>--list-tasks</code> cannot show the tasks inside roles, and <code>--check</code> is no substitute <span class=\"ev ev-code\">CODE</span>. <code>deploy-containers</code> then restarts only the containers reported changed, on the hosts of the limit."
    see: "31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites"
  - title: "Push a common config change to every host"
    situation: "You need to push a change of the former common config (fluentd, cron logrotate, kolla_toolbox) to every host of the cloud. A colleague suggests <code>-t chrony</code>, because that tag reached every host in old releases."
    ask: "What would you do?"
    choices:
      - text: "Run <code>kolla-ansible deploy -t common,cron,fluentd</code>, with <code>-e kolla_serial=N</code> if you want batches."
        verdict: "best"
        why: "In 2026.2 the former <code>common</code> work is four plays: <code>-t common</code> selects <code>logs</code> and <code>kolla_toolbox</code>, and <code>cron</code> and <code>fluentd</code> have their own tags <span class=\"ev ev-code\">CODE</span>. For these roles <code>deploy</code> and <code>reconfigure</code> run the same tasks, and <code>deploy</code> is the one that accepts <code>-e kolla_serial=N</code>: <code>reconfigure</code> always adds <code>kolla_serial=0</code> after your <code>-e</code> <span class=\"ev ev-code\">CODE</span>. These containers are not on the VM or API path."
      - text: "Run <code>kolla-ansible reconfigure -t chrony</code>, as your colleague suggests."
        verdict: "avoid"
        why: "<code>chrony</code> does not exist in 2026.2: there is no chrony play and no chrony role, so the tag runs only the <code>always</code> plays (fact gathering, <code>group_by</code>). It is not a way to reach every host; use <code>-t common,cron,fluentd</code>."
      - text: "Run an untagged <code>reconfigure</code> of the whole cloud."
        verdict: "risky"
        why: "An untagged run also reaches these roles, but it runs all 69 plays on all hosts, every host at once: every changed container restarts, with all bootstrap/DB-sync containers and the Keystone registration of all services. The page calls it the full blast radius."
    see: "4-practical-consequences"
quiz:
  - q: "In 2026.2, does <code>kolla-ansible reconfigure -t keystone</code> restart HAProxy when the Keystone frontend changed?"
    options: ["Yes, because handlers ignore tags", "No: the step that would notify the HAProxy restart carries only the loadbalancer play's tags, so it is skipped"]
    answer: 1
    explain: "The final <code>check-containers</code> include of the loadbalancer play has no tag of its own and inherits only <code>haproxy</code>, <code>keepalived</code> and <code>loadbalancer</code> <span class=\"ev ev-code\">CODE</span>. Handlers still ignore tags, but nothing notifies the HAProxy handler in that run."
    see: "22-handlers-ignore-tags-code"
  - q: "Does a tag restrict which hosts a play targets?"
    options: ["Yes, a tag selects the hosts of its service", "No: use <code>--limit</code> for that"]
    answer: 1
    explain: "A tag never restricts which hosts a play targets; use <code>--limit</code> for that."
    see: "4-practical-consequences"
  - q: "Does any play of the <code>nova-api</code> tag target compute hosts?"
    options: ["Yes", "No"]
    answer: 1
    explain: "<code>nova</code> and <code>nova-cell</code> target the computes; <code>nova-api</code> does not."
    see: "3-what-a-tag-really-executes-master-table"
  - q: "With <code>kolla-ansible deploy -e kolla_serial=1</code>, is the etcd play run one host at a time?"
    options: ["Yes, like every service play", "No: the etcd play has no <code>serial</code>"]
    answer: 1
    explain: "The etcd play does not set <code>serial</code>, so <code>kolla_serial</code> does not batch it; its handlers order the restarts instead <span class=\"ev ev-code\">CODE</span>."
    see: "25-run_once-with-serial-code"
---

# What a tag really executes

How tags actually select work in Kolla-Ansible 2026.2, and what each important tag executes. Read [Repository
architecture §3–4](../concepts/repository-architecture.md#3-anatomy-of-siteyml) first for the play and role skeleton.

> [!NOTE]
> **Key answers**
>
> - **What a tag executes, on which hosts, and which containers can restart:** the master table
>   ([§3](#3-what-a-tag-really-executes-master-table)). Config files, running VMs, API availability, networking and
>   storage, safety and prerequisites per tag:
>   [§3.1](#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites).
> - **Which tags reach the computes:** among the tags of this page, `nova`, `nova-cell`, `neutron`, `openvswitch`,
>   `ovn` (through `ovn-controller`), `iscsi` (when `iscsid` is enabled), `common`, `cron`, `fluentd` and `prometheus`
>   (through the new `prometheus-node-exporters` play) target compute hosts, as do
>   `baremetal` (`bootstrap-servers`, all hosts) and `nova-reload`/`nova-cell-reload` (work only on `upgrade`);
>   `nova-api` does not touch computes ([§3](#3-what-a-tag-really-executes-master-table)). `chrony` still does not
>   exist.
> - **Since 2025.1: loop-notify is gone.** The shared check step notifies only the containers reported changed,
>   so a nova-compute-only override restarts `nova_compute` and no longer `nova_libvirt` and `nova_ssh` [CODE]
>   ([§2.4](#24-loop-notify-is-gone-since-20251-code)).
> - **Since 2025.1: a service tag no longer restarts HAProxy.** Handlers still ignore tags, but the only step that
>   notifies the HAProxy restart is skipped under `-t <svc>`; the new frontend file waits for a later run with no tag
>   or with `-t haproxy` [CODE] ([§2.2](#22-handlers-ignore-tags-code)).
> - **Since 2026.1: `-t common` no longer reaches cron and fluentd** [CODE]. The `common` role is split into four
>   plays: `logs` and `kolla_toolbox` carry the `common` tag, `cron` and `fluentd` only their own name
>   (`site.yml:84-140`). A service tag runs none of them, so kolla_toolbox changes need `-t common` (or
>   `-t kolla_toolbox`), cron and fluentd changes need `-t cron` and `-t fluentd`, or an untagged run
>   ([§2.1](#21-dynamic-include_tasks-and-tag-inheritance-code), [§4](#4-practical-consequences)).
> - **A tag never restricts which hosts a play targets; use `--limit` for that.** `--skip-tags haproxy` skips the entire
>   loadbalancer play ([§4](#4-practical-consequences)).
> - **New and removed tags:** **since 2026.1**, `logs`, `kolla_toolbox`, `cron`, `fluentd` and
>   `prometheus-node-exporters`; `influxdb`, `kuryr`, `redis`, `telegraf`, `venus` and `zun` select nothing any more.
>   Since 2025.1: `valkey` has a play of its own (`site.yml:432-443`), the `swift` tag selects nothing, and
>   `nova-libvirt-version-check` is a tag inside the nova-cell role (**since 2026.2** without `nova-libvirt-script-check`)
>   ([§1](#1-where-tags-are-defined), [Tag index](tag-index.md)).

> **The single most important rule:** a tag name does **not** describe the work a run performs. What runs depends on:
>
> - which plays carry or inherit the tag;
> - the loadbalancer play's per-service includes, and its final check step, which carries only the play's tags;
> - handlers, which are **never filtered by tags**;
> - for MariaDB and RabbitMQ, the restart plays that the handlers fill through `group_by`.
>
> Everything below is read from the source; nothing was run against a host. The evidence labels **[CODE]** and
> **[NOT AVAILABLE]** are defined once, in [Evidence labels](../start/conventions.md#evidence-labels).

---

## 1. Where tags are defined

| Source | Example (evidence) | Inherited by |
|---|---|---|
| **Play-level tags** | loadbalancer play: `tags: [haproxy, keepalived, loadbalancer]` (`site.yml:157-160`); **since 2026.1**, the `logs` and `kolla_toolbox` plays: `tags: [common, logs]` and `tags: [common, kolla_toolbox]` (`site.yml:92-94, :107-109`), the `cron` and `fluentd` plays `tags: [cron]` and `tags: [fluentd]` (`:122-123, :137-138`). All 10 plays of `nova.yml`, e.g. `tags: [nova, nova-cell, nova-cell-deploy, nova-cell-upgrade]` (`nova.yml:135-139`). Every play of `mariadb.yml` and `rabbitmq.yml` carries `mariadb` or `rabbitmq` (`mariadb.yml:12-13,30-31,49-50,66-67,83-84`; `rabbitmq.yml:12-13,42-43,62-63`) | every task of the play, including statically imported roles and the loadbalancer play's final `check-containers` include (`site.yml:385-391`) |
| **Role-level tags** in `roles:` | `- { role: neutron, tags: neutron }` (`site.yml:704-705`). memcached has `tags: [memcache, memcached]` (`:456`); letsencrypt `tags: letsencrypt` (`:416-417`); valkey `tags: valkey` (`:442-443`); **since 2026.1**, prometheus-node-exporters `tags: [prometheus, prometheus-node-exporters]` (`:491-492`) | every task of the role. No role has a meta dependency (no role under `ansible/roles/` has a `meta/` directory), so nothing else is pulled in |
| **Task-level tags on `include_role`** | loadbalancer block: `include_role: {name: nova, tasks_from: loadbalancer}` with `tags: [nova, nova-api]` (`site.yml:318-325`) | the include statement only; see [§2.3](#23-include_role--tags-always-inside-the-haproxy-play-code) |
| **`tags: always`** | gather-facts and group_by plays (`gather-facts.yml:26,62`, `site.yml:71`). `import_role: loadbalancer-config` in every one of the 35 `loadbalancer.yml` files; nova-cell's reaches it through `import_tasks: proxy_loadbalancer.yml` → looped `include_tasks: cell_proxy_loadbalancer.yml` → `import_role`, with `tags: always` at every level (`roles/nova-cell/tasks/loadbalancer.yml:57,95,133`; `proxy_loadbalancer.yml:19`; `cell_proxy_loadbalancer.yml:13`). `roles/opensearch/tasks/register.yml:8`. `rabbitmq-upgrade.yml:17` | runs regardless of `--tags`, unless the enclosing dynamic include is skipped |
| **Tags inside roles** | `roles/nova/tasks/stop.yml:8` (`tags: nova`). `roles/service-rabbitmq/tasks/main.yml:7-8` (`tags: [service-rabbitmq]`). `roles/service-images-pull/tasks/main.yml:17-18`, `roles/rabbitmq/tasks/precheck.yml:115` (`rabbitmq-ha-precheck`), `roles/rabbitmq/tasks/version-check.yml:5` (`rabbitmq-version-check`). **Since 2025.1:** `roles/nova-cell/tasks/version-check.yml:7` (`nova-libvirt-version-check`; the `nova-libvirt-script-check` tag of 2026.1 is gone in 2026.2). `roles/cron/tasks/main.yml:2-3` carries no tag | – |
| **Other playbooks** | `kolla-host.yml:14-15` (`baremetal`, role `openstack.kolla.baremetal`), `mariadb-backup.yml:9-10`, `mariadb-recovery.yml:9-10` (`mariadb`; **since 2026.1**, the files are named with a hyphen), `bifrost.yml:5-6` (`bifrost`) | – |

The full per-play tag list is generated in [Generated inventory
§1](../reference/generated-inventory.md#1-plays-executed-by-siteyml-in-order). Per-service cards (tags, task flow,
handlers, node types) are in [Components](../components/index.md). The output of `ansible-playbook --list-tags` against
the real 2026.1 `site.yml`, produced with ansible-core 2.21.7, is in
[list-tags-site.txt](../reference/listings/list-tags-site.txt). Per play it shows the *task tags* after inheritance:
`common` is a tag of the `logs` and `kolla_toolbox` plays only (`site.yml:84-111`; listing lines 68-72), and the
letsencrypt play shows `TAGS: []` with task tag `letsencrypt` (listing lines 86-87).

---

## 2. Ansible 2.9 semantics that Kolla relies on

The heading keeps its Ussuri name for stable links. Kolla-Ansible 2026.2 installs with ansible-core 2.20 or 2.21
(`requirements.txt:14`). **Since 2026.1:** the version is checked again at run time, by the prechecks
(`roles/prechecks/vars/main.yml:4-5`, `roles/prechecks/tasks/package_checks.yml:22-32`). Everything below is read in
ansible-core 2.21.7. Whether ansible-core 2.20 behaves the same is [NOT AVAILABLE] (not studied).

### 2.1 Dynamic `include_tasks` and tag inheritance [CODE]

Every role starts with `include_tasks: "{{ kolla_action }}.yml"` (dynamic). In ansible-core 2.21, tasks inside a
dynamically included file:

- **do inherit** the tags of the enclosing *role* and *play*: `nova`, `neutron`, `common`, `haproxy`, …;
- **do not inherit** tags written on the `include_tasks` statement itself (they apply to the include only, unless
  `apply:` is used — Kolla never uses `apply:`).

In the source (ansible-core 2.21.7): without `apply:`, the include itself becomes the parent of the included blocks
(`lib/ansible/playbook/task_include.py:105-125`, used at `lib/ansible/plugins/strategy/__init__.py:805`). An include
is not statically loaded (`task_include.py:46-48`), so `Block._get_parent_attribute` skips it and takes the tags of
the include's own parent (`lib/ansible/playbook/block.py:227-245`), of the role and its dependency chain
(`block.py:246-267`) and of the play (`block.py:268-277`); `tags` is an `extend` attribute
(`lib/ansible/playbook/taggable.py:46`). The included tasks are then filtered on those tags
(`lib/ansible/plugins/strategy/linear.py:294`, `block.py:283-307`). Applied to Kolla 2026.1, where the `kolla_toolbox`
play carries `tags: [common, kolla_toolbox]`, the `cron` play `tags: [cron]` (`site.yml:98-125`), and their roles'
`include_tasks` carries no tag (`roles/cron/tasks/main.yml:2-3`):

```text
--tags common            → the logs and kolla_toolbox plays run: the include_tasks and every task of the included file (play tag `common`)
--tags common            → the cron and fluentd plays are skipped (since 2026.1: they carry only `cron` and `fluentd`)
--tags nova              → the four plays are skipped; the nova plays' included tasks run
--tags service-rabbitmq  → nothing: the include that would load the tagged task does not carry the tag
```

Still holds in 2026.2: no role has a `meta/` directory. **Since 2026.1:** no play applies a `common` role any
more; `roles/common/` holds only an unused template (`roles/common/templates/kolla-toolbox.json.j2`).

The filter applies `--skip-tags` too (`taggable.py:103-116`), and there a tag written inside an included file does
work: the included task carries it, so `--skip-tags rabbitmq-version-check` drops the RabbitMQ version check
(`roles/rabbitmq/tasks/version-check.yml:2-102`, imported at `roles/rabbitmq/tasks/deploy.yml:2-3`) while `--tags
rabbitmq-version-check` alone runs nothing of it [CODE]. The same holds for the nova-cell check: its own
failure message tells you to skip `nova-libvirt-version-check` (`roles/nova-cell/tasks/version-check.yml:73-74`);
**since 2026.2** the `nova-libvirt-script-check` of 2026.1 is gone.

### 2.2 Handlers ignore tags [CODE]

A notified handler runs even if its own tags do not match `--tags`. Only the play's task blocks are filtered on tags
(ansible-core 2.21.7 `lib/ansible/executor/play_iterator.py:204-208`, `lib/ansible/playbook/block.py:283-307`); the
handler list is copied unfiltered (`play_iterator.py:210-215`) and, during a flush, a handler runs for every host it was
notified for, with no tag check (`play_iterator.py:427-441`; `lib/ansible/playbook/handler.py:55-59`). A
notification is first saved per host by name (`lib/ansible/plugins/strategy/__init__.py:628-646`,
`play_iterator.py:653-657`) and resolved to handlers at `meta: flush_handlers` (`lib/ansible/plugins/strategy/__init__.py:870-880`). A
notify reaches the handler of that name and every handler that `listen`s to that name (`lib/ansible/plugins/strategy/__init__.py:465-518`).
Tasks that a handler pulls in with `include_tasks` are not tag-filtered either: the strategy filters included blocks
only when the include is not a handler (`lib/ansible/plugins/strategy/linear.py:269-294`). This matters for etcd, whose
handlers are `include_tasks` statements with `listen` (`roles/etcd/handlers/main.yml:1-68`).

**Since 2025.1: `-t keystone` no longer restarts HAProxy.** In 2024.1 the `haproxy-config` task, imported under
`tags: always`, notified `Restart haproxy container`, and the handler then ran whatever the tag. In 2026.2
`roles/haproxy-config/tasks/main.yml` notifies nothing. The HAProxy restart is notified only by the loadbalancer role's
`check-containers`, which the loadbalancer play includes once, after all per-service includes, with no tag of its own
(`site.yml:385-391`); it inherits only the play's tags `haproxy`, `keepalived` and `loadbalancer` (`site.yml:157-160`).
Under `-t keystone` that include is not selected, so nothing notifies the HAProxy handler: the Keystone frontend file
under `services.d/` is rewritten, but HAProxy keeps the old configuration until a later run reaches the check step
(no tag, or `-t haproxy`, `keepalived` or `loadbalancer`) [CODE]. ansible-core lists the play that way: under
`--list-tasks -t nova` it shows only the `nova` and `nova-cell` includes ([list-tasks-nova.txt](../reference/listings/list-tasks-nova.txt),
lines 84-87). [NOT AVAILABLE] To be confirmed by the community. The restart sequence of an untagged or
`-t haproxy` run is in [§5](#5-role--handler-map-core-services).

### 2.3 `include_role` + `tags: always` inside (the haproxy play) [CODE]

The loadbalancer play (the "haproxy play" of Ussuri) holds per-service `include_role` statements, 35 in 2026.1
(`site.yml:169-384`; 38 in 2025.1), then the loadbalancer role's `check-containers`
(`:380-386`). The includes are dynamic too. Their own tags (`keystone`, `nova`, …) only select the include statement:
the included role's blocks get the `include_role` as parent (ansible-core 2.21.7
`lib/ansible/playbook/role_include.py:106,113,120`), which is skipped as in
[§2.1](#21-dynamic-include_tasks-and-tag-inheritance-code), while `tags: always` matches any `--tags`
(`lib/ansible/playbook/taggable.py:94-95`). For the work inside to run, 34 of the 35 `loadbalancer.yml` files wrap a
single `import_role: loadbalancer-config` with `tags: always` (e.g. `roles/keystone/tasks/loadbalancer.yml:9-14`), and
`loadbalancer-config` imports `haproxy-config` (when `haproxy_config_install`, true for every project except `mariadb`
with ProxySQL) and `proxysql-config` (when `enable_proxysql`, which **in 2026.1 follows `enable_mariadb`**)
(`roles/loadbalancer-config/tasks/main.yml:2-10`, `roles/loadbalancer-config/defaults/main.yml:2`,
`group_vars/all/proxysql.yml:2`). nova-cell's file reaches the same role through `import_tasks: proxy_loadbalancer.yml`, a
looped `include_tasks: cell_proxy_loadbalancer.yml` and then `import_role`
(`roles/nova-cell/tasks/cell_proxy_loadbalancer.yml:3-13`), with `tags: always` at every level, so the effect is the
same. Net effect: `-t <svc>` writes that service's HAProxy (and ProxySQL) config on all `loadbalancer` hosts, and,
since 2025.1, does not restart HAProxy ([§2.2](#22-handlers-ignore-tags-code)).

### 2.4 Loop-notify is gone since 2025.1 [CODE]

The Ansible behaviour is unchanged: in ansible-core 2.21.7, when a looped task reports changed, the notify list of
*every* executed item is saved (`lib/ansible/plugins/strategy/__init__.py:621-635`; `_ansible_notify` is attached to
every executed item, `lib/ansible/executor/task_executor.py:632`; the loop is changed if any item changed,
`lib/ansible/_internal/_task.py:725-730`). In 2024.1 Kolla's `config.yml` and `check-containers.yml` looped over `<role>_services`
with `notify: "Restart {{ item.key }} container"`, so one changed item restarted every container of the role on that
host.

Since 2025.1 Kolla no longer relies on it. The shared `service-check-containers` role compares every container in one loop that
notifies nothing (`roles/service-check-containers/tasks/main.yml:4-29`), then a separate, non-looped task notifies a
list built from the changed results only:
`container_check.results | select('changed') | map(attribute='item.key')` → `Restart <key> container` (`:34-42`).
The config tasks no longer notify at all (three exceptions in 2026.1, see [Conventions](../start/conventions.md#operation-impact-classes),
row `writes-config`). So **a change that concerns one container restarts that container only.**

Applied to the real playbook [CODE]. An override that only touches `/etc/kolla/config/nova/nova-compute.conf` changes
only nova-compute's `nova.conf` (`roles/nova-cell/tasks/config.yml:127-144`, source at `:136`). `kolla_set_configs
--check` in `nova_compute` then exits 1 (kolla `kolla/docker/base/set_configs.py:42-45,187-192,254-256,749-751`), so
its `compare_container` result is changed (`module_utils/kolla_container_worker.py:63-87`,
`module_utils/kolla_docker_worker.py:147-186`, `library/kolla_container.py:428-429`). The other items on a compute host
with the defaults (`enable_nova_libvirt_container` true for the default `kvm`, `enable_nova_ssh: yes`,
`enable_nova_fake: no`; `group_vars/all/nova.yml:4,6,37,14`) are `nova-libvirt` and `nova-ssh`
(`roles/nova-cell/defaults/main.yml:5-23`), whose files did not change, so the handlers restart **`nova_compute`
only**, on every compute host the run reaches. A scheduler-only override likewise restarts `nova_scheduler` only
(`roles/nova/tasks/config.yml:57-70`), not `nova_api` as in 2024.1.

Impact analysis in [Operations](../operations/index.md). [NOT AVAILABLE] Confirmation on a lab that only the changed
container restarts (to be confirmed by the community).

### 2.5 `run_once` with `serial` [CODE]

With `kolla_serial` > 0, a `run_once` task runs once **per batch**, not once per play: each batch is a separate run of
the play (ansible-core 2.21.7 `lib/ansible/executor/playbook_executor.py:174-182`), and `run_once` only ends the host
loop inside that run (`lib/ansible/plugins/strategy/linear.py:182,226-227`). This applies to bootstrap containers,
Keystone registration, DB creation and the new nova-cell version check. It is not harmful for idempotent steps, but it
multiplies the number of DB-sync containers and Keystone API calls ([fact sheet C, cross-cutting table][sheet-c-0]).
**Since 2025.1:** only the commands that do not set `kolla_serial` themselves can be batched this way (`deploy`,
`deploy-containers`, `pull`, `stop`, …); `reconfigure` and `upgrade` always run with `kolla_serial=0`
([Execution flow §5](../concepts/deployment-execution-flow.md#5-batching-serial-and-its-interaction-with-order)).

With `kolla-ansible deploy -e kolla_serial=1` and the three controllers of the `multinode` inventory
(`inventory/multinode:3-7`, `:89-90`, `:207-208`) [CODE]:

- `nova_api_bootstrap` (`run_once`, no `delegate_to`, `roles/nova/tasks/bootstrap_service.yml:2-21`) runs 3 times,
  once per controller batch, and each time on that batch's host (once more when `map_cell0` reports changed,
  `roles/nova/tasks/map_cell0.yml:83-85`).
- The `map_cell0` block (`run_once`, `roles/nova/tasks/map_cell0.yml:2-3`) runs 3 times; it is delegated to the first
  `nova-api` host every time (`map_cell0.yml:4-10`).
- The compute registration wait plus `list_cells` run once per batch that holds a compute: they are gated on the batch's
  first compute and delegated to the first conductor (`roles/nova-cell/tasks/wait_discover_computes.yml:60-61,95-98`;
  `discover_computes.yml:5-11`; `roles/nova-cell/tasks/deploy.yml:31-50`).
- Nova containers restart strictly one host at a time, since each one-host batch finishes before the next starts.

The MariaDB and RabbitMQ restart plays do not use `kolla_serial`: they have their own `serial: "33%"`
(`mariadb.yml:25,44`; `rabbitmq.yml:37`), which is one host per batch for up to five hosts (a percentage rounds
down with a minimum of 1, `lib/ansible/utils/helpers.py:23-32`, used at `playbook_executor.py:281`).

The etcd play has no `serial` (`site.yml:524-534`), so `kolla_serial` does not batch it. Its handlers order the
restarts instead: they look up the leader, restart the non-leaders through an `include_tasks` looped over `0..3` with
`groups.etcd.index(inventory_hostname) % 4 == item` (outside `upgrade`), then the leader, whose handler is defined
after them (`roles/etcd/handlers/main.yml:9-15,38-61`). On `upgrade`, the non-leader handler loops over `groups.etcd`
without using `item` (`:27-34`); its comment says "one by one", but the actual order across hosts is [NOT AVAILABLE].

Every play also sets `max_fail_percentage`, default 100 (e.g. `site.yml:103-106`). It counts the failures of the
current batch only: each batch is a separate `TaskQueueManager.run()` (`playbook_executor.py:174-182`), which clears
the failed hosts first (`lib/ansible/executor/task_queue_manager.py:392`), and the check compares them with the
batch size (`linear.py:365-376`). With 100 it never stops a play early [CODE].

### 2.6 `--list-tasks` is not usable for Kolla [CODE]

Because of [§2.1](#21-dynamic-include_tasks-and-tag-inheritance-code), `ansible-playbook site.yml --list-tasks -t nova`
lists only `include_tasks` placeholders for each role: the listing walks only the statically compiled play
(ansible-core 2.21.7 `lib/ansible/cli/playbook.py:183-215`), while dynamic includes are loaded at run time
(`lib/ansible/plugins/strategy/linear.py:258-294`). `config.yml` and `check-containers.yml` are invisible: the `Apply
role nova` and `Apply role nova-cell` plays show one `include_tasks` each
([list-tasks-nova.txt](../reference/listings/list-tasks-nova.txt), lines 184-190). Plays whose host pattern depends on
the `group_by` groups (`&enable_nova_True`) also resolve to **0 hosts** at list time. Those groups are created at run
time (`[WARNING]: Could not match supplied host pattern, ignoring: enable_nova_True`, listing line 30), and an `&`
pattern keeps only the hosts that match it (`lib/ansible/inventory/manager.py:461-463`). The same holds for the
MariaDB and RabbitMQ restart plays, whose groups (`mariadb_restart`, `rabbitmq_restart`; listing lines 11 and 19) only
the handlers create. The `kolla-ansible` CLI has no `--list-tags`, and its `--list-tasks` option, documented as having no
effect, is in fact passed on to `ansible-playbook` ([Ansible listings](../reference/listings/index.md)). `--check` is no substitute: `kolla_container`
does not declare check-mode support (`library/kolla_container.py:358-362`), so its module exits as skipped under
`--check` (ansible-core 2.21.7 `lib/ansible/module_utils/basic.py:452-453`) [CODE], and whether such a run is usable
is [NOT AVAILABLE] ([Predict and inspect a run](../operations/predict-a-run.md), [Open questions
Q9](../troubleshooting/open-questions.md#q9)). To predict restarts, use `genconfig` plus `kolla_set_configs --check`
(end of [§3.1](#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites)), or the new `kolla-ansible
check` to see which containers are missing or stopped (in 23.0.0 it still misses unhealthy ones,
[Execution flow §4](../concepts/deployment-execution-flow.md#4-action-matrix-what-each-kolla_action-does)).

---

## 3. What a tag really executes (master table)

"Target hosts" assumes the 2026.1 `multinode` example inventory. "Containers" lists those that *can* be restarted or
recreated, **only if** a parameter, image or config change is detected for **that** container: in 2026.1 a restart
handler runs only when the shared check step reports that container changed
([§2.4](#24-loop-notify-is-gone-since-20251-code)) [CODE]. `compare_container` reports *changed* only when the container
is missing, differs from the task in a compared parameter (image, volumes, environment, dimensions, command,
privileges, labels, healthcheck, state, …), its systemd unit file is missing or differs, or `kolla_set_configs --check`
reports drift (`module_utils/kolla_container_worker.py:63-132`; `module_utils/kolla_systemd_worker.py:161-174`) [CODE].
With Docker, drift is exit 1 or 137 or a Docker client error (`module_utils/kolla_docker_worker.py:147-186`); with
Podman, exit 1, a container that is not running, or a Podman client error
(`module_utils/kolla_podman_worker.py:523-559`). **Since 2026.1:** the check step prints why each container differs
([Repository architecture §4.3](../concepts/repository-architecture.md#43-the-config--check--handler-pattern)).
[NOT AVAILABLE] Which containers differ at the first run after an upgrade from 2025.1 whatever the tag, and whether,
on an unchanged cloud and apart from the exception below, nothing restarts.

The kolla source shows one exception, still present in 2026.2: `kolla_set_configs --check` exits 1 on every run for a
`config_files` entry with `preserve_properties` and no `perm`, as soon as a matching file or subdirectory has been
copied (the expected `perm` is then empty and never equals the actual mode; kolla `kolla/docker/base/set_configs.py:192-198,
:219-224`; [Kolla images §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).
So `prometheus_server` restarts on every deploy/reconfigure whenever `{{ node_custom_config }}/prometheus/extras/`
holds files already copied into the container (`roles/prometheus/templates/prometheus-server.json.j2:16-21`;
`roles/prometheus/tasks/deploy.yml:2-9`). A newly added extras file makes the check fail too: a source without a
destination is a plain mismatch (`set_configs.py:181-183`), so `--check` exits 1 and `prometheus_server` restarts
([Predict and inspect a run](../operations/predict-a-run.md)).

**Since 2026.1:** the work of the `common` role is done by four roles, each in its own play (`site.yml:84-140`),
on the `kolla_logs`, `kolla_toolbox`, `cron` and `fluentd` groups (renamed from `kolla-logs` and `kolla-toolbox`), which
are all children of `common` (`inventory/multinode:49-54, :187-197`). `kolla.target` is no longer installed by these
roles but by `bootstrap-servers`. No other row runs them. A tag that selects a loadbalancer include rewrites that service's frontend but, in 2026.1, does not restart
`haproxy` ([§2.2](#22-handlers-ignore-tags-code)).

| Tag | Plays / roles selected | Tasks executed | Target hosts | Containers that can restart | Other side effects | Potential impact |
|---|---|---|---|---|---|---|
| *(no tag)* | all 69 plays ([Generated inventory §1](../reference/generated-inventory.md#1-plays-executed-by-siteyml-in-order)) | everything for `kolla_action` | all | all | all bootstrap/DB-sync containers, Keystone registration of all services | Full blast radius |
| `common` (since 2026.1; also `logs`, `kolla_toolbox` for one play each) | the `logs` and `kolla_toolbox` plays (`site.yml:84-111`) | `logs`: `kolla_logs` volume and `/var/log/kolla` link (`roles/logs/tasks/main.yml:2-17`); `kolla_toolbox`: config (`config.json`, Erlang cookie, `rabbitmq-env.conf`, `erl_inetrc`, `clouds.yaml`), check-containers, flush (`roles/kolla_toolbox/tasks/deploy.yml:2-12`, `config.yml:2-83`) [CODE] | every host of the `common` group (control, network, compute, storage, monitoring) | `kolla_toolbox` | – | Every host at once unless `-e kolla_serial=N` on a command that accepts it; the container is not on the VM or API path. **Does not reach `cron` or `fluentd` any more** |
| `cron` (since 2026.1) | the `cron` play (`site.yml:113-125`) | config (`config.json`, logrotate config, `roles/cron/tasks/config.yml:2-98`), check-containers, flush (`roles/cron/tasks/deploy.yml:2-12`) | every host of the `common` group | `cron` | – | as `common` |
| `fluentd` (since 2026.1) | the `fluentd` play (`site.yml:127-140`), only with `enable_fluentd` | config (`config.json`, `fluentd.conf` and the custom input, filter, format and output files, `/var/log/journal` on EL hosts; `roles/fluentd/tasks/config.yml:2-141`), check-containers, flush (`roles/fluentd/tasks/deploy.yml:2-12`) | every host of the `common` group | `fluentd` | – | as `common`; [NOT AVAILABLE] whether logs are lost while fluentd restarts |
| `haproxy` (also `keepalived`, `loadbalancer`: same play) | loadbalancer play (`site.yml:147-391`): loadbalancer role (config-host, config, check-containers, no flush), all 35 loadbalancer includes evaluated, but only those of enabled services run (each except placement's has a `when` on `enable_*` flags), then the loadbalancer `check-containers` step (not on `genconfig`); the whole block only with `enable_haproxy` and `kolla_action` in deploy/reconfigure/upgrade/config (`site.yml:164-167`) | sysctl (through the `sysctl` role), keepalived kernel module, `haproxy.cfg`, `keepalived.conf`, keepalived checks, ProxySQL config (on by default), the single external frontend map when enabled, certs, `haproxy-ssh` files with letsencrypt, the `services.d/*.cfg` of every enabled service (`roles/loadbalancer/tasks/config-host.yml`, `config.yml`) | `loadbalancer` hosts (network in `multinode`, `inventory/multinode:74-75`) | `haproxy`, `keepalived`, `proxysql`, `haproxy_ssh` (with `enable_letsencrypt`) | – | API and DB path interruption if anything changed; hosts without the VIP first, then the VIP holder ([§5](#5-role--handler-map-core-services)); whether the VIP moves is [NOT AVAILABLE] ([A §1.8](../reference/factsheets/a-infra-lb-ovn.md#18-operationally-notable-behaviour)). The letsencrypt play is **not** selected (it carries only the role tag `letsencrypt`). **This is now the tag that applies frontend changes written by earlier `-t <svc>` runs** |
| `<svc>` (e.g. `keystone`, `glance`, `cinder`, `heat`, `placement`; `horizon` differs, see below the table) | loadbalancer play (that service's include only) + the service play | `services.d/<svc>*.cfg` (and ProxySQL user/rules files); register, config, check-containers, bootstrap of the service | loadbalancer hosts + service hosts | the service's containers that changed (one at a time per container, all hosts of the play at once); **not `haproxy`** (since 2025.1, [§2.2](#22-handlers-ignore-tags-code)) | DB sync container, Keystone registration | Service API outage during the parallel restart of the changed containers. A changed frontend is **not applied** until a run with `-t haproxy` or no tag |
| `letsencrypt` | loadbalancer letsencrypt include + the letsencrypt play (`site.yml:406-417`), both only with `enable_letsencrypt` (default `false`, `group_vars/all/letsencrypt.yml:2`) | haproxy-config for the letsencrypt frontend; letsencrypt role: config (`letsencrypt-webserver.conf`, lego files), check-containers, flush (`roles/letsencrypt/tasks/deploy.yml:2-9`, `config.yml:2-51`) | loadbalancer hosts; the letsencrypt play's hosts are `letsencrypt`, a child of `loadbalancer` (`inventory/multinode:172-173`) | `letsencrypt_webserver`, `letsencrypt_lego` | – | [NOT AVAILABLE] what a restart of the letsencrypt containers does to a certificate renewal in progress. `haproxy_ssh` is in the loadbalancer play, not under this tag |
| `valkey` (since 2025.1) | the valkey play (`site.yml:432-443`), only with `enable_valkey` | valkey role | `valkey` hosts | valkey containers | – | See [Tag index](tag-index.md) and [Components](../components/index.md) |
| `nova` | loadbalancer (nova + nova-cell includes), all 10 `nova.yml` plays | API/cell0/cell DB bootstrap, cell create/update, nova + nova-cell config/check (with the new libvirt version and image checks), discovery, scheduler SIGHUP; reload/online-migration plays are no-ops except on `upgrade` | loadbalancer, `nova-api`, `nova-scheduler`, `nova-conductor`, consoles, **every `compute`** | the nova API/scheduler/conductor/metadata/console containers that changed, and on **every compute**, `nova_compute`, `nova_libvirt` or `nova_ssh` if that container changed | 6 one-shot container runs on `control01` when cell0 is mapped with an unchanged connection and the cell is unchanged (API DB sync, map_cell0, list_cells for cell0, cell DB sync, list_cells ×2) [CODE] (`roles/nova/tasks/bootstrap.yml:58-62`, `map_cell0.yml:2-81`, `roles/nova-cell/tasks/bootstrap.yml:45-49`, `create_cells.yml:2-3`, `discover_computes.yml:10-11`), plus the libvirt check containers; RabbitMQ vhost/user for the cell; `kill -HUP` of nova_scheduler on every scheduler | See [Nova deep dive](../components/nova-deep-dive.md), [Reconfigure Nova](../operations/reconfigure-nova.md) |
| `nova-api` | loadbalancer nova include, API DB bootstrap play, nova play, scheduler cell-cache refresh, API reload/migrations | haproxy-config for the nova API/metadata frontends; nova_api + nova_cell0 DB/user creation and API DB sync on the first host of the play (`run_once`), `map_cell0` delegated to `nova-api[0]`; nova role: Keystone registration, config, check-containers, flush (`roles/nova/tasks/deploy.yml:2-12`); scheduler SIGHUP | controllers + loadbalancer | nova_api, nova_metadata, nova_scheduler, nova_super_conductor (only with `enable_cells`), each only if it changed | API DB sync, map_cell0 | Does **not** touch computes |
| `nova-cell` | loadbalancer nova-cell include, cell DB bootstrap, nova-cell play, cell reload/migrations | haproxy-config for the console-proxy frontends; on the first conductor: cell DB/user, RabbitMQ vhost/user (gated on the first conductor but run via `delegate_to` on the first host of the cell RPC/notify group, `rabbitmq[0]` by default, `roles/nova-cell/tasks/rabbitmq.yml:3-31`), cell DB sync, cell create/update; nova-cell role: version check, config-host, config, check-containers, flush, then compute discovery delegated to the first conductor (`roles/nova-cell/tasks/deploy.yml:6-50`) | conductors, consoles, **all computes** | nova_conductor, consoles, nova_compute, nova_libvirt, nova_ssh, each only if it changed | cell DB sync, cell create/update, RabbitMQ vhost/user for the cell, discovery | Touches every compute |
| `nova-bootstrap`, `nova-api-bootstrap`, `nova-cell-bootstrap` | the two bootstrap plays (`nova.yml:29-100`) | DB creation, DB sync containers, cell mapping | all `nova-api` hosts (API play) and all `nova-conductor` hosts (cell play); DB tasks and one-shot containers: the first `nova-api` host of the play, `nova-conductor[0]` | none: `include_role` compiles only the role and its dependencies (ansible-core 2.21.7 `lib/ansible/playbook/role_include.py:92-93,106-113`, `lib/ansible/playbook/role/__init__.py:619-641`), and no role has dependencies; one-shot bootstrap containers only | RabbitMQ vhost/user for the cell | Schema changes only if images are newer |
| `nova-reload`, `nova-api-reload`, `nova-cell-reload` | reload plays (`nova.yml:181-257`) | `recreate_or_restart` of nova services **only when `kolla_action == upgrade`** | as named | on upgrade: all nova services | – | No-op outside upgrade |
| `nova-online-data-migrations` (+ `-api-`, `-cell-`) | `nova.yml:262-308` (both plays `any_errors_fatal: true`, `:274,300`) | `nova-manage db online_data_migrations` | `nova-api[0]`, `nova-conductor[0]` | – | upgrade only | – |
| `nova-refresh-scheduler-cell-cache` | `nova.yml:152-173` (`import_role: nova, tasks_from: refresh_scheduler_cell_cache`) | `kill -HUP` of `nova_scheduler` (`roles/nova/tasks/refresh_scheduler_cell_cache.yml:4-13`) | nova-scheduler hosts | `nova_scheduler` only gets SIGHUP (no restart) | – | Runs on **every** deploy/reconfigure with `nova` or `nova-api` (`nova.yml:157-160,171-173`); it adds only the signal |
| `neutron` | loadbalancer neutron include, neutron play (hosts include **`compute`** and `manila-share`, `site.yml:685-705`) | plugin/agent check, register, config-host, config, check-containers, DB and DB-user creation, `bootstrap_neutron` DB-sync container on every deploy and reconfigure (`roles/neutron/tasks/deploy.yml:2-31`, `bootstrap.yml:40-41`, `bootstrap_service.yml:2-21`, no `when`) | loadbalancer, neutron-server, network agent hosts, **every compute** | neutron_server and the agents that changed | DB sync container | OVS agent restarts on computes, L3/DHCP agent restarts on network nodes, when they changed; [NOT AVAILABLE] whether flows are resynced and traffic is interrupted ([Reconfigure Neutron](../operations/reconfigure-neutron.md)) |
| `openvswitch` | openvswitch play, only while `enable_ovs_dpdk` is `no` (`site.yml:626-637`; `ovs-dpdk` has its own play and tag); **now before the Nova plays** | config-host, config, check-containers, flush, **post-config**: `system-id`, `hostname` and `hw-offload` set through `kolla_toolbox` + `openvswitch_db`; bridges and ports through `kolla_toolbox` + `openvswitch_bridge` / `openvswitch_port` (`roles/openvswitch/tasks/deploy.yml:2-15`, `roles/openvswitch/tasks/post-config.yml:3-53`) | `openvswitch` group (network + **compute** + manila-share, `inventory/multinode:95-98`) | `openvswitch_db`, `openvswitch_vswitchd` | a changed `system-id`/`hostname`/`hw-offload` notifies `Restart openvswitch-vswitchd container`, run at the end of the play (`roles/openvswitch/tasks/post-config.yml:22-23`) | [NOT AVAILABLE] whether a vswitchd restart interrupts **all VM traffic** on that host ([Risk register R7](risk-register.md#r7)) |
| `ovn` (also `ovn-controller`, `ovn-db`: one play each) | ovn-controller play and ovn-db play (`site.yml:652-680`), **now before the Nova plays** | ovn-controller: config, check-containers, chassis setup (`br-int`, then the `external_ids` keys through `openvswitch_db`, `roles/ovn-controller/tasks/setup-ovs.yml:2-61`), flush; ovn-db: cluster lookup, config, check-containers, flush, DB bootstrap (`roles/ovn-db/tasks/deploy.yml:2-27`) | ovn-controller (**every compute and network**, `inventory/multinode:577-585`), OVN DB hosts (control) | `ovn_controller`; `ovn_nb_db`, `ovn_sb_db`, `ovn_northd` (and the SB relay, [OVN](../components/ovn.md)) | sets or removes `ovn-cms-options` from `ovn_cms_opts` (`roles/ovn-controller/tasks/setup-ovs.yml:60`) | [A §5.8](../reference/factsheets/a-infra-lb-ovn.md#58-operationally-notable) |
| `mariadb` | loadbalancer mariadb include, the five `mariadb.yml` plays (`mariadb.yml:3-96`) | cluster lookup, bootstrap or recovery when needed, config, check-containers; the handlers only sort hosts into `mariadb_restart` / `mariadb_start` (`roles/mariadb/handlers/main.yml:59-74`), and the restart plays then restart them in `serial: "33%"` batches, each waiting for the port and WSREP `Synced` (`roles/mariadb/tasks/restart_services.yml:2-53`); post-config | mariadb hosts | mariadb (one host per batch with three nodes); **since 2026.1:** `mariadb_clustercheck` is gone | – | [B §1](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#1-mariadb-ansiblerolesmariadb) |
| `rabbitmq` | loadbalancer include, the three `rabbitmq.yml` plays (`rabbitmq.yml:3-72`) | haproxy-config for the `rabbitmq_management` frontend; version check (`roles/rabbitmq/tasks/deploy.yml:2-3`, `version-check.yml:2-102`), removal of the `ha-all` policy, now included on every run (`deploy.yml:5-6`), config (`config.json`, `rabbitmq-env.conf`, `rabbitmq.conf`, `erl_inetrc`, `advanced.config`, `definitions.json`, `enabled_plugins`; `roles/rabbitmq/tasks/config.yml:2-101`), check-containers, bootstrap; the handler only adds the host to `rabbitmq_restart` (`roles/rabbitmq/handlers/main.yml:2-4`); restart play: drain, restart, `rabbitmqctl wait`, `serial: "33%"`; post-config | rabbitmq hosts | rabbitmq (one by one with three nodes) | `rabbitmq_version_check` one-shot | [B §2](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#2-rabbitmq-ansiblerolesrabbitmq-used-twice) |
| `etcd` (when `enable_etcd`, default `false`, `group_vars/all/etcd.yml:2`) | loadbalancer etcd include + the etcd play (`site.yml:524-534`, no `serial`) | config, check-containers, bootstrap (cluster lookup; facts that notify the bootstrap handlers), flush (`roles/etcd/tasks/deploy.yml`) | loadbalancer hosts; `etcd` hosts (control, `inventory/multinode:62-63`) | `etcd`: non-leaders through the `% 4` loop, the leader last ([§2.5](#25-run_once-with-serial-code)) | cluster bootstrap or member addition when volumes are new; removal of deleted members (since 2026.1; `roles/etcd/handlers/main.yml:2-7,17-24,62-68`) | Not batched by `kolla_serial`; [NOT AVAILABLE] whether clients lose the cluster during the restarts |
| `memcached` / `memcache` | memcached play (`memcache` does **not** select the loadbalancer include) | config dir + `config.json`, check-containers. `memcached` also selects the loadbalancer include, which renders a frontend only with `enable_haproxy_memcached` (default `false`, `group_vars/all/memcached.yml:7`) | memcached hosts | memcached (all at once). **Since 2025.1:** a memcached setting is in the `command` of `config.json`, which `--check` now compares, so a setting change restarts it even after `genconfig` ([Execution flow §4](../concepts/deployment-execution-flow.md#4-action-matrix-what-each-kolla_action-does)) | – | [NOT AVAILABLE] whether the restart empties the token cache and the Horizon sessions kept there ([Kolla images §6](../concepts/kolla-images.md#6-day-2-consequences) item 14) |
| `chrony` | **none**: `site.yml` has no chrony play and there is no chrony role (`ansible/roles/`) | only the `always` plays (fact gathering, `group_by`) | – | none | – | Not a way to reach every host; use `-t common,cron,fluentd` ([§4](#4-practical-consequences)) |
| removed services: `influxdb`, `kuryr`, `redis`, `telegraf`, `venus`, `zun` (removed in 2026.1), `swift` (removed in 2025.1), and from earlier releases `freezer`, `monasca`, `murano`, `sahara`, `senlin`, `solum`, `vitrage`, `kafka`, `storm`, `zookeeper`, `outward-rabbitmq` | **none**: their roles are gone from `ansible/roles/` and no playbook has a play for them | only the `always` plays | – | none: no tagged run stops or removes their containers [CODE] | – | [NOT AVAILABLE] what happens to the containers of these services left on a host after the upgrade ([Swift](../components/swift.md)) |
| `iscsi` | iscsi play (`site.yml:494-506`), only where `enable_iscsid` is true (default: `enable_cinder` and `enable_cinder_backend_iscsi`, `group_vars/all/iscsi.yml:2`) | config-host (load and persist `configfs`, `roles/iscsi/tasks/config-host.yml:2-10`), config dirs + `config.json`, check-containers, flush (`roles/iscsi/tasks/deploy.yml`) | iscsid (compute + storage + ironic), tgtd (storage) (`inventory/multinode:311-317`) | iscsid, tgtd | – | Volume attach path on computes ([D §5.2](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#52-iscsi-iscsid-tgtd)) |
| `service-rabbitmq` | the RabbitMQ user/vhost blocks inside roles | **nothing** on its own (inside dynamic includes) | – | – | – | Not usable as a selector |
| `baremetal` | `kolla-host.yml` only (role `openstack.kolla.baremetal` from ansible-collection-kolla) | host preparation: `/etc/hosts`, packages, the container engine, `kolla` user, engine SDK ([fact sheet E](../reference/factsheets/e-host-bootstrap-ops-playbooks.md)) | `baremetal` group (all node groups in `multinode`, kolla-ansible `ansible/inventory/multinode:35-40`) | **Docker daemon restart if `daemon.json` changed** (ansible-collection-kolla's `roles/docker/tasks/config.yml:50-55`, `roles/docker/handlers/main.yml:2-8`) | packages, users, `/etc/hosts` | [E §1–3](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#1-ansiblekolla-hostyml-the-bootstrap-servers-command) |

`horizon` follows the `<svc>` row without registration and, by default, without bootstrap. The role has no
`register.yml`, so it is never registered in Keystone. Its DB creation and `bootstrap_horizon` DB sync run only when
`horizon_backend_database` is true (default `false`, `group_vars/all/horizon.yml:22`). With defaults, `-t horizon` runs the
loadbalancer horizon include, config, check-containers and, if the container changed, the horizon restart handler.

### 3.1 Per-tag answers: files, VMs, APIs, networking/storage, safety, prerequisites

This table answers the remaining per-tag questions. What runs, which services are affected and which containers can
restart are in the master table above. Which handlers can fire is in [§5](#5-role--handler-map-core-services): handlers
fire only for containers reported changed, and tags never filter them ([§2.2](#22-handlers-ignore-tags-code)). "R*n*"
refers to [Risk register](risk-register.md). Everything assumes a change was detected. A "none" or "none directly"
under Running VMs or Networking / storage means that the tag cannot restart `nova_compute`, `nova_libvirt`,
`nova_ssh`, an Open vSwitch, OVN or Neutron agent container, `iscsid` or `tgtd` [CODE]; whether its restarts reach
running VMs or traffic another way is [NOT AVAILABLE] ([Limits of the
study](../reference/method-and-limits.md#limits-of-this-study)).

| Tag | Config files that can change | Running VMs | API availability | Networking / storage | Safe on its own? | Prerequisites |
|---|---|---|---|---|---|---|
| `haproxy` | `haproxy.cfg`, `services.d/*.cfg` of enabled services, `keepalived.conf`, keepalived checks, ProxySQL config, single external frontend map when enabled, TLS PEMs, `haproxy-ssh` files with letsencrypt, sysctl | no direct effect; [NOT AVAILABLE] whether instance metadata requests, which the metadata agents send to nova through the internal FQDN, fail while HAProxy is down | **yes**: HAProxy is stopped and started (never reloaded); hosts that do not hold the VIP go first and are waited for, then the VIP holder's HAProxy is stopped and started (`roles/loadbalancer/handlers/main.yml:54-68,90-120,181-195,226-255`), and all APIs and the DB path go through it (ProxySQL too, by default); [NOT AVAILABLE] whether established connections are cut and whether keepalived drops or moves the VIP while the master's HAProxy is down ([R8](risk-register.md#r8)) | control plane only | yes if nothing reports a change; with a change, prefer a window. It also applies every frontend left pending by earlier `-t <svc>` runs | facts of every backend host; certificates if TLS is on |
| `<svc>` API service (`keystone`, `glance`, `cinder`, `heat`, `placement`, `horizon`) | service configs on its hosts, its `services.d` frontend (not applied until `-t haproxy` or an untagged run) | none for keystone/heat/placement/horizon; glance/cinder transfers in progress are SIGKILLed after 60 s (`docker_graceful_timeout`, `group_vars/all/common.yml:55`, [R24](risk-register.md#r24)) | **yes**: the changed containers restart on all the service's hosts at once; [NOT AVAILABLE] whether other APIs fail authentication while Keystone restarts ([R19](risk-register.md#r19)) and whether scheduling stops while Placement restarts ([Nova deep dive §3](../components/nova-deep-dive.md#3-what-must-be-available-before-nova-can-operate) item 4) | cinder: volume operations; `iscsid` and `tgtd` are in the `iscsi` play, not under `-t cinder` (`site.yml:494-506`) | yes, it is the intended unit; it still runs Keystone registration and DB sync (horizon: neither, by default). `reconfigure` cannot batch it; use `deploy -e kolla_serial=N` or `--limit`; the glance file backend has one host ([R20](risk-register.md#r20)). A changed frontend (new endpoint, TLS change) needs a follow-up `-t haproxy` | MariaDB, RabbitMQ, memcached, Keystone (registration), HAProxy VIP |
| `letsencrypt` | letsencrypt `config.json` files, `letsencrypt-webserver.conf`, lego files, letsencrypt frontend (`roles/letsencrypt/tasks/config.yml:2-51`) | none | none directly; the letsencrypt frontend is applied only by a later `-t haproxy` or untagged run | none | yes; it touches only loadbalancer hosts | `enable_letsencrypt`; HAProxy |
| `nova` | API and cell `nova.conf`, `config.json`, policy, libvirt (`libvirtd.conf`, `qemu.conf`, SASL), nova-ssh files, Ceph keyrings when enabled, nova frontends | [CODE] `nova_libvirt` restarts only if its own container changed (a libvirt setting, a new image, a changed container parameter) ([R1](risk-register.md#r1)); [NOT AVAILABLE] whether live migrations in progress fail and whether running VMs survive ([Nova deep dive §5](../components/nova-deep-dive.md#5-nova-libvirt-why-its-restart-is-special), [Reconfigure Nova §5](../operations/reconfigure-nova.md#5-running-vms-live-migration-scheduling)) | the changed nova API, metadata, scheduler and conductor containers restart at once; [NOT AVAILABLE] whether instance actions fail meanwhile | [NOT AVAILABLE] whether attach/detach and port binding in flight fail; no OVS change | only with batching and a window; prefer `genconfig` + `deploy-containers --limit` ([Write config first, apply in controlled batches §2](../operations/controlled-batches.md#2-separate-write-config-from-apply-recommended-pattern)). The new version checks fail the play on a libvirt downgrade or an old `nova_libvirt` image | MariaDB, RabbitMQ, memcached, Keystone, Placement, Glance, Neutron registered |
| `nova-api` | API-side `nova.conf`, `config.json`, policy, nova frontends | none | the changed nova API, metadata, scheduler, super-conductor (with `enable_cells`) containers | none | yes; does not touch computes | as `nova` |
| `nova-cell` | cell `nova.conf`, libvirt, nova-ssh and Ceph files on computes and conductors, console frontends | **yes**, as `nova` | conductors and console proxies | as `nova` | as `nova` | the API DB and cell0 mapping (`nova-api`/`nova`), RabbitMQ |
| `neutron` | `neutron.conf`, `ml2_conf.ini`, `openvswitch_agent.ini`, `l3_agent.ini`, `dhcp_agent.ini`, `metadata_agent.ini` (+ enabled features), neutron frontend | **yes** when the agent changed: OVS agent restart on computes ([NOT AVAILABLE] whether and how it resyncs flows, and whether traffic is lost), L3/DHCP/metadata agent restarts on network nodes; running L3 agents restart in the order of the host list, spaced by `neutron_l3_agent_failover_delay` per host (default `0`, so no spacing; `roles/neutron/handlers/main.yml:112-179`, `roles/neutron/defaults/main.yml:703`); with `enable_neutron_agent_ha`, the L3 agent wrapper runs `neutron-netns-cleanup` before the agent starts, and what that command deletes is [NOT AVAILABLE] ([R6](risk-register.md#r6)) | neutron-server restarts on all controllers at once when it changed | **networking: yes** ([Reconfigure Neutron §4](../operations/reconfigure-neutron.md#4-impact-on-networking)); storage: no | risky without batching ([R5](risk-register.md#r5), [R6](risk-register.md#r6)) | Open vSwitch or OVN running, MariaDB, RabbitMQ, Keystone |
| `openvswitch` | `config.json` of `openvswitch_db`/`openvswitch_vswitchd`; `system-id`, `hostname` and `hw-offload` (through `openvswitch_db`), and bridges and ports on network nodes (and on computes when `computes_need_external_bridge`) | [NOT AVAILABLE] whether running VMs are affected if `openvswitch_vswitchd` restarts or is recreated, e.g. whether all VM traffic on the host stops until flows are reinstalled ([R7](risk-register.md#r7)). The start scripts of 2024.1 are gone; the start path is on the [Open vSwitch](../components/openvswitch.md) page | none | **networking: yes** | yes if unchanged; a changed `system-id`, `hostname` or `hw-offload` restarts `openvswitch_vswitchd` (`roles/openvswitch/tasks/post-config.yml:22-23`); whether the `openvswitch_db`, `openvswitch_bridge` and `openvswitch_port` modules, run inside `kolla_toolbox`, report *ok* when the value is already set is [NOT AVAILABLE] (the modules are not in the studied sources); image changes per host batch | `openvswitch` kernel module |
| `ovn` | `config.json` of the OVN containers; chassis `external_ids` (`ovn-cms-options` set from `ovn_cms_opts` or removed) | [NOT AVAILABLE] whether an ovn-controller restart re-programs flows on the host | NB/SB DB restarts interrupt neutron-server's OVN driver | **networking: yes** | check manual `ovn-cms-options` first ([A §5.8](../reference/factsheets/a-infra-lb-ovn.md#58-operationally-notable)) | Open vSwitch |
| `mariadb` | `galera.cnf` (lists all nodes), `config.json`, `wsrep-notify.sh` | none directly | restart in `serial: "33%"` batches of the hosts the handlers put in `mariadb_restart` (one host at a time with three nodes, `mariadb.yml:19-36`); with ProxySQL, the default in 2026.2, the writer is chosen by ProxySQL ([fact sheet B](../reference/factsheets/b-mariadb-rabbitmq-keystone.md)); [NOT AVAILABLE] in which batch the writer restarts ([R9](risk-register.md#r9)) | DB only | only on a healthy, fully synced cluster | every node `Synced` |
| `rabbitmq` | `rabbitmq.conf`, `rabbitmq-env.conf`, `erl_inetrc`, `advanced.config`, `definitions.json`, `enabled_plugins`, `config.json` | none directly; [NOT AVAILABLE] whether nova-compute and the agents lose RPC while their broker restarts | restarts are one by one with three nodes: each node is drained into maintenance mode, restarted and waited for (`rabbitmq.yml:31-51`; `roles/rabbitmq/tasks/restart_services.yml:10-51`); [NOT AVAILABLE] whether RPC-backed API calls time out meanwhile | none directly; [NOT AVAILABLE] whether the agents reconnect by themselves | yes on a healthy cluster; membership changes are [R3](risk-register.md#r3) | no partitions, all nodes running |
| `etcd` | `config.json` and environment of `etcd` | none | etcd restarts in handler order, not in `kolla_serial` batches ([§2.5](#25-run_once-with-serial-code)); [NOT AVAILABLE] whether its clients fail meanwhile | none directly | only on a healthy cluster; the `upgrade` restart order is [NOT AVAILABLE] | `enable_etcd` |
| `memcached` / `memcache` | `config.json` (its `command` holds every setting) | none | memcached restarts on all memcached hosts at once; [NOT AVAILABLE] whether that empties the token cache (with extra load on Keystone) and loses the Horizon sessions kept in memcached ([Kolla images §6](../concepts/kolla-images.md#6-day-2-consequences) item 14) | none | yes, off-peak | none |
| `chrony` | none: no chrony play | none | none | none | does nothing | – |
| `common` (2026.1: `logs` and `kolla_toolbox` plays) | kolla_toolbox files (`config.json`, Erlang cookie, RabbitMQ client files, `clouds.yaml`), on **every** host of `common` [CODE] (`roles/kolla_toolbox/tasks/config.yml`) | none | none directly; [NOT AVAILABLE] whether a Kolla-Ansible run that uses `kolla_toolbox` on that host at the same moment fails | none | yes, with `-t cron,fluentd` added to push the whole former `common` config fleet-wide ([§4](#4-practical-consequences)) | – |
| `cron`, `fluentd` (since 2026.1) | cron: `config.json`, logrotate config (lists services by their `enable_*` flags); fluentd: `config.json`, `fluentd.conf` and the custom files (`roles/cron/tasks/config.yml`, `roles/fluentd/tasks/config.yml`) | none | none | none | yes | fluentd: `enable_fluentd` |
| `iscsi` | `config.json` of `iscsid`/`tgtd`; `configfs` persistence | `iscsid`: [NOT AVAILABLE] whether existing sessions are kernel-held and whether attach/detach during the window fails. `tgtd` (LVM backend with `tgtadm`, the default target helper on Debian/Ubuntu): [NOT AVAILABLE] whether tgtd keeps its targets across a restart, and so whether a `tgtd` restart cuts disk I/O for VMs using LVM volumes from that host ([Kolla images §5](../concepts/kolla-images.md#5-per-image-start-behaviour)) | none | **storage path on computes** ([D §5.2](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#52-iscsi-iscsid-tgtd)) | with care, per host batch | – |
| `baremetal` (`bootstrap-servers`) | `daemon.json`, `/etc/hosts`, packages, users | **yes** if `daemon.json` changes: the Docker restart (`state: restarted` unless `docker_systemd_reload`, default `false`, ansible-collection-kolla's `roles/docker/handlers/main.yml:2-8`, `roles/docker/defaults/main.yml:67`) stops every container, `nova_libvirt` and OVS included ([R14](risk-register.md#r14)) | yes on controllers | yes | no on a live host unless `daemon.json` is unchanged; use `--limit` | – |

Validation: `--list-tags` lists only the tags it can see statically (ansible-core 2.21.7
`lib/ansible/cli/playbook.py:198,217-218`; [list-tags-site.txt](../reference/listings/list-tags-site.txt)); tags
that occur only inside dynamically included files, such as `service-rabbitmq` (reached through `include_role:
nova-cell, tasks_from: bootstrap`, `nova.yml:85-88`), do not appear. `--list-tasks` cannot show the tasks inside roles,
because they come from dynamic includes ([§2.6](#26---list-tasks-is-not-usable-for-kolla-code)). Use `genconfig` plus
`docker exec -u root <c> /usr/local/bin/kolla_set_configs --check` to predict restarts ([Predict and inspect a
run](../operations/predict-a-run.md); [Kolla images
§3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).

---

## 4. Practical consequences

1. **Since 2026.1: reconfiguring the former `common` services is `-t common,cron,fluentd`.** The four plays
   (`site.yml:84-140`) are run by no service play [CODE] ([§2.1](#21-dynamic-include_tasks-and-tag-inheritance-code)).
   Changes reach a host only through:
   - `-t common` (or `-t kolla_toolbox`) for kolla_toolbox, `-t cron` for cron and `-t fluentd` for fluentd, on
     every host of the `common` group;
   - an untagged run.

   A 2025.1 habit of running `-t common` after a logrotate or fluentd change now changes nothing on `cron` and
   `fluentd`. `-t chrony` does not exist (no chrony play), and `-t nova` or `-t neutron` do not touch these
   containers. No step pulls the fluentd image under `genconfig` (since 2025.1).
2. **A service tag drags in shared infrastructure.**
   - `-t nova` also runs the loadbalancer play (nova frontends), Keystone registration and the DB bootstrap containers
     [CODE] (`site.yml:318-333`, `nova.yml:103-147`, `roles/nova/tasks/deploy.yml:2-3`, `nova.yml:29-100`). It does not
     run `common`: no role has a `meta/main.yml` dependency.
   - `-t neutron` also runs the neutron role on all computes.
   - A tag never restricts *which hosts* a play targets; use `--limit` for that.
3. **Since 2025.1: a service tag leaves frontend changes pending.** Because the loadbalancer play's check step
   carries only `haproxy`, `keepalived` and `loadbalancer` ([§2.2](#22-handlers-ignore-tags-code)), a change that
   alters a service's HAProxy frontend (a new port, a TLS setting, a new backend host) and is applied with `-t <svc>`
   needs a second run with `-t haproxy` (or `loadbalancer`), or an untagged run. Until then HAProxy serves the old
   frontend while the service runs with the new config [CODE]. That second run restarts HAProxy, hosts without the VIP
   first ([§5](#5-role--handler-map-core-services)).
4. **The impact is data-dependent.** The same command can be a no-op or a fleet-wide restart, depending on whether a
   rendered file, a container parameter or an image changed. That in turn depends on *global* variables (`enable_*`,
   group membership, passwords), not only on the tagged service [CODE]: e.g. the cron logrotate config lists
   services by their `enable_*` flags (`roles/cron/tasks/config.yml:28-88`). Since only the `cron` play renders it,
   enabling a service with `-t <svc>` leaves the logrotate config stale until `-t cron` or an untagged run, and that
   run then restarts `cron` through its check.
5. **`--skip-tags` can avoid the loadbalancer play.** `--skip-tags haproxy` skips the entire loadbalancer play,
   including the per-service includes ([fact sheet A §1.9][sheet-a-19]), because every task of the play inherits the
   play tags `haproxy`, `keepalived` and `loadbalancer` and one skipped tag is enough
   (ansible-core 2.21.7 `lib/ansible/playbook/taggable.py:105-116`), while leaving the service play untouched. Combining
   `-t nova` with `--skip-tags haproxy` is valid, and in 2026.1 it differs from `-t nova` alone only in not rewriting
   the frontend files, since `-t nova` restarts no HAProxy anyway. Some tags select no loadbalancer include at all:
   - `memcache` (only the memcached play);
   - nova's narrower play tags: `-t nova-bootstrap,nova-api-deploy,nova-cell-deploy,nova-refresh-scheduler-cell-cache`
     does what a `-t nova` deploy/reconfigure does, minus the loadbalancer includes (`site.yml:318-333`);
   - `common`, `logs`, `kolla_toolbox`, `cron`, `fluentd`, `openvswitch`, `ovn`, `iscsi`, `valkey` (their own plays
     only).

   `--skip-tags haproxy` does not skip the letsencrypt play, which carries only `letsencrypt` (`site.yml:406-417`).
6. **Tags do not change `kolla_action` logic, but the command decides batching.** For a given tag, `deploy` and
   `reconfigure` execute the same tasks (e.g. `-t nova deploy` and `-t nova reconfigure`; [Repository architecture
   §4.2](../concepts/repository-architecture.md#42-reconfigure-is-deploy)). Apart from bifrost, whose
   `reconfigure.yml` has its own logic, every role's `reconfigure.yml` imports or includes `deploy.yml` [CODE].
   Neutron's `bootstrap_neutron` container runs on deploy and reconfigure alike
   (`roles/neutron/tasks/bootstrap_service.yml:2-21`, no `when`; `roles/neutron/tasks/reconfigure.yml:2-3`). The other
   difference is `kolla_serial`: `reconfigure` always passes 0, `deploy` passes nothing, so only `deploy` honours your
   `-e kolla_serial=N` ([Repository architecture §2](../concepts/repository-architecture.md#2-from-cli-to-ansible-playbook)).

---

## 5. Role → handler map (core services)

Handlers run in **definition order** after `meta: flush_handlers` (end of `deploy.yml`) or at the end of the play
(ansible-core 2.21.7 `lib/ansible/executor/play_iterator.py:427-441`). All use `kolla_container`
`recreate_or_restart_container` unless noted. In 2026.2 each restart handler is notified by the shared check step for
its own container only ([§2.4](#24-loop-notify-is-gone-since-20251-code)). The complete list for all roles is in
[Generated inventory §3](../reference/generated-inventory.md#3-role-task-structure-handlers-and-helper-role-usage).

| Role | Handlers (definition order) | Special logic | Evidence |
|---|---|---|---|
| kolla_toolbox, cron, fluentd (2026.1: one role each) | Restart kolla-toolbox (→ Initializing toolbox); Restart cron; Restart fluentd, each in its own play | – | `roles/kolla_toolbox/handlers/main.yml:2-25`, `roles/cron/handlers/main.yml`, `roles/fluentd/handlers/main.yml` |
| haproxy (role `loadbalancer`) | Check IP addresses on the API interface → Group HA nodes by status (VIP holder or not) → Stop backup keepalived / haproxy / proxysql → Start backup haproxy (→ wait) → Start backup proxysql (→ wait) → Start backup keepalived → Stop master haproxy / proxysql / keepalived → Start master haproxy (→ wait) → Start master proxysql (→ wait) → Start master keepalived → Wait for haproxy / proxysql to listen on the VIP → Restart haproxy-ssh | the stop/start handlers `listen` on `Restart haproxy container`, `Restart proxysql container` or `Restart keepalived container`; keepalived is stopped only when it is itself notified; stop/start, never reload; no flush in `deploy.yml`; **notified only by the play's final check step** (`site.yml:385-391`) | `roles/loadbalancer/handlers/main.yml:9-347`, `roles/loadbalancer/tasks/deploy.yml:2-14`, [A §1.5](../reference/factsheets/a-infra-lb-ovn.md#15-handlers-ansibleroleshaproxyhandlersmainyml-definition-order--run-order-see-common-mechanics) |
| mariadb | Bootstrap MariaDB cluster (listen: first container, port, WSREP, then `mariadb_bootstrap_restart` group) → Restart MariaDB on existing cluster members (`group_by: mariadb_restart`) → Start MariaDB on new nodes (`group_by: mariadb_start`); **since 2026.1:** no clustercheck handler | the two `group_by` handlers now `listen` to `Restart mariadb container`, the name the shared check step notifies; the restart itself is in the `mariadb.yml` restart plays, `serial: "33%"`, waiting for port + WSREP `Synced` | `roles/mariadb/handlers/main.yml:2-74`, `mariadb.yml:19-55`, `roles/mariadb/tasks/restart_services.yml:2-53`, [B §1.5](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#15-handlers-ansiblerolesmariadbhandlersmainyml-in-definition-order) |
| rabbitmq | Restart rabbitmq container (`group_by: <project>_restart`) | the restart play drains the node (`rabbitmq_upgrade drain`), restarts it and waits with `rabbitmqctl wait`, `serial: "33%"` | `roles/rabbitmq/handlers/main.yml:2-4`, `rabbitmq.yml:31-51`, `roles/rabbitmq/tasks/restart_services.yml:10-51`, [B §2.5](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#25-handlers-ansiblerolesrabbitmqhandlersmainyml-in-definition-order) |
| etcd | Bootstrap etcd on new cluster → Look up the cluster leader → Bootstrap etcd on new services → Upgrade etcd non-leaders (upgrade only) → Rolling restart of etcd non-leaders (`% 4` loop) → Restart etcd leader → Remove deleted members | every handler is an `include_tasks` with `listen`; the restart itself is `roles/etcd/tasks/restart_services.yml` (restart, wait for the client port, `etcdctl endpoint health`) | `roles/etcd/handlers/main.yml:1-68`, `roles/etcd/tasks/restart_services.yml:2-42` |
| keystone | (Init keystone database upgrade, upgrade only) → Restart keystone-ssh → Restart keystone-fernet → Restart keystone-api (named `keystone` before 2026.2) → Restart keystone-httpd (since 2026.1) → (Finish keystone database upgrade, upgrade only) | all hosts at once | `roles/keystone/handlers/main.yml:5-106`, [B §3.5](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#35-handlers-ansibleroleskeystonehandlersmainyml-order-is-load-bearing-comment-roleskeystonehandlersmainyml2-3) |
| nova | Restart nova-super-conductor → nova-scheduler → nova-api → nova-metadata | skipped on upgrade when `nova_safety_upgrade` | `roles/nova/handlers/main.yml:2-68` |
| nova-cell | Restart nova-conductor → novncproxy → spicehtml5proxy → serialproxy → nova-ssh → **nova-libvirt** (retries 5; with `libvirt_enable_sasl`, default `true`, notifies the two next) → Checking libvirt container is ready → Create libvirt SASL user → Reload libvirtd (host service, notified from `external_ceph.yml`) → nova-compute → nova-compute-ironic → fake → Wait for nova-compute services (upgrade only) | libvirt is restarted **before** nova-compute when both changed | `roles/nova-cell/handlers/main.yml:2-221`, `roles/nova-cell/defaults/main.yml:639` |
| neutron | one handler per agent/server; L3 agent: stopped agents started first, then running agents in host-list order, each loop item preceded by a `neutron_l3_agent_failover_delay` pause (default `0`: no spacing, `roles/neutron/defaults/main.yml:703`) | L3 agent only | `roles/neutron/handlers/main.yml:112-179` |
| openvswitch | Restart openvswitch-db-server (→ Waiting for openvswitch_db) → Restart openvswitch-vswitchd | – | `roles/openvswitch/handlers/main.yml:2-41` |

## Related

- [Operations](../operations/index.md) (impact of each scenario, commands)
- [Risk register](risk-register.md) (risks from [R1](risk-register.md#r1))
- [Components](../components/index.md)
- [Tag index](tag-index.md) (tag index)
- [Ansible listings](../reference/listings/index.md) (ansible-core 2.21.7 `--list-tags` and `--list-tasks`)
- [Execution flow §7](../concepts/deployment-execution-flow.md#7-dependencies-introduced-by-handlers) (the loadbalancer
  restart step)

[sheet-a-19]: ../reference/factsheets/a-infra-lb-ovn.md#19-what-exactly-happens-in-the-haproxy-play-for--t-service-and--t-haproxy
[sheet-c-0]: ../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#0-cross-cutting-facts-apply-to-all-five-roles
