---
title: "Memcached"
description: "The study of Memcached on OKD: infra-operator, a StatefulSet without storage, and a server list rendered into every service that uses it."
tags: [memcached, cache, statefulset, keystone]
---

# Memcached

This page is the starting point for Memcached, run by `infra-operator` from the `Memcached` resources that
`openstack-operator` creates out of `spec.memcached.templates` [CODE]. The lab has one instance, `memcached`, with one
replica (`lab/deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl:76-79`) [CODE]. The pod runs the
Kolla image through `dumb-init` and `kolla_start` (`infra-operator/internal/memcached/statefulset.go:70`) [CODE]. It
holds no persistent data: deleting the pod only flushes the cache.

What sets it apart [CODE]:

- **Defaults:** 1 replica, a cache of 9932 MB, 8192 connections and the log level `debug`
  (`infra-operator/apis/memcached/v1beta1/memcached_types.go:52-82`).
- **Every pod is named in the services' configuration.** The operator publishes one entry per replica,
  `memcached-<n>.memcached.openstack.svc:<port>`, in `status.serverList`
  (`infra-operator/internal/controller/memcached/memcached_controller.go:397-399,660-690`), and the service operators
  render that list into their configuration, as Keystone does
  (`keystone-operator/internal/controller/keystoneapi_controller.go:1552-1553`). A change of `replicas` therefore
  changes the rendered configuration, and so the input hash, of every service that uses the instance: all of them roll.

## Where to look

### Operate

- **Inspect:** `oc get memcached -n openstack` and `oc get memcached memcached -n openstack -o jsonpath='{.status.serverList}'`.
- **Restart:** delete `memcached-0`. Services keep working with an empty cache; tokens validated from the cache are
  validated again by Keystone.

### Impact and risk

- **Scaling rolls every consumer** [CODE above]. Plan a change of `replicas` like a configuration change of Keystone,
  Nova, Glance, Placement and Neutron together.
- In a minor update Memcached comes after Galera and before Keystone
  ([Reconciliation flow §4](../concepts/reconciliation-flow.md#4-the-minor-update-sequence)).

### Dependencies

- Keystone waits for a ready Memcached before it renders its configuration
  (`keystone-operator/internal/controller/keystoneapi_controller.go:1088-1137`) [CODE]
  ([Reconciliation flow §2](../concepts/reconciliation-flow.md#2-inside-a-service-operator)).
- Each service names its instance with `memcachedInstance` in its template, `memcached` by default for Keystone
  (`keystone-operator/api/v1beta1/keystoneapi_types.go:79-83`) [CODE]; the lab manifest sets none, so every service
  uses the single `memcached` instance.

### Known limits and open points

- The default log level `debug` is verbose; whether it matters for the size of the node's logs was not measured
  [NOT AVAILABLE].

## Service card

| Item | Value |
|---|---|
| Operator | `infra-operator` |
| Resource | `Memcached` |
| Section of `OpenStackControlPlane` | `spec.memcached.templates.<instance>` |
| Instance on the lab | `memcached` |
| Workload | StatefulSet `memcached`, pod `memcached-0` |
| Storage | None |
| Consumers | Every service whose template names the instance; the server list is part of their rendered configuration |

## Related

- [Keystone](keystone.md) — the first consumer
- [Component dependencies](dependencies.md) — who uses the cache
- [Memcached (Kolla-Ansible 2026.1)](../../day2/2026.1/components/memcached/) — the same component deployed by
  Kolla-Ansible
