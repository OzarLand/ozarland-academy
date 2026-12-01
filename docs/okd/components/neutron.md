---
title: "Neutron"
description: "The study of Neutron on OKD: neutron-operator, neutron-server alone with ML2/OVN, the agent Secrets it renders for the data plane, and MTU."
tags: [neutron, ovn, ml2, metadata, dataplane, mtu]
---

# Neutron

This page is the starting point for Neutron, run by `neutron-operator` from the `NeutronAPI` resource that
`openstack-operator` creates out of `spec.neutron.template`. Only `neutron-server` runs on the control plane, as the
Deployment `neutron`. The defaults are the ML2 core plugin with the `ovn` mechanism driver and 1 replica
(`neutron-operator/api/v1beta1/neutronapi_types.go:97-129`) [CODE]. There are no L3, DHCP or Open vSwitch agents: OVN
provides those functions, and the only Neutron agent of the lab is the OVN metadata agent on the compute node
[LAB: 2026-11-12].

What sets it apart [CODE]:

- **It renders the agents' configuration for the data plane.** For each agent kind it writes a Secret
  `<neutronapi>-<agent>-neutron-config`, among them `neutron-ovn-metadata-agent-neutron-config`
  (`neutron-operator/internal/controller/neutronapi_controller.go:1494-1512`). The data plane service
  `neutron-metadata` reads that Secret, `nova-metadata-neutron-config` and an optional `neutron-metadata-extra-config`
  (`openstack-operator/config/services/dataplane_v1beta1_openstackdataplaneservice_neutron_metadata.yaml:1-13`). A
  change reaches the nodes only with a data plane run.
- **It follows the OVN databases.** The controller watches the `OVNDBCluster` resources and reads the NB and SB
  addresses from them (`neutron-operator/internal/controller/neutronapi_controller.go:355,1565`).
- **It is attached to internalapi** on the lab, through `networkAttachments`, and gets the real MTU through
  `customServiceConfig` (`lab/deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl:155-169`).

## Where to look

### Operate

- **Inspect:** `oc get neutronapi -n openstack`; `openstack network agent list` shows an `OVN Controller Gateway
  agent` and an `OVN Metadata agent` per compute node [LAB: 2026-11-12].
- The lab records on networking: [OpenStack networking with OVN](../reference/knowledge-base/openstack-networking-ovn.md).
- **MTU:** `global_physnet_mtu` and `path_mtu` are set from the lab's tenant MTU; the chain is explained in the
  [architecture](../installation/architecture.md#mtu).

### Impact and risk

- **A configuration change of the agents is two steps:** the operator re-renders the Secret at once, the nodes get it
  at the next run of `neutron-metadata`.
- **A database restore** leaves Neutron and the OVN NB database out of step
  ([How do I detect and repair Neutron and OVN after a restore?](../reference/knowledge-base/backup-and-restore-drills.md#how-do-i-detect-and-repair-neutron-and-ovn-after-a-restore))
  [LAB: 2026-11-12].

### Dependencies

- Galera, RabbitMQ (`messagingBus`), Memcached, Keystone, the OVN NB and SB databases
  (`neutron-operator/api/v1beta1/neutronapi_types.go:62-94`) [CODE].
- Nova calls it for every port; the metadata agent on each node calls `nova-metadata`.

### Known limits and open points

- The OVN agents' late reconnection after a DNS outage is described in [OVN](ovn.md#known-limits-and-open-points).
- Provider networks other than the lab's flat network on ctlplane were not tried [NOT AVAILABLE].

## Service card

| Item | Value |
|---|---|
| Operator | `neutron-operator` |
| Resource | `NeutronAPI` |
| Section of `OpenStackControlPlane` | `spec.neutron.template` |
| Workload | Deployment `neutron` (`neutron-server`) |
| Plugin | ML2 with the `ovn` mechanism driver |
| Secrets for the data plane | `neutron-ovn-metadata-agent-neutron-config` and the other `<neutronapi>-<agent>-neutron-config` |
| Storage | None |

## Related

- [OVN](ovn.md) — the databases it writes to
- [Data plane](dataplane.md) — the `neutron-metadata` service on the nodes
- [Neutron (Kolla-Ansible 2026.1)](../../day2/2026.1/components/neutron/) — the same service deployed by Kolla-Ansible
