---
title: "Reconciliation flow"
description: "How the OpenStack operators decide what runs when: the control plane pass, the steps inside a service operator, the minor update order and the data plane run."
tags: [reconciliation, controlplane, minor-update, dataplane, jobs, conditions]
remember:
  - "There is no deployment run on the control plane: each operator runs its reconcile again whenever an object it watches changes, and creates what is missing. <span class=\"ev ev-code\">CODE</span>"
  - "One control plane pass creates the infrastructure, then every enabled service, without waiting for each to be ready. <span class=\"ev ev-code\">CODE</span>"
  - "Inside a service operator the order is fixed: inputs, database, message bus, cache, configuration, hash, jobs, workload. <span class=\"ev ev-code\">CODE</span>"
  - "A minor update waits for a data plane deployment twice: once for OVN, after the OVN control plane, and once for everything at the end. <span class=\"ev ev-code\">CODE</span>"
quiz:
  - q: "During a minor update, the OVN control plane is updated. What does the update wait for next?"
    options: ["RabbitMQ", "A data plane deployment that brings the new <code>ovn-controller</code> image to every NodeSet"]
    answer: 1
    explain: "The <code>OpenStackVersion</code> controller checks the OVN controller image of every NodeSet before it goes on to RabbitMQ <span class=\"ev ev-code\">CODE</span>; you create that deployment."
    see: "4-the-minor-update-sequence"
  - q: "Keystone's database is not ready yet. Does the Keystone operator render its configuration?"
    options: ["Yes, configuration comes first", "No: the database step comes before the configuration step and returns until it is ready"]
    answer: 1
    explain: "The steps run in a fixed order and each one that cannot complete returns; the configuration is rendered after the database, the transport URL and Memcached <span class=\"ev ev-code\">CODE</span>."
    see: "2-inside-a-service-operator"
  - q: "Which change creates Ansible Jobs on the compute nodes?"
    options: ["An edit of <code>OpenStackControlPlane</code>", "Only the creation of an <code>OpenStackDataPlaneDeployment</code>"]
    answer: 1
    explain: "The deploy loop of the data plane has a single caller, the controller of <code>OpenStackDataPlaneDeployment</code> <span class=\"ev ev-code\">CODE</span>."
    see: "5-the-data-plane-run"
---

# Reconciliation flow

How the OpenStack operators of `18-stable` decide *what runs when*: the order of one pass of the control plane, the
steps inside a service operator, what rolls a pod or runs a Job again, the order of a minor update, and what one data
plane run does. This page is the counterpart of the Kolla-Ansible
[deployment execution flow](../../day2/2026.1/concepts/deployment-execution-flow/).

> [!NOTE]
> **Key answers**
>
> - **No run, a loop:** an operator reconciles again whenever an object it owns or watches changes, and every pass
>   starts from the top [CODE] ([§1](#1-how-the-order-is-decided)).
> - **One pass, all services:** infrastructure first, then the services in a fixed order, created without waiting for
>   each to be ready [CODE] ([§1](#1-how-the-order-is-decided)).
> - **Inside a service operator** the order is inputs, database, message bus, cache, configuration, hash, jobs,
>   endpoints, workload [CODE] ([§2](#2-inside-a-service-operator)).
> - **A pod rolls when its input hash changes; a Job runs again when its pod template changes** [CODE]
>   ([§3](#3-what-rolls-a-pod-and-what-runs-a-job-again)).
> - **A minor update is sequenced and waits for you twice,** for an OVN data plane run and for a full data plane run
>   [CODE] ([§4](#4-the-minor-update-sequence)).
> - **The data plane runs only when a deployment is created,** one Job per service and NodeSet, in the order of the
>   NodeSet's service list [CODE] ([§5](#5-the-data-plane-run)).

> Creation order (this page) is not runtime dependency. A service created early waits, with a `False` condition, for
> the inputs it needs.

## 1. How the order is decided

Kolla-Ansible orders its work with plays, tasks and handlers. The operators have none of these. Each controller has a
`Reconcile` function, called by controller-runtime whenever an object of its kind, or an object it owns or watches,
changes. Each call starts from the top and walks a fixed list of steps. A step that cannot complete sets its condition
to `False` and returns; the next event, or a requeue, starts the walk again. A step that is already satisfied changes
nothing, because objects are written with `CreateOrPatch`, which sends no update when they already match
(`lib-common/modules/common/deployment/deployment.go:59-68`) [CODE].

The top of the chain is `OpenStackControlPlane`. One pass of its controller
(`openstack-operator/internal/controller/core/openstackcontrolplane_controller.go:141-409`) [CODE]:

```mermaid
flowchart TD
    fin["Finalizer on a new object<br/>(:229-233)"] --> ver["OpenStackVersion found and initialized<br/>(:234-288)"]
    ver --> bkp["OpenStackBackupConfig<br/>(:290-301)"]
    bkp --> q{"Minor update<br/>in progress?"}
    q -->|no| infra["Infrastructure: CAs, DNS, RabbitMQ,<br/>Galera, Memcached, OVN (:520-562)"]
    q -->|yes| upd["Update sequence (§4)<br/>(:317-408)"]
    infra --> ir["Condition InfrastructureReady<br/>(:564-598)"]
    ir --> stage{"deployment-stage:<br/>infrastructure-only?"}
    stage -->|yes| stop["Stop (:601-604)"]
    stage -->|no| svc["Keystone, Placement, Glance, Cinder, Neutron, Nova, Heat,<br/>Ironic, client, Manila, Horizon, Telemetry, Barbican, Redis,<br/>Octavia, Designate, Swift, test operator, Instance HA, Watcher<br/>(:606-747)"]
```

A service step creates or patches the service resource, copies its conditions and returns without a requeue, even
when the service is not ready yet (`openstack-operator/internal/openstack/keystone.go:176-200`) [CODE]. All the
enabled services are therefore created in the first pass, and they come up in parallel, each waiting for its own
inputs. The `Ready` condition of the control plane is computed at the end of every pass: true when all the other
conditions are true, otherwise a copy of the highest-priority one that is not
(`openstack-operator/internal/controller/core/openstackcontrolplane_controller.go:190-214`) [CODE].

The annotation `core.openstack.org/deployment-stage: infrastructure-only`
(`openstack-operator/api/core/v1beta1/openstackcontrolplane_types.go:70-73`) [CODE] stops the pass after the infrastructure. It is the
only way to hold the services back without disabling them.

## 2. Inside a service operator

Every service operator follows the same shape. For Keystone, `reconcileNormal` runs these steps in this order
(`keystone-operator/internal/controller/keystoneapi_controller.go:1009-1468`) [CODE]:

| # | Step | Lines | Condition it sets |
|---|---|---|---|
| 1 | Check the password Secret and its keys | `:1026-1035` | `InputReady` |
| 2 | Create the database and its account | `:1042`, `:2064` | `DBReady` |
| 3 | Request the `TransportURL` and wait for its Secret | `:1053-1081` | `RabbitMqTransportURLReady` |
| 4 | Find the Memcached instance and wait until it is ready | `:1088-1137` | `MemcachedReady` |
| 5 | Render the configuration Secrets, Fernet keys and federation files | `:1140-1190` | `ServiceConfigReady` |
| 6 | Check the TLS Secrets and hash them | `:1194-1228` | `TLSInputReady` |
| 7 | Compute the hash of all inputs | `:1232-1240` | `ServiceConfigReady` |
| 8 | Check the network attachments | `:1245-1270` | `NetworkAttachmentsReady` |
| 9 | `reconcileInit`: db-sync Job, Kubernetes Services and endpoints, bootstrap Job | `:1286`, `:532-762` | `DBSyncReady`, `CreateServiceReady`, `BootstrapReady` |
| 10 | Topology, then the Deployment with the input hash | `:1310-1422` | `DeploymentReady` |
| 11 | The CronJob that flushes trusts | `:1430-1455` | `CronJobReady` |
| 12 | The `clouds.yaml` configuration of the client | `:1461` | |

Two consequences you can act on:

- The first `False` condition in this order is where the service is stuck. A service whose database never becomes
  ready has no rendered configuration and no pod.
- The db-sync Job runs before the Deployment is patched with the new hash. After an image change the schema is
  migrated first, then the pods roll.

The other service operators read their own steps in the same order: inputs, database, bus, cache, configuration,
hash, jobs, workload. Their exact lines are cited in the component pages.

## 3. What rolls a pod, and what runs a Job again

| Event | What reacts | Why |
|---|---|---|
| A value of the section changes | The service resource is patched with the new template; the service operator reconciles | `openstack-operator/internal/openstack/keystone.go:130-138` [CODE] |
| The rendered configuration or a watched Secret changes | The input hash changes; `CONFIG_HASH` in the pod template changes; the Deployment rolls | `keystone-operator/internal/controller/keystoneapi_controller.go:1232`, `keystone-operator/internal/keystone/deployment.go:84` [CODE] |
| The image changes | The db-sync Job's pod template changes, so the Job runs again, then the Deployment rolls | `lib-common/modules/common/job/job.go:126-160` [CODE] |
| Nothing changes | Nothing is written and nothing rolls | `lib-common/modules/common/deployment/deployment.go:59-68` [CODE] |
| Someone edits the Deployment | The operator, which owns it, writes the pod template back | `keystone-operator/internal/controller/keystoneapi_controller.go:408` [CODE] |
| A finished Job is 10 minutes old | Kubernetes deletes it, unless `preserveJobs` is true | `lib-common/modules/common/job/job.go:97-124` [CODE] |

The hash is the impact class [`restarts-on-drift`](../start/conventions.md#operation-impact-classes): a change rolls
exactly the services whose inputs changed. A shared input, such as `osp-secret` or the CA bundle, is an input of every
service that reads it, so it rolls all of them
(`keystone-operator/internal/controller/keystoneapi_controller.go:934-936,979-980`) [CODE].

## 4. The minor update sequence

When `OpenStackVersion` has a `targetVersion` that is not yet deployed, the control plane runs a different pass
(`openstack-operator/internal/controller/core/openstackcontrolplane_controller.go:317-408`) [CODE], and the
`OpenStackVersion` controller records each phase as a condition
(`openstack-operator/internal/controller/core/openstackversion_controller.go:262-471`) [CODE]:

```mermaid
flowchart TD
    ovncp["1. OVN control plane<br/>(OVN databases and northd)"] --> ovndp["2. OVN on the data plane<br/>waits for a deployment that brings the new<br/>ovn-controller image to every NodeSet"]
    ovndp --> rmq["3. RabbitMQ"]
    rmq --> db["4. Galera"]
    db --> mc["5. Memcached"]
    mc --> ks["6. Keystone"]
    ks --> rest["7. The rest of the control plane<br/>(then every image must match the target)"]
    rest --> dp["8. Data plane<br/>waits until every NodeSet is deployed with the new version"]
```

| Phase | Condition | Lines |
|---|---|---|
| OVN control plane | `MinorUpdateOVNControlplane` | control plane `:319-334`, version `:263-281` |
| OVN data plane | `MinorUpdateOVNDataplane` | version `:282-367` |
| RabbitMQ | `MinorUpdateRabbitMQ` | control plane `:342-353` |
| Galera | `MinorUpdateMariaDB` | control plane `:355-366` |
| Memcached | `MinorUpdateMemcached` | control plane `:368-379` |
| Keystone | `MinorUpdateKeystone` | control plane `:381-392`, version `:413-426` |
| Rest of the control plane | `MinorUpdateControlplane` | control plane `:394-406`, version `:428-457` |
| Data plane | `MinorUpdateDataplane` | version `:459-471` |

Phases 2 and 8 do not happen by themselves: the update waits until you create the data plane deployments. Phase 2
needs a deployment that runs the `ovn` service; phase 8 needs a deployment of every NodeSet. The procedure is in
[Minor update](../docs/lifecycle/01-openstack-version-and-minor-update.md). Whether the sequence can be resumed
cleanly after a failure in the middle is [NOT AVAILABLE].

## 5. The data plane run

Nothing on this side is continuous. A NodeSet only records a configuration hash
(`openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:237-245`) [CODE]. The
deploy loop has a single caller, the controller of `OpenStackDataPlaneDeployment`
(`openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:301-317`) [CODE], and
that controller returns at once for a deployment that has already succeeded (`:108-110`) [CODE].

One run:

1. For each NodeSet of the deployment, take its service list, or `servicesOverride` when it is set.
2. For each service, in order, create one Job named `<service>-<deployment>-<nodeset>` that runs the service's playbook
   with `ansible-runner` (`openstack-operator/internal/dataplane/deployment.go:62-140`,
   `openstack-operator/internal/dataplane/util/ansible_execution.go:247-254`) [CODE].
3. Wait for the Job. A failed Job is retried up to `backoffLimit` (6 by default); past it, the deployment is failed
   for good and is not reconciled again, even when its NodeSets change
   (`openstack-operator/internal/dataplane/deployment.go:186-272`,
   `openstack-operator/api/dataplane/v1beta1/openstackdataplanedeployment_types.go:31-36`,
   `openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:112-125`) [CODE].
4. When every service has succeeded, the NodeSet copies the hash of the deployment into `deployedConfigHash`, whatever
   its service list
   (`openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:609-628`) [CODE].

Whether the NodeSets of one deployment run in parallel or one after the other is not described on this page; the
component page of the data plane reads it.

## 6. What each change does

| You change | Control plane | Data plane | Impact class |
|---|---|---|---|
| A field of a section of `OpenStackControlPlane` | The service whose inputs changed rolls | Nothing until a deployment | `restarts-on-drift` |
| `osp-secret` | Every service that reads the changed key rolls; no Keystone password changes | Nothing until a deployment | `restarts-on-drift` |
| `enabled: false` on a section | The service resource and its pods are deleted (`openstack-operator/internal/openstack/keystone.go:32-39`) [CODE] | Nothing | (none: the service stops) |
| `targetVersion` of `OpenStackVersion` | The sequence of §4 | Two deployments are needed | `maintenance-window` |
| A NodeSet | Nothing | A new `configHash`, nothing runs | `writes-config` |
| A new `OpenStackDataPlaneDeployment` | Nothing | One Job per service and NodeSet | `recreates-containers` on the nodes that need it |
| A pod deleted | Its workload recreates it | Nothing | `recreates-containers` |

The impact classes are defined in [Conventions](../start/conventions.md#operation-impact-classes). What a data plane
run actually restarts on a node depends on the edpm-ansible roles; it is read in the component page of the data plane.

## Related

- [Operators, CRDs and reconciliation](operators-crds-and-reconciliation.md) — what an operator is, and why manual
  edits do not last
- [Control plane and data plane](control-plane-and-data-plane.md) — the two halves this flow runs on
- [Minor update](../docs/lifecycle/01-openstack-version-and-minor-update.md) — the procedure behind §4
- [Deployment execution flow (Kolla-Ansible 2026.1)](../../day2/2026.1/concepts/deployment-execution-flow/) — the
  same questions for Kolla-Ansible
