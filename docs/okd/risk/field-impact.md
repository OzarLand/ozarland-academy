---
title: "What a field really touches"
description: "From a section of OpenStackControlPlane to the resource, the workload, the pods that roll, the shared inputs and the data plane run it needs."
tags: [openstackcontrolplane, sections, hash, shared-inputs, dataplane, memcached, osp-secret]
---

# What a field really touches

The counterpart of "what a tag really executes" in the Kolla-Ansible study. A Kolla-Ansible tag selects plays and hosts;
here a field selects a section of `OpenStackControlPlane`, and the operators decide what follows. This page gives, for
each section, the resource it becomes, the workload that runs it, what rolls when it changes, which other services read
it, and whether the compute nodes need a run.

> [!NOTE]
> **Key answers**
>
> - **One section, one service resource:** the control plane copies the section into the resource of the service; the
>   service operator rolls its workload when the rendered inputs change ([§1](#1-the-chain-from-a-field-to-a-pod))
>   [CODE].
> - **Shared inputs fan out:** `osp-secret`, the CA bundle, and the server list of Memcached are inputs of several
>   services; a change rolls all of them ([§3](#3-shared-inputs)) [CODE].
> - **Three sections reach the compute nodes, only through a run:** Nova, Neutron and OVN render Secrets or a
>   ConfigMap for the data plane ([§4](#4-what-needs-a-data-plane-run)) [CODE].
> - **Some fields are fixed after creation** or refused by a webhook ([§2](#2-section-by-section)) [CODE].

## 1. The chain from a field to a pod

1. You save `OpenStackControlPlane`. The control plane controller copies each section into the resource of the service
   (`openstack-operator/internal/openstack/keystone.go:130-138`) [CODE].
2. The service operator renders the configuration, hashes its inputs, and writes the hash into the pod template as
   `CONFIG_HASH` (`keystone-operator/internal/keystone/deployment.go:84`) [CODE].
3. A new hash changes the pod template, and the Deployment or StatefulSet rolls; the same hash writes nothing
   (`lib-common/modules/common/deployment/deployment.go:59-68`) [CODE].
4. A new image changes the pod template of the Jobs too, so the database sync runs again before the roll
   (`lib-common/modules/common/job/job.go:126-160`) [CODE].

The order in which the sections are reconciled is in [Reconciliation flow §1](../concepts/reconciliation-flow.md#1-how-the-order-is-decided).

## 2. Section by section

| Section | Resource | Workload | A change rolls | Fixed or refused |
|---|---|---|---|---|
| `spec.keystone.template` | `KeystoneAPI` | Deployment `keystone` | Keystone; the Fernet keys rotate without a roll (`keystone-operator/internal/controller/keystoneapi_controller.go:1738-1830`) | – |
| `spec.glance.template` | `Glance`, `GlanceAPI` | StatefulSet `glance-<api>-<type>` | The Glance APIs | `type` of an existing API, `split` with a `file` backend (`glance-operator/api/v1beta1/glance_webhook.go:418-446`, `glance-operator/api/v1beta1/glance_webhook.go:181-198`) |
| `spec.placement.template` | `PlacementAPI` | Deployment `placement` | Placement | – |
| `spec.nova.template` | `Nova`, `NovaAPI`, `NovaScheduler`, `NovaMetadata`, `NovaCell`, `NovaConductor`, `NovaNoVNCProxy` | StatefulSets `nova-*` | The Nova services whose inputs changed | – |
| `spec.neutron.template` | `NeutronAPI` | Deployment `neutron` | `neutron-server` | – |
| `spec.ovn.template` | `OVNDBCluster`, `OVNNorthd`, `OVNController` | StatefulSets `ovsdbserver-nb`, `ovsdbserver-sb`; `ovn-northd` | The OVN pods; no `ovn-controller` on the control plane without `nicMappings` (`openstack-operator/internal/openstack/ovn.go:414-430`) | – |
| `spec.galera.templates.<instance>` | `Galera` | StatefulSet `<instance>-galera` | The database pods | `replicas` above 3; an even number only warns (`mariadb-operator/api/v1beta1/galera_webhook.go:185-194`) |
| `spec.rabbitmq.templates.<instance>` | `RabbitMq` | StatefulSet `<instance>-server` | The broker pods; a version step or a queue type move wipes the storage (`infra-operator/internal/controller/rabbitmq/rabbitmq_controller.go:205-232`) | `replicas` lower than the current one (`infra-operator/apis/rabbitmq/v1beta1/rabbitmq_webhook.go:224,286-314`) |
| `spec.memcached.templates.<instance>` | `Memcached` | StatefulSet `memcached` | Memcached, and every consumer when the server list changes ([§3](#3-shared-inputs)) | – |
| `enabled: false` on any section | The resource is deleted (`openstack-operator/internal/openstack/keystone.go:32-39`) | – | The service stops | – |

All the rows are [CODE]. The component pages give the details: [Components](../components/index.md).

## 3. Shared inputs

| Input | Read by | A change |
|---|---|---|
| `osp-secret` | Every service whose password or key it holds | Rolls every service that reads the changed key (`keystone-operator/internal/controller/keystoneapi_controller.go:934-936,979-980`) [CODE]; the Keystone user keeps its old password ([R1](risk-register.md#r1)) |
| CA bundle and TLS Secrets | Every service with TLS | Part of the input hash of each service (`keystone-operator/internal/controller/keystoneapi_controller.go:934-936,979-980`) [CODE] |
| Memcached server list | Every service that names the Memcached instance | Rendered into the consumers' configuration (`infra-operator/internal/controller/memcached/memcached_controller.go:660-690`, `keystone-operator/internal/controller/keystoneapi_controller.go:1552-1553`) [CODE]; a new server list changes their hash [CODE: same chain as §1] |
| The OVN database addresses | Neutron | Neutron watches the `OVNDBCluster` resources and reads the addresses from them (`neutron-operator/internal/controller/neutronapi_controller.go:355,1565`) [CODE] |

## 4. What needs a data plane run

| Section | What it renders for the nodes | The data plane service that applies it |
|---|---|---|
| `spec.nova.template` | Secret `<cell>-compute-config` (`nova-operator/internal/controller/nova/novacell_controller.go:768-830`) | `nova` |
| `spec.neutron.template` | Secrets `<neutronapi>-<agent>-neutron-config` (`neutron-operator/internal/controller/neutronapi_controller.go:1494-1512`) | `neutron-metadata` (`openstack-operator/config/services/dataplane_v1beta1_openstackdataplaneservice_neutron_metadata.yaml:1-13`) |
| `spec.ovn.template` | ConfigMap `ovncontroller-config` (`ovn-operator/internal/controller/ovndbcluster_controller.go:1069-1111`) | `ovn` (`openstack-operator/config/services/dataplane_v1beta1_openstackdataplaneservice_ovn.yaml:1-25`) |

Nothing on this list reaches a node by itself: the change waits for a new `OpenStackDataPlaneDeployment`
(`openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:301-317`) [CODE], and the
NodeSet status does not show that it waits ([R9](risk-register.md#r9)).

## Related

- [Predict a change](../operations/predict-a-change.md) — the commands to see a change before saving it
- [Reconciliation flow](../concepts/reconciliation-flow.md) — the order and the steps of the operators
- [Risk register](risk-register.md) — the rated risks behind the rows
