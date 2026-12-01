---
template: home.html
title: "OpenStack on OKD"
description: "Study of OpenStack run by Kubernetes operators on OKD: one pinned 18-stable build, read in the operator sources and run on a reproducible lab."
tags: [operators, okd, reconciliation, risk, evidence, unknowns]
---

# OpenStack on OKD

<img src="assets/images/S6-opening.webp" width="1536" height="1024" alt="LUMO and Kest, a bearded keeper in a navy coat resting a hand on a brass lever, stand at the gate of a seaside citadel where brass arms move identical crates along rails.">

## Start from what you need

<div class="grid cards" markdown>

- **[I am about to change the cloud](operations/index.md)**

    ---

    Operations: one page per day-2 operation, with its commands, its impact classes, what was measured on the lab and
    the risks it names.

- **[Something is stuck or failed](troubleshooting/index.md)**

    ---

    Troubleshooting: runbooks by symptom, the known bugs and limitations, the open questions, and what is not known.

- **[I need the facts about one component](components/index.md)**

    ---

    Components: one page per operator and service, from `openstack-operator` and Galera to the data plane and the OKD
    platform.

- **[I need to judge the risk of a change](risk/index.md)**

    ---

    Risk and impact: the 24 rated risks, what a field of `OpenStackControlPlane` really touches, and why a small change
    creates a large workload.

- **[I want to understand the operator model](concepts/index.md)**

    ---

    Concepts: from Kolla-Ansible to operators, the Kubernetes building blocks, reconciliation, configuration and data,
    the control plane and the data plane.

- **[I want to build the lab](installation/index.md)**

    ---

    Installation: the architecture, the prerequisites and seven explained steps from an empty project to an instance
    booted on a compute node.

- **[I need the detailed evidence](reference/index.md)**

    ---

    Reference: findings, glossary, generated inventory, knowledge base, versions and validation, and the method and
    limits of the study.

</div>

Operator situations, from a change that does not apply to a failed data plane run, are mapped to the pages to open
first in [Start from a situation](start/find-it-fast.md#start-from-a-situation).

> [!NOTE]
> The lab lives in `docs/okd/` of ozarland-academy, with its scripts, manifests and Terraform. Clone the repository and
> run every command of these pages from that folder:
> `git clone https://github.com/OzarLand/ozarland-academy && cd ozarland-academy/docs/okd`.

## What changes when you come from Kolla-Ansible

Each point gives the section that holds the evidence.

- **You edit one resource, the operators do the rest.** A section of `OpenStackControlPlane` becomes a service
  resource, and only the services whose rendered inputs changed roll ([F1](reference/findings.md#f1),
  [What a field really touches](risk/field-impact.md)).
- **A manual edit does not last.** The operators reconcile the desired state, so a ConfigMap edited by hand is
  reverted ([Manual changes reverted](troubleshooting/manual-changes-reverted.md)).
- **Shared inputs fan out.** A key of `osp-secret` or the Memcached server list rolls every service that reads it
  ([F2](reference/findings.md#f2), [Why a small change creates a large workload](risk/small-change-large-workload.md)).
- **The compute nodes wait for a run.** Nova, Neutron and OVN changes reach the nodes only through a new
  `OpenStackDataPlaneDeployment` ([F5](reference/findings.md#f5), [Data plane changes](operations/dataplane-changes.md)).
- **Versions move in two steps, and nothing has a downgrade.** An operator upgrade and a service update are separate,
  and "redeploy the previous tag" has no equivalent for three of the four version axes ([F3](reference/findings.md#f3),
  [Rollback limitations](risk/rollback-limitations.md)).
- **One node, one replica.** On the lab every restart is an outage of that service, 20 to 60 seconds
  ([Restart a service](operations/restart-a-service.md)); nothing here measures several replicas under load
  ([What is not known](troubleshooting/what-is-not-known.md#4-replicas-and-high-availability)).

## Frequently used procedures

The operation pages that [Find it fast](start/find-it-fast.md) and [Ten things to know before changing the
lab](start/ten-things-to-know.md) point to most often:

- [Reconfigure a service](operations/reconfigure-a-service.md) — change a section of `OpenStackControlPlane` and
  follow the roll
- [Restart a service](operations/restart-a-service.md) — what a restart means when the operators own the pods
- [Passwords and secrets](operations/passwords-and-secrets.md) — the two steps of a password rotation
- [Data plane changes](operations/dataplane-changes.md) — a new deployment, limited with `servicesOverride`
- [Update OpenStack](operations/update-openstack.md) — the staged minor update of both planes
- [Backup and restore](operations/backup-and-restore.md) — resources, Galera, etcd and volume snapshots

Every operation page is in the [Operations catalogue](operations/index.md), and the [Command quick
lookup](operations/command-quick-lookup.md) has one row per command.

## Before any change

- [Pre-execution checklist](operations/pre-execution-checklist.md) — the checks to make before every change
- [Predict a change](operations/predict-a-change.md) — the commands that show what a change would roll before you save
  it
- [Ten things to know before changing the lab](start/ten-things-to-know.md) — ten points, each with the section that
  gives the evidence

## Recently updated

<div data-portal-recent="8" markdown>

Every change is in the
[commit history of the repository](https://github.com/OzarLand/ozarland-academy/commits/main/docs/okd).

</div>

## How to read this portal

<img src="assets/images/S6-lumo-pose.webp" width="280" height="280" loading="lazy" alt="LUMO in a navy cape holds a book and a full-size brass lantern, with a small brass key hanging from the belt.">

Every statement carries one of three evidence labels, defined in [Evidence labels](start/conventions.md#evidence-labels):

- [CODE] shown by the pinned operator sources, with a `path:line` citation nearby.
- [LAB] seen on the lab between 2026-11-11 and 2026-11-14, often with its date.
- [NOT AVAILABLE] neither the sources nor the lab establish it; these points are listed in [What is not
  known](troubleshooting/what-is-not-known.md).

An operation page shows its impact classes under its title. A class says that at least one command of the page has that
impact, not that all do. The classes are defined in [Operation impact classes](start/conventions.md#operation-impact-classes).

[Find it fast](start/find-it-fast.md) lists typical operator questions and the section that answers each one, and the
[Learning journey](start/learning-journey.md) gives reading paths. There are more ways into the study: by service
([Components](components/index.md)), by term ([Glossary](reference/glossary.md)) and by what is not known ([What is not
known](troubleshooting/what-is-not-known.md)). This page adds no finding of its own: every entry restates what the
linked section says, and the linked section is the reference.

## Architecture at a glance

```mermaid
flowchart TB
    ws["workstation<br/>Terraform, cloud credentials"] -- ssh --> bastion["bastion<br/>DNS, oc client, jump host"]
    bastion -- "oc / ssh" --> okd
    subgraph okd["OKD node: single-node cluster, 16 vCPU / 32 GB"]
        direction TB
        ops["OpenStack operators"] -- reconcile --> cp["OpenStack control plane (pods)<br/>Keystone, Glance, Placement, Neutron/OVN, Nova<br/>Galera, RabbitMQ, Memcached"]
        plat["OKD platform, cert-manager, MetalLB"]
    end
    subgraph compute["compute node: CentOS Stream 9, 8 vCPU / 16 GB"]
        dp["nova-compute, libvirt, ovn-controller"]
    end
    ops -- "Ansible jobs over SSH (ctlplane)" --> dp
    dp -- "RabbitMQ, OVN southbound DB (internalapi)" --> cp
    dp -. "Geneve tunnels (tenant)" .- cp
```

Details, sizing rationale and the constraints of running a cloud inside a
cloud: [Architecture](installation/architecture.md).

## Scope

The study covers one build of the operators, pinned by digest, on one lab.

| Component | Version |
|---|---|
| OKD | `4.22.0-okd-scos.10` (Kubernetes 1.35) |
| OpenStack operators | branch `18-stable`, `openstack-operator.v0.8.0`, catalog pinned by digest |
| OpenStack services | 2023.1 "Antelope" images (`current-podified`) |
| Compute node OS | CentOS Stream 9 |

- **Sources at pinned commits.** The operators are read at the commits of [Conventions §
  Sources](start/conventions.md#sources); the OpenStack code of the services is not read.
- **One lab, one replica.** Every [LAB] statement comes from one deployment on one host cloud, with KVM and behind an
  HTTPS proxy, run from 2026-11-11 to 2026-11-14; no new run was made for this study.
- **Not run.** An operator upgrade through OLM, the OKD upgrade, a volume snapshot rollback and the QEMU path; these
  points are left for the community to confirm.

The versions, the validated digest and the status of each part of the lab are in [Versions and validation
status](reference/versions-and-validation.md); the other limits are in [Method and limits of the
study](reference/method-and-limits.md). The Kolla-Ansible studies of the Academy are on 2026.1 ([Day-2
study](../day2/)).

## Acknowledgements

The control plane, data plane and network manifests are derived from the
samples of the upstream
[openstack-operator](https://github.com/openstack-k8s-operators/openstack-operator)
and [install_yamls](https://github.com/openstack-k8s-operators/install_yamls)
projects (Apache License 2.0). Each derived file names its source.

## License

[Apache License 2.0](https://github.com/OzarLand/ozarland-academy/blob/main/LICENSE).
