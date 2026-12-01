---
title: "Services not deployed"
description: "The services the lab disables, why, what disabling and enabling do in the operator sources, and what the study cannot say about them."
tags: [horizon, cinder, swift, telemetry, enable, disable]
---

# Services not deployed

The lab manifest disables eleven sections: Horizon, Cinder, Swift, Barbican, Telemetry, Heat, Manila, Ironic,
Octavia, Designate and Redis (`lab/deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl:244-269`) [CODE].
The reasons are the memory budget of a 32 GB node, no storage backend for Cinder and Swift, and, for Telemetry, an
image hosted on a registry that requires a vendor account
([architecture](../installation/architecture.md#software-layers)). Their operators are installed all the same, so each can be
enabled by a change of `OpenStackControlPlane`.

What the sources say about the switch [CODE]:

- **Disabling deletes the service resource.** A section with `enabled: false` makes the control plane delete the
  service resource and remove its conditions (`openstack-operator/internal/openstack/keystone.go:32-39` shows the step
  for Keystone; every service has the same one). The resource owns its Deployment, Jobs and Secrets, so they go too.
- **Disabling does not drop the database.** Deleting a `MariaDBDatabase` only removes finalizers
  (`mariadb-operator/internal/controller/mariadbdatabase_controller.go:123-139`): the schema stays in Galera, and
  enabling the service again finds it.
- **Disabling does not clean the catalog of other services** beyond what the service's own `KeystoneService` and
  `KeystoneEndpoint` remove when they are deleted; what each operator's finalizer removes was not read service by
  service [NOT AVAILABLE].

## Where to look

### Operate

- **Enable a service:** Horizon is the worked example. On the lab a `Horizon` resource, a Deployment and a Route named
  `horizon` appeared within about a minute, and it was disabled again [LAB: 2026-11-11]
  ([Enable a service](../operations/enable-a-service.md)).
- **Telemetry without the vendor image:** override that image in `OpenStackVersion`
  (`spec.customContainerImages`, `openstack-operator/api/core/v1beta1/openstackversion_types.go:47`) [CODE]; not tried.

### Impact and risk

- Enabling Horizon rolled the Glance pod once on the lab [LAB: 2026-11-11]: enabling a service can touch others.
- Cinder and Swift need a storage backend; enabling them on the lab as it is would leave their resources not ready.

### Known limits and open points

- None of these services was studied in its operator's source; their behaviour is [NOT AVAILABLE] beyond the switch
  above.

## Service card

| Service | Operator | Section | Lab | Blocking reason |
|---|---|---|---|---|
| Horizon | `horizon-operator` | `spec.horizon` | Disabled; enabled once and disabled again | Memory |
| Cinder | `cinder-operator` | `spec.cinder` | Disabled | No storage backend |
| Swift | `swift-operator` | `spec.swift` | Disabled | No storage backend |
| Barbican | `barbican-operator` | `spec.barbican` | Disabled | Memory |
| Telemetry | `telemetry-operator` | `spec.telemetry` | Disabled | Image from a vendor registry |
| Heat | `heat-operator` | `spec.heat` | Disabled | Memory |
| Manila | `manila-operator` | `spec.manila` | Disabled | Memory, storage |
| Ironic | `ironic-operator` | `spec.ironic` | Disabled | No bare metal |
| Octavia | `octavia-operator` | `spec.octavia` | Disabled | Memory |
| Designate | `designate-operator` | `spec.designate` | Disabled | Memory |
| Redis | `infra-operator` | `spec.redis` | Disabled | Not used by the deployed services |

## Related

- [Enable a service](../operations/enable-a-service.md) — the procedure
- [Architecture](../installation/architecture.md#software-layers) — the choices of the lab
