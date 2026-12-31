---
title: "Placement"
description: "The study of Placement on OKD: run by nova-operator, a stateless Deployment with its db-sync Job, and the password change that broke it on the lab."
tags: [placement, nova, passwords, deployment]
---

# Placement

This page is the starting point for Placement. It has no operator of its own: the `PlacementAPI` controller lives in
`nova-operator` (`nova-operator/internal/controller/placement/api_controller.go:105`) [CODE], and
`openstack-operator` creates the `PlacementAPI` resource out of `spec.placement.template`
(`openstack-operator/internal/openstack/placement.go:21-22`) [CODE]. It runs as a Deployment `placement`
(`nova-operator/internal/placement/deployment.go:101`) in front of the `placement` database, with 1 replica by default
and its password under the key `PlacementPassword` of `osp-secret`
(`nova-operator/api/placement/v1beta1/api_types.go:78-91,158-162`) [CODE].

It follows the common pattern of a service operator: it owns its database and account, its `KeystoneService` and
`KeystoneEndpoint`, its db-sync Job and its Deployment
(`nova-operator/internal/controller/placement/api_controller.go:843-853`) [CODE].

## Where to look

### Operate

- **Inspect:** `oc get placementapi -n openstack`; on the OpenStack side, `openstack resource provider list`.
- **Restart:** delete the pod; it is stateless.

### Impact and risk

- **The password change that broke it.** On the lab `PlacementPassword` was changed in `osp-secret`: the operator
  re-rendered the configuration and restarted the pod, but the Keystone user `placement` kept its old password, and
  Placement answered 503 while every condition was `True` [LAB: 2026-11-11]. The cause is in lib-common: an existing
  user is reused as it is (`lib-common/modules/openstack/user.go:58-61`) [CODE]. See
  [Passwords and secrets](../operations/passwords-and-secrets.md).
- **A database restore** leaves allocations that no longer match Nova
  ([What is inconsistent after a cell database restore?](../reference/knowledge-base/backup-and-restore-drills.md#what-is-inconsistent-after-a-cell-database-restore-and-how-do-i-repair-it))
  [LAB: 2026-11-12].

### Dependencies

- Galera (`openstack` on the lab), Keystone, Memcached. Nova's scheduler and every `nova_compute` call it through the
  internal endpoint on the shared MetalLB address [LAB: 2026-11-12].

### Known limits and open points

- Conditions do not test the service: a `True` Placement can still refuse every request, as the password case shows
  [LAB: 2026-11-11]. Check with `openstack resource provider list` after any change.

## Service card

| Item | Value |
|---|---|
| Operator | `nova-operator` (no Placement operator) |
| Resource | `PlacementAPI` |
| Section of `OpenStackControlPlane` | `spec.placement.template` |
| Workload | Deployment `placement` |
| Jobs | `placement-db-sync` |
| Storage | None |
| Password key | `PlacementPassword` |

## Related

- [Nova](nova.md) — the same operator
- [Keystone](keystone.md) — why the password did not follow
- [Nova and Placement (Kolla-Ansible 2026.1)](../../day2/2026.1/components/nova/) — the same service deployed by
  Kolla-Ansible
