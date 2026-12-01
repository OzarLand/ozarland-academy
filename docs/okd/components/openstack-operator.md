---
title: "openstack-operator"
description: "The study of openstack-operator: the init Deployment, the operators it installs, the control plane, version, data plane, client and backup controllers."
tags: [operators, olm, controlplane, openstackversion, dataplane, backup]
---

# openstack-operator

This page is the starting point for `openstack-operator`, the operator at the top of the chain. It is the only one
that OLM installs; it then installs the others and drives them through the resources it writes. The study reads it at
`fdd663b`, the last `18-stable` commit before the build of 2026-11-09 ([Conventions](../start/conventions.md)).

It has two halves [CODE]:

- **The init Deployment** `openstack-operator-controller-init`, carried by the CSV, reconciles one `OpenStack` resource
  in `openstack-operators`. It applies the CRDs and the RBAC once per operator image, then the Deployments of
  `openstack-operator` and of the service operators
  (`openstack-operator/internal/controller/operator/openstack_controller.go:574-596`). The operator images are pinned
  by digest in its environment, twenty of them
  (`openstack-operator/config/operator/manager_operator_images.yaml:14-55`). On the lab: 21 operator Deployments,
  `openstack-operator` and `infra-operator` with 512Mi, the others with 256Mi [LAB: 2026-11-12].
- **The manager** `openstack-operator-controller-manager` runs eight controllers
  (`openstack-operator/internal/controller/`): `OpenStackControlPlane` and `OpenStackVersion` (core),
  `OpenStackDataPlaneNodeSet`, `OpenStackDataPlaneDeployment` and `OpenStackDataPlaneService` (data plane),
  `OpenStackClient`, `OpenStackBackupConfig`, and the `OpenStack` controller of the init half.

## Where to look

### Operate

- **Inspect the chain:** `oc get subscription,installplan,csv -n openstack-operators`, then
  `oc get openstack -n openstack-operators`, then `oc get deploy -n openstack-operators`
  ([How are the OpenStack operators installed?](../reference/knowledge-base/okd-olm-and-operators.md#how-are-the-openstack-operators-installed-and-how-do-i-check-every-link-of-the-chain)).
- **Stop or resize one operator:** `operatorOverrides` in the `OpenStack` resource, with a name, `replicas`,
  resources and tolerations (`openstack-operator/api/operator/v1beta1/openstack_types.go:179-212`) [CODE]. Scaling the
  Deployment by hand does not hold: the init controller writes it back [LAB: 2026-11-11]
  ([How do I switch off or resize individual operators?](../reference/knowledge-base/okd-olm-and-operators.md#how-do-i-switch-off-or-resize-individual-operators-operatoroverrides)).
- **Read its logs:** `oc logs -n openstack-operators deploy/openstack-operator-controller-manager`.

### Impact and risk

- **It owns every service resource.** A manual edit of `KeystoneAPI` and the others is overwritten at the next
  reconcile ([Operators, CRDs and reconciliation](../concepts/operators-crds-and-reconciliation.md#the-operator-hierarchy-in-this-lab)).
- **It decides the images.** The image of each service is taken from `OpenStackVersion`
  (`openstack-operator/internal/openstack/keystone.go:137`) [CODE]; the default images are the 2023.1 Antelope images
  under a moving tag (`openstack-operator/config/operator/default_images.yaml:172-175`) [CODE].
- **An operator upgrade does not update the services.** Approving an InstallPlan replaces the operators; the
  services change only when `targetVersion` is set
  ([Reconciliation flow §4](../concepts/reconciliation-flow.md#4-the-minor-update-sequence)).

### Dependencies

- **Above it:** OLM, its `Subscription` (`Manual` approval on the lab) and the catalog
  ([OKD in brief](../concepts/okd-in-brief.md#operator-lifecycle-manager)).
- **Below it:** every service operator, through the resources it writes; the order of creation is in
  [Reconciliation flow §1](../concepts/reconciliation-flow.md#1-how-the-order-is-decided).
- **Backup labels:** the `OpenStackBackupConfig` that the control plane creates
  (`openstack-operator/internal/controller/core/openstackcontrolplane_controller.go:290-301`) labels the Secrets,
  ConfigMaps and NetworkAttachmentDefinitions that have no owner, that is the ones you provided, with
  `backup.openstack.org/*` labels and a restore order
  (`openstack-operator/internal/controller/backup/openstackbackupconfig_controller.go:87-128`,
  `lib-common/modules/common/backup/labels.go:35-42`) [CODE]. Whether a backup tool of the lab used them is
  [NOT AVAILABLE].

### Evidence

- The install chain, the logs and the garbage left behind:
  [OLM and operators](../reference/knowledge-base/okd-olm-and-operators.md) [LAB: 2026-11-12].
- Manual edits reverted: [Manual changes reverted](../troubleshooting/manual-changes-reverted.md) [LAB: 2026-11-11].

### Known limits and open points

- Three commits reached `18-stable` after the studied build: new default exporter images (`f444ac9`), RBAC for
  `rabbitmqclusters` (`adc61ed`) and the removal of legacy OLM references (`9cce3fa`). They are named, not studied
  ([Method and limits](../reference/method-and-limits.md)).
- No newer bundle was offered during the lab, so a real operator upgrade was not observed [LAB: 2026-11-12]
  ([Operator upgrade](../operations/upgrade-the-operators.md)).

## Service card

| Item | Value |
|---|---|
| Installed by | OLM, `Subscription` `openstack-operator` in `openstack-operators` |
| Deployments | `openstack-operator-controller-init` (from the CSV), `openstack-operator-controller-manager` |
| Resources it reconciles | `OpenStack`, `OpenStackControlPlane`, `OpenStackVersion`, `OpenStackDataPlaneNodeSet`, `OpenStackDataPlaneDeployment`, `OpenStackDataPlaneService`, `OpenStackClient`, `OpenStackBackupConfig` |
| Resources it writes | The `OpenStack*` resource of every enabled service, the infrastructure resources, the Ansible Jobs of the data plane |
| Operators it installs | Twenty, pinned by digest |
| Studied commit | `fdd663b` (`18-stable`, 2026-11-09) |

## Related

- [Operators, CRDs and reconciliation](../concepts/operators-crds-and-reconciliation.md) — the layering
- [Reconciliation flow](../concepts/reconciliation-flow.md) — what its controllers run, in order
- [Data plane](dataplane.md) — its data plane half in detail
