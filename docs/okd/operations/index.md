---
title: "Operations"
description: "Catalogue of the Day-2 operation pages of OpenStack on OKD, with their commands, impact classes and lab timings, and the rule they share."
tags: [operations, openstackcontrolplane, openstackversion, olm, dataplane, backup, okd]
---

# Operations

What the operator model does when you change a live platform: the daily work of an OpenStack operator (status, logs,
restart, reconfigure, enable, scale, passwords, data plane runs) and the lifecycle (service update, operator upgrade,
backup and restore, node maintenance, OKD upgrade). Each page was run on the lab, and says on which day and what was
not run.

<img src="../assets/images/S6-operations.webp" width="1536" height="1024" loading="lazy" alt="Kest pulls the brass lever on its stand while LUMO watches; the gears of the mechanism stay behind a rope barrier.">

> [!NOTE]
> **Key answers**
>
> - **One rule:** change the `OpenStackControlPlane` resource, nothing below it; the objects under it are outputs of
>   an operator ([The one rule](#the-one-rule)).
> - **No reconfigure command:** saving the resource is the trigger, and the result arrives seconds to minutes later,
>   in conditions ([Reconfigure a service](reconfigure-a-service.md)). Before saving, see what the field will trigger
>   ([Predict a change](predict-a-change.md)).
> - **Compute nodes change only on a run:** a new `OpenStackDataPlaneDeployment`
>   ([Data plane changes](dataplane-changes.md)) [CODE].
> - **`True` is not "the API answers":** finish every change with a call to the API
>   ([Inspect service status](inspect-service-status.md)).
> - **Four version axes:** OKD, the operators, the service images, the compute node packages. Upgrading the operators
>   does not update OpenStack: `targetVersion` does ([The four version axes](#the-four-version-axes)) [CODE].
> - **Single node:** any reboot of the OKD node stops every OpenStack API for about six minutes; instances keep
>   running [LAB: 2026-11-11] ([OKD node maintenance](okd-node-maintenance.md)).
> - **No downgrade on any axis:** save the state first ([Backup and restore](backup-and-restore.md)).

## Operations catalogue

One row per operation page, in the order of the navigation. The impact classes are defined in
[Operation impact classes](../start/conventions.md#operation-impact-classes); the durations are those of the example of
each page on the lab, and the risks are those of the [Risk register](../risk/risk-register.md).

| Operation | Commands covered | Impact | Measured on the lab | Risks |
|---|---|---|---|---|
| [Inspect service status](inspect-service-status.md) | `oc get openstackcontrolplane`<br>`oc get pods`<br>`oc rsh openstackclient openstack endpoint list` | `read-only` | Read-only | [R20](../risk/risk-register.md#r20) |
| [Logs](logs.md) | `oc logs <pod> [-c <container>] [--previous]`<br>`oc -n openstack-operators logs deployment/<operator>-controller-manager`<br>`oc adm must-gather` | `read-only` | A must-gather collection takes about 2 min 30 s | [R24](../risk/risk-register.md#r24) |
| [Restart a service](restart-a-service.md) | `oc delete pod -l service=<name>` | `recreates-containers` | 20 to 60 s per pod | [R8](../risk/risk-register.md#r8), [R24](../risk/risk-register.md#r24) |
| [Reconfigure a service](reconfigure-a-service.md) | `oc patch openstackcontrolplane openstack --type=merge` on `customServiceConfig` | `restarts-on-drift` | About 35 s (Keystone) | [R2](../risk/risk-register.md#r2), [R3](../risk/risk-register.md#r3), [R4](../risk/risk-register.md#r4), [R5](../risk/risk-register.md#r5) |
| [Enable a service](enable-a-service.md) | `oc patch openstackcontrolplane openstack` on `spec.<service>.enabled` | `restarts-on-drift` | About 50 s to enable, 30 s to disable | [R6](../risk/risk-register.md#r6) |
| [Scale a service](scale-a-service.md) | `oc patch openstackcontrolplane openstack` on `replicas` | `recreates-containers` | About 30 s up, 3 s down | [R8](../risk/risk-register.md#r8) |
| [Passwords and secrets](passwords-and-secrets.md) | `oc get secret osp-secret`<br>`oc patch secret osp-secret` | `restarts-on-drift` | About 25 s of rollout (Placement) | [R1](../risk/risk-register.md#r1) |
| [Data plane changes](dataplane-changes.md) | `oc patch openstackdataplanenodeset`<br>`oc apply` of an `OpenStackDataPlaneDeployment` with `servicesOverride` | `writes-config`, `recreates-containers` | 2 min 30 s (`nova` only) to about 14 min (full run) | [R9](../risk/risk-register.md#r9), [R10](../risk/risk-register.md#r10), [R22](../risk/risk-register.md#r22) |
| [Pre-execution checklist](pre-execution-checklist.md) | `oc patch … --dry-run=server -o yaml`<br>`oc adm top node` | `read-only` | Read-only checks before and after | all |
| [Predict a change](predict-a-change.md) | `oc patch … --dry-run=server`<br>`oc get <service resource> -o yaml` | `read-only` | Read-only | [R6](../risk/risk-register.md#r6), [R7](../risk/risk-register.md#r7), [R23](../risk/risk-register.md#r23) |
| [Update OpenStack](update-openstack.md) | `oc patch openstackversion openstack` on `targetVersion` or `customContainerImages`<br>data plane deployments with `update` | `recreates-containers`, `maintenance-window` | About 10 min (both planes); about 1 min for one image | [R7](../risk/risk-register.md#r7), [R11](../risk/risk-register.md#r11) |
| [Upgrade the operators](upgrade-the-operators.md) | `oc -n openstack-operators patch catalogsource`<br>`oc -n openstack-operators patch installplan … approved=true` | `restarts-on-drift`, `maintenance-window` | Not run: no newer bundle offered | [R12](../risk/risk-register.md#r12) |
| [Backup and restore](backup-and-restore.md) | `GaleraBackup`, `GaleraRestore`<br>etcd backup<br>export of resources and Secrets | `recovery` | 15 s per database backup; 7 to 25 s per restore | [R16](../risk/risk-register.md#r16), [R17](../risk/risk-register.md#r17) |
| [OKD node maintenance](okd-node-maintenance.md) | node reboot and shutdown<br>`MachineConfig`<br>`oc adm certificate approve` | `recreates-containers`, `maintenance-window`, `critical` | About 6 min per reboot | [R13](../risk/risk-register.md#r13), [R14](../risk/risk-register.md#r14), [R15](../risk/risk-register.md#r15) |
| [OKD upgrade](okd-upgrade.md) | `oc adm upgrade` | `recreates-containers`, `maintenance-window` | Not run | [R13](../risk/risk-register.md#r13) |
| [Command quick lookup](command-quick-lookup.md) | One-liners by topic, from the knowledge base | – | Run on 2026-11-12 | – |

A failed or stalled update is a troubleshooting case: [Failed update](../docs/lifecycle/03-failed-upgrade.md). What a
change cannot undo: [Rollback limitations](../risk/rollback-limitations.md).

## The one rule

**Change the `OpenStackControlPlane` resource, nothing below it.** Deployments,
StatefulSets, ConfigMaps, Secrets with generated configuration and the
per-service custom resources (`KeystoneAPI`, `NovaAPI`, ...) are all outputs
of an operator. Editing them by hand is either reverted within a second or,
worse, silently kept until the next reconciliation overwrites it. See
[manual changes reverted](../docs/troubleshooting/manual-changes-reverted.md).

It is the same discipline as never editing `/etc/kolla/<service>/` on a
controller: the files are generated, the source of truth is elsewhere.

## The four version axes

| Axis | What it versions | Who changes it | How you trigger it | Where you read it |
|---|---|---|---|---|
| 1. OKD | Kubernetes, the node OS (CentOS Stream CoreOS), cluster operators | Cluster Version Operator | `oc adm upgrade` | `oc get clusterversion` |
| 2. OpenStack operators | The controllers (openstack-operator and the service operators), their CRDs and webhooks | OLM (Operator Lifecycle Manager) | New catalog content, then approving an InstallPlan | `oc -n openstack-operators get csv` |
| 3. OpenStack services | The service container images (Keystone, Nova, Galera, OVN, ...) on the control plane and on compute nodes | openstack-operator, through the `OpenStackVersion` resource | Setting `spec.targetVersion` | `oc -n openstack get openstackversion` |
| 4. Data plane host | Packages and OS of the compute nodes (CentOS Stream) | Ansible jobs started by a data plane deployment | An `OpenStackDataPlaneDeployment` with the update services | The node itself (`rpm`, `podman ps`) |

Key consequences:

- **Upgrading the operators does not upgrade OpenStack.** A new operator
  bundle only *publishes* a newer set of service images as
  `status.availableVersion`. Service containers keep running the old images
  until you set `spec.targetVersion`
  ([Update OpenStack](update-openstack.md),
  [Upgrade the operators](upgrade-the-operators.md)).
- **Upgrading OKD does not upgrade the operators or OpenStack**, but it
  restarts everything, because the single node reboots
  ([OKD node maintenance](okd-node-maintenance.md)).
- **The control plane does not update compute nodes by itself.** The data
  plane only changes when you create a deployment
  ([Update OpenStack](update-openstack.md)).

### How the axes depend on each other

Each axis constrains the one below it; read the arrows as "comes before".

```mermaid
flowchart TD
    A["OKD / Kubernetes version"]
    B["Operator bundle<br/>(CSV minKubeVersion, API usage)"]
    C["availableVersion<br/>(a set of service image references)"]
    D["Control plane pods"]
    E["Data plane containers and packages"]
    A -- "must be supported by" --> B
    B -- "publishes" --> C
    C -- "targetVersion applies it to" --> D
    D -- "then, by explicit deployments" --> E
```

Ordering rules that follow from this:

1. Before an OKD upgrade, check that the installed operator bundle supports
   the target Kubernetes version ([OKD upgrade](okd-upgrade.md)).
2. Upgrade operators before services: a service update is only possible to a
   version the running operator knows about.
3. Within a service update, OVN on the control plane goes first, then OVN on
   the data plane, then the rest of the control plane, then the rest of the
   data plane. The operator enforces the control plane part of this order
   and waits for you between the stages. (On the lab the first stage is
   empty: see [Update OpenStack](update-openstack.md).)
4. Change one axis at a time and let the platform return to `Ready` before
   touching the next one.

### From Kolla-Ansible

| Kolla-Ansible | Operator-managed lab | Notes |
|---|---|---|
| Edit `globals.yml` / config overrides, `kolla-ansible reconfigure` | Edit the `OpenStackControlPlane` CR; reconciliation applies it | No command to run; see [operations](index.md) |
| Bump `openstack_release`, `kolla-ansible pull` + `upgrade` | Operator upgrade (new images become *available*), then `targetVersion` (images are *applied*) | Two separate decisions |
| `kolla-ansible upgrade --limit compute01` | `OpenStackDataPlaneDeployment` with `servicesOverride` and optionally `ansibleLimit` | Each run is a new resource |
| Upgrade the deployment tool itself (`pip install kolla-ansible==...`) | Operator upgrade through OLM | The "tool" runs permanently inside the cluster |
| Host OS upgrade of controllers | OKD upgrade (node OS is part of the OKD release) | Not managed with a package manager |
| Host OS/package update of computes | Data plane deployment with the `update` service | |
| `mariabackup` via `kolla-ansible mariadb_backup` | `GaleraBackup` / `GaleraRestore` resources | [Backup and restore](backup-and-restore.md) |
| Roll back by redeploying the previous tag | No supported downgrade on any axis | [Rollback limitations](../risk/rollback-limitations.md) |

## Measured durations

How long each operation takes, as measured on the lab (one OKD node, one
compute node):

| Operation | Page | Duration | Effect seen from outside |
|---|---|---|---|
| Override of one image (Keystone) | [Update OpenStack](update-openstack.md) | about 1 min | Service resource not `Ready` meanwhile; rolling replacement |
| Staged minor update, both planes | [Update OpenStack](update-openstack.md) | about 10 min | Every service restarted once; compute packages updated |
| Database backup job (`GaleraBackup`) | [Backup and restore](backup-and-restore.md) | 15 s per instance | None |
| etcd backup | [Backup and restore](backup-and-restore.md) | a few seconds | None |
| Database restore (`GaleraRestore` script) | [Backup and restore](backup-and-restore.md) | 7 s (cell), 25 s (main) | No failed API request on the idle lab |
| etcd restore | [Backup and restore](backup-and-restore.md) | etcd unavailable 9 min, then 5 min more | Keystone and a running instance not interrupted |
| Planned reboot of the OKD node | [OKD node maintenance](okd-node-maintenance.md) | about 6 min | All OpenStack APIs down |
| MachineConfig change (one roll) | [OKD node maintenance](okd-node-maintenance.md) | about 7 min until the pool is `Updated` | All OpenStack APIs down |
| Graceful shutdown, volume snapshots, restart | [Backup and restore](backup-and-restore.md), [OKD node maintenance](okd-node-maintenance.md) | about 10 min | All OpenStack APIs down |

## Assumed deployment and conventions

Every page assumes the lab as deployed by the [Installation](../docs/installation/index.md): one OKD node `okd-0`, one
compute node, the services of [Components](../components/index.md), and a shell on the bastion with the kubeconfig of
the lab. Commands target the `openstack` namespace unless they say otherwise; set it once (this changes only your local
client context):

```bash
oc project openstack
```

Every command block carries a label, **[READ-ONLY]**, **[CHANGE]** or **[DESTRUCTIVE]**, defined in
[Command labels](../start/conventions.md#command-labels). Most pages follow seven numbered sections: initial symptoms
(usually a need), read-only investigation, expected observations, root cause (the mechanism that makes the procedure
work), resolution, verification, risks and precautions.

## Daily toolkit

**[READ-ONLY]**

```bash
# The whole control plane in one line, then its per-service conditions.
oc get openstackcontrolplane            # short names: oscp, osctlplane
oc get oscp openstack -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.message}{"\n"}{end}'

# Everything that runs.
oc get pods
oc get pods -o wide --sort-by=.status.startTime
oc get deployments,statefulsets,jobs,cronjobs

# One object in detail: spec, status, and the events at the bottom.
oc describe pod <pod>

# What happened recently in the namespace, oldest first.
oc get events --sort-by=.lastTimestamp

# Logs (see the Logs page).
oc logs <pod> [-c <container>] [--previous] [-f]

# The OpenStack CLI, already authenticated as admin.
oc rsh openstackclient openstack endpoint list
oc rsh openstackclient                      # interactive shell

# Data plane.
oc get openstackdataplanenodeset            # short name: osdpns
oc get openstackdataplanedeployment         # short name: osdpd
```

### Which resource and which operator own this pod?

Kubernetes records ownership in `metadata.ownerReferences`. Walk it upwards:

**[READ-ONLY]**

```bash
pod=keystone-xxxxxxxxxx-yyyyy   # any pod name

# 1. Pod -> ReplicaSet, StatefulSet, DaemonSet or Job
oc get pod "${pod}" -o jsonpath='{range .metadata.ownerReferences[*]}{.kind}/{.name}{"\n"}{end}'

# 2. Repeat on the owner until the kind is an OpenStack one
oc get replicaset <name> -o jsonpath='{range .metadata.ownerReferences[*]}{.kind}/{.name}{"\n"}{end}'
oc get deployment keystone -o jsonpath='{range .metadata.ownerReferences[*]}{.apiVersion} {.kind}/{.name}{"\n"}{end}'
```

On the lab the three commands print, in order:

```text
ReplicaSet/keystone-7b45c49ccb
Deployment/keystone
keystone.openstack.org/v1beta1 KeystoneAPI/keystone
```

The API group of the last hop (`keystone.openstack.org`) names the operator:
its controller runs in the `openstack-operators` namespace as the Deployment
`keystone-operator-controller-manager`.

**[READ-ONLY]**

```bash
oc -n openstack-operators get deployments
oc -n openstack-operators get deployments | grep -i keystone
oc -n openstack-operators get pods -l openstack.org/operator-name=keystone
```

There is one `<service>-operator-controller-manager` Deployment per service
operator (22 Deployments in total, including the operators of services the
lab does not enable). Two groups have no Deployment of their own:
`placement.openstack.org` is served by the nova operator, and
`rabbitmq.openstack.org`, `memcached.openstack.org` and
`network.openstack.org` by the infra operator.

The `KeystoneAPI/keystone` resource is itself owned by
`OpenStackControlPlane/openstack`, which is the object you edit.

Shortcut: most service pods carry a `service=<name>` label. The values on
the lab are `keystone`, `placement`, `glance`, `neutron`, `nova-api`,
`nova-scheduler`, `nova-conductor`, `nova-metadata`, `nova-novncproxy`,
`openstack-galera`, `openstack-cell1-galera`, `memcached`, `dnsmasq`,
`ovn-northd`, `ovsdbserver-nb`, `ovsdbserver-sb` and `openstackclient`.
The RabbitMQ pods are the exception: they have no `service` label and are
selected with `app.kubernetes.io/name`.

**[READ-ONLY]**

```bash
oc get pods -L service
oc get pods -l service=keystone
oc get pods -l app.kubernetes.io/name=rabbitmq
oc get pods -l app=galera
```

## Related

- [Reconciliation flow](../concepts/reconciliation-flow.md) — what the operators do after you save a resource
- [Components](../components/index.md) — the service card of each component
- [Troubleshooting](../docs/troubleshooting/index.md) — when something is broken rather than to be changed
