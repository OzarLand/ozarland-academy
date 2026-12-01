---
title: "Keystone"
description: "The study of Keystone on OKD: keystone-operator, its reconcile steps, Fernet keys rotated without restart, the catalog resources, and passwords that do not follow."
tags: [keystone, fernet, catalog, passwords, jobs, cronjob]
---

# Keystone

This page is the starting point for Keystone, run by `keystone-operator` from the `KeystoneAPI` resource that
`openstack-operator` creates out of `spec.keystone.template` (`openstack-operator/internal/openstack/keystone.go:130-155`)
[CODE]. It is the service every page of this study uses as its example: its reconcile steps are listed in
[Reconciliation flow §2](../concepts/reconciliation-flow.md#2-inside-a-service-operator), and its rendered
configuration in [Configuration, secrets and data](../concepts/configuration-secrets-and-data.md#service-configuration).

What sets it apart [CODE]:

- **Fernet keys rotate without a restart.** The operator keeps the keys in the Secret `keystone`, rotates them when
  `fernetRotationDays` (default 1) have passed since the annotation `keystone.openstack.org/rotatedat`, and keeps at
  most `fernetMaxActiveKeys` (default 5, minimum 3)
  (`keystone-operator/api/v1beta1/keystoneapi_types.go:131-142`,
  `keystone-operator/internal/controller/keystoneapi_controller.go:1738-1830`). Their hash is deliberately left out
  of the input hash: the kubelet updates the mounted files and the pods do not roll (`:1804-1806`). The rotation runs
  at the first reconcile after the period has passed; the operator schedules no reconcile for it.
- **The catalog is two resource kinds.** Every service operator declares its service and its endpoints with a
  `KeystoneService` and a `KeystoneEndpoint`; the controller of `KeystoneService` watches only its own resources
  (`keystone-operator/internal/controller/keystoneservice_controller.go:252-256`), so an endpoint changed with
  `openstack endpoint set` stays wrong until that resource is reconciled again.
- **Passwords do not follow.** The service users are created once and then reused as they are
  (`lib-common/modules/openstack/user.go:58-61`): a password changed in `osp-secret` is rendered into the services'
  configuration but never set on the Keystone user.
- **Two Jobs and a CronJob:** `keystone-db-sync` and `keystone-bootstrap`, which run again only when their pod template
  changes, and `keystone-cron`, which flushes expired trusts every hour by default
  (`keystone-operator/api/v1beta1/keystoneapi_types.go:118-130`,
  `keystone-operator/internal/keystone/cronjob.go:87-91`).

## Where to look

### Operate

- **Inspect:** `oc get keystoneapi,keystoneservice,keystoneendpoint -n openstack`;
  `oc logs -n openstack deployment/keystone`.
- **Change its configuration:** `customServiceConfig` in `spec.keystone.template`
  ([Change service configuration](../docs/operations/04-change-service-configuration.md)).
- **Restart:** delete the pod; it was ready again after about 35 seconds on the lab [LAB: 2026-11-11].
- **Credentials and endpoints from the client pod:**
  [Where is the admin client and which credentials does it use?](../docs/knowledge-base/openstack-identity-and-tenants.md#where-is-the-admin-client-and-which-credentials-does-it-use).

### Impact and risk

- **A password change is a two-step change:** change the Secret, then set the same password on the Keystone user with
  the client; in between the service fails its calls to Keystone. On the lab Placement answered 503 while every condition was
  `True` [LAB: 2026-11-11] ([Passwords and secrets](../docs/operations/07-passwords-and-secrets.md)).
- **The admin password** is the key named by `passwordSelectors.admin`, `AdminPassword` by default
  (`keystone-operator/api/v1beta1/keystoneapi_types.go:143-147`) [CODE].
- **Replicas:** 1 by default, 0 to 32 (`keystone-operator/api/v1beta1/keystoneapi_types.go:100-105`) [CODE]. With one
  replica, a restart is a short outage of every API, since every request validates its token.

### Dependencies

- **Before it renders:** `osp-secret`, its database and account, its `TransportURL`, a ready Memcached
  ([Component dependencies §1](dependencies.md#1-creation-and-readiness)).
- **After it is ready:** every other service operator waits for Keystone to answer before its own `KeystoneService`
  and `KeystoneEndpoint` become ready.
- In a minor update Keystone is updated alone, after Memcached and before the rest of the control plane
  ([Reconciliation flow §4](../concepts/reconciliation-flow.md#4-the-minor-update-sequence)).

### Evidence

- The rendered files: `keystone.conf`, `custom.conf`, `httpd.conf`, `ssl.conf`, `my.cnf`, `keystone-api-config.json`
  [LAB: 2026-11-11].
- The experiments with manual changes: [Manual changes reverted](../docs/troubleshooting/manual-changes-reverted.md).

### Known limits and open points

- How late a Fernet rotation can run when nothing wakes the controller was not measured [NOT AVAILABLE].
- Whether a token issued just before a rotation stays valid on every pod while the kubelet updates the mounted files
  was not tested with several replicas [NOT AVAILABLE].

## Service card

| Item | Value |
|---|---|
| Operator | `keystone-operator` |
| Resources | `KeystoneAPI`; `KeystoneService`, `KeystoneEndpoint` (from every service operator) |
| Section of `OpenStackControlPlane` | `spec.keystone.template` |
| Workload | Deployment `keystone`, container `keystone-api` |
| Jobs | `keystone-db-sync`, `keystone-bootstrap`; CronJob `keystone-cron` (trust flush, hourly) |
| Secrets | `keystone-config-data`, `keystone-scripts`, `keystone` (Fernet and credential keys) |
| Storage | None |
| Input hash | Rendered configuration, `osp-secret`, CA bundle, TLS Secrets; not the Fernet keys |

## Related

- [Reconciliation flow](../concepts/reconciliation-flow.md) — its reconcile, step by step
- [Memcached](memcached.md) — its token cache
- [Passwords and secrets](../docs/operations/07-passwords-and-secrets.md) — the two-step change
- [Keystone (Kolla-Ansible 2026.1)](../../day2/2026.1/components/keystone/) — the same service deployed by
  Kolla-Ansible
