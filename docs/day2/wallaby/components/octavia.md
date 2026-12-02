---
title: Octavia
description: Where the study covers Octavia (role octavia), which has no operation page of its own, from its fact sheet to the amphora resources it creates and known bugs.
tags: [octavia, upgrade, one-shot, dependencies, bugs, unknowns]
---

# Octavia

This page is the starting point for Octavia, the `octavia` role: the containers `octavia_api`, `octavia_health_manager`,
`octavia_housekeeping` and `octavia_worker` (and `octavia_driver_agent`, since Victoria, for the OVN provider), on the
control nodes of the example inventory, selected by the tag `octavia`. Since Victoria: with `octavia_auto_configure`
(default `yes`) the role creates the amphora flavor, keypair, security groups and management network itself; the
amphora image and the certificates stay manual, the latter helped by `kolla-ansible octavia-certificates`
([F17](../reference/findings.md#f17)). New in Wallaby: `octavia_api` runs under Apache/mod_wsgi with a backend TLS
option, the four main containers have healthchecks, `octavia_auto_configure` moved to `group_vars/all.yml`, and
`octavia_network_type: tenant` lets the role create the health-manager interface `o-hm0` on the health-manager hosts
([fact sheet D §2](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#2-octavia)) [CODE]. The lists below say where the study
covers how to operate it, its impact, its dependencies and the evidence, what to check around a run and what stays open;
the service card follows them.

## Where to look

### Operate

No operation page gives a command line for the `octavia` tag, and the tag has no row of its own in [Tags
§3](../risk/tags.md#3-what-a-tag-really-executes-master-table) or in the [Tag index](../risk/tag-index.md). What the
study says about running it is in fact sheet D: the plays the tag selects
([§2.1](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#21-plays)) and the task flow per action
([§2.3](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#23-task-flow)).

### Dependencies

- **Dependencies:** [Component dependencies §3](dependencies.md#3-control-plane-services)

### Evidence

- **Fact sheet:** [fact sheet D §2](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#2-octavia)
- **Image side:** [Kolla images
  §4](../concepts/kolla-images.md#4-one-shot-containers-what-the-environment-variables-run) (row `octavia-api`), [Kolla
  images §5](../concepts/kolla-images.md#5-per-image-start-behaviour)

### Before and after a run

- [fact sheet D §2.5][sheet-d-25], "OpenStack resources": with `octavia_auto_configure` on (the default) `deploy` and
  `reconfigure` create the amphora flavor, keypair, security groups and lb-mgmt network by their configured names, and
  `octavia.conf` takes their ids from them; the operator's `octavia_amp_*` id variables count only when it is off. The
  amphora image and the certificates are not created. On an upgrade from Ussuri, set `octavia_auto_configure: no`
  first, as the comment in `group_vars/all.yml` says ([F17](../reference/findings.md#f17)).
- [fact sheet D §2.6][sheet-d-26], health-manager network requirements: every octavia host (api, worker and housekeeping
  too) must have `octavia_network_interface` with an address, or templating fails; with the default `provider` network
  type Kolla does not create the lb-mgmt interface, bridge or VLAN on the controllers; with `tenant` (new in Wallaby) it
  creates a Neutron port, an OVS internal port `o-hm0` and a host systemd unit on each health-manager host.
- [fact sheet D §2.3](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#23-task-flow):
  `reconfigure` = `deploy`, so the DB sync, keystone registration and resource creation re-run; `upgrade` does not run
  `register.yml`; in Wallaby every `config.yml` run (deploy, reconfigure, upgrade, genconfig) looks the amphora resources
  up when auto-configure is on.
- [fact sheet C §4.2][sheet-c-42]: enabling or disabling any service that has a horizon plugin (designate, octavia,
  magnum, …) changes the horizon container environment; the horizon container is then recreated on the next
  deploy/reconfigure even if no horizon config changed.

### Known limits and open points

- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md), row `octavia`. The Ussuri upgrade
  bug (removal of the octavia admin role on `admin`) no longer holds since Victoria: the task is gone
  ([fact sheet D §2.3](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#23-task-flow)).
- [F17](../reference/findings.md#f17): auto-configuration on by default; NOT AVAILABLE: what an upgrade from Ussuri
  does when it is left on and no resource carries the default names.
- [fact sheet D §2.6][sheet-d-26]: adding or removing a health-manager host changes octavia.conf on all octavia hosts
  and restarts them. NOT AVAILABLE: whether the controller list is written into an amphora at boot, so that existing
  amphorae keep the old list until failover.
- [fact sheet D
  §7](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#7-consolidated-bugs-and-oddities), item
  5: `heartbeat_key = insecure` is hard-coded; the HM precheck uses the wrong address; the CA private key is copied to
  3 services. The Ussuri oddities "empty amphora resources" and "upgrade removes the admin role" no longer hold.
- [fact sheet D §2.5][sheet-d-25]: if `enable_barbican`, the region and endpoint for the cert manager are set in
  `octavia.conf`. NOT AVAILABLE: whether TLS-terminated listeners need barbican.
- [fact sheet D §8](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#8-not-available-list):
  NOT AVAILABLE: Octavia amphora behaviour after a change in the health-manager host list.
- [fact sheet D
  §7](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#7-consolidated-bugs-and-oddities), item
  15: Barbican and other bootstraps (octavia, manila, ceilometer, masakari, zun, cyborg) re-run their DB sync container
  on every deploy/reconfigure.
- [F5](../reference/findings.md#f5), "`reconfigure` = `deploy`": a reconfigure re-runs Keystone registration, DB
  creation/grants and the DB-sync bootstrap containers of most services [CODE].
- [What is not known](../troubleshooting/what-is-not-known.md#in-the-fact-sheets): fact sheet D has its own
  NOT AVAILABLE list, and its §2.3, §2.5 and §2.6 are among the sections that contain NOT AVAILABLE marks.
- [Open questions](../troubleshooting/open-questions.md) has no entry on Octavia; [Findings](../reference/findings.md)
  has [F17](../reference/findings.md#f17).

## Service card

The rows of the card are explained on the [Components](index.md#how-to-read-a-service-card) page.

<!-- BEGIN GENERATED: tools/service_cards.py octavia -->

| Item | Value |
|---|---|
| Play | site.yml:1091 |
| Tags | octavia |
| Play host patterns | octavia-api, octavia-health-manager, octavia-housekeeping, octavia-worker |
| Node types in play (example inventory) | control |
| Node types running its containers | control |
| Containers | `octavia_api`, `octavia_driver_agent`, `octavia_health_manager`, `octavia_housekeeping`, `octavia_worker` |
| deploy/reconfigure flow (`tasks/deploy.yml`) | register → prepare (if) → config-host → config → check-containers → clone (if) → bootstrap → flush handlers |
| Task files | bootstrap.yml, bootstrap_service.yml, check-containers.yml, check.yml, clone.yml, config-host.yml, config.yml, copy-certs.yml, deploy-containers.yml, deploy.yml, get_resources_info.yml, hm-interface.yml, loadbalancer.yml, main.yml, openrc.yml, precheck.yml, prepare.yml, pull.yml, reconfigure.yml, register.yml, stop.yml, upgrade.yml |
| Templates | `octavia-api.json.j2`, `octavia-driver-agent.json.j2`, `octavia-health-manager.json.j2`, `octavia-housekeeping.json.j2`, `octavia-interface.service.j2`, `octavia-openrc.sh.j2`, `octavia-worker.json.j2`, `octavia-wsgi.conf.j2`, `octavia.conf.j2` |
| Handlers (definition order) | Restart octavia-api container; Restart octavia-driver-agent container; Restart octavia-health-manager container; Restart octavia-housekeeping container; Restart octavia-worker container |
| Key variables | `enable_octavia`, `octavia_amp_*`, `octavia_network_interface` |
| Role dependencies | none |

<!-- END GENERATED -->

## Related

- [fact sheet D §2](../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#2-octavia) — the per-role
  evidence: plays, services, task flow, config files and handlers, health-manager network requirements
- [Horizon](horizon.md) — octavia is one of the services with a horizon plugin: enabling or disabling it recreates the
  horizon container on the next deploy/reconfigure
- [Barbican](barbican.md) — if `enable_barbican`, `octavia.conf` gets the region and endpoint for the cert manager
- [Component dependencies §3](dependencies.md#3-control-plane-services) — Octavia's config references Nova, Neutron and
  Glance
- [Execution flow §2.2](../concepts/deployment-execution-flow.md#22-openstack-control-plane-deployment-order) — Octavia
  is near the end of the deployment order
- [Components](index.md) — the other component pages

[sheet-c-42]: ../reference/factsheets/c-glance-placement-cinder-horizon-heat.md#42-horizon_services-ansibleroleshorizondefaultsmainyml2-77
[sheet-d-25]: ../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#25-openstack-resources-kolla-creates-them-by-default-in-victoria
[sheet-d-26]: ../reference/factsheets/d-barbican-octavia-swift-manila-compute-roles.md#26-health-manager-network-requirements
