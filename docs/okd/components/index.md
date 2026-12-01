---
title: "Components"
description: "One page per component of the OKD study, with its operator, resources, workload and storage, plus the pages on dependencies and on the services not deployed."
tags: [operators, galera, rabbitmq, memcached, ovn, keystone, glance, placement, nova, neutron, dataplane, okd]
---

# Components

The entry point by component: the operator at the top, four infrastructure components, five OpenStack services, the
data plane and the OKD platform. Each page says where the study covers the component, lists what the sources show and
what stays open, and ends with its service card. Two more pages cut across them:
[Component dependencies](dependencies.md) and [Services not deployed](not-deployed.md).


## Operators and platform

| Component | Operator | Resources | Runs as | Page |
|---|---|---|---|---|
| openstack-operator | (installed by OLM) | `OpenStack`, `OpenStackControlPlane`, `OpenStackVersion`, data plane resources | Deployments in `openstack-operators` | [openstack-operator](openstack-operator.md) |
| OKD platform | (cluster operators) | — | Single node `okd-0` | [OKD platform](okd-platform.md) |
| Data plane | `openstack-operator` | `OpenStackDataPlaneNodeSet`, `OpenStackDataPlaneDeployment`, `OpenStackDataPlaneService` | Ansible Jobs; podman and systemd on the nodes | [Data plane](dataplane.md) |

## Infrastructure

| Component | Operator | Resources | Runs as | Persistent data | Page |
|---|---|---|---|---|---|
| Galera | `mariadb-operator` | `Galera`, `MariaDBDatabase`, `MariaDBAccount`, `GaleraBackup`, `GaleraRestore` | StatefulSet per instance | Yes | [Galera](galera.md) |
| RabbitMQ | `infra-operator` | `RabbitMq`, `TransportURL` | StatefulSet per instance | Yes | [RabbitMQ](rabbitmq.md) |
| Memcached | `infra-operator` | `Memcached` | StatefulSet | No | [Memcached](memcached.md) |
| OVN | `ovn-operator` | `OVNDBCluster`, `OVNNorthd`, `OVNController` | StatefulSets; `ovn_controller` on the nodes | Yes | [OVN](ovn.md) |

## OpenStack services

| Service | Operator | Resources | Runs as | Persistent data | Page |
|---|---|---|---|---|---|
| Keystone | `keystone-operator` | `KeystoneAPI`, `KeystoneService`, `KeystoneEndpoint` | Deployment | No | [Keystone](keystone.md) |
| Glance | `glance-operator` | `Glance`, `GlanceAPI` | StatefulSet per API | Yes (file store) | [Glance](glance.md) |
| Placement | `nova-operator` | `PlacementAPI` | Deployment | No | [Placement](placement.md) |
| Nova | `nova-operator` | `Nova`, `NovaAPI`, `NovaScheduler`, `NovaMetadata`, `NovaCell`, `NovaConductor`, `NovaNoVNCProxy` | StatefulSets; `nova_compute` on the nodes | No | [Nova](nova.md) |
| Neutron | `neutron-operator` | `NeutronAPI` | Deployment; metadata agent on the nodes | No | [Neutron](neutron.md) |

Horizon, Cinder, Swift, Barbican, Telemetry, Heat, Manila, Ironic, Octavia, Designate and Redis are disabled on the
lab: [Services not deployed](not-deployed.md).

## How to read a service card

| Row | Meaning |
|---|---|
| Operator | The Deployment in `openstack-operators` that reconciles the component |
| Resources | The custom resources of the component; the first one is created by `openstack-operator` |
| Section of `OpenStackControlPlane` | Where you change it; the operator copies it into the resource |
| Workload | The Kubernetes object that runs the pods, and its name on the lab |
| Storage | The volume claims, and whether they hold the only copy of the data |
| The other rows | What sets the component apart, read in its sources |

## Related

- [Architecture and concepts](../concepts/index.md) — the model the components share
- [Service lifecycle reference](../concepts/service-lifecycle-reference.md) — the short card of each service, with its
  lab timings
- [Components (Kolla-Ansible 2026.1)](../../day2/2026.1/components/) — the same entry point for Kolla-Ansible
