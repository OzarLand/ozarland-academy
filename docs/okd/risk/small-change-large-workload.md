---
title: "Why a small change creates a large workload"
description: "Six small changes of OpenStack on OKD that roll many pods, rebuild a cluster, reboot the node or run Ansible for a quarter of an hour, and why."
tags: [osp-secret, memcached, rabbitmq, targetversion, machineconfig, dataplane]
---

# Why a small change creates a large workload

A one-line change of a resource can be a large piece of work for the platform: the operators fan it out to every
service that reads it, and some fields stand for a whole procedure. Each row below names the change, why it is large,
and the evidence.

> [!NOTE]
> **Key answers**
>
> - **Shared inputs multiply restarts:** a key of `osp-secret` or the Memcached server list rolls every service that
>   reads it [CODE].
> - **A version is a procedure:** one `targetVersion` line restarts every service and needs two data plane runs
>   [CODE] [LAB: 2026-11-12]; a RabbitMQ version step rebuilds the broker from empty storage [CODE].
> - **One node pays for everything:** a one-file MachineConfig reboots `okd-0`, and the whole control plane with it
>   [LAB: 2026-11-12].
> - **A data plane run is all services unless limited:** about 14 minutes for a full run against two and a half for
>   `nova` alone [LAB: 2026-11-12].

## The changes

| Small change | Why it is large | Evidence |
|---|---|---|
| One key of `osp-secret` | Every service whose inputs include the key gets a new hash and rolls; the change is not made in Keystone | `keystone-operator/internal/controller/keystoneapi_controller.go:934-936,979-980` [CODE]; [R1](risk-register.md#r1) |
| Memcached `replicas` | The server list is rendered into the configuration of every consumer, so each one rolls | `infra-operator/internal/controller/memcached/memcached_controller.go:660-690`, `keystone-operator/internal/controller/keystoneapi_controller.go:1552-1553` [CODE] |
| `targetVersion` of `OpenStackVersion` | Every service image changes: Jobs run again, every service restarts once, and the update stops twice for data plane runs, the second one with a full `dnf update` of the nodes | `openstack-operator/internal/controller/core/openstackversion_controller.go:262-471` [CODE]; about 10 minutes on the lab [LAB: 2026-11-12]; [R11](risk-register.md#r11) |
| A RabbitMQ version step in `OpenStackVersion` | The broker cluster is deleted and started again on empty storage | `infra-operator/internal/controller/rabbitmq/rabbitmq_controller.go:205-232` [CODE]; [R7](risk-register.md#r7) |
| One file in a `MachineConfig` | The single node is rewritten and reboots: every OpenStack API stops for about 7 minutes per roll, and the OVN agents of the compute nodes may need a restart after | [OKD node maintenance](../operations/okd-node-maintenance.md) [LAB: 2026-11-12]; [R13](risk-register.md#r13) |
| One option in `nova-extra-config`, applied with a full deployment | Every service of the NodeSet runs on every node, about 14 minutes, where `servicesOverride: [nova]` takes about two and a half | [Data plane changes](../operations/dataplane-changes.md) [LAB: 2026-11-12] |

## The work every change pays

- **One node, one replica.** Every roll of a lab service is an outage of that service, 20 to 60 seconds per pod
  [LAB: 2026-11-11] ([Restart a service](../operations/restart-a-service.md)).
- **Reconciliation of the whole resource.** The control plane walks every section on each change of
  `OpenStackControlPlane`, even when one section changed
  (`openstack-operator/internal/controller/core/openstackcontrolplane_controller.go:520-747`) [CODE]; only the
  sections whose rendered inputs changed roll.
- **Ansible on each node.** A data plane run is one Job per service and NodeSet
  (`openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:301-317`) [CODE], so its
  time grows with the services selected and the nodes in the NodeSet.

## Related

- [What a field really touches](field-impact.md) — the shared inputs, section by section
- [Predict a change](../operations/predict-a-change.md) — see the fan-out before saving
- [Risk register](risk-register.md) — the rated risks
