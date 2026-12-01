---
title: "Find it fast"
description: "Typical operator questions about OpenStack on OKD, each with the section that answers it and how the answer is labelled there, plus situations."
tags: [questions, situations, operations, risk, unknowns]
---

# Find it fast

Typical operator questions and the section that answers them. The last column says how the answer is labelled there.
To look something up by service or by term, use the [Components](../components/index.md) pages and the
[Glossary](../reference/glossary.md). Everything marked [NOT AVAILABLE] is in
[What is not known](../troubleshooting/what-is-not-known.md).

> [!NOTE]
> **Key answers**
>
> - **By question:** the [question table](#by-question), grouped by topic.
> - **By situation:** an incident, a change to prepare, an update, a node to reboot
>   ([Start from a situation](#start-from-a-situation)).

## By question

| Topic | Question | Go to | Evidence there |
|---|---|---|---|
| Changes | Where do I change an OpenStack option? | [Reconfigure a service](../operations/reconfigure-a-service.md) | [CODE], [LAB] |
| Changes | What will a change roll before I save it? | [Predict a change](../operations/predict-a-change.md), [What a field really touches](../risk/field-impact.md) | [CODE] |
| Changes | Why did my manual edit disappear? | [Manual changes reverted](../troubleshooting/manual-changes-reverted.md) | [CODE], [LAB] |
| Changes | Why did so many services roll after one change? | [Why a small change creates a large workload](../risk/small-change-large-workload.md) | [CODE], [LAB] |
| Changes | How do I translate a Kolla-Ansible habit? | [From Kolla-Ansible to operators](../concepts/from-kolla-to-operators.md) | [CODE] |
| Status | Is the platform healthy? Where do I stop looking? | [Inspect service status](../operations/inspect-service-status.md) | [LAB] |
| Status | Why is a resource still `False`? | [Reconciliation not progressing](../troubleshooting/reconciliation-not-progressing.md), [Reconciliation flow](../concepts/reconciliation-flow.md) | [CODE], [LAB] |
| Restarts | How do I restart a service, and what does a restart cost? | [Restart a service](../operations/restart-a-service.md) | [LAB] |
| Data plane | Why did my change not reach the compute node? | [Data plane changes](../operations/dataplane-changes.md), [R9](../risk/risk-register.md#r9) | [CODE], [LAB] |
| Data plane | Can I trust `True` on the NodeSet? | [Control plane and data plane](../concepts/control-plane-and-data-plane.md#detecting-undeployed-changes) | [CODE] |
| Data plane | How do I add or remove a compute node? | [Data plane](../components/dataplane.md#removing-a-node-scale-in), [Data plane scale-out and migration](../reference/knowledge-base/dataplane-scale-out-and-migration.md) | [CODE], [LAB] |
| Versions | Does an operator upgrade update OpenStack? | [The four version axes](../operations/index.md#the-four-version-axes) | [CODE] |
| Versions | Why does the update wait with nothing failing? | [Reconciliation flow §4](../concepts/reconciliation-flow.md#4-the-minor-update-sequence), [Failed update](../troubleshooting/failed-update.md) | [CODE], [LAB] |
| Versions | Can I go back? | [Rollback limitations](../risk/rollback-limitations.md) | [CODE], [LAB], [NOT AVAILABLE] |
| Data | What do I back up, and in which order do I restore? | [Backup and restore](../operations/backup-and-restore.md) | [CODE], [LAB] |
| Data | Which fields can wipe data? | [R6](../risk/risk-register.md#r6), [R7](../risk/risk-register.md#r7) | [CODE] |
| Passwords | How do I rotate a service password? | [Passwords and secrets](../operations/passwords-and-secrets.md), [R1](../risk/risk-register.md#r1) | [CODE], [LAB] |
| Platform | What does a reboot of the OKD node do to OpenStack? | [OKD node maintenance](../operations/okd-node-maintenance.md) | [LAB] |
| Platform | Why does `oc adm upgrade` say "No updates available"? | [OKD platform](../components/okd-platform.md#known-limits-and-open-points) | [LAB] |
| Components | What is a service made of, and where do I change it? | [Components](../components/index.md), [Service lifecycle reference](../concepts/service-lifecycle-reference.md) | [CODE] |
| Commands | Where is the one-liner I need? | [Command quick lookup](../operations/command-quick-lookup.md) | [LAB] |
| Evidence | Was this really tested? | [Versions and validation status](../reference/versions-and-validation.md#validation-status), the lab evidence line of the page | [LAB] |
| Evidence | What is known to be broken? | [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md) | [CODE], [LAB] |
| Evidence | What could the study not establish? | [What is not known](../troubleshooting/what-is-not-known.md), [Open questions](../troubleshooting/open-questions.md) | [NOT AVAILABLE] |

## Start from a situation

| Situation | Open first | Then |
|---|---|---|
| An API fails and you do not know where | [Troubleshooting: triage](../troubleshooting/index.md#triage-which-layer-is-broken) | The runbook the triage names |
| Instances get no network or metadata after a restart | [Node and OKD](../troubleshooting/node-and-okd.md) | [R13](../risk/risk-register.md#r13), [R20](../risk/risk-register.md#r20) |
| You must change an option this afternoon | [Pre-execution checklist](../operations/pre-execution-checklist.md) | [Predict a change](../operations/predict-a-change.md), [Reconfigure a service](../operations/reconfigure-a-service.md) |
| A newer version of the services is available | [Update OpenStack](../operations/update-openstack.md) | [Backup and restore](../operations/backup-and-restore.md), [R7](../risk/risk-register.md#r7), [R11](../risk/risk-register.md#r11) |
| The OKD node must be rebooted or patched | [OKD node maintenance](../operations/okd-node-maintenance.md) | [R13](../risk/risk-register.md#r13), [R14](../risk/risk-register.md#r14) |
| A data plane run failed | [Data plane runbook](../troubleshooting/dataplane.md) | [R10](../risk/risk-register.md#r10), [R19](../risk/risk-register.md#r19) |
| You restored a database | [Backup and restore](../operations/backup-and-restore.md) | [R16](../risk/risk-register.md#r16) |

## Related

- [Learning journey](learning-journey.md) — the path through the study in order
- [Ten things to know before changing the lab](ten-things-to-know.md) — the essentials
