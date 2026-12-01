---
title: "Risk and impact"
description: "Entry to the risk pages of OpenStack on OKD: the rated risks, what a field really touches, why a small change is large, and the rollback limits."
tags: [risk, impact, rollback, openstackcontrolplane]
---

# Risk and impact

Potentially dangerous operations on OpenStack deployed by the operators on OKD, what a field of the control plane
really touches, why a small change can create a large workload, and what cannot be undone. Ratings are relative to the
single-node lab with running instances.

## Start from

- **By operation:** the [Operations](../operations/index.md) catalogue has one row per operation page, with its impact
  classes.
- **By field:** [What a field really touches](field-impact.md) goes from a section of `OpenStackControlPlane` to the
  pods that roll and the data plane run it needs.
- **By component:** [Components](../components/index.md) has one page per component, with its known limits.
- **By severity:** the [matrix of the risk register](risk-register.md#matrix) gives the likelihood and the severity of
  each risk.

## Pages

| Page | What it holds |
|---|---|
| [Risk register](risk-register.md) | 24 rated risks, R1 to R24, each with what actually happens, its blast radius, instance and API impact, likelihood, severity, precautions and evidence |
| [What a field really touches](field-impact.md) | The chain from a field to a pod, section by section, the shared inputs, and what needs a data plane run |
| [Why a small change creates a large workload](small-change-large-workload.md) | Six small changes, why each is large, and the work every change pays |
| [Rollback limitations](rollback-limitations.md) | What can and cannot be undone, and how to prepare the way back |

## Related

- [Pre-execution checklist](../operations/pre-execution-checklist.md) — what to check before a change
- [Predict a change](../operations/predict-a-change.md) — see what a change triggers before saving it
- [Conventions](../start/conventions.md#operation-impact-classes) — the impact classes, among them `critical`
- [Risk and impact (Kolla-Ansible 2026.1)](../../day2/2026.1/risk/) — the same pages for Kolla-Ansible
