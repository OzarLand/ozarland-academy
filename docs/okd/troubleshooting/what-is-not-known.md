---
title: "What is not known"
description: "Everything the OKD study marks NOT AVAILABLE, grouped by topic, with the page that marks each point; left for the community to confirm."
tags: [unknowns, evidence, upgrade, rollback, rabbitmq, galera, keystone, dataplane, okd]
remember:
  - "This page lists what neither the pinned sources nor the lab establish; nothing here is an answer. These points are left for the community to confirm."
  - "Not run on the lab: an operator upgrade through OLM, an OKD upgrade, a real downgrade, a volume snapshot rollback, a real drain and an unclean stop of the node. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
  - "Which RabbitMQ and <code>edpm-ansible</code> code the lab ran is not known: the images use moving tags. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
  - "The lab runs one replica of everything: how three-replica Galera, RabbitMQ and OVN clusters behave on a failure is <span class=\"ev ev-na\">NOT AVAILABLE</span>"
---

# What is not known

Everything the study marks [NOT AVAILABLE], grouped by topic, with the page that marks it. A point is here when the
pinned sources do not establish it and the lab did not show it. The questions the lab raised and could not answer are
numbered in [Open questions](open-questions.md); this page cites them by their Q number when they overlap. Nothing
here is an answer: these points are left for the community to confirm.

> [!NOTE]
> **Key answers**
>
> - **Never run on the lab:** an operator upgrade through OLM, an OKD upgrade, a real downgrade of any axis, a volume
>   snapshot rollback, a real drain, an unclean stop of the node ([§1](#1-operations-never-run-on-the-lab)).
> - **Versions:** which RabbitMQ and `edpm-ansible` code the lab ran is not known, because the images use moving tags
>   ([§2](#2-versions-and-images)).
> - **Failures in the middle:** whether a minor update resumes cleanly after a failure, and what the services do while
>   RabbitMQ is wiped, are open ([§3](#3-updates-and-failures)).
> - **Several replicas:** the lab runs one replica of everything; the behaviour of three-replica Galera, RabbitMQ and
>   OVN clusters is not known ([§4](#4-replicas-and-high-availability)).

## 1. Operations never run on the lab

| Point | Marked in |
|---|---|
| An InstallPlan approval and the replacement of the operators by OLM: no newer bundle was offered | [Upgrade the operators](../operations/upgrade-the-operators.md), Q41 |
| An OKD upgrade, and whether the OpenStack operators run on the next Kubernetes version | [OKD upgrade](../operations/okd-upgrade.md), [OKD platform](../components/okd-platform.md) |
| A real downgrade, and what the services and their databases do after a `targetVersion` set back | [From Kolla-Ansible to operators](../concepts/from-kolla-to-operators.md), [Rollback limitations](../risk/rollback-limitations.md) |
| A rollback to the volume snapshots | [Backup and restore](../operations/backup-and-restore.md), [Rollback limitations](../risk/rollback-limitations.md) |
| A real drain and an unclean stop of `okd-0` | [OKD platform](../components/okd-platform.md), [R14](../risk/risk-register.md#r14), Q39 |
| A restart after a power-off long enough to need certificate approval | [OKD node maintenance](../operations/okd-node-maintenance.md) |
| The rotation of the database passwords and of `AdminPassword` | [Passwords and secrets](../operations/passwords-and-secrets.md) |
| Disabling a service that has a database | [Enable a service](../operations/enable-a-service.md) |
| The emulated path `virt_type = qemu` on a compute node | [Control plane and data plane](../concepts/control-plane-and-data-plane.md) |
| Provider networks other than the flat network on ctlplane | [Neutron](../components/neutron.md) |
| Swift and Cinder backends for Glance | [Glance](../components/glance.md), Q34 |
| A real out-of-memory situation on the node | [Resource exhaustion](resource-exhaustion.md), Q42 |

## 2. Versions and images

| Point | Marked in |
|---|---|
| Which RabbitMQ version the lab's image ran: the registry is not reachable from the study | [RabbitMQ](../components/rabbitmq.md) |
| Which `edpm-ansible` the runner image held, and what a later run of `18-stable-latest` will hold | [Data plane](../components/dataplane.md), [Conventions](../start/conventions.md#sources) |
| Whether a rebuilt 18-stable catalog shows up as an OLM upgrade | [Upgrade the operators](../operations/upgrade-the-operators.md) |

## 3. Updates and failures

| Point | Marked in |
|---|---|
| Whether the minor update sequence resumes cleanly after a failure in the middle | [Reconciliation flow §4](../concepts/reconciliation-flow.md#4-the-minor-update-sequence) |
| What the services do while the RabbitMQ brokers are wiped and rebuilt | [RabbitMQ](../components/rabbitmq.md), [R7](../risk/risk-register.md#r7) |
| Whether the operator creates a failed db-sync Job again once its TTL removed it | [Kubernetes building blocks](../concepts/kubernetes-building-blocks.md) |
| What a cert-manager renewal restarts | [Configuration, secrets and data](../concepts/configuration-secrets-and-data.md) |
| Whether a key of `osp-secret` reaches the compute nodes before the next data plane run | [Dependencies](../components/dependencies.md), [R1](../risk/risk-register.md#r1) |
| Whether a RabbitMQ scale-up changes the transport URL of its consumers | [Dependencies](../components/dependencies.md) |
| What each operator's finalizer removes from the catalog when a service is disabled | [Services not deployed](../components/not-deployed.md) |
| Why enabling or disabling Horizon rolls the Glance pod | [Glance](../components/glance.md), [Service lifecycle reference](../concepts/service-lifecycle-reference.md) |
| The keys of the `status.hash` map of each service resource other than Keystone | [Predict a change](../operations/predict-a-change.md) |

## 4. Replicas and high availability

| Point | Marked in |
|---|---|
| How Galera behaves when two of three replicas are lost at once | [Galera](../components/galera.md) |
| Whether a three-replica RabbitMQ restarts its pods one at a time on a configuration change | [RabbitMQ](../components/rabbitmq.md) |
| Whether a three-replica OVN database survives the loss of one pod without a client reconnection | [OVN](../components/ovn.md) |
| Whether a token issued just before a Fernet rotation stays valid on every Keystone pod | [Keystone](../components/keystone.md), Q32 |
| How late a Fernet rotation can run when nothing wakes the controller | [Keystone](../components/keystone.md) |

## 5. Compute nodes and instances

| Point | Marked in |
|---|---|
| Whether metadata and new ports fail while the OVN agents are disconnected | [R13](../risk/risk-register.md#r13), [R20](../risk/risk-register.md#r20) |
| What a failed data plane run leaves on the node, by step | [R10](../risk/risk-register.md#r10) |
| Whether the archive CronJob of a large cell finishes within a day | [Nova](../components/nova.md) |

## 6. Observability

| Point | Marked in |
|---|---|
| Whether the `debug` log level of Memcached matters for the size of the node's logs | [Memcached](../components/memcached.md) |
| Whether a backup tool of the lab used the `backup.openstack.org/*` labels | [openstack-operator](../components/openstack-operator.md) |

## Related

- [Open questions](open-questions.md) — what the lab saw and could not explain
- [Known bugs and limitations](known-bugs-and-limitations.md) — what the sources do explain
- [Method and limits of the study](../reference/method-and-limits.md) — why a study of one build on one lab cannot say more
