---
title: "Component dependencies"
description: "What depends on what with the OpenStack operators, in four kinds: creation order, configuration inputs, runtime reachability, and which change rolls what."
tags: [dependencies, galera, rabbitmq, memcached, ovn, dns, keystone, dataplane]
remember:
  - "Creation order is fixed by the control plane reconcile, but a service waits only for its own inputs: there is no global chain of waits. <span class=\"ev ev-code\">CODE</span>"
  - "A service's input hash covers its rendered configuration, the password Secret and the CA bundle: whatever lands in them rolls the service. <span class=\"ev ev-code\">CODE</span>"
  - "The Memcached server list and the transport URL are rendered into each consumer's configuration: changing their members rolls every consumer. <span class=\"ev ev-code\">CODE</span>"
  - "Compute nodes depend on three control plane addresses: dnsmasq-dns, RabbitMQ cell1 and the internal API address, plus the SB database by name."
quiz:
  - q: "You scale Memcached from 1 to 3 replicas. What rolls?"
    options: ["Only Memcached", "Memcached and every service that uses it, because the server list is part of their rendered configuration"]
    answer: 1
    explain: "The operator publishes one entry per replica in <code>status.serverList</code>, and the service operators render it into their configuration <span class=\"ev ev-code\">CODE</span>."
    see: "2-configuration-dependencies"
  - q: "Does the Keystone operator wait for RabbitMQ before it renders its configuration?"
    options: ["No, RabbitMQ is optional for Keystone", "Yes: it waits for its TransportURL Secret, then for Memcached, then renders"]
    answer: 1
    explain: "The steps of <code>reconcileNormal</code> run in a fixed order: inputs, database, transport URL, Memcached, configuration <span class=\"ev ev-code\">CODE</span>."
    see: "1-creation-and-readiness"
---

# Component dependencies

This page maps **what depends on what** when the OpenStack operators run the platform, and keeps four kinds of
dependency apart:

| Kind | Question it answers | Where it lives in the code |
|---|---|---|
| **Creation and readiness** | What must exist, or be ready, before a service is deployed? | The control plane reconcile and the steps of each service operator |
| **Configuration** | Whose addresses, passwords and certificates end up in *my* rendered files? | The template parameters and the input hash of each service operator |
| **Runtime** | What must be reachable for the service to work? | Service names, MetalLB addresses, DNS records |
| **Operational** | Which change of X rolls Y? | The input hash, the watches of each controller, the data plane runs |

> [!NOTE]
> **Key answers**
>
> - **No global chain of waits:** the control plane creates everything in one pass; each service waits for its own
>   inputs [CODE] ([§1](#1-creation-and-readiness)).
> - **Shared inputs roll many services:** the password Secret, the CA bundle, the Memcached server list and the
>   transport URL are part of each consumer's input hash [CODE] ([§2](#2-configuration-dependencies)).
> - **Compute nodes depend on names and fixed addresses** of the control plane, and on its DNS above all
>   ([§3](#3-runtime-dependencies)).
> - **The data plane follows only when deployed:** a change of a ConfigMap or Secret it reads waits for the next run
>   [CODE] ([§4](#4-operational-dependencies)).

## 1. Creation and readiness

The control plane creates the infrastructure first (CAs, DNS, RabbitMQ, Galera, Memcached, OVN), then every enabled
service, without waiting for each to be ready
(`openstack-operator/internal/controller/core/openstackcontrolplane_controller.go:520-747`,
`openstack-operator/internal/openstack/keystone.go:176-200`) [CODE]. The waits are inside each service operator. For
Keystone (`keystone-operator/internal/controller/keystoneapi_controller.go:1009-1468`) [CODE]:

```mermaid
flowchart LR
    sec["osp-secret<br/>and its keys"] --> db["MariaDBDatabase<br/>and account"]
    db --> mq["TransportURL<br/>Secret"]
    mq --> mc["Memcached<br/>ready"]
    mc --> cfg["Rendered<br/>configuration"]
    cfg --> tls["TLS Secrets"]
    tls --> jobs["db-sync, Services,<br/>bootstrap"]
    jobs --> dep["Deployment"]
```

The other services read Keystone too: their operators register their users, services and endpoints through
`KeystoneService` and `KeystoneEndpoint` resources, which the Keystone operator serves once Keystone answers. The
details per service are in [Reconciliation flow §2](../concepts/reconciliation-flow.md#2-inside-a-service-operator).

## 2. Configuration dependencies

| Input | Rendered into | Hashed into the consumer's pods | Source |
|---|---|---|---|
| `osp-secret` (or the service's own Secret) | The service's passwords | Yes, the whole Secret | `keystone-operator/internal/controller/keystoneapi_controller.go:934-936` [CODE] |
| The CA bundle `combined-ca-bundle` | The trust store of the pods | Yes | `keystone-operator/internal/controller/keystoneapi_controller.go:979-980` [CODE] |
| The service's TLS certificates | The pod's certificate files | Yes | `keystone-operator/internal/controller/keystoneapi_controller.go:1194-1225` [CODE] |
| The transport URL Secret | `transport_url` | Yes, through the rendered configuration | `keystone-operator/internal/controller/keystoneapi_controller.go:1555` [CODE] |
| The Memcached server list | `memcache_servers` and the cache options | Yes, through the rendered configuration | `keystone-operator/internal/controller/keystoneapi_controller.go:1552-1553`, `infra-operator/internal/controller/memcached/memcached_controller.go:660-690` [CODE] |
| The database account Secret | The `[database]` connection | Yes, through the rendered configuration | `keystone-operator/internal/controller/keystoneapi_controller.go:1556-1558` [CODE] |

The rendered configuration Secret itself is hashed into the pod template
(`keystone-operator/internal/controller/keystoneapi_controller.go:1150,1645`) [CODE], so anything that changes the
rendered text rolls the Deployment. The Keystone controller is woken by changes of the Secrets it reads and of
Memcached (`keystone-operator/internal/controller/keystoneapi_controller.go:400-420`) [CODE].

## 3. Runtime dependencies

| From | To | How it is reached | Evidence |
|---|---|---|---|
| Every API pod | Galera | The Service `<instance>`, one active pod selected by name | `mariadb-operator/internal/mariadb/service.go:8-38` [CODE] |
| Every service | RabbitMQ | The URL in the transport Secret | [RabbitMQ](rabbitmq.md) [CODE] |
| Keystone and the APIs | Memcached | One address per pod, `memcached-<n>.memcached.openstack.svc` | [Memcached](memcached.md) [CODE] |
| Neutron | OVN NB and SB | The database Services on the pod network | [OVN](ovn.md) |
| `nova_compute` | `rabbitmq-cell1` | MetalLB address on internalapi, 5671/tcp TLS | [LAB: 2026-11-12] |
| `nova_compute` | The internal APIs | The shared MetalLB address on internalapi | [LAB: 2026-11-12] |
| `ovn_controller`, `ovn_metadata_agent` | OVN SB | `ssl:ovsdbserver-sb.openstack.svc:6642`, resolved by `dnsmasq-dns` | `ovn-operator/internal/ovndbcluster/dnsdata.go:16-70` [CODE] |
| Every compute node | `dnsmasq-dns` | MetalLB address on ctlplane, its only resolver | [LAB: 2026-11-12] |
| The Ansible Jobs | The compute nodes | SSH on ctlplane | [Data plane](dataplane.md) |

The full table of connections and their symptoms is in
[Control plane and data plane](../concepts/control-plane-and-data-plane.md#connections-to-keep-in-mind-when-troubleshooting).

## 4. Operational dependencies

| You change | Rolls on the control plane | Needs a data plane run |
|---|---|---|
| A key of `osp-secret` | Every service that reads the Secret | Probably, for the passwords rendered into the computes' configuration; not run on the lab [NOT AVAILABLE] |
| The CA bundle (a renewed CA) | Every service that mounts it | Yes for the nodes to trust it: the data plane services carry `caCerts: combined-ca-bundle` (`openstack-operator/config/services/dataplane_v1beta1_openstackdataplaneservice_ovn.yaml:23`) [CODE] |
| Memcached `replicas` | Memcached and every consumer [CODE] | No |
| RabbitMQ `replicas` (up only) | RabbitMQ; its consumers if their transport URL changes, which was not read [NOT AVAILABLE] | Same question for `nova` |
| A Galera instance's settings | That instance; its consumers only if their rendered text changes [CODE] | No |
| An OVN database setting applied at run time (election timer, probe, log level) | Nothing: a Job applies it (`ovn-operator/internal/controller/ovndbcluster_controller.go:1135-1150`) [CODE] | No |
| `nova-extra-config` | Nothing | Yes, `nova`; the NodeSet hash does not show it (`openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:966-972`) [CODE] |

Which of the data plane rows the lab actually ran is in
[Data plane changes](../docs/operations/08-dataplane-changes.md); the rows without a lab run are reasoned from the
code above.

## Related

- [Reconciliation flow](../concepts/reconciliation-flow.md) — the order behind §1
- [Configuration, secrets and data](../concepts/configuration-secrets-and-data.md) — the inputs behind §2
- [Control plane and data plane](../concepts/control-plane-and-data-plane.md) — the networks behind §3
- [Component dependencies (Kolla-Ansible 2026.1)](../../day2/2026.1/components/dependencies/) — the same map for
  Kolla-Ansible
