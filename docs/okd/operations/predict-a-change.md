---
title: "Predict a change"
description: "What a field change of OpenStackControlPlane, OpenStackVersion, osp-secret or a NodeSet will trigger, and how to see it before saving it."
tags: [dry-run, prediction, hash, webhook, openstackcontrolplane, nodeset]
impact: [read-only]
---

# Predict a change

The counterpart of a Kolla-Ansible `genconfig` and `--check` before a run: here there is no run to preview, because
saving a resource is the change. What you can predict is what the API server will store, what the admission webhooks
will refuse, and which services read the field you change. The commands of this page are read-only.

The mechanism is read in the sources [CODE] and described in the [Reconciliation flow](../concepts/reconciliation-flow.md);
the dry-run examples were run on the lab on 2026-11-11 [LAB: 2026-11-11].

> [!NOTE]
> **Key answers**
>
> - **What will be stored:** `oc patch … --dry-run=server` runs the schema and the admission webhooks without storing
>   anything; diff its output against the live object ([§1](#1-preview-what-the-api-server-stores)) [LAB: 2026-11-11].
> - **What will roll:** only the services whose rendered inputs change; a shared input, such as `osp-secret`, rolls
>   every service that reads the changed key ([§2](#2-what-each-kind-of-change-triggers)) [CODE].
> - **What will not happen yet:** nothing reaches a compute node before a new `OpenStackDataPlaneDeployment`, and a
>   new `targetVersion` stops twice for you ([§2](#2-what-each-kind-of-change-triggers)) [CODE].
> - **Changes that destroy:** a RabbitMQ major or minor version change, or a move from Mirrored to Quorum queues,
>   wipes its storage; `enabled: false` deletes the service resource
>   ([§3](#3-changes-that-cost-more-than-they-look)) [CODE].
> - **After saving:** compare the `status.hash` of the service resource before and after; same hash, no rollout
>   ([§4](#4-check-the-prediction-after-saving)) [CODE].

## 1. Preview what the API server stores

**[READ-ONLY]**

```bash
oc patch openstackcontrolplane openstack --type=merge --dry-run=server -o yaml -p '<your patch>' \
  | diff -u <(oc get oscp openstack -o yaml) - | less
```

The diff shows your change and `generation` increased by one. A refusal names the field: the schema refuses a wrong
type, a webhook a forbidden value. Two refusals seen on the lab [LAB: 2026-11-11]:

```text
admission webhook "mopenstackcontrolplane-v1beta1.kb.io" denied the request: json: cannot unmarshal string into Go struct field KeystoneAPISpecCore.spec.keystone.template.replicas of type int32
The OpenStackControlPlane "openstack" is invalid: spec.rabbitmq.template[rabbitmq].replicas: Forbidden: scaling down from 1 to 0 replicas is not supported; ...
```

What a dry run does **not** check: the content of `customServiceConfig`, which is passed to the service as it is. A
wrong section is ignored and an unparsable value stops the new pod at start-up
([Reconfigure a service](reconfigure-a-service.md)) [LAB: 2026-11-11].

## 2. What each kind of change triggers

| You change | Control plane | Data plane | Impact class |
|---|---|---|---|
| A field of a section of `OpenStackControlPlane` | The section is copied into the service resource (`openstack-operator/internal/openstack/keystone.go:130-138`); the service rolls if its rendered inputs change (`keystone-operator/internal/keystone/deployment.go:83-84`) | Nothing until a deployment | `restarts-on-drift` |
| A key of `osp-secret` | Every service that reads the key rolls (`keystone-operator/internal/controller/keystoneapi_controller.go:934-936,979-980`); no password changes in Keystone | Nothing until a deployment | `restarts-on-drift` |
| `targetVersion` of `OpenStackVersion` | The staged sequence: OVN, then a wait for the data plane, then the rest of the control plane (`openstack-operator/internal/controller/core/openstackversion_controller.go:282-457`) | Two deployments are needed (`openstack-operator/internal/controller/core/openstackversion_controller.go:459-471`) | `recreates-containers`, `maintenance-window` |
| One image in `customContainerImages` | The service of that image only: its Jobs run again, then it rolls (`lib-common/modules/common/job/job.go:126-160`) | Nothing until a deployment | `recreates-containers` |
| A NodeSet | Nothing | A new `status.configHash`; nothing runs (`openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:237-245`) | `writes-config` |
| A new `OpenStackDataPlaneDeployment` | Nothing | One Job per service and NodeSet (`openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:301-317`) | `recreates-containers` on the nodes that need it |

All the rows are [CODE]. The full matrix, with what a deleted pod or an edited Deployment does, is in
[Reconciliation flow §6](../concepts/reconciliation-flow.md#6-what-each-change-does).

## 3. Changes that cost more than they look

| Change | What happens | Source |
|---|---|---|
| `enabled: false` on a section | The service resource is deleted, and its Deployment, Jobs and Secrets with it; the database stays | `openstack-operator/internal/openstack/keystone.go:32-39`, [Services not deployed](../components/not-deployed.md) [CODE] |
| A RabbitMQ major or minor version, or Mirrored to Quorum queues | The storage of the cluster is wiped before it starts again | `infra-operator/internal/controller/rabbitmq/rabbitmq_controller.go:205-232` [CODE] |
| RabbitMQ `replicas` lower than the current value | Refused by the webhook | `infra-operator/apis/rabbitmq/v1beta1/rabbitmq_webhook.go:286-314` [CODE] |
| Glance API `type` on an existing API | Refused by the webhook | `glance-operator/api/v1beta1/glance_webhook.go:418-446` [CODE] |
| Galera `replicas` to an even number | Accepted, with a warning only | `mariadb-operator/api/v1beta1/galera_webhook.go:185-194` [CODE] |
| A NodeSet, then a run limited with `servicesOverride` | The NodeSet turns `True` although the other services were not applied | [Control plane and data plane](../concepts/control-plane-and-data-plane.md#detecting-undeployed-changes) [CODE] |

The component pages list the other changes of each service: [Components](../components/index.md).

## 4. Check the prediction after saving

Each service resource records the hashes of its inputs. Read them before and after the change: a hash that did not move
means no rollout and no Job.

**[READ-ONLY]**

```bash
oc get keystoneapi keystone -o jsonpath='{.status.hash}{"\n"}'
oc get pods -l service=keystone -o custom-columns=NAME:.metadata.name,START:.status.startTime
```

The `status.hash` map of `KeystoneAPI` holds `deployment`, `dbsync`, `bootstrap` and `fernetkeys`
(`keystone-operator/api/v1beta1/keystoneapi_types.go:36-46,270`) [CODE]. The other service resources keep the same
kind of map; their keys were not read service by service [NOT AVAILABLE].

## Related

- [Pre-execution checklist](pre-execution-checklist.md) — the checks around the change
- [Reconciliation flow](../concepts/reconciliation-flow.md) — what the operators do after you save
- [Reconfigure a service](reconfigure-a-service.md) — the most common change, step by step
