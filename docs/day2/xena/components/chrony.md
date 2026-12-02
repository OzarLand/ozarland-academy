---
title: Chrony
description: Chrony in Xena - the chrony role, play, groups and image are removed; a chrony-cleanup command removes the old container, and host time sync is only checked by the prechecks.
tags: [chrony, fluentd, cron, kolla-toolbox, tags, risk, dependencies, unknowns]
---

# Chrony

This page was the starting point for chrony, the `chrony` role of Ussuri. **Xena has no chrony role** [CODE]:
`ansible/roles/` has no `chrony` directory, `site.yml` has no chrony play (its first service play is "Apply role
common", `site.yml:91-102`), `inventory/multinode` has no `chrony` or `chrony-server` group, and kolla Xena has no
`docker/chrony` image. Xena is the release that removes it: Kolla-Ansible no longer deploys a time service, and the
only chrony code left is the way out of it, a `kolla-ansible chrony-cleanup` command and a precheck that fails while a
`chrony` container runs ([Before and after a run](#before-and-after-a-run)). Time sync is left to the host. The page
keeps its sections so that links to it still resolve; each says what still applies.

## Where to look

### Operate

- **Scenario:** none for chrony in Xena. The Ussuri use of `-t chrony` to push `common` changes is replaced by
  `-t common` ([Apply `common` changes (fluentd, cron, kolla_toolbox)
  §3](../operations/apply-common-changes.md#3-how-common-actually-reaches-hosts)).
- **Command:** [Apply `common` changes (fluentd, cron, kolla_toolbox)
  §1.1](../operations/apply-common-changes.md#11-apply-common-changes-fluentd-cron-kolla_toolbox):
  `kolla-ansible -i multinode -t common reconfigure`.
- [Command quick lookup by tag](../operations/command-quick-lookup.md), row `-t chrony reconfigure`: no `chrony` role or
  play in Xena; only the `always`-tagged plays run (fact gathering, `site.yml:2` and `gather-facts.yml`; host
  grouping, `site.yml:7-82`).
- **Upgrade from Wallaby:** `kolla-ansible -i multinode chrony-cleanup` (`tools/kolla-ansible:510-512`) runs
  `ansible/chrony-cleanup.yml`, which stops and removes the `chrony` container and deletes `/etc/kolla/chrony` on the
  `chrony-server` and `chrony` groups if the inventory still has them, otherwise on every host, wherever
  `docker.service` is active (`ansible/chrony-cleanup.yml:2-33`) [CODE]. It installs no host NTP daemon: install and
  configure one before the next prechecks (the precheck message says so, `roles/prechecks/tasks/timesync_checks.yml:11-19`).
- Host time sync itself is checked by `kolla-ansible prechecks` (`tools/kolla-ansible:383-385` sets
  `kolla_action=precheck`; the prechecks play runs on the group `kolla_action_precheck`, `site.yml:84-89`).

### Impact and risk

- **What the tag executes (`chrony`):** [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table) and [Tags
  §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), rows `chrony`:
  nothing besides the `always` plays.
- **Risks:** [R2](../risk/risk-register.md#r2) and [R25](../risk/risk-register.md#r25) no longer involve chrony: the
  `common` play is reached with `-t common` or an untagged run (R25 does not apply to Xena).

### Dependencies

- **Dependencies:** [Component dependencies §2](dependencies.md#2-infrastructure-components) (row "Chrony"),
  [Component dependencies §5](dependencies.md#5-compute-node-dependency-summary): no chrony container and no
  `chrony.conf` on any host, so the internal VIP and `external_ntp_servers` are no longer inputs of a compute host's
  configuration [CODE] (no reference to `external_ntp_servers` in `ansible/`, and no `chrony` reference outside
  `roles/prechecks/tasks/timesync_checks.yml` and `chrony-cleanup.yml`).

### Evidence

- **Fact sheet:** [fact sheet A §4](../reference/factsheets/a-infra-lb-ovn.md#4-chrony-role) describes the removal and the cleanup.
- **Code for Xena:** `roles/prechecks/tasks/timesync_checks.yml:4-21` (fails while a `chrony` container runs),
  `:23-68` (host NTP daemon and clock checks), `ansible/chrony-cleanup.yml:2-33` (the cleanup),
  `roles/prechecks/tasks/main.yml:7-9` (where they run), `roles/prechecks/defaults/main.yml:6` (the switch).
- **Image side:** [Kolla images §5](../concepts/kolla-images.md#5-per-image-start-behaviour): no chrony image in kolla
  Xena.
- **Host side:** `bootstrap-servers` (Kolla-Ansible's own `baremetal` role in Xena) neither installs nor configures an
  NTP daemon (no `chrony` or `ntp` in `roles/baremetal`), and no longer removes the host `chrony` package
  ([R14](../risk/risk-register.md#r14)) [CODE].

### Before and after a run

- `kolla-ansible prechecks`, on every host except those of the `deployment` group (`roles/prechecks/tasks/main.yml:7-9`)
  and only while `prechecks_enable_host_ntp_checks` is true (the default, `roles/prechecks/defaults/main.yml:6`;
  `roles/prechecks/tasks/timesync_checks.yml:68`) [CODE]:
  1. fails when `kolla_container_facts` reports a `chrony` container, with a message pointing to
     `kolla-ansible chrony-cleanup` (`timesync_checks.yml:4-21`); this test runs whatever the switch below;
  2. `systemctl is-active chrony chronyd ntp ntpd systemd-timesyncd`; fails with "No host NTP daemon is running" when
     the command's return code is not 0 (`timesync_checks.yml:24-49`);
  3. `timedatectl status`; fails when its output lacks `synchronized: yes` (`timesync_checks.yml:51-67`).
- `roles/prechecks/tasks/datetime_checks.yml:1-26` also fails when `/etc/localtime` is missing (all hosts) or
  `/etc/timezone` is missing (Debian family): both are bind-mounted into the containers (e.g.
  `roles/iscsi/defaults/main.yml:43-44`) [CODE].
- Set `prechecks_enable_host_ntp_checks: false` only when the host runs a daemon the check does not know, or one
  `timedatectl` does not recognise (the messages at `timesync_checks.yml:42-47, :60-65`).

### Known limits and open points

- The fact sheet items on the Ussuri role
  ([fact sheet A §4.7](../reference/factsheets/a-infra-lb-ovn.md#47-dependencies),
  [§4.8](../reference/factsheets/a-infra-lb-ovn.md#48-operationally-notable); [fact sheet D
  §5.12](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#512-chrony)): the VIP as internal time
  source, `ip_nonlocal_bind` on the chrony servers, the public pool default, a chrony restart stepping the clock. None
  of them applies to Xena: there is no chrony container, configuration or VIP time source to restart or reconfigure.
- [NOT AVAILABLE] Which time source the hosts use, and how the operator configures it: the host NTP daemon is outside
  the Kolla-Ansible code. The precheck only proves that one of five daemons is active and that `timedatectl` reports a
  synchronised clock at precheck time; no deploy or reconfigure task checks it again.
- A `chrony` container left on a host from Wallaby is not touched by deploy, reconfigure or upgrade: only the precheck
  detects it and only `chrony-cleanup` removes it [CODE]. `kolla_container_facts` calls `client.containers()` without
  `all=True` (`library/kolla_container_facts.py:72`), which in the Docker SDK lists running containers only, so a
  stopped `chrony` container would pass the precheck (Docker SDK behaviour, not in the sources read).
- [R14](../risk/risk-register.md#r14): a `bootstrap-servers` re-run on a live host still removes host packages
  (`open-iscsi`, `libvirt*`, …), but `chrony` is no longer among them (`roles/baremetal/defaults/main.yml:86-95`).
- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md), [Open
  questions](../troubleshooting/open-questions.md) and [Findings](../reference/findings.md) have no entry on chrony.

## Service card

The rows of the card are explained in [How to read a service card](index.md#how-to-read-a-service-card).

<!-- Service card removed: there is no chrony role in Xena. -->

## Related

- [Apply `common` changes (fluentd, cron, kolla_toolbox)](../operations/apply-common-changes.md) — `-t common
  reconfigure`, the Xena command that pushes `common` changes (it replaces `-t chrony reconfigure`)
- [Common: fluentd, cron, kolla_toolbox](common.md) — the `common` role and its own play
- [HAProxy + Keepalived](haproxy-keepalived.md) — the loadbalancer role; the VIP is no longer a time source
- [Component dependencies §5](dependencies.md#5-compute-node-dependency-summary) — the global inputs of a compute host
- [Components](index.md) — the other component pages
