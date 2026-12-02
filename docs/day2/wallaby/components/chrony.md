---
title: Chrony
description: Where the study covers chrony (role chrony), deprecated and off by default in Wallaby, the timesync precheck that replaces it, chrony-cleanup, and its open points.
tags: [chrony, tags, prechecks, risk, dependencies, unknowns]
---

# Chrony

This page is the starting point for chrony, the `chrony` role: one container, `chrony`, on the compute, control,
monitoring, network and storage nodes of the example inventory, selected by the tag `chrony`. **In Wallaby the role is
deprecated and off by default**: `enable_chrony` defaults to `no` (`group_vars/all.yml:611`), the role prints "chrony
role is deprecated and will be removed in Xena" (`roles/chrony/tasks/main.yml:2-5`), and its play, still the first
service play after the common play, reaches only the hosts of `enable_chrony_True` (`site.yml:107-117`; [Tags
§3](../risk/tags.md#3-what-a-tag-really-executes-master-table), row `chrony`) [CODE]. In Ussuri `-t chrony` also ran
`common`; since Victoria it runs chrony only, and `-t common` pushes `common` changes ([Apply `common` changes (fluentd,
cron, kolla_toolbox) §3](../operations/apply-common-changes.md#3-how-common-actually-reaches-hosts)).

With `enable_chrony` at `no`, the prechecks run `timesync_checks.yml` on every host outside the `deployment` group
(`roles/prechecks/tasks/main.yml:5-8`) [CODE]. New in Wallaby, it fails first if a `chrony` container is still running
(`roles/prechecks/tasks/timesync_checks.yml:4-26`), then, unless `prechecks_enable_host_ntp_checks` is false
(`roles/prechecks/defaults/main.yml:6`), if none of chrony, chronyd, ntp, ntpd or systemd-timesyncd is active on the
host (`:28-54`) or `timedatectl status` does not report a synchronised clock (`:56-72`). The new command
`kolla-ansible chrony-cleanup` (`tools/kolla-ansible:502-504`) runs `ansible/chrony-cleanup.yml:1-14`, which stops and
removes the `chrony` container and its config directory when `enable_chrony` is false
(`roles/chrony/tasks/cleanup.yml:1-12`) [CODE]. See [F20](../reference/findings.md#f20).
The lists below say where the study covers how to operate it, its impact, its dependencies and the evidence, what to
check around a run and what stays open; the service card follows them.

## Where to look

### Operate

- [Command quick lookup by tag](../operations/command-quick-lookup.md), row `-t chrony reconfigure`: with
  `enable_chrony: yes`, hosts touched with the default inventory: all hosts; can restart, only if drift is detected:
  chrony. With the Wallaby default (`no`) the play matches no host.
- `kolla-ansible chrony-cleanup`: removes the container and `/etc/kolla/chrony` on the chrony hosts when chrony is
  disabled (`ansible/chrony-cleanup.yml:1-14`).

### Impact and risk

- **What the tag executes (`chrony`):** [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table) and [Tags
  §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), rows `chrony`
- **Risks:** none of its own in the [Risk register](../risk/risk-register.md); in Ussuri it carried [R2](../risk/risk-register.md#r2) through `common`, which no longer holds since Victoria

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
- With `enable_chrony: no` (the Wallaby default), run `kolla-ansible chrony-cleanup` on a cloud that still runs the
  container, install a host NTP daemon, and run `kolla-ansible prechecks` only once the host clocks are synchronised:
  the timesync precheck fails otherwise (`roles/prechecks/tasks/timesync_checks.yml:11-26,45-54,63-72`) [CODE]. To keep
  the container for the Wallaby cycle, set `enable_chrony: yes` explicitly ([F20](../reference/findings.md#f20)).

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
- [F20](../reference/findings.md#f20): chrony is off by default and the prechecks fail while its container runs.
  NOT AVAILABLE: the effect on Galera, RabbitMQ and token validation of the window between `chrony-cleanup` and a
  running host NTP daemon.
- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md) and [Open
  questions](../troubleshooting/open-questions.md) have no entry on chrony.

## Service card

The rows of the card are explained in [How to read a service card](index.md#how-to-read-a-service-card).

<!-- BEGIN GENERATED: tools/service_cards.py chrony -->

| Item | Value |
|---|---|
| Play | site.yml:107 |
| Tags | chrony |
| Play host patterns | chrony-server, chrony |
| Node types in play (example inventory) | compute, control, monitoring, network, storage |
| Node types running its containers | compute, control, monitoring, network, storage |
| Containers | `chrony` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | config → check-containers → flush handlers |
| Task files | check-containers.yml, check.yml, cleanup.yml, config.yml, deploy-containers.yml, deploy.yml, main.yml, precheck.yml, pull.yml, reconfigure.yml, stop.yml, upgrade.yml |
| Templates | `chrony.conf.j2`, `chrony.json.j2` |
| Handlers (definition order) | Restart chrony container |
| Key variables | `enable_chrony`, `external_ntp_servers` |
| Role dependencies | none |

<!-- END GENERATED -->

## Related

- [Apply `common` changes (fluentd, cron, kolla_toolbox)](../operations/apply-common-changes.md) — why `-t chrony` no
  longer pushes `common` changes in Wallaby
- [HAProxy + Keepalived](haproxy-keepalived.md) — in the example inventory `chrony-server` is the haproxy group, and the
  VIP is the internal time source
- [Component dependencies §5](dependencies.md#5-compute-node-dependency-summary) — the global inputs of a compute's
  `chrony.conf`
- [Components](index.md) — the other component pages
