---
title: "Technical findings"
description: "The headline findings of the OKD study, F1 to F22, each with its evidence in the pinned sources and why it matters to an operator."
tags: [evidence, findings, reconciliation, hash, dataplane, rabbitmq, galera, keystone, glance, ovn, backup, edpm-ansible]
remember:
  - "A change rolls only the services whose rendered inputs changed; a shared input such as <code>osp-secret</code> rolls all of its readers (F1, F2). <span class=\"ev ev-code\">CODE</span>"
  - "Operator upgrade and service update are two steps, and a minor update stops twice for the data plane (F3, F4). <span class=\"ev ev-code\">CODE</span>"
  - "Nothing reaches a compute node without a new deployment, and a limited run satisfies the NodeSet (F5, F6). <span class=\"ev ev-code\">CODE</span>"
  - "A RabbitMQ version step or a move to Quorum queues wipes the broker (F9). <span class=\"ev ev-code\">CODE</span>"
quiz:
  - q: "You change one option of Keystone in <code>OpenStackControlPlane</code>. Which pods roll?"
    options: ["Every pod of the control plane", "The Keystone pods only: their input hash changed"]
    answer: 1
    explain: "The service operator writes the hash of its inputs into the pod template; other services keep theirs <span class=\"ev ev-code\">CODE</span> (F1)."
    see: "f1"
  - q: "An update is waiting with <code>targetVersion</code> different from <code>deployedVersion</code> and nothing failing. What is it waiting for?"
    options: ["A data plane deployment: the sequence stops for the OVN run and for the full run", "An operator restart"]
    answer: 0
    explain: "The version controller waits twice for the data plane <span class=\"ev ev-code\">CODE</span> (F4)."
    see: "f4"
---

# Technical findings

The headline findings of the study of the operators at the pinned commits ([Sources](../start/conventions.md#sources)):
what the code does that an operator coming from Kolla-Ansible would not expect, each with its evidence and why it
matters. Every finding is [CODE]; a [LAB] label adds what the lab showed of it.

> [!NOTE]
> **Key answers**
>
> - **What rolls:** only the services whose inputs changed ([F1](#f1)); shared inputs fan out ([F2](#f2)).
> - **Versions:** two steps ([F3](#f3)), and two stops for the data plane in a minor update ([F4](#f4)).
> - **Data plane:** nothing without a deployment ([F5](#f5)), a limited run satisfies the NodeSet ([F6](#f6)), a
>   failed run is final ([F7](#f7)), three sections render for the nodes ([F14](#f14)).
> - **Data loss and fixed choices:** disabling deletes the resource ([F8](#f8)), RabbitMQ version steps wipe
>   ([F9](#f9)), the Glance layout is fixed ([F13](#f13)).
> - **Bugs:** backup scripts ([F16](#f16)), certificates after scale-in ([F17](#f17)), bootstrap packages ([F18](#f18)),
>   health checks ([F19](#f19)), the `FRRConfiguration` watch ([F20](#f20)).

## Headline findings

| # | Finding |
|---|---|
| [F1](#f1) | The control plane copies each section into a service resource; the service operator rolls only on a new input hash |
| [F2](#f2) | Shared inputs fan out |
| [F3](#f3) | An operator upgrade and a service update are two steps |
| [F4](#f4) | A minor update stops twice for the data plane |
| [F5](#f5) | Nothing reaches a compute node without a new deployment |
| [F6](#f6) | A limited run satisfies the NodeSet |
| [F7](#f7) | A failed data plane deployment is final |
| [F8](#f8) | `enabled: false` deletes the service resource, not the database |
| [F9](#f9) | A RabbitMQ version step or a queue type move wipes the broker |
| [F10](#f10) | RabbitMQ cannot scale down; Galera warns only on an even size |
| [F11](#f11) | Galera serves one pod at a time |
| [F12](#f12) | Fernet keys rotate without a pod restart |
| [F13](#f13) | The Glance layout is fixed at creation |
| [F14](#f14) | Three sections render configuration for the compute nodes |
| [F15](#f15) | No `ovn-controller` on the control plane without `nicMappings` |
| [F16](#f16) | The Galera backup scripts keep everything and lose `set -e` |
| [F17](#f17) | Certificates of a removed node can stay |
| [F18](#f18) | A failed bootstrap package install passes on CentOS Stream |
| [F19](#f19) | Nothing acts on an unhealthy container on the nodes |
| [F20](#f20) | infra-operator needs the `FRRConfiguration` definition |
| [F21](#f21) | Deleting a running data plane deployment needs a confirmation annotation |
| [F22](#f22) | Finished Jobs disappear after 10 minutes |

<a id="f1"></a>

### F1 — The control plane copies each section into a service resource; the service operator rolls only on a new input hash

| | |
|---|---|
| **Finding** | Saving `OpenStackControlPlane` patches the service resource with the section's template; the service operator hashes its rendered inputs and writes the hash into the pod template as `CONFIG_HASH`. Same inputs, same hash, nothing written |
| **Evidence** | `openstack-operator/internal/openstack/keystone.go:130-138`, `keystone-operator/internal/keystone/deployment.go:84`, `lib-common/modules/common/deployment/deployment.go:59-68` [CODE] |
| **Why it matters** | A change rolls exactly the services whose inputs changed: the impact class `restarts-on-drift` ([Reconciliation flow §3](../concepts/reconciliation-flow.md#3-what-rolls-a-pod-and-what-runs-a-job-again)) |

<a id="f2"></a>

### F2 — Shared inputs fan out

| | |
|---|---|
| **Finding** | `osp-secret` and the CA bundle are part of the input hash of every service that reads them; the Memcached server list is rendered into the configuration of its consumers |
| **Evidence** | `keystone-operator/internal/controller/keystoneapi_controller.go:934-936,979-980`, `infra-operator/internal/controller/memcached/memcached_controller.go:660-690`, `keystone-operator/internal/controller/keystoneapi_controller.go:1552-1553` [CODE] |
| **Why it matters** | A one-key change can roll most of the control plane ([What a field really touches §3](../risk/field-impact.md#3-shared-inputs)) |

<a id="f3"></a>

### F3 — An operator upgrade and a service update are two steps

| | |
|---|---|
| **Finding** | OLM replaces the operators and publishes a newer `availableVersion`; the service images change only when `targetVersion` of `OpenStackVersion` is set |
| **Evidence** | `openstack-operator/internal/controller/core/openstackversion_controller.go:262-471`; `lab/deployment/openstack/operators/operators.yaml.tmpl:36-41` (manual approval) [CODE] |
| **Why it matters** | Two decisions, two windows ([Upgrade the operators](../operations/upgrade-the-operators.md), [Update OpenStack](../operations/update-openstack.md)) |

<a id="f4"></a>

### F4 — A minor update stops twice for the data plane

| | |
|---|---|
| **Finding** | The version controller updates OVN on the control plane, waits for an OVN data plane run, updates the rest of the control plane, then waits for the full data plane run |
| **Evidence** | `openstack-operator/internal/controller/core/openstackversion_controller.go:282-457`, `:459-471` [CODE] |
| **Why it matters** | The update is not finished until you run the data plane twice ([Reconciliation flow §4](../concepts/reconciliation-flow.md#4-the-minor-update-sequence)) |

<a id="f5"></a>

### F5 — Nothing reaches a compute node without a new deployment

| | |
|---|---|
| **Finding** | A NodeSet edit only records a new `configHash`; Ansible runs only when an `OpenStackDataPlaneDeployment` is created, one Job per service and NodeSet |
| **Evidence** | `openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:237-245`, `openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:301-317` [CODE] |
| **Why it matters** | The impact class `writes-config`; changes wait silently ([R9](../risk/risk-register.md#r9)) |

<a id="f6"></a>

### F6 — A limited run satisfies the NodeSet

| | |
|---|---|
| **Finding** | The NodeSet takes the hash of any `Ready` deployment whose recorded hash equals its own, old deployments and runs limited with `servicesOverride` included |
| **Evidence** | `openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:579-586` [CODE] |
| **Why it matters** | `True` is not proof that every service ran ([Control plane and data plane](../concepts/control-plane-and-data-plane.md#detecting-undeployed-changes)) |

<a id="f7"></a>

### F7 — A failed data plane deployment is final

| | |
|---|---|
| **Finding** | Past its `backoffLimit` a deployment does not run again, even when the NodeSet changes |
| **Evidence** | `openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:112-125` [CODE] |
| **Why it matters** | Create a new deployment with a new name ([R10](../risk/risk-register.md#r10)) |

<a id="f8"></a>

### F8 — `enabled: false` deletes the service resource, not the database

| | |
|---|---|
| **Finding** | The control plane deletes the service resource and its conditions; the owned Deployment, Jobs and Secrets go with it. Deleting a `MariaDBDatabase` only removes finalizers |
| **Evidence** | `openstack-operator/internal/openstack/keystone.go:32-39`, `mariadb-operator/internal/controller/mariadbdatabase_controller.go:123-139` [CODE] |
| **Why it matters** | Disabling is an outage of the service; enabling it again finds the schema ([R6](../risk/risk-register.md#r6)) |

<a id="f9"></a>

### F9 — A RabbitMQ version step or a queue type move wipes the broker

| | |
|---|---|
| **Finding** | When the target version differs in its major or minor number, or the queue type goes from Mirrored to Quorum, the controller deletes the cluster's resources and wipes its storage. The target version comes from `OpenStackVersion`, 4.2 for a new deployment |
| **Evidence** | `infra-operator/internal/controller/rabbitmq/rabbitmq_controller.go:205-232`, `infra-operator/internal/rabbitmq/cluster.go:60-76`, `openstack-operator/internal/openstack/version.go:240-241` [CODE] |
| **Why it matters** | An update can rebuild the message bus from empty storage ([R7](../risk/risk-register.md#r7)) |

<a id="f10"></a>

### F10 — RabbitMQ cannot scale down; Galera warns only on an even size

| | |
|---|---|
| **Finding** | The RabbitMQ webhook refuses a lower `replicas`; Galera accepts 0 to 3 replicas and only warns on an even number; its PodDisruptionBudget exists only above one replica |
| **Evidence** | `infra-operator/apis/rabbitmq/v1beta1/rabbitmq_webhook.go:224,286-314`, `mariadb-operator/api/v1beta1/galera_webhook.go:185-194`, `mariadb-operator/internal/controller/galera_controller.go:727-750` [CODE] |
| **Why it matters** | Size the infrastructure once; a single replica has no disruption budget ([R8](../risk/risk-register.md#r8), [R14](../risk/risk-register.md#r14)) |

<a id="f11"></a>

### F11 — Galera serves one pod at a time

| | |
|---|---|
| **Finding** | The database Service selects one pod by name: active-passive, the operator choosing the best candidate |
| **Evidence** | `mariadb-operator/internal/mariadb/service.go:8-38`, `mariadb-operator/internal/controller/galera_controller.go:130-184` [CODE] |
| **Why it matters** | Write traffic goes to one node even with three replicas ([Galera](../components/galera.md)) |

<a id="f12"></a>

### F12 — Fernet keys rotate without a pod restart

| | |
|---|---|
| **Finding** | The keystone operator rotates the keys in their Secret; the keys are not part of the input hash |
| **Evidence** | `keystone-operator/internal/controller/keystoneapi_controller.go:1738-1830`, `keystone-operator/api/v1beta1/keystoneapi_types.go:131-142` [CODE] |
| **Why it matters** | No rollout on rotation; token validity across pods is [NOT AVAILABLE] ([Keystone](../components/keystone.md)) |

<a id="f13"></a>

### F13 — The Glance layout is fixed at creation

| | |
|---|---|
| **Finding** | The webhook refuses a change of `type` on an existing API and `split` with a `file` backend; an empty `storageRequest` means external storage |
| **Evidence** | `glance-operator/api/v1beta1/glance_webhook.go:418-446`, `glance-operator/api/v1beta1/glance_webhook.go:181-198`, `glance-operator/api/v1beta1/glance_webhook.go:96-99` [CODE] |
| **Why it matters** | Choose the layout once ([R23](../risk/risk-register.md#r23)) |

<a id="f14"></a>

### F14 — Three sections render configuration for the compute nodes

| | |
|---|---|
| **Finding** | Nova writes `<cell>-compute-config`, Neutron the `<neutronapi>-<agent>-neutron-config` Secrets, OVN the `ovncontroller-config` ConfigMap; the data plane services read them at their next run |
| **Evidence** | `nova-operator/internal/controller/nova/novacell_controller.go:768-830`, `neutron-operator/internal/controller/neutronapi_controller.go:1494-1512`, `ovn-operator/internal/controller/ovndbcluster_controller.go:1069-1111` [CODE] |
| **Why it matters** | A change of these sections is two steps ([What a field really touches §4](../risk/field-impact.md#4-what-needs-a-data-plane-run)) |

<a id="f15"></a>

### F15 — No `ovn-controller` on the control plane without `nicMappings`

| | |
|---|---|
| **Finding** | The control plane creates the OVN controller only when `nicMappings` is set |
| **Evidence** | `openstack-operator/internal/openstack/ovn.go:414-430` [CODE] |
| **Why it matters** | On the lab the gateway chassis are the compute nodes ([OVN](../components/ovn.md)) |

<a id="f16"></a>

### F16 — The Galera backup scripts keep everything and lose `set -e`

| | |
|---|---|
| **Finding** | Retention lists old backups and deletes none; both scripts source a helper that runs `set +eu`; the restore exit handler is malformed |
| **Evidence** | `mariadb-operator/templates/galerabackup/bin/backup_galera:278-281`, `mariadb-operator/templates/galera/bin/mysql_root_auth.sh:2`, `mariadb-operator/templates/galerabackup/bin/restore_galera:58` [CODE] |
| **Why it matters** | Prune backups yourself; read a restore's output ([R17](../risk/risk-register.md#r17)) |

<a id="f17"></a>

### F17 — Certificates of a removed node can stay

| | |
|---|---|
| **Finding** | The cleanup runs only while the NodeSet has an undeployed configuration, which an old matching deployment cancels |
| **Evidence** | `openstack-operator/internal/dataplane/cert.go:90-91,305-360`, `openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:579-586` [CODE] |
| **Why it matters** | Seen after both scale-ins of the lab [LAB: 2026-11-13] ([R18](../risk/risk-register.md#r18)) |

<a id="f18"></a>

### F18 — A failed bootstrap package install passes on CentOS Stream

| | |
|---|---|
| **Finding** | The task fails only on `redhat`; the `rpm -V` check only on `%verify` in its error output |
| **Evidence** | `edpm-ansible/roles/edpm_bootstrap/tasks/packages.yml:44-64` [CODE] |
| **Why it matters** | A run fails much later on an unrelated task [LAB: 2026-11-14] ([R19](../risk/risk-register.md#r19)) |

<a id="f19"></a>

### F19 — Nothing acts on an unhealthy container on the nodes

| | |
|---|---|
| **Finding** | Every container is a systemd unit with `Restart=always`, restarted on exit only; the metadata agent's health check is `true` |
| **Evidence** | `edpm-ansible/roles/edpm_container_manage/templates/systemd-service.j2:1-25`, `edpm-ansible/roles/edpm_neutron_metadata/files/healthchecks/ovn_metadata_agent/healthcheck:1-3` [CODE] |
| **Why it matters** | Monitor the agent lists, not the container status ([R20](../risk/risk-register.md#r20)) |

<a id="f20"></a>

### F20 — infra-operator needs the `FRRConfiguration` definition

| | |
|---|---|
| **Finding** | Its BGP controller watches the kind without the REST mapper check that guards two other optional watches |
| **Evidence** | `infra-operator/internal/controller/network/bgpconfiguration_controller.go:355-365`, `infra-operator/internal/controller/rabbitmq/transporturl_controller.go:762` [CODE] |
| **Why it matters** | Without the definition the operator crash-loops [LAB: 2026-11-11] ([R21](../risk/risk-register.md#r21)) |

<a id="f21"></a>

### F21 — Deleting a running data plane deployment needs a confirmation annotation

| | |
|---|---|
| **Finding** | The webhook refuses the deletion unless `dataplane.openstack.org/confirm-delete=true` is set, and warns that the nodes may be left inconsistent |
| **Evidence** | `openstack-operator/api/dataplane/v1beta1/openstackdataplanedeployment_webhook.go:118-136`, `openstack-operator/api/dataplane/v1beta1/const.go:23-25` [CODE] |
| **Why it matters** | A safety net, and a reason to let runs finish ([R22](../risk/risk-register.md#r22)) |

<a id="f22"></a>

### F22 — Finished Jobs disappear after 10 minutes

| | |
|---|---|
| **Finding** | lib-common deletes a finished Job after its TTL unless `preserveJobs` is true |
| **Evidence** | `lib-common/modules/common/job/job.go:97-124` [CODE] |
| **Why it matters** | Save the log of a Job you need ([R24](../risk/risk-register.md#r24)) |

## Related

- [Risk register](../risk/risk-register.md) — the rated risks that follow from the findings
- [Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md) — the bugs, with their status
- [Method and limits of the study](method-and-limits.md) — how the sources were read
