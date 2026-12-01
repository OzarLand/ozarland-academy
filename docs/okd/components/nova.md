---
title: "Nova"
description: "The study of Nova on OKD: nova-operator, explicit cells, StatefulSets with stable names, the compute configuration Secret, manual host discovery and the cell purge."
tags: [nova, cells, compute, discovery, dataplane, cronjob]
---

# Nova

This page is the starting point for Nova, run by `nova-operator` from the `Nova` resource that `openstack-operator`
creates out of `spec.nova.template`. The `Nova` resource names a Keystone, an API database and message bus, the API,
scheduler and metadata templates, and one entry per cell under `cellTemplates`
(`nova-operator/api/nova/v1beta1/nova_types.go:38-147`) [CODE]. The operator turns it into a `NovaAPI`, a
`NovaScheduler`, a `NovaMetadata` and one `NovaCell` per cell, each cell with its `NovaConductor` and, except cell0,
its `NovaNoVNCProxy` (`nova-operator/api/nova/v1beta1/novacell_types.go:31-91`) [CODE]. Every component runs as a
StatefulSet with parallel pod management (`nova-operator/internal/nova/scheduler/deployment.go:89-99`) [CODE], so that
its pod name, used as the service host, survives a restart [LAB: 2026-11-11].

What sets it apart [CODE]:

- **`nova-compute` is not here.** The cell renders the configuration of its computes into the Secret
  `<cell>-compute-config` (`nova-operator/internal/controller/nova/novacell_controller.go:768-830`), which the data
  plane service `nova` reads with `nova-extra-config`
  (`openstack-operator/config/services/dataplane_v1beta1_openstackdataplaneservice_nova.yaml:1-18`). A change reaches
  the computes only with a data plane run.
- **Host discovery is manual for data plane computes.** The operator's host-discover Job returns at once for a cell
  without compute templates of its own (`nova-operator/internal/controller/nova/nova_controller.go:1411-1425`); the
  lab script runs `nova-manage cell_v2 discover_hosts` (`lab/scripts/bastion/07-openstack-dataplane.sh:180-181`).
- **Each cell archives and purges its database.** A CronJob, every midnight by default, archives deleted rows older
  than 30 days and purges archived rows older than 90 (`nova-operator/api/nova/v1beta1/novacell_types.go:224-246`).
- **Removing a cell runs a deletion Job** (`nova-operator/internal/controller/nova/nova_controller.go:753-760,852-878`).

## Where to look

### Operate

- **Inspect:** `oc get novaapi,novascheduler,novaconductor,novametadata,novanovncproxy -n openstack`. `nova` and
  `novacell` print only an `AGE` column [LAB: 2026-11-12]: read their conditions with a `jsonpath` query.
- **Restart one component:** `oc delete pod -n openstack nova-scheduler-0`.
- **Configuration:** `customServiceConfig` exists at the top and on each component template; use the narrowest
  ([Change service configuration](../docs/operations/04-change-service-configuration.md)). For the computes, use
  `nova-extra-config` and a data plane run ([Data plane](dataplane.md)).
- The lab records on compute: [OpenStack compute](../docs/knowledge-base/openstack-compute.md) and
  [Data plane scale-out and migration](../docs/knowledge-base/dataplane-scale-out-and-migration.md).

### Impact and risk

- **A bad value crash-loops the scheduler.** On the lab a bad `customServiceConfig` put `nova-scheduler` in
  `CrashLoopBackOff`, while the API pods failed without crash-looping [LAB: 2026-11-11].
- **A cell database restore leaves Nova inconsistent** with Placement and Neutron
  ([What is inconsistent after a cell database restore?](../docs/knowledge-base/backup-and-restore-drills.md#what-is-inconsistent-after-a-cell-database-restore-and-how-do-i-repair-it))
  [LAB: 2026-11-12].
- **The compute configuration is shared:** a change of the cell's inputs (transport URL, passwords) changes
  `<cell>-compute-config`, and every compute of the cell needs a data plane run.

### Dependencies

- The API database (`apiDatabaseInstance`), the cell databases (`cellDatabaseInstance`), RabbitMQ per cell
  (`messagingBus.cluster`), Memcached, Keystone, Placement, Neutron and Glance.
- On the lab cell0 and the API use `openstack`, cell1 uses `openstack-cell1` and `rabbitmq-cell1`
  (`lab/deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl:199-240`) [CODE].

### Known limits and open points

- Migration and evacuation between two compute nodes were run on the lab; the records are in
  [Data plane scale-out and migration](../docs/knowledge-base/dataplane-scale-out-and-migration.md) [LAB: 2026-11-12].
- Whether the archive CronJob of a large cell finishes within a day was not measured [NOT AVAILABLE].

## Service card

| Item | Value |
|---|---|
| Operator | `nova-operator` |
| Resources | `Nova`; `NovaAPI`, `NovaScheduler`, `NovaMetadata`; per cell `NovaCell`, `NovaConductor`, `NovaNoVNCProxy` |
| Section of `OpenStackControlPlane` | `spec.nova.template` (`apiServiceTemplate`, `schedulerServiceTemplate`, `metadataServiceTemplate`, `cellTemplates.<cell>`) |
| Workloads | StatefulSets `nova-api`, `nova-scheduler`, `nova-metadata`, `nova-cell0-conductor`, `nova-cell1-conductor`, `nova-cell1-novncproxy` |
| Storage | None |
| Compute configuration | Secret `<cell>-compute-config`, read by the data plane service `nova` |
| Host discovery | Manual for data plane computes |
| CronJobs | Per cell: archive after 30 days, purge after 90, at midnight |

## Related

- [Placement](placement.md) — run by the same operator
- [Data plane](dataplane.md) — where `nova_compute` runs
- [Control plane and data plane](../concepts/control-plane-and-data-plane.md#configuring-nova-compute) — the compute
  configuration path
- [Nova (Kolla-Ansible 2026.1)](../../day2/2026.1/components/nova/) — the same service deployed by Kolla-Ansible
