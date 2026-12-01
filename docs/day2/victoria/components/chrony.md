---
title: Chrony
description: Where the study covers chrony (role chrony), whose play reaches every host with the default inventory, the Victoria timesync precheck when it is disabled, and its open points.
tags: [chrony, tags, prechecks, risk, dependencies, unknowns]
---

# Chrony

This page is the starting point for chrony, the `chrony` role: one container, `chrony`, on the compute, control,
monitoring, network and storage nodes of the example inventory, selected by the tag `chrony`. Its play is the first
service play after the common play (`site.yml:111-136`; [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table),
row `chrony`). In Ussuri `-t chrony` also ran `common` and was the way to push `common` changes; in Victoria it runs
chrony only, and `-t common` pushes `common` changes ([Apply `common` changes (fluentd, cron, kolla_toolbox)
§3](../operations/apply-common-changes.md#3-how-common-actually-reaches-hosts)). New in Victoria, when `enable_chrony` is
`no` the prechecks require every host outside the `deployment` group to report a synchronised clock with
`timedatectl status` (`roles/prechecks/tasks/main.yml:5-8`, `roles/prechecks/tasks/timesync_checks.yml:2-14`) [CODE].
The lists below say where the study covers how to operate it, its impact, its dependencies and the evidence, what to
check around a run and what stays open; the service card follows them.

## Where to look

### Operate

- [Command quick lookup by tag](../operations/command-quick-lookup.md), row `-t chrony reconfigure`: hosts touched with
  the default inventory: all hosts; can restart, only if drift is detected: chrony.

### Impact and risk

- **What the tag executes (`chrony`):** [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table) and [Tags
  §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), rows `chrony`
- **Risks:** none of its own in the [Risk register](../risk/risk-register.md); in Ussuri it carried [R2](../risk/risk-register.md#r2) through `common`, which no longer holds in Victoria

### Dependencies

- **Dependencies:** [Component dependencies §2](dependencies.md#2-infrastructure-components), [Component dependencies
  §5](dependencies.md#5-compute-node-dependency-summary)

### Evidence

- **Fact sheet:** [fact sheet A §4](../reference/factsheets/a-infra-lb-ovn.md#4-chrony-role)
- **Image side:** [Kolla images §5](../concepts/kolla-images.md#5-per-image-start-behaviour) (row `chrony`)

### Before and after a run

- [Tags §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), row `chrony`:
  prerequisite: VIP up for the chrony clients.
- [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table), row `chrony`: the only container that can
  restart, if a change is detected, is chrony.
- With `enable_chrony: no`, run `kolla-ansible prechecks` only once the host clocks are synchronised by the host's own
  time service: the timesync precheck fails otherwise (`roles/prechecks/tasks/timesync_checks.yml:8-14`) [CODE].

### Known limits and open points

- [fact sheet A §4.8](../reference/factsheets/a-infra-lb-ovn.md#48-operationally-notable), "Operationally notable", four
  items: low data-plane risk (NOT AVAILABLE: whether a restart steps the clock); cost scales with the number of hosts;
  chrony.conf depends on the haproxy group; the VIP is the internal time source (NOT AVAILABLE: whether reachable
  external NTP servers mitigate the change of clock source when the VIP fails over).
- [fact sheet A §4.7](../reference/factsheets/a-infra-lb-ovn.md#47-dependencies): NOT AVAILABLE: whether, on a first
  deploy, chronyd on a non-VIP chrony-server host can bind the VIP before `ip_nonlocal_bind` is set, and whether it then
  serves before a later restart.
- [fact sheet D §5.12](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#512-chrony): by default
  every compute queries public pool servers. NOT AVAILABLE: whether a chrony restart (image or config change) on a
  drifted compute steps the clock by more than 3 s in the first updates.
- [R14](../risk/risk-register.md#r14): a `bootstrap-servers` re-run on a live host removes host packages (`open-iscsi`,
  `libvirt*`, `chrony`, …).
- [What is not known](../troubleshooting/what-is-not-known.md#in-the-fact-sheets): the fact sheets mark their own
  NOT AVAILABLE points inline; the table lists fact sheet A §4.7 and §4.8 and fact sheet D §5.12 among the sections that
  contain such marks.
- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md), [Open
  questions](../troubleshooting/open-questions.md) and [Findings](../reference/findings.md) have no entry on chrony.

## Service card

The rows of the card are explained in [How to read a service card](index.md#how-to-read-a-service-card).

<!-- BEGIN GENERATED: tools/service_cards.py chrony -->

| Item | Value |
|---|---|
| Play | site.yml:124 |
| Tags | chrony |
| Play host patterns | chrony-server, chrony |
| Node types in play (example inventory) | compute, control, monitoring, network, storage |
| Node types running its containers | compute, control, monitoring, network, storage |
| Containers | `chrony` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | config → check-containers → flush handlers |
| Task files | check-containers.yml, check.yml, config.yml, deploy-containers.yml, deploy.yml, main.yml, precheck.yml, pull.yml, reconfigure.yml, stop.yml, upgrade.yml |
| Templates | `chrony.conf.j2`, `chrony.json.j2` |
| Handlers (definition order) | Restart chrony container |
| Key variables | `enable_chrony`, `external_ntp_servers` |
| Role dependencies | none |

<!-- END GENERATED -->

## Related

- [Apply `common` changes (fluentd, cron, kolla_toolbox)](../operations/apply-common-changes.md) — why `-t chrony` no
  longer pushes `common` changes in Victoria
- [HAProxy + Keepalived](haproxy-keepalived.md) — in the example inventory `chrony-server` is the haproxy group, and the
  VIP is the internal time source
- [Component dependencies §5](dependencies.md#5-compute-node-dependency-summary) — the global inputs of a compute's
  `chrony.conf`
- [Components](index.md) — the other component pages
