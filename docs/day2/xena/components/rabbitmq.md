---
title: RabbitMQ
description: "Where the study covers RabbitMQ (two plays in site.yml): tag impact, membership and upgrade risks, dependencies, known bugs and open points."
tags: [rabbitmq, serial, upgrade, inventory, risk, dependencies, bugs, unknowns]
---

# RabbitMQ

This page is the starting point for RabbitMQ, the `rabbitmq` role: the containers `rabbitmq` and `outward_rabbitmq`
(the container is named after `project_name`, `roles/rabbitmq/defaults/main.yml:4`; `project_name: outward_rabbitmq`
for the outward instance, `site.yml:501`), on the control nodes of the example inventory
(`inventory/multinode:98-102`). Two plays of `site.yml` apply the role, both with the role tag `rabbitmq` and no
`serial`: one for `rabbitmq` and one for `outward-rabbitmq` (when `enable_outward_rabbitmq`) (`site.yml:474-513`).
The restarts happen at the role's flush: the handlers restart the first node of the group, then each other node on
its own (`roles/rabbitmq/handlers/main.yml:6-26`) [CODE]. There is no separate restart or post-configuration play in
Xena. The service
card below summarises these plays. The lists below say where the study covers how to operate it, its impact, its
dependencies and the evidence, what to check around a run and what stays open; the service card follows them.

## Where to look

### Operate

- **Scenario:** [Change control-plane membership
  §2](../operations/change-control-plane-membership.md#2-change-control-plane-membership-add-or-remove-a-controller)
- **Command:** [Change control-plane membership
  §1.1](../operations/change-control-plane-membership.md#11-remove-or-replace-a-controller), [Command quick lookup by
  tag](../operations/command-quick-lookup.md)

### Impact and risk

- **What the tag executes (`rabbitmq`):** [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table) and [Tags
  §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), rows `rabbitmq`
- **Risks:** [R3](../risk/risk-register.md#r3), [R10](../risk/risk-register.md#r10)

### Dependencies

- **Dependencies:** [Component dependencies
  §1](dependencies.md#1-the-shared-substrate-what-every-openstack-service-uses), [Component dependencies
  §2](dependencies.md#2-infrastructure-components)

### Evidence

- **Fact sheet:** [fact sheet B
  §2](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#2-rabbitmq-ansiblerolesrabbitmq-used-twice)
- **Image side:** [Kolla images
  §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run) (row `rabbitmq`), [Kolla
  images §5](../concepts/kolla-images.md#5-per-image-start-behaviour)
- **Also:** handlers: [Tags §5](../risk/tags.md#5-role--handler-map-core-services)

### Before and after a run

- [Pre-execution checklist](../operations/pre-execution-checklist.md), step 3 (batch size): `ANSIBLE_SERIAL` covers
  `reconfigure`/`upgrade` and `-e kolla_serial=N` covers `deploy`; mariadb and rabbitmq ignore it.
- [Pre-execution checklist](../operations/pre-execution-checklist.md), step 5 (health gates): before the run, check
  RabbitMQ: cluster status, no partitions. Repeat after each batch.
- [Tags §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), row `rabbitmq`:
  safe on its own "yes on a healthy cluster; membership changes are R3"; prerequisites: no partitions, all nodes
  running.
- [R3](../risk/risk-register.md#r3), precautions for a change of RabbitMQ group membership, password or port: plan as a
  maintenance; batch with `--limit`; verify RabbitMQ cluster health first.
- [R10](../risk/risk-register.md#r10), precautions for a RabbitMQ image change (`upgrade`): maintenance window; watch
  for agent and compute services reported down. In Xena `upgrade` is still a full stop: when the image differs, it stops every broker but the first, then the
  first, and the handlers start the first node and then the others one by one, each waited for with
  `rabbitmqctl wait`, which in Xena has no `--timeout` (`roles/rabbitmq/tasks/upgrade.yml:2-49`, `roles/rabbitmq/handlers/main.yml:6-26`,
  `roles/rabbitmq/tasks/restart_services.yml:2-22`) [CODE]. The drained rolling restart arrives in 2023.1.

### Known limits and open points

- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md), first row `rabbitmq`: outward RabbitMQ
  `pull` looks up `outward_rabbitmq_services`. Status in Xena: [CODE]: with outward RabbitMQ enabled, the outward
  play sets `project_name: outward_rabbitmq` (`site.yml:503`) and no `kolla_role_name`, so
  `service-images-pull` looks up `outward_rabbitmq_services` (`roles/rabbitmq/tasks/pull.yml:2-3`,
  `roles/service-images-pull/tasks/main.yml:14`); that variable is not defined anywhere, the `vars` lookup raises an
  undefined-variable error (ansible-core 2.11.12 `lib/ansible/plugins/lookup/vars.py:94-104`) and "Pull images" fails
  on the outward-rabbitmq hosts.
- Xena has no RabbitMQ post-configuration and no feature-flag step: the role's task files are listed in the service
  card below, and none enables feature flags [CODE]. [NOT AVAILABLE] Which feature flags the brokers run with after
  an upgrade, and whether a later upgrade needs them enabled.
- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md), second row `rabbitmq`: the image
  writes `.erlang.cookie` only in the bootstrap container (new volume); a cookie change recreates the brokers (env
  compare) but they keep the old cookie, while `kolla_toolbox` gets the new one. Status: [CODE]; consequences
  [NOT AVAILABLE].
- [What is not
  known](../troubleshooting/what-is-not-known.md#control-plane-haproxy-mariadb-rabbitmq-keystone-memcached-heat), row
  "RabbitMQ": the sources do not establish whether nova-compute heartbeats are lost and services are reported down
  while brokers are stopped and restarted on upgrade ([R10](../risk/risk-register.md#r10)); whether, during a
  one-by-one restart, nova-compute and the agents lose RPC, RPC-backed API calls time out and the agents reconnect by
  themselves; the consequences of a changed Erlang cookie.
- [Q14](../troubleshooting/open-questions.md#q14), answered from the source [CODE]: RabbitMQ writes the Erlang cookie
  only in its bootstrap container.
- [F6](../reference/findings.md#f6), "Global inputs are rendered into per-host files": `enable_*` flags,
  RabbitMQ/memcached membership, service passwords and the external FQDN end up in compute-side files [CODE].
- [fact sheet B
  §2.8](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#28-operationally-notable-behaviour-risks-and-oddities),
  "Operationally notable behaviour, risks and oddities", eight items. Checked against Xena [CODE]: reconfigure with a
  config change (a restart of the first node, then of the others one by one, see R10 above); "upgrade = full outage
  of the message bus" still holds: `roles/rabbitmq/tasks/upgrade.yml:28-46` stops every broker when the image differs
  ([R10](../risk/risk-register.md#r10));
  uncontrolled full stop (the brokers come back through the same handlers; which node is up first is
  [NOT AVAILABLE]); scaling the rabbitmq group changes `transport_url` (the templates of 30 roles
  reference `rpc_transport_url`, grep of `roles/*/templates`; `group_vars/all.yml:209,219`); password change; the
  `kolla-ansible pull` bug with outward rabbitmq enabled (still present, see above); `check.yml` is empty
  (`roles/rabbitmq/tasks/check.yml`), and `rabbitmq_hostname` is still defined but unused
  (`roles/rabbitmq/defaults/main.yml:84`);
  the precheck still runs `getent` for every rabbit host on every rabbit host, N² lookups
  (`roles/rabbitmq/tasks/precheck.yml:64-68,154-158`).
- [fact sheet B §2.4](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#24-config-files-ansiblerolesrabbitmqtasksconfigyml):
  classic mirroring of every queue on every node is the Xena default. Unless `rabbitmq_remove_ha_all_policy` (default
  `false`) or `om_enable_rabbitmq_high_availability` (default `false`) is set, `definitions.json` carries an `ha-all`
  policy with `ha-mode: all` and pattern `.*` (`roles/rabbitmq/templates/definitions.json.j2:27-32`,
  `roles/rabbitmq/defaults/main.yml:92`, `group_vars/all.yml:226`) [CODE]. Setting `rabbitmq_remove_ha_all_policy`
  makes deploy run `rabbitmqctl clear_policy ha-all` (`roles/rabbitmq/tasks/remove-ha-all-policy.yml:18-22`). What a
  rolling restart does to mirrors that are not yet synchronised is [NOT AVAILABLE].
- [Kolla images §6](../concepts/kolla-images.md#6-day-2-consequences), items 9 and 10: the RabbitMQ cookie is fixed at
  bootstrap [CODE; consequences NOT AVAILABLE]; `kolla_toolbox` gets the new cookie only when the `common` play runs
  (an untagged run or `-t common`; `roles/common/tasks/config.yml:253-263`, a `copy` of `rabbitmq_cluster_cookie`, `site.yml:91-102`); recursive
  chown on data volumes at every start, the RabbitMQ mnesia
  directory among them [CODE].

## Service card

The rows of the card are explained in [How to read a service card](index.md#how-to-read-a-service-card).

<!-- BEGIN GENERATED: tools/service_cards.py rabbitmq -->

| Item | Value |
|---|---|
| Play | site.yml:474, site.yml:495 |
| Tags | rabbitmq |
| Play host patterns | rabbitmq, outward-rabbitmq |
| Node types in play (example inventory) | control |
| Node types running its containers | control |
| Containers | `rabbitmq`, `outward_rabbitmq` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | remove-ha-all-policy (if) → config → check-containers → bootstrap → flush handlers |
| Task files | bootstrap.yml, check-containers.yml, check.yml, config.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, loadbalancer.yml, main.yml, precheck.yml, pull.yml, reconfigure.yml, remove-ha-all-policy.yml, restart_services.yml, stop.yml, upgrade.yml |
| Templates | `advanced.config.j2`, `definitions.json.j2`, `enabled_plugins.j2`, `erl_inetrc.j2`, `rabbitmq-env.conf.j2`, `rabbitmq.conf.j2`, `rabbitmq.json.j2` |
| Handlers (definition order) | Restart first rabbitmq container; Restart remaining rabbitmq containers |
| Key variables | `enable_rabbitmq`, `om_rpc_*`, `rabbitmq_*`, `rpc_transport_url` |
| Role dependencies | none |

<!-- END GENERATED -->

## Related

- [Change control-plane membership](../operations/change-control-plane-membership.md) — changing the `rabbitmq`
  membership changes the transport URL everywhere
- [Update container images §4](../operations/update-container-images.md#4-risks) — with a tag change, `deploy`
  restarts RabbitMQ node by node, `upgrade` stops all brokers first
- [Component dependencies §1](dependencies.md#1-the-shared-substrate-what-every-openstack-service-uses) — RabbitMQ hosts
  are listed one by one in the configs of the services that use them
- [Common: fluentd, cron, kolla_toolbox](common.md) — `kolla_toolbox` gets the new cookie when
  `rabbitmq_cluster_cookie` changes and the `common` play runs
- [Pre-execution checklist](../operations/pre-execution-checklist.md) — the eight checks before every production run
- [Components](index.md) — the other component pages
