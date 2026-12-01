---
title: "RabbitMQ"
description: "The study of RabbitMQ on OKD: infra-operator runs the brokers itself, quorum queues for new clusters, the storage wipe on a version change, TransportURL."
tags: [rabbitmq, transporturl, quorum, upgrade, metallb, risk]
---

# RabbitMQ

This page is the starting point for RabbitMQ. `openstack-operator` creates one `RabbitMq` resource per entry of
`spec.rabbitmq.templates`, copies the template into it, and sets its image and its target version from
`OpenStackVersion` (`openstack-operator/internal/openstack/rabbitmq.go:270-288`) [CODE]. `infra-operator` then runs the
brokers itself, as a StatefulSet `<name>-server` with parallel pod management and a volume claim template
`persistence` (`infra-operator/internal/rabbitmq/statefulset.go:138-173,488`) [CODE]: in this build there is no
separate RabbitMQ cluster operator. The lab has two instances, `rabbitmq` for the API services and `rabbitmq-cell1`
for the cell, each with one replica and a MetalLB address on internalapi
(`lab/deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl:54-75`) [CODE].

What to know before touching it [CODE]:

- **Defaults:** 1 replica, requests of 1 CPU and 2Gi, limits of 2 CPU and 2Gi, a 60-second termination grace period
  and a 30-second start delay for DNS (`infra-operator/apis/rabbitmq/v1beta1/rabbitmq_types.go:155-244`). They are
  the only OpenStack pods of the lab with resource requests [LAB: 2026-11-12].
- **Queue type:** a new instance gets `Quorum`; an existing instance without a value keeps `Mirrored`
  (`infra-operator/apis/rabbitmq/v1beta1/rabbitmq_webhook.go:67-110`).
- **No scale-down:** the admission webhook refuses any value of `replicas` lower than the current one
  (`infra-operator/apis/rabbitmq/v1beta1/rabbitmq_webhook.go:224,286-314`).
- **A version change wipes the storage.** The target version comes from `OpenStackVersion` (4.2 for a new
  deployment, `openstack-operator/internal/openstack/version.go:240-241`). When the target differs from the current
  version in its major or minor number, or when the queue type goes from `Mirrored` to `Quorum`, the controller wipes
  the brokers' storage and rebuilds the cluster
  (`infra-operator/internal/controller/rabbitmq/rabbitmq_controller.go:205-232`,
  `infra-operator/internal/rabbitmq/cluster.go:60-76`). Messages and queues in flight are lost.

## Where to look

### Operate

- **Inspect:** `oc get rabbitmq,transporturl -n openstack`; `rabbitmqctl cluster_status` and
  `rabbitmqctl list_queues name messages consumers` in `rabbitmq-server-0`
  ([Inspect service status](../docs/operations/01-inspect-service-status.md)).
- **Restart:** delete the pod. On the lab `rabbitmq-server-0` was ready again after about 60 seconds, the services
  reconnected by themselves, and the control plane went back to `True` unaided [LAB: 2026-11-11].
- **Pause this controller:** the label `rabbitmq.openstack.org/pauseReconciliation=true` on a `RabbitMq` resource
  makes `infra-operator` skip it entirely
  (`infra-operator/internal/controller/rabbitmq/rabbitmq_controller.go:84-88,159-163`) [CODE]. It is the only pause
  switch of this kind met in the study; `openstack-operator` still patches the resource's spec while it is set. Not
  tried on the lab.

### Impact and risk

- **Scaling is one-way:** 1 to 3 is accepted, 3 to 1 is refused [CODE above]. Plan the size once.
- **An image update can be a wipe:** a minor update that moves the target version across a minor number rebuilds the
  cluster from empty storage [CODE above]. Which RabbitMQ version the lab's image actually ran could not be read: the
  image registry is not reachable from the study [NOT AVAILABLE].
- **Changing the queue type to `Quorum` on an existing instance** also wipes the storage [CODE above].
- In a minor update RabbitMQ is updated right after OVN, before Galera
  ([Reconciliation flow §4](../concepts/reconciliation-flow.md#4-the-minor-update-sequence)).

### Dependencies

- **Who uses it:** each service operator creates a `TransportURL` naming a cluster, and optionally a user and a vhost
  (`infra-operator/apis/rabbitmq/v1beta1/transporturl_types.go:25-41`). `infra-operator` writes the complete URL into
  the Secret `rabbitmq-transport-url-<name>`
  (`infra-operator/internal/controller/rabbitmq/transporturl_controller.go:624`), which the service renders as
  `transport_url` (`keystone-operator/internal/controller/keystoneapi_controller.go:1555`) [CODE]. The lab has four
  `TransportURL` objects [LAB: 2026-11-12].
- **The data plane:** `nova_compute` connects to `rabbitmq-cell1` through its MetalLB address, 172.17.0.86 on the lab,
  port 5671 with TLS [LAB: 2026-11-12] ([Control plane and data plane](../concepts/control-plane-and-data-plane.md#connections-to-keep-in-mind-when-troubleshooting)).

### Evidence

- The not-ready scenario: [Galera and RabbitMQ runbook, scenario B](../docs/troubleshooting/galera-and-rabbitmq.md#scenario-b-rabbitmq-not-ready).
- The restart timings: [Service lifecycle reference](../concepts/service-lifecycle-reference.md#rabbitmq) [LAB: 2026-11-11].

### Before and after a change

- Before a minor update, compare `status.currentVersion` of each `RabbitMq` with the target version that
  `OpenStackVersion` will set: a different minor number means a wipe.
- After: `oc get rabbitmq -n openstack` is `Ready`, and `openstack compute service list` shows every compute `up`.

### Known limits and open points

- What the services do while the brokers are wiped and rebuilt (lost RPC calls, compute services reported down) was
  not observed [NOT AVAILABLE].
- Whether a three-replica cluster restarts its pods one at a time on a configuration change was not read in the
  StatefulSet update strategy [NOT AVAILABLE].

## Service card

| Item | Value |
|---|---|
| Operator | `infra-operator` (`openstack-operators` namespace) |
| Resources | `RabbitMq`; `TransportURL`, `RabbitMQUser`, `RabbitMQVhost`, `RabbitMQPolicy` |
| Section of `OpenStackControlPlane` | `spec.rabbitmq.templates.<instance>` |
| Instances on the lab | `rabbitmq`, `rabbitmq-cell1` |
| Workload | StatefulSet `<instance>-server`, parallel pod management |
| Storage | Claim template `persistence`, claims `persistence-<instance>-server-<n>` |
| Service | `<instance>`, `LoadBalancer` with a MetalLB address on the lab |
| Queue type | `Quorum` for a new instance, `Mirrored` kept for an old one |
| Version | Set by `OpenStackVersion` (4.2 for a new deployment); a minor change wipes the storage |
| Scale-down | Refused by the webhook |

## Related

- [Galera](galera.md) — the other stateful infrastructure component
- [Component dependencies](dependencies.md) — who talks to RabbitMQ
- [Minor update](../docs/lifecycle/01-openstack-version-and-minor-update.md) — where a version change happens
- [RabbitMQ (Kolla-Ansible 2026.1)](../../day2/2026.1/components/rabbitmq/) — the same component deployed by
  Kolla-Ansible
