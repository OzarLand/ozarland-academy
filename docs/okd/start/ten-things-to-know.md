---
title: "Ten things to know before changing the lab"
description: "Ten things to know before changing OpenStack on OKD, each with the page that gives the evidence."
tags: [openstackcontrolplane, hash, dataplane, openstackversion, rabbitmq, okd, backup, risk]
remember:
  - "Change <code>OpenStackControlPlane</code>, nothing below it: the operators write back what they own. <span class=\"ev ev-code\">CODE</span>"
  - "A change rolls only the services whose rendered inputs changed; <code>osp-secret</code> and the Memcached server list fan out. <span class=\"ev ev-code\">CODE</span>"
  - "Nothing reaches a compute node without a new <code>OpenStackDataPlaneDeployment</code>, and a limited run turns the NodeSet <code>True</code>. <span class=\"ev ev-code\">CODE</span>"
  - "A reboot of <code>okd-0</code> stops every OpenStack API for about six minutes; instances keep running. <span class=\"ev ev-lab\">LAB</span>"
quiz:
  - q: "You edit the <code>keystone</code> Deployment to add an environment variable. What happens?"
    options: ["It stays until the next change of the control plane", "The keystone operator writes its own pod template back"]
    answer: 1
    explain: "The operator owns the Deployment and reconciles it <span class=\"ev ev-code\">CODE</span>; change the section of <code>OpenStackControlPlane</code> instead."
    see: "1-change-the-top-resource-only"
  - q: "You approved a newer operator bundle. Are the service images newer?"
    options: ["Yes", "No: they change when <code>targetVersion</code> of <code>OpenStackVersion</code> is set"]
    answer: 1
    explain: "Operator upgrade and service update are two steps <span class=\"ev ev-code\">CODE</span>."
    see: "5-versions-move-in-two-steps"
---

# Ten things to know before changing the lab

Ten points to keep in mind before you change OpenStack on OKD, most of them with the page that gives the evidence.

> [!NOTE]
> **Key answers**
>
> - **Where and what:** change the top resource only (1); a change rolls only what it feeds (2); some inputs feed
>   everyone (3).
> - **When:** the compute nodes wait for a run (4); versions move in two steps and the update waits for you (5).
> - **What it costs:** one node means one outage (6); some fields destroy (7); nothing has a downgrade (8).
> - **How to check:** `True` is not "it works" (9); not everything was tested (10).

## 1. Change the top resource only

Edit `OpenStackControlPlane`, `OpenStackVersion`, the NodeSet or a new deployment. Every object below them is an output
of an operator, which writes it back (`keystone-operator/internal/controller/keystoneapi_controller.go:408`) [CODE]
([Manual changes reverted](../troubleshooting/manual-changes-reverted.md)).

## 2. A change rolls only what it feeds

The service operator hashes its rendered inputs into the pod template; same hash, no rollout
(`keystone-operator/internal/keystone/deployment.go:84`, `lib-common/modules/common/deployment/deployment.go:59-68`)
[CODE] ([F1](../reference/findings.md#f1)).

## 3. Some inputs feed everyone

A key of `osp-secret`, the CA bundle and the Memcached server list are inputs of several services: a change rolls all
of them [CODE] ([What a field really touches §3](../risk/field-impact.md#3-shared-inputs)). A password changed in
`osp-secret` is not changed in Keystone ([R1](../risk/risk-register.md#r1)).

## 4. The compute nodes wait for a run

Nothing reaches a node without a new `OpenStackDataPlaneDeployment`, and a run limited with `servicesOverride` turns the
NodeSet `True` [CODE] ([Data plane changes](../operations/dataplane-changes.md), [R9](../risk/risk-register.md#r9)).

## 5. Versions move in two steps

An operator upgrade publishes a newer version; `targetVersion` applies it, and the minor update stops twice for data
plane runs [CODE] ([Update OpenStack](../operations/update-openstack.md),
[Reconciliation flow §4](../concepts/reconciliation-flow.md#4-the-minor-update-sequence)).

## 6. One node is one outage

A reboot or a MachineConfig roll of `okd-0` stops every OpenStack API for about six to seven minutes, and the OVN agents
of the compute nodes may need a restart after [LAB: 2026-11-12]. Never drain the single node
([OKD node maintenance](../operations/okd-node-maintenance.md), [R13](../risk/risk-register.md#r13),
[R14](../risk/risk-register.md#r14)).

## 7. Some fields destroy

`enabled: false` deletes the service resource; a RabbitMQ version step or a move to Quorum queues wipes the broker
[CODE] ([R6](../risk/risk-register.md#r6), [R7](../risk/risk-register.md#r7)).

## 8. Nothing has a downgrade

No axis has a supported downgrade: OKD, the operators, the service images. Save the state first
([Rollback limitations](../risk/rollback-limitations.md), [Backup and restore](../operations/backup-and-restore.md)).

## 9. `True` is not "it works"

Conditions say that what was asked is done, not that the API answers: finish every change with a call to the API. After
a password change every condition was `True` while the API answered 503 [LAB: 2026-11-11]
([Inspect service status](../operations/inspect-service-status.md)).

## 10. Not everything was tested

The lab ran one deployment, one OKD node, one compute node (three for a few hours). An operator upgrade, an OKD upgrade,
a real drain and a snapshot rollback were not run [NOT AVAILABLE]
([What is not known](../troubleshooting/what-is-not-known.md),
[Versions and validation status](../reference/versions-and-validation.md)).

## Related

- [Find it fast](find-it-fast.md) — from a question to the page that answers it
- [Risk register](../risk/risk-register.md) — the rated risks
- [Technical findings](../reference/findings.md) — the evidence behind most points
