---
title: "OVN"
description: "The study of OVN on OKD: ovn-operator, the NB and SB database clusters, northd, ovn-controller only on compute nodes, and how they find the SB database."
tags: [ovn, neutron, ovsdb, dataplane, dns, bugs]
---

# OVN

This page is the starting point for the OVN of Neutron, run by `ovn-operator` from the `OVNDBCluster`, `OVNNorthd`
and `OVNController` resources that `openstack-operator` creates out of `spec.ovn.template`. It is not OVN-Kubernetes,
the network plugin of OKD, which lives in `openshift-ovn-kubernetes`: the two are independent. The lab declares two
database clusters, `ovndbcluster-nb` and `ovndbcluster-sb`, each with a 5Gi volume and a pod interface on internalapi
(`lab/deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl:180-198`) [CODE].

What sets it apart from the `ovn-db` and `ovn-controller` roles of Kolla-Ansible [CODE]:

- **No `ovn-controller` on the control plane** unless `nicMappings` is declared: without it the operator deletes the
  `OVNController` resource and marks it ready
  (`openstack-operator/internal/openstack/ovn.go:414-430`). On the lab `ovn-controller` runs only on the compute node,
  as the podman container `ovn_controller` deployed by the data plane service `ovn` [LAB: 2026-11-12].
- **The volumes are kept.** The database StatefulSets retain their claims when they are deleted or scaled down
  (`ovn-operator/internal/ovndbcluster/statefulset.go:236,253-256`).
- **Some settings change without a restart.** The election timer, the inactivity probe and the log level are applied
  by Jobs at run time, not through the pod template
  (`ovn-operator/internal/controller/ovndbcluster_controller.go:1135-1150`). Defaults: 1 replica, election timer
  10000 ms, inactivity probe 60000 ms (`ovn-operator/api/v1beta1/ovndbcluster_types.go:76-107`).

## Where to look

### Operate

- **Inspect:** `oc get ovndbcluster,ovnnorthd -n openstack`; `oc get pods -n openstack -l service=ovsdbserver-sb`.
  On the compute node: `sudo podman logs --tail 50 ovn_controller`
  ([Control plane and data plane](../concepts/control-plane-and-data-plane.md#what-runs-on-a-compute-node)).
- **Restart the agents of a compute node:** `systemctl restart edpm_ovn_controller edpm_ovn_metadata_agent` on the
  node.
- The lab records on OVN and Neutron: [OpenStack networking with OVN](../reference/knowledge-base/openstack-networking-ovn.md).

### Impact and risk

- **The compute nodes depend on the control plane's DNS to reach the SB database.** The address handed to them is a
  name, `ssl:ovsdbserver-sb.openstack.svc:6642`, built from the Service name
  (`ovn-operator/internal/ovndbcluster/dnsdata.go:64-70`). The operator publishes that name with the pod's internalapi
  address in a `DNSData` record (`ovn-operator/internal/ovndbcluster/dnsdata.go:16-47`), which `dnsmasq-dns` serves to
  the nodes [CODE]. When `dnsmasq-dns` is away, the agents lose the database (below).
- In a minor update OVN goes first, then waits for a data plane run of the `ovn` service before anything else
  ([Reconciliation flow §4](../concepts/reconciliation-flow.md#4-the-minor-update-sequence)).

### Dependencies

- **To the data plane:** the operator writes the address into the ConfigMap `ovncontroller-config`
  (`ovn-operator/internal/controller/ovndbcluster_controller.go:1069-1111`), a data source of the data plane service
  `ovn` (`openstack-operator/config/services/dataplane_v1beta1_openstackdataplaneservice_ovn.yaml:1-25`) [CODE]. A
  change of that ConfigMap reaches the nodes only with a new data plane deployment that runs `ovn`.
- **From Neutron:** `neutron-server` connects to the NB and SB databases over the pod network.
- **Geneve:** instance traffic between chassis goes over the `tenant` network, port 6081/udp [LAB: 2026-11-12].

### Evidence

- The reboot case where the metadata agent did not reconnect:
  [Node and OKD runbook](../troubleshooting/node-and-okd.md) [LAB: 2026-11-11].
- Repairing Neutron and OVN after a database restore:
  [Backup and restore drills](../reference/knowledge-base/backup-and-restore-drills.md#how-do-i-detect-and-repair-neutron-and-ovn-after-a-restore)
  [LAB: 2026-11-12].

### Known limits and open points

- **Agents stay disconnected for up to 15 minutes after a DNS outage.** When `dnsmasq-dns` was away for more than
  about a minute, `ovn_controller` and `ovn_metadata_agent` kept failing after the name resolved again and reconnected
  only about 15 minutes later; a restart of the two units reconnected them in seconds [LAB: 2026-11-14]. The Unbound
  file that edpm-ansible mounts for the agents lowers only `cache-max-negative-ttl` to 30 seconds
  (`edpm-ansible/roles/edpm_neutron_metadata/defaults/main.yml:30-37`) [CODE]; on the lab the delay matched the
  libunbound `infra-host-ttl` default of 900 seconds, and `infra-keep-probing: yes` or `infra-host-ttl: 60` in that
  file brought the reconnection under a minute [LAB: 2026-11-14]. After any outage of the control plane's DNS, restart
  the two units on every compute node.
- Whether a three-replica database cluster survives the loss of one pod without a client reconnection was not tried
  [NOT AVAILABLE].

## Service card

| Item | Value |
|---|---|
| Operator | `ovn-operator` |
| Resources | `OVNDBCluster` (one NB, one SB), `OVNNorthd`, `OVNController` (absent without `nicMappings`) |
| Section of `OpenStackControlPlane` | `spec.ovn.template` (`ovnDBCluster`, `ovnNorthd`, `ovnController`) |
| Workloads | StatefulSets `ovsdbserver-nb`, `ovsdbserver-sb`; `ovn-northd` |
| Storage | Claims `ovndbcluster-nb-etc-ovn-ovsdbserver-nb-0`, `ovndbcluster-sb-etc-ovn-ovsdbserver-sb-0`, retained |
| Address for the nodes | `ssl:ovsdbserver-sb.openstack.svc:6642`, resolved by `dnsmasq-dns` to the pod's internalapi address |
| On the compute node | `ovn_controller` and `ovn_metadata_agent`, units `edpm_ovn_controller`, `edpm_ovn_metadata_agent` |

## Related

- [Neutron](neutron.md) — the only user of this OVN
- [Data plane](dataplane.md) — the `ovn` and `neutron-metadata` services on the nodes
- [Control plane and data plane](../concepts/control-plane-and-data-plane.md#networks) — why the nodes need a name
- [OVN (Kolla-Ansible 2026.1)](../../day2/2026.1/components/ovn/) — the same component deployed by Kolla-Ansible
