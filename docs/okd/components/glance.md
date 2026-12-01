---
title: "Glance"
description: "The study of Glance on OKD: glance-operator, the API layouts, a file store on a volume, a layout that cannot change, and the nightly database purge."
tags: [glance, images, storage, layout, cronjob]
---

# Glance

This page is the starting point for Glance, run by `glance-operator` from the `Glance` resource that
`openstack-operator` creates out of `spec.glance.template`. A `Glance` holds one or more APIs under `glanceAPIs`;
the operator creates a `GlanceAPI` resource and a StatefulSet named `glance-<api>-<type>` for each
(`glance-operator/internal/controller/glance_controller.go:1039`) [CODE]. The lab has one API, `default`, of type
`single`, with images on a 10Gi volume through the `file` backend
(`lab/deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl:118-150`) [CODE]: hence the StatefulSet
`glance-default-single` and its pod `glance-default-single-0`.

What sets it apart [CODE]:

- **The layout is fixed at creation.** `type` is `split` by default (one public and one internal API), `single` or
  `edge` (`glance-operator/api/v1beta1/common_types.go:97-100`). The webhook refuses a change of `type` on an existing
  API (`glance-operator/api/v1beta1/glance_webhook.go:418-446`) and refuses `split` with a `file` backend
  (`glance-operator/api/v1beta1/glance_webhook.go:181-198`). The same webhook warns that `split` is deprecated.
- **No `storageRequest`, no volume.** Without it the operator marks the storage external and creates no claim
  (`glance-operator/api/v1beta1/glance_webhook.go:96-99`, `glance-operator/internal/glanceapi/statefulset.go:270-286`).
  With it, the claim is a template of the StatefulSet: with one replica, it is the only copy of the images.
- **The backend is configuration.** `enabled_backends` and `[glance_store]` come from `customServiceConfig`; the
  operator does not create a store.
- **A nightly purge:** a CronJob purges database records older than 30 days, at `1 0 * * *` by default
  (`glance-operator/api/v1beta1/glance_types.go:171-182`).

## Where to look

### Operate

- **Inspect:** `oc get glance,glanceapi -n openstack`; `oc get pods -n openstack -l service=glance`.
- **Where an uploaded image lands on the node:**
  [Where does Glance store an uploaded image on the node?](../reference/knowledge-base/openstack-identity-and-tenants.md#where-does-glance-store-an-uploaded-image-on-the-node)
  [LAB: 2026-11-12].
- **Restart:** delete `glance-default-single-0`; uploads in progress fail.

### Impact and risk

- **Changing the layout means a new API entry**, with a new StatefulSet and a new volume, and moving the images by
  hand [CODE: the webhook above]. Choose the layout once.
- **Deleting the claim deletes every image** of a file store. A database restore does not bring image files back,
  and leaves files that no image references
  ([Which image files are left in the Glance store after a restore?](../reference/knowledge-base/backup-and-restore-drills.md#which-image-files-are-left-in-the-glance-store-after-a-restore))
  [LAB: 2026-11-12].
- Enabling or disabling Horizon rolled the Glance pod once on the lab [LAB: 2026-11-11]; the cause was not read
  [NOT AVAILABLE].

### Dependencies

- Galera (`databaseInstance`), Memcached, Keystone (`keystoneEndpoint` names the API registered in the catalog),
  and optionally a notification bus (`glance-operator/api/v1beta1/glance_types.go:53-150`) [CODE].
- Nova reaches it through the internal endpoint on the shared MetalLB address [LAB: 2026-11-12].

### Known limits and open points

- Swift and Cinder backends were not available on the lab; their behaviour is [NOT AVAILABLE].
- The image cache (`imageCache.size`) adds a second claim (`glance-operator/internal/glanceapi/statefulset.go:279-286`)
  [CODE]; it was not enabled on the lab.

## Service card

| Item | Value |
|---|---|
| Operator | `glance-operator` |
| Resources | `Glance`, `GlanceAPI` (one per entry of `glanceAPIs`) |
| Section of `OpenStackControlPlane` | `spec.glance.template` |
| Workload | StatefulSet `glance-<api>-<type>`, parallel pod management (`glance-operator/internal/glanceapi/statefulset.go:164`) |
| Storage | Claim template when `storage.storageRequest` is set; none otherwise |
| Layout | `split` (default, deprecated), `single`, `edge`; fixed once created |
| Lab | API `default`, `single`, file store on 10Gi |
| CronJobs | Database purge, `1 0 * * *`, 30 days |

## Related

- [Configuration, secrets and data](../concepts/configuration-secrets-and-data.md#persistent-data) — what survives
- [Backup and restore](../operations/backup-and-restore.md) — the images are not in the database backup
- [Glance (Kolla-Ansible 2026.1)](../../day2/2026.1/components/glance/) — the same service deployed by Kolla-Ansible
