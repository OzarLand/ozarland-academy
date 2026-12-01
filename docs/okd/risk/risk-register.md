---
title: "Risk register"
description: "24 potentially dangerous operations on OpenStack on OKD, with impact, likelihood, severity, precautions and evidence from the sources and the lab."
tags: [risk, osp-secret, customserviceconfig, rabbitmq, galera, ovn, dataplane, olm, okd, etcd, backup, certificates]
remember:
  - "Rated Critical: draining the single node (R14) and a full disk under etcd and the databases (R15)."
  - "<code>enabled: false</code> deletes the service resource and what it owns; the database stays (R6). <span class=\"ev ev-code\">CODE</span>"
  - "A RabbitMQ version step or a move from Mirrored to Quorum queues wipes the storage of the cluster (R7). <span class=\"ev ev-code\">CODE</span>"
  - "A NodeSet turns <code>True</code> after any finished deployment, even one limited to one service (R9). <span class=\"ev ev-code\">CODE</span>"
quiz:
  - q: "An update brings a new RabbitMQ minor version in <code>OpenStackVersion</code>. What happens to the queues of the cluster?"
    options: ["They are kept: RabbitMQ upgrades in place", "The storage of the cluster is wiped before it starts again"]
    answer: 1
    explain: "A major or minor version change makes the controller wipe the storage <span class=\"ev ev-code\">CODE</span> (R7)."
    see: "r7"
  - q: "You must apply a kernel argument on <code>okd-0</code>. Do you drain the node first?"
    options: ["Yes, as on any cluster", "No: there is nowhere for the pods to go, and Galera and RabbitMQ have no disruption budget with one replica"]
    answer: 1
    explain: "On one node a drain only stops the control plane; the MachineConfig roll reboots the node anyway (R13, R14)."
    see: "r14"
---

# Risk register

Potentially dangerous operations on OpenStack deployed by the operators on OKD, rated for the single-node lab with
running instances. Each risk says what actually happens, its blast radius, the impact on instances and on the APIs, a
likelihood, a severity, the precautions and the evidence.

> [!NOTE]
> **Key answers**
>
> - **Critical:** draining the single node ([R14](#r14)) and a full disk under etcd and the databases ([R15](#r15)).
> - **Data loss by a field:** a RabbitMQ version step or queue type move wipes its storage ([R7](#r7)) [CODE];
>   `enabled: false` deletes the service resource ([R6](#r6)) [CODE].
> - **Silent acceptance:** `customServiceConfig` is not validated ([R2](#r2)), a merge patch replaces the whole string
>   ([R3](#r3)), and a password change can leave every condition `True` with the API failing ([R1](#r1))
>   [LAB: 2026-11-11].
> - **Data plane blind spots:** nothing reaches the nodes without a deployment, a limited run satisfies the NodeSet
>   ([R9](#r9)), a failed run is final ([R10](#r10)), and two checks on the nodes pass when they should not
>   ([R19](#r19), [R20](#r20)) [CODE].
> - **Whole-platform outages:** a reboot or a MachineConfig roll of `okd-0` stops every OpenStack API, and the OVN
>   agents of the compute nodes may come back late ([R13](#r13)) [LAB: 2026-11-12].
> - **After a restore:** Neutron and the OVN Northbound database are out of step ([R16](#r16)) [LAB: 2026-11-12].

- **Likelihood** = how likely the operation is to cause the impact *when the triggering condition is present*.
- **Severity** = worst realistic outcome on the lab: one OKD node, one or two compute nodes.
- **Evidence** cites the pinned sources ([Conventions](../start/conventions.md#sources)) and the lab records. The
  ratings are the study's judgement. [NOT AVAILABLE] marks outcomes neither the sources nor the lab establish.

## Matrix

| # | Risk | Likelihood | Severity |
|---|---|---|---|
| [R1](#r1) | A key of `osp-secret` changed | Certain (services that read it) | High |
| [R2](#r2) | `customServiceConfig` with a wrong section or value | High | Medium |
| [R3](#r3) | `--type=merge` patch of `customServiceConfig` | Certain (when the string had content) | Medium |
| [R4](#r4) | Manual edit below `OpenStackControlPlane` | Certain | Low (reverted), Medium (believed applied) |
| [R5](#r5) | A test patch not written to the lab templates | High | Medium (drift) |
| [R6](#r6) | `enabled: false` on a section | Certain | High |
| [R7](#r7) | RabbitMQ version step or Mirrored to Quorum queues | Certain | High |
| [R8](#r8) | Restart or forced deletion of a single-replica Galera or RabbitMQ pod | Certain | High |
| [R9](#r9) | NodeSet or data plane input changed, no full deployment | High | Medium |
| [R10](#r10) | Failed data plane deployment | Medium | Medium |
| [R11](#r11) | Minor update of the services (`targetVersion`) | Certain | High |
| [R12](#r12) | Operator upgrade through OLM | Certain (on approval) | High |
| [R13](#r13) | Reboot or MachineConfig roll of `okd-0` | Certain | High |
| [R14](#r14) | Drain of the single node | Certain | Critical |
| [R15](#r15) | Full disk on `okd-0` | Low | Critical |
| [R16](#r16) | Database restore | Certain | High |
| [R17](#r17) | Galera backup scripts trusted as written | Certain (retention), Medium (errors) | Medium |
| [R18](#r18) | Scale-in of the data plane | Certain | Low |
| [R19](#r19) | Bootstrap packages fail on CentOS Stream | Medium | Medium |
| [R20](#r20) | Container health on the nodes taken as service health | High | Medium |
| [R21](#r21) | infra-operator without the `FRRConfiguration` definition | Certain | High |
| [R22](#r22) | Deletion of a running data plane deployment | Low | Medium |
| [R23](#r23) | Glance API layout change after creation | Certain | Medium |
| [R24](#r24) | Logs and Job pods deleted with the pod | Certain | Low |

<a id="r1"></a>

### R1 — A key of `osp-secret` changed

| | |
|---|---|
| **Operation / trigger** | A password or key changed in `osp-secret`, by hand or by a script |
| **What actually happens** | Every service whose inputs include the changed key gets a new input hash and rolls. The operator changes the Secret side only: the Keystone user keeps its old password unless it is changed in Keystone too. Every condition can say `True` while the API answers 503 |
| **Blast radius** | All services that read the key; for a shared key, all of them |
| **VM impact** | None from the control plane roll; [NOT AVAILABLE] for a key read on the compute nodes before the next data plane run |
| **API impact** | Rolling restarts; then authentication failures until both halves match |
| **Likelihood** | Certain (services that read the key) |
| **Severity** | High |
| **Precautions** | Change the Keystone user and the Secret to the same value; verify by calling the API, not by the conditions; do not rotate database passwords on the only lab |
| **Evidence** | `keystone-operator/internal/controller/keystoneapi_controller.go:934-936,979-980` [CODE]; [Passwords and secrets](../operations/passwords-and-secrets.md) [LAB: 2026-11-11] |

<a id="r2"></a>

### R2 — `customServiceConfig` with a wrong section or value

| | |
|---|---|
| **Operation / trigger** | An option added to `customServiceConfig` of a service |
| **What actually happens** | The string is passed to the service as it is. A wrong section is silently ignored; an unparsable value keeps the new pod from starting, and the old one keeps running while the rollout waits |
| **Blast radius** | One service |
| **VM impact** | None |
| **API impact** | None with an ignored option; a stalled rollout with a bad value |
| **Likelihood** | High |
| **Severity** | Medium |
| **Precautions** | Check the rendered file in the new pod; watch the rollout; keep the previous value at hand |
| **Evidence** | [Reconfigure a service](../operations/reconfigure-a-service.md) [LAB: 2026-11-11]; [Configuration, secrets and data](../concepts/configuration-secrets-and-data.md) |

<a id="r3"></a>

### R3 — `--type=merge` patch of `customServiceConfig`

| | |
|---|---|
| **Operation / trigger** | `oc patch openstackcontrolplane openstack --type=merge` on a `customServiceConfig` that already holds options |
| **What actually happens** | A merge patch replaces the whole string: the options already there (Glance and Neutron on the lab) are removed |
| **Blast radius** | One service |
| **VM impact** | [NOT AVAILABLE]: depends on the removed option; on the lab, the Neutron MTU options are in that string |
| **API impact** | The service rolls with the reduced configuration |
| **Likelihood** | Certain (when the string had content) |
| **Severity** | Medium |
| **Precautions** | Read the current string first and include it in the patch; preview with `--dry-run=server` |
| **Evidence** | [Reconfigure a service](../operations/reconfigure-a-service.md) [LAB: 2026-11-11]; `lab/deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl:155-169` [CODE] |

<a id="r4"></a>

### R4 — Manual edit below `OpenStackControlPlane`

| | |
|---|---|
| **Operation / trigger** | Editing a Deployment, a StatefulSet, a generated ConfigMap or Secret, or a service resource such as `KeystoneAPI` |
| **What actually happens** | The owning operator writes its version back at the next reconciliation, at once for a watched object |
| **Blast radius** | The edited object |
| **VM impact** | None |
| **API impact** | A roll back to the operator's version |
| **Likelihood** | Certain |
| **Severity** | Low when reverted at once; Medium when the change is believed to be applied |
| **Precautions** | Change the highest-level resource only |
| **Evidence** | `keystone-operator/internal/controller/keystoneapi_controller.go:408` [CODE]; [Manual changes reverted](../troubleshooting/manual-changes-reverted.md) |

<a id="r5"></a>

### R5 — A test patch not written to the lab templates

| | |
|---|---|
| **Operation / trigger** | A change made with `oc patch` and not in the repository templates, then a run of a lab script |
| **What actually happens** | The scripts apply the templates again and remove the patch; for the data plane the script re-applies the NodeSet before it starts a deployment |
| **Blast radius** | Every patched resource |
| **VM impact** | Depends on the patch |
| **API impact** | The services roll back to the template |
| **Likelihood** | High |
| **Severity** | Medium (drift) |
| **Precautions** | Put lasting changes in the templates; start a test deployment with `oc apply` rather than with the script |
| **Evidence** | `lab/scripts/bastion/06-openstack-controlplane.sh:74-75`, `lab/scripts/bastion/07-openstack-dataplane.sh:153-167` [CODE]; [Data plane changes](../operations/dataplane-changes.md) [LAB: 2026-11-11] |

<a id="r6"></a>

### R6 — `enabled: false` on a section

| | |
|---|---|
| **Operation / trigger** | `enabled: false` on a service section of `OpenStackControlPlane` |
| **What actually happens** | The control plane deletes the service resource and its conditions; the resource owns its Deployment, Jobs and Secrets, which go too. The database is not dropped. On the lab, two TLS Secrets of Horizon stayed behind |
| **Blast radius** | One service, and every service that calls it |
| **VM impact** | None for Horizon; [NOT AVAILABLE] for a service the instances depend on |
| **API impact** | The service is gone |
| **Likelihood** | Certain |
| **Severity** | High (Critical for Keystone, which every call needs) |
| **Precautions** | Preview with `--dry-run=server`; never on Keystone, Nova, Neutron, Placement, Glance or the infrastructure sections of a running cloud |
| **Evidence** | `openstack-operator/internal/openstack/keystone.go:32-39`, `mariadb-operator/internal/controller/mariadbdatabase_controller.go:123-139` [CODE]; [Enable a service](../operations/enable-a-service.md) [LAB: 2026-11-11] |

<a id="r7"></a>

### R7 — RabbitMQ version step or Mirrored to Quorum queues

| | |
|---|---|
| **Operation / trigger** | A new major or minor RabbitMQ version, which the control plane copies into the `RabbitMq` resource from `OpenStackVersion` (`status.serviceDefaults.rabbitmqVersion`), or `queueType: Quorum` on a cluster that runs Mirrored queues |
| **What actually happens** | The controller deletes the cluster's resources and wipes its storage before starting it again on the new version or queue type |
| **Blast radius** | Every service that uses the cluster |
| **VM impact** | [NOT AVAILABLE]: messages in flight between Nova services are lost |
| **API impact** | Messaging outage while the cluster is rebuilt |
| **Likelihood** | Certain |
| **Severity** | High |
| **Precautions** | Before an update or an operator upgrade, compare the RabbitMQ version it brings with the running one; plan a version step as a maintenance, with no operation in flight; check `status.upgradePhase` and the queue type after |
| **Evidence** | `infra-operator/internal/controller/rabbitmq/rabbitmq_controller.go:205-232`, `infra-operator/internal/rabbitmq/cluster.go:60-76`, `openstack-operator/internal/openstack/rabbitmq.go:283-288`, `openstack-operator/internal/openstack/version.go:240-241`, `infra-operator/apis/rabbitmq/v1beta1/rabbitmq_webhook.go:67-110` [CODE]; [RabbitMQ](../components/rabbitmq.md) |

<a id="r8"></a>

### R8 — Restart or forced deletion of a single-replica Galera or RabbitMQ pod

| | |
|---|---|
| **Operation / trigger** | `oc delete pod` on `openstack-galera-0`, `openstack-cell1-galera-0` or a RabbitMQ pod; with `--force --grace-period=0` at worst |
| **What actually happens** | With one replica the database or the broker is down until the pod is back. There is no PodDisruptionBudget below two Galera replicas. A forced deletion skips the clean shutdown |
| **Blast radius** | Every service of the cell or of the whole control plane |
| **VM impact** | None on running instances; operations in flight may fail [NOT AVAILABLE] |
| **API impact** | Errors for the duration of the restart |
| **Likelihood** | Certain |
| **Severity** | High |
| **Precautions** | Only with a reason, one pod at a time, never `--force`; save the logs first |
| **Evidence** | `mariadb-operator/internal/controller/galera_controller.go:727-750` [CODE]; [Restart a service](../operations/restart-a-service.md) [LAB: 2026-11-11] |

<a id="r9"></a>

### R9 — NodeSet or data plane input changed, no full deployment

| | |
|---|---|
| **Operation / trigger** | A NodeSet edit, or a change of a Secret or ConfigMap the data plane services read (`nova-extra-config`, the `<cell>-compute-config` and `neutron-ovn-metadata-agent-neutron-config` Secrets) |
| **What actually happens** | Nothing reaches the nodes until a new `OpenStackDataPlaneDeployment`. A NodeSet edit only changes `status.configHash`; a changed ConfigMap shows nothing at all. Any finished deployment, even one limited with `servicesOverride`, sets the NodeSet back to `True` |
| **Blast radius** | All the nodes of the NodeSet |
| **VM impact** | None until a run |
| **API impact** | None until a run |
| **Likelihood** | High |
| **Severity** | Medium |
| **Precautions** | Keep a list of the changes waiting for a run; run the services that read the change; do not take `True` as proof |
| **Evidence** | `openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:237-245`, `openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:579-586`, `openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:301-317` [CODE]; [Data plane changes](../operations/dataplane-changes.md) [LAB: 2026-11-11] |

<a id="r10"></a>

### R10 — Failed data plane deployment

| | |
|---|---|
| **Operation / trigger** | A service Job of a deployment fails past its `backoffLimit` |
| **What actually happens** | The deployment is final: it does not run again, even when the NodeSet changes. The nodes are left between two states |
| **Blast radius** | The nodes of the run |
| **VM impact** | [NOT AVAILABLE]: depends on the step that failed |
| **API impact** | None on the control plane |
| **Likelihood** | Medium |
| **Severity** | Medium |
| **Precautions** | Read the Job log; fix the cause; create a new deployment with a new name |
| **Evidence** | `openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:112-125` [CODE]; [Data plane runbook](../troubleshooting/dataplane.md) |

<a id="r11"></a>

### R11 — Minor update of the services (`targetVersion`)

| | |
|---|---|
| **Operation / trigger** | A new `spec.targetVersion` on `OpenStackVersion` |
| **What actually happens** | A staged sequence: OVN on the control plane, a wait for an OVN data plane run, the rest of the control plane, a wait for the full data plane run. Every service restarts once. The `update` data plane service also runs a full `dnf update` of the compute node, kernel included, without a reboot |
| **Blast radius** | The whole platform |
| **VM impact** | None from the restarts seen on the lab; the new kernel waits for a reboot |
| **API impact** | Each service restarts once; about 10 minutes on the lab |
| **Likelihood** | Certain |
| **Severity** | High |
| **Precautions** | Back up first; plan a maintenance window; plan the compute reboot apart |
| **Evidence** | `openstack-operator/internal/controller/core/openstackversion_controller.go:262-471` [CODE]; [Update OpenStack](../operations/update-openstack.md) [LAB: 2026-11-12] |

<a id="r12"></a>

### R12 — Operator upgrade through OLM

| | |
|---|---|
| **Operation / trigger** | Approving the InstallPlan of a newer bundle |
| **What actually happens** | OLM replaces the operators, their CRDs and webhooks as one bundle. The service images do not change, but new controllers can render a different configuration and roll services. There is no downgrade |
| **Blast radius** | The whole control plane |
| **VM impact** | [NOT AVAILABLE] |
| **API impact** | [NOT AVAILABLE]: no newer bundle was offered to the lab |
| **Likelihood** | Certain (on approval) |
| **Severity** | High |
| **Precautions** | Back up; read the release notes of the bundle; keep the approval manual |
| **Evidence** | `lab/deployment/openstack/operators/operators.yaml.tmpl:36-41` [CODE]; [Upgrade the operators](../operations/upgrade-the-operators.md) [LAB: 2026-11-12] |

<a id="r13"></a>

### R13 — Reboot or MachineConfig roll of `okd-0`

| | |
|---|---|
| **Operation / trigger** | A reboot of the OKD node, a MachineConfig change, an OKD upgrade |
| **What actually happens** | Kubernetes and every OpenStack API stop; the same pods start again. After the control plane is back, the OVN agents of a compute node can stay disconnected: up to 15 minutes left alone, seconds after a restart |
| **Blast radius** | The whole control plane |
| **VM impact** | Instances keep running with their network; whether metadata and new ports fail while the agents are disconnected is [NOT AVAILABLE] |
| **API impact** | About 6 minutes for a planned reboot, about 7 for one MachineConfig roll |
| **Likelihood** | Certain |
| **Severity** | High |
| **Precautions** | Maintenance window; pause the pool to group MachineConfig changes; check `openstack network agent list` after the restart |
| **Evidence** | [OKD node maintenance](../operations/okd-node-maintenance.md) [LAB: 2026-11-11] [LAB: 2026-11-12] |

<a id="r14"></a>

### R14 — Drain of the single node

| | |
|---|---|
| **Operation / trigger** | `oc adm drain okd-0` as a routine step before maintenance |
| **What actually happens** | There is no other node for the pods. Galera and RabbitMQ with one replica have no disruption budget, so the drain evicts them; the control plane stops before the reboot even starts |
| **Blast radius** | The whole control plane |
| **VM impact** | None expected on running instances [NOT AVAILABLE: a real drain was not run] |
| **API impact** | Full outage until the node is uncordoned and the pods start again |
| **Likelihood** | Certain |
| **Severity** | Critical |
| **Precautions** | Do not drain the single node; let the MachineConfig roll reboot it; a dry run (`--dry-run=server`) lists what would be evicted |
| **Evidence** | `mariadb-operator/internal/controller/galera_controller.go:727-750` [CODE]; [OKD platform](../components/okd-platform.md); [OKD node maintenance records](../reference/knowledge-base/okd-node-maintenance.md) [LAB: 2026-11-12] |

<a id="r15"></a>

### R15 — Full disk on `okd-0`

| | |
|---|---|
| **Operation / trigger** | Images, logs, a backup or a volume fill the only disk of the node |
| **What actually happens** | etcd, the container images, the logs and every OpenStack volume share one disk. A full disk stops etcd and the databases together; the kubelet evicts pods before that |
| **Blast radius** | The whole control plane |
| **VM impact** | [NOT AVAILABLE] |
| **API impact** | Full outage |
| **Likelihood** | Low |
| **Severity** | Critical |
| **Precautions** | Watch the disk; copy backups off the node |
| **Evidence** | `lab/deployment/okd/storage/persistentvolume.yaml.tmpl:1-20` [CODE]; [etcd, images, logs and volumes share one disk](../reference/knowledge-base/okd-storage.md#etcd-images-logs-and-volumes-share-one-disk-what-are-the-risks-and-how-do-i-watch-it) [LAB: 2026-11-12] |

<a id="r16"></a>

### R16 — Database restore

| | |
|---|---|
| **Operation / trigger** | A `GaleraRestore`, or the import of a logical dump |
| **What actually happens** | The tables come back, not the consistency with what lives outside the database: Neutron and the OVN Northbound database are out of step, and Nova, Placement and Glance must be checked |
| **Blast radius** | The cell or the whole control plane |
| **VM impact** | Ports created after the backup are unknown to Neutron |
| **API impact** | No failed API request was seen on the idle lab during the restore |
| **Likelihood** | Certain |
| **Severity** | High |
| **Precautions** | Follow the restore order; repair Neutron and OVN after it |
| **Evidence** | `mariadb-operator/internal/controller/galerarestore_controller.go:219-256` [CODE]; [Backup and restore](../operations/backup-and-restore.md) [LAB: 2026-11-12]; [How do I detect and repair Neutron and OVN after a restore?](../reference/knowledge-base/backup-and-restore-drills.md#how-do-i-detect-and-repair-neutron-and-ovn-after-a-restore) |

<a id="r17"></a>

### R17 — Galera backup scripts trusted as written

| | |
|---|---|
| **Operation / trigger** | Relying on the retention and the error handling of `GaleraBackup` and `GaleraRestore` |
| **What actually happens** | The retention step lists old backups and deletes nothing. Both scripts source a helper that runs `set +eu`, so a later error does not stop them. The restore script contains a malformed variable reference |
| **Blast radius** | The backup volume; the restore of one instance |
| **VM impact** | None |
| **API impact** | None until the volume is full ([R15](#r15)) |
| **Likelihood** | Certain (retention), Medium (errors) |
| **Severity** | Medium |
| **Precautions** | Delete old backups yourself; read the job log, not only its status |
| **Evidence** | `mariadb-operator/templates/galerabackup/bin/backup_galera:278-281`, `mariadb-operator/templates/galera/bin/mysql_root_auth.sh:2`, `mariadb-operator/templates/galerabackup/bin/backup_galera:3,167`, `mariadb-operator/templates/galerabackup/bin/restore_galera:3,125`, `mariadb-operator/templates/galerabackup/bin/restore_galera:58` [CODE]; [Galera](../components/galera.md) |

<a id="r18"></a>

### R18 — Scale-in of the data plane

| | |
|---|---|
| **Operation / trigger** | A node removed from the NodeSet |
| **What actually happens** | The operator does nothing on the removed node. Its certificates are cleaned up only while the NodeSet has a configuration not yet deployed; when an old deployment matches the new spec, the cleanup is skipped and cert-manager keeps renewing them. The other nodes keep its SSH host key until `ssh-known-hosts` runs |
| **Blast radius** | The removed node and the NodeSet |
| **VM impact** | None |
| **API impact** | A dead compute service and agents in the lists until deleted |
| **Likelihood** | Certain |
| **Severity** | Low |
| **Precautions** | Follow the scale-in steps of the data plane page |
| **Evidence** | `openstack-operator/internal/dataplane/cert.go:90-91,305-360`, `openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:579-586` [CODE]; [Data plane](../components/dataplane.md#removing-a-node-scale-in) [LAB: 2026-11-13] |

<a id="r19"></a>

### R19 — Bootstrap packages fail on CentOS Stream

| | |
|---|---|
| **Operation / trigger** | A first data plane run on a CentOS Stream node whose package installation fails |
| **What actually happens** | The install task fails only on `redhat`, and the `rpm -V` check fails only on `%verify` in its error output: a `dnf` failure passes, and the play stops much later on a task that needs a missing package |
| **Blast radius** | The new node |
| **VM impact** | None |
| **API impact** | None |
| **Likelihood** | Medium |
| **Severity** | Medium |
| **Precautions** | When a run fails on a strange task, check the bootstrap packages first |
| **Evidence** | `edpm-ansible/roles/edpm_bootstrap/tasks/packages.yml:44-64` [CODE]; [Data plane](../components/dataplane.md#known-limits-and-open-points) [LAB: 2026-11-14] |

<a id="r20"></a>

### R20 — Container health on the nodes taken as service health

| | |
|---|---|
| **Operation / trigger** | Monitoring the compute nodes by the health of their containers |
| **What actually happens** | The metadata agent's health check is `true`; nothing acts on an `unhealthy` container, because the units restart on exit only. `ovn_controller` stayed `unhealthy` for 8 to 15 minutes on the lab with no reaction |
| **Blast radius** | One node |
| **VM impact** | [NOT AVAILABLE]: whether metadata or new ports fail while the agent is disconnected |
| **API impact** | None |
| **Likelihood** | High |
| **Severity** | Medium |
| **Precautions** | Monitor `openstack network agent list` and `openstack compute service list` |
| **Evidence** | `edpm-ansible/roles/edpm_neutron_metadata/files/healthchecks/ovn_metadata_agent/healthcheck:1-3`, `edpm-ansible/roles/edpm_container_manage/templates/systemd-service.j2:1-25` [CODE]; [Data plane](../components/dataplane.md#known-limits-and-open-points) [LAB: 2026-11-14] |

<a id="r21"></a>

### R21 — infra-operator without the `FRRConfiguration` definition

| | |
|---|---|
| **Operation / trigger** | Installing the operators on a cluster without the `FRRConfiguration` CRD |
| **What actually happens** | The BGP controller watches the kind with no check that it exists: the operator crash-loops, and DNS, Memcached and RabbitMQ management stop with it |
| **Blast radius** | The infrastructure services of the control plane |
| **VM impact** | None at install; [NOT AVAILABLE] on a running cloud |
| **API impact** | The resources managed by infra-operator are no longer reconciled |
| **Likelihood** | Certain |
| **Severity** | High |
| **Precautions** | Install the definition before the operators, as the lab does |
| **Evidence** | `infra-operator/internal/controller/network/bgpconfiguration_controller.go:355-365`, `lab/scripts/bastion/04-platform-services.sh:101-118` [CODE]; [OKD platform](../components/okd-platform.md#known-limits-and-open-points) [LAB: 2026-11-11] |

<a id="r22"></a>

### R22 — Deletion of a running data plane deployment

| | |
|---|---|
| **Operation / trigger** | `oc delete openstackdataplanedeployment` while its Jobs run |
| **What actually happens** | The webhook refuses it unless the resource carries `dataplane.openstack.org/confirm-delete=true`, and warns that the nodes may be left inconsistent |
| **Blast radius** | The nodes of the run |
| **VM impact** | [NOT AVAILABLE] |
| **API impact** | None on the control plane |
| **Likelihood** | Low |
| **Severity** | Medium |
| **Precautions** | Let the run finish; delete finished deployments only |
| **Evidence** | `openstack-operator/api/dataplane/v1beta1/openstackdataplanedeployment_webhook.go:118-136`, `openstack-operator/api/dataplane/v1beta1/const.go:23-25` [CODE] |

<a id="r23"></a>

### R23 — Glance API layout change after creation

| | |
|---|---|
| **Operation / trigger** | Changing the `type` of an existing Glance API, or choosing `split` with a `file` backend |
| **What actually happens** | The webhook refuses both; the layout can only be changed by deleting the API |
| **Blast radius** | Glance |
| **VM impact** | None |
| **API impact** | None (refused) |
| **Likelihood** | Certain |
| **Severity** | Medium |
| **Precautions** | Choose the layout once, at deployment |
| **Evidence** | `glance-operator/api/v1beta1/glance_webhook.go:418-446`, `glance-operator/api/v1beta1/glance_webhook.go:181-198` [CODE]; [Glance](../components/glance.md) |

<a id="r24"></a>

### R24 — Logs and Job pods deleted with the pod

| | |
|---|---|
| **Operation / trigger** | A pod restart, or a finished Job older than 10 minutes |
| **What actually happens** | Control plane logs live in the container output and go with the pod; Kubernetes deletes finished Jobs after 10 minutes unless `preserveJobs` is true |
| **Blast radius** | The evidence of an incident |
| **VM impact** | None |
| **API impact** | None |
| **Likelihood** | Certain |
| **Severity** | Low |
| **Precautions** | Save the logs before a restart; set `preserveJobs` while you investigate a Job |
| **Evidence** | `lib-common/modules/common/job/job.go:97-124` [CODE]; [Logs](../operations/logs.md) [LAB: 2026-11-11] |

## Heat map (likelihood × severity)

```mermaid
quadrantChart
  title Risk heat map (relative)
  x-axis Low likelihood --> High likelihood
  y-axis Low severity --> High severity
  quadrant-1 Prevent or control strictly
  quadrant-2 Prepare contingency
  quadrant-3 Accept
  quadrant-4 Standardise procedure
  R1 osp-secret key: [0.85, 0.72]
  R2 customServiceConfig: [0.75, 0.5]
  R3 merge patch: [0.8, 0.5]
  R6 enabled false: [0.3, 0.78]
  R7 RabbitMQ wipe: [0.35, 0.8]
  R8 single replica restart: [0.7, 0.7]
  R9 NodeSet not run: [0.8, 0.5]
  R11 minor update: [0.6, 0.72]
  R13 node reboot: [0.75, 0.75]
  R14 drain: [0.25, 0.95]
  R15 full disk: [0.15, 0.95]
  R16 restore: [0.3, 0.72]
  R20 health checks: [0.8, 0.45]
  R21 FRRConfiguration: [0.2, 0.7]
  R24 logs lost: [0.9, 0.2]
```

## Related

- [Operations](../operations/index.md) — the commands, by page
- [What a field really touches](field-impact.md) — from a section of `OpenStackControlPlane` to what rolls
- [Rollback limitations](rollback-limitations.md) — what cannot be undone
- [Pre-execution checklist](../operations/pre-execution-checklist.md) — the checks around a change
