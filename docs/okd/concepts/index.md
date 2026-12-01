---
title: "Architecture and concepts"
description: "Entry to the OKD concept pages: from Kolla-Ansible to operators, the Kubernetes objects, reconciliation, configuration, the two halves and OKD itself."
tags: [operators, reconciliation, kubernetes, dataplane, okd]
---

# Architecture and concepts

How OpenStack is deployed and operated when the operators of `openstack-k8s-operators` (`18-stable`) manage it on
OKD. The pages are written for an engineer who already runs OpenStack with Kolla-Ansible: every Kubernetes object is
shown on an OpenStack service of the lab, and every behaviour of the operators is read in their sources. The one idea
to take away: you no longer run a deployment tool. You declare the platform in one object, `OpenStackControlPlane`,
and the operators keep the running services identical to it. **Write at the top, read everywhere.**

<img src="../assets/images/S6-compare.webp" width="1536" height="1024" loading="lazy" alt="Jo, holding a crate, LUMO and Kest stand behind two scale models of the same size: a timber workshop and a stone citadel with brass gears.">

## Pages

<div class="grid cards" markdown>

- **[From Kolla-Ansible to operators](from-kolla-to-operators.md)** — What stays the same (the images are Kolla images,
  started by `kolla_start` with a `config.json`) and what changes, with a translation table from `globals.yml`,
  `passwords.yml` and the `kolla-ansible` commands to the resources and loops that replace them.
- **[Kubernetes building blocks](kubernetes-building-blocks.md)** — Pod, Deployment, StatefulSet, Job, Service, Route,
  Secret and volume claim, each seen on a real OpenStack service of the lab, with its Kolla-Ansible counterpart.
- **[Operators, CRDs and reconciliation](operators-crds-and-reconciliation.md)** — What an operator does, how the
  OpenStack operators are layered, why manual edits do not last, and where the bridge to OpenStack is one-way.
- **[Reconciliation flow](reconciliation-flow.md)** — What runs when: one pass of the control plane, the steps inside a
  service operator, what rolls a pod or runs a Job again, the minor update sequence and one data plane run. The
  counterpart of the Kolla-Ansible deployment execution flow.
- **[Configuration, secrets and data](configuration-secrets-and-data.md)** — Where `keystone.conf` comes from, where
  the passwords live, the three layers of configuration, TLS, and which data survives.
- **[Service lifecycle reference](service-lifecycle-reference.md)** — One card per service of the lab: operator,
  resources, workload, storage, jobs, and what is particular about its lifecycle.
- **[Control plane and data plane](control-plane-and-data-plane.md)** — What runs on OKD, what runs on the compute
  nodes, how a data plane run works, and the networks between the two halves.
- **[OKD in brief](okd-in-brief.md)** — Just enough OKD to operate OpenStack on it: cluster health, appliance nodes,
  OLM, Routes, SCCs and the single-node lab.

</div>

The first three pages are enough to start the operations guide. The others are references you will come back to.

## Lab baseline

| Item | Value |
|---|---|
| Cluster | Single-node OKD 4.22 (CentOS Stream CoreOS) |
| OpenStack operator | `openstack-operator`, branch `18-stable`, build of 2026-11-09 (bundle `v0.8.0`) |
| OpenStack services | 2023.1 Antelope images (`current-podified`) |
| Data plane node OS | CentOS Stream 9 |
| Namespaces | `openstack-operators` for the operators, `openstack` for the services |
| Main resources | `OpenStackControlPlane/openstack`, `OpenStackDataPlaneNodeSet/openstack-edpm` |
| Services deployed | Galera, RabbitMQ, Memcached, DNS, Keystone, Placement, Glance, Neutron with OVN, Nova |

The sources read and the labels used are described in [Conventions](../start/conventions.md); what the study could not
read is in [Method and limits](../reference/method-and-limits.md).

## Related

- [Conventions](../start/conventions.md) — the evidence labels and the impact classes
- [Glossary](../reference/glossary.md) — the terms these pages use
- [Architecture of the lab](../installation/architecture.md) — machines, networks and the services left out
- [Architecture and concepts (Kolla-Ansible 2026.1)](../../day2/2026.1/concepts/) — the same questions for
  Kolla-Ansible
