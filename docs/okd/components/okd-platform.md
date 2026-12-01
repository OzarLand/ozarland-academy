---
title: "OKD platform"
description: "The layer under OpenStack on the lab: a single OKD 4.22 node, OLM, MetalLB, cert-manager, local volumes, etcd, and the limits found running the operators."
tags: [okd, olm, metallb, cert-manager, storage, etcd, upgrade, bugs]
---

# OKD platform

This page is the starting point for the cluster under OpenStack. OKD itself was not read in source for this study:
its facts are lab observations or general platform behaviour, and the scripts of the lab are cited where they decide
something. The general introduction is [OKD in brief](../concepts/okd-in-brief.md); the lab's records are the
`okd-*` pages of the [knowledge base](../reference/knowledge-base/index.md).

The lab's platform [LAB: 2026-11-12]:

- **One node,** `okd-0`, OKD `4.22.0-okd-scos.10`, at the same time Kubernetes control plane and the only worker.
  A reboot stops the whole OpenStack control plane; instances on the compute nodes keep running.
- **Platform services installed from upstream manifests,** because the community catalog lacks them: cert-manager,
  MetalLB in layer 2 mode, and the definition of `FRRConfiguration` without the frr-k8s daemon
  (`lab/scripts/bastion/04-platform-services.sh:101-118`) [CODE].
- **Storage:** no provisioner. The StorageClass `local-storage` binds claims to twelve volumes created in advance,
  each a directory on the node (`lab/deployment/okd/storage/persistentvolume.yaml.tmpl:1-20`) [CODE]. etcd, images,
  logs and every OpenStack volume share one disk.
- **Operators:** installed by OLM from the `openstack-operator-index` catalog with `installPlanApproval: Manual`
  (`lab/deployment/openstack/operators/operators.yaml.tmpl:36-41`) [CODE].

## Where to look

### Operate

- **Cluster health first:** `oc get nodes`, `oc get clusteroperators`
  ([What are the 34 cluster operators for?](../reference/knowledge-base/okd-cluster-health-and-etcd.md#what-are-the-34-cluster-operators-for-and-which-ones-matter-to-openstack)).
- **etcd:** [How do I check etcd?](../reference/knowledge-base/okd-cluster-health-and-etcd.md#how-do-i-check-etcd-members-health-size-alarms-and-latency)
  and its backup ([Backup and restore §5.3](../operations/backup-and-restore.md#53-etcd-backup-okd)).
- **Node changes:** [How do I apply a MachineConfig on the single node?](../reference/knowledge-base/okd-node-maintenance.md#how-do-i-apply-a-machineconfig-on-the-single-node-and-what-happens-step-by-step)
  [LAB: 2026-11-12].
- **Storage:** [How is persistent storage provided?](../reference/knowledge-base/okd-storage.md#how-is-persistent-storage-provided-and-how-does-a-claim-find-its-volume).

### Impact and risk

- **A MachineConfig change is a reboot:** about six minutes of control plane outage per roll on the lab, then the OVN
  agents of the compute node may need a restart [LAB: 2026-11-12]
  ([OKD node maintenance](../operations/okd-node-maintenance.md)).
- **Do not drain the single node** as a routine step: there is nowhere for the pods to go, and Galera and RabbitMQ
  have no disruption budget with one replica ([Galera](galera.md)) [CODE].
- **One disk for everything:** a full disk stops etcd and the databases together
  ([etcd, images, logs and volumes share one disk](../reference/knowledge-base/okd-storage.md#etcd-images-logs-and-volumes-share-one-disk-what-are-the-risks-and-how-do-i-watch-it)).

### Known limits and open points

- **infra-operator needs the `FRRConfiguration` definition.** Its BGP controller watches `FRRConfiguration` with no
  check that the kind exists (`infra-operator/internal/controller/network/bgpconfiguration_controller.go:355-365`),
  while two other optional watches of the same operator are guarded by a lookup in the REST mapper
  (`infra-operator/internal/controller/rabbitmq/transporturl_controller.go:762`,
  `infra-operator/internal/controller/instanceha/instanceha_controller.go:878`) [CODE]. Without the definition the
  operator crash-loops, and with it DNS, Memcached and RabbitMQ management stop [LAB: 2026-11-11]. The lab installs the
  definition alone for that reason.
- **"No updates available" on 4.22.** A cluster installed with 4.22 keeps the release controller as update source and
  the channel `stable-scos-4`; with those settings `oc adm upgrade` reports no update, while the OKD update service
  offers 5.0 builds on its own channels [LAB: 2026-11-13]. Moving to 5.0 means changing the update source and the
  channel first, and checking that the OpenStack operators support the target ([OKD upgrade](../operations/okd-upgrade.md)).
- An unclean stop of the node, a real drain and a 4.22 to 5.0 update were not run [NOT AVAILABLE].

## Service card

| Item | Value |
|---|---|
| Distribution | OKD `4.22.0-okd-scos.10`, CentOS Stream CoreOS |
| Topology | Single node `okd-0` |
| Platform services | cert-manager, MetalLB (layer 2), `FRRConfiguration` definition only |
| Storage | StorageClass `local-storage`, twelve pre-created local volumes |
| Operator install | OLM, `Manual` approval |
| Update source | Release controller, channel `stable-scos-4` (as installed) |

## Related

- [OKD in brief](../concepts/okd-in-brief.md) — the platform for an OpenStack operator
- [OpenStack operator](openstack-operator.md) — what OLM installs
- [Node and OKD runbook](../troubleshooting/node-and-okd.md) — when the layer underneath fails
