---
title: "Learning journey"
description: "A guided path through the OKD study for an operator who knows Kolla-Ansible: six stages, from the conventions to the findings, with three shorter paths."
tags: [learning, beginner, reading-path]
---

# Learning journey

The path through the study for an OpenStack operator who knows Kolla-Ansible and little Kubernetes. The stages follow
the way the lab is learned: get your bearings, understand the model, build, practise, judge the risks, then go deeper.
Each stage lists its pages in reading order.

<img src="../assets/images/S6-lumo-pose.webp" width="280" height="280" loading="lazy" alt="LUMO in a navy cape holds a book and a full-size brass lantern, with a small brass key hanging from the belt.">

> [!NOTE]
> **Key answers**
>
> - **Six stages:** Discover, Understand, Build, Practise, Judge the risks, Master ([Stages](#stages)).
> - **Short of time:** one hour for the idea, one day to operate the lab, one week for the whole path
>   ([Shorter paths](#shorter-paths)).
> - **A precise question:** [Find it fast](find-it-fast.md).

## Stages

### 1. Discover

Get your bearings: how the pages are written, the essentials, and the words used everywhere.

1. [Conventions and evidence labels](conventions.md)
2. [Ten things to know before changing the lab](ten-things-to-know.md)
3. [Glossary](../reference/glossary.md)
4. [Find it fast](find-it-fast.md)

### 2. Understand

See how the operators turn one resource into a running cloud, and what happens when you change it.

1. [From Kolla-Ansible to operators](../concepts/from-kolla-to-operators.md)
2. [Kubernetes building blocks](../concepts/kubernetes-building-blocks.md)
3. [Operators, CRDs and reconciliation](../concepts/operators-crds-and-reconciliation.md)
4. [Reconciliation flow](../concepts/reconciliation-flow.md)
5. [Control plane and data plane](../concepts/control-plane-and-data-plane.md)
6. [OKD in brief](../concepts/okd-in-brief.md)

### 3. Build

Rebuild the lab and know what each step did.

1. [Architecture](../installation/architecture.md)
2. [Prerequisites](../installation/prerequisites.md)
3. [Installation](../installation/index.md), steps 1 to 7

### 4. Practise

Change the running lab one step at a time: check, predict, apply, verify.

1. [Inspect service status](../operations/inspect-service-status.md) and [Logs](../operations/logs.md)
2. [Pre-execution checklist](../operations/pre-execution-checklist.md)
3. [Predict a change](../operations/predict-a-change.md)
4. [Reconfigure a service](../operations/reconfigure-a-service.md)
5. [Data plane changes](../operations/dataplane-changes.md)
6. [Command quick lookup](../operations/command-quick-lookup.md), to keep open

### 5. Judge the risks

Learn what a field really touches, why small changes grow, and which risks and bugs are known.

1. [What a field really touches](../risk/field-impact.md)
2. [Why a small change creates a large workload](../risk/small-change-large-workload.md)
3. [Risk register](../risk/risk-register.md)
4. [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md)

### 6. Master

Go deeper: the components one by one, the lifecycle, the findings, and the limits of what is known.

1. [Components](../components/index.md) and [Component dependencies](../components/dependencies.md)
2. [Update OpenStack](../operations/update-openstack.md), [Backup and restore](../operations/backup-and-restore.md),
   [OKD node maintenance](../operations/okd-node-maintenance.md)
3. [Technical findings](../reference/findings.md)
4. [Method and limits of the study](../reference/method-and-limits.md)
5. [What is not known](../troubleshooting/what-is-not-known.md)

## Shorter paths

### One hour: the idea

1. The [home page](../index.md), down to "Architecture at a glance".
2. [From Kolla-Ansible to operators](../concepts/from-kolla-to-operators.md): the translation table between the two
   operating models.
3. [Operators, CRDs and reconciliation](../concepts/operators-crds-and-reconciliation.md): the two diagrams and the
   section "How a change propagates".
4. [Ten things to know before changing the lab](ten-things-to-know.md).

### One day: operate the lab

1. [Architecture](../installation/architecture.md), then the first three concept pages.
2. [Operations](../operations/index.md): status, logs, restart, reconfigure.
3. [Control plane and data plane](../concepts/control-plane-and-data-plane.md), then
   [Data plane changes](../operations/dataplane-changes.md).
4. One runbook end to end, for example
   [Reconciliation not progressing](../troubleshooting/reconciliation-not-progressing.md).
5. The [Command quick lookup](../operations/command-quick-lookup.md), to keep open.

### One week: the whole path

| Day | Goal | Material |
|---|---|---|
| 1 | Understand the model | Stages 1 and 2 |
| 2 | Rebuild the lab and know what each step did | Stage 3 |
| 3 | Day-2 operations | Stage 4, with the lab |
| 4 | Failures and risks | Stage 5, the [Troubleshooting](../troubleshooting/index.md) runbooks; reproduce the safe faults |
| 5 | Lifecycle | Update, backup and restore, node maintenance |
| Later | Depth | Stage 6, the [Knowledge base](../reference/knowledge-base/index.md) by topic, the open questions |

## Related

- [Find it fast](find-it-fast.md) — from a question or a situation to the page that answers it
- [Conventions](conventions.md) — the evidence labels and the impact classes
