---
title: "15. Four more services"
description: "Heat, Octavia, Barbican and Designate: orchestration, load balancing, secrets and DNS."
remember:
- "Heat creates and deletes a set of linked resources (a stack) from a template."
- "Octavia spreads connections over the members of a pool and takes failing members out."
- "Barbican stores secrets; Designate manages DNS zones and records. All four are optional, depending on the cloud."
quiz:
- q: "Which service would you use to describe two VMs, a network and a load balancer as one unit?"
  options:
  - "Heat"
  - "Barbican"
  - "Designate"
  answer: 0
  explain: "A Heat template describes a stack of linked resources, created in dependency order."
  see: "what-it-is-in-openstack"
- q: "Is every one of these services available on every OpenStack cloud?"
  options:
  - "Yes, they are part of every deployment"
  - "No, operators choose which to enable"
  answer: 1
  explain: "They are optional; check the catalog of your cloud."
  see: "what-it-is-in-openstack"
---

# 15. Four more services

The service of the team grows, and new needs appear. How do you create two machines, a network and a load balancer in one go,
and remove them the same way? How do you spread the visitors over several machines, and leave out the one that does not
answer? Where do you keep a certificate that nobody should leave in a file? How do visitors use a name instead of an
address?

OpenStack has one service for each of these questions. They are four different tools, and not every cloud has them.

> [!IMPORTANT]
> **Keep in mind.** These services are optional. Whether a cloud offers them, and how they behave, depends on what the
> operators enabled, the plugins and back ends they chose, and the policies they set.

## What it is in OpenStack

- **Heat** is orchestration: a **template** (HOT, in YAML) describes a set of linked resources, a **stack**, that Heat
  creates, updates and deletes together, in dependency order.
- **Octavia** is load balancing as a service: a **load balancer** with **listeners** and **pools** of **members**,
  with health monitors that take failing members out.
- **Barbican** is the key manager: it stores **secrets** (keys, certificates, passphrases) and controls who may read
  them. Other services, such as Octavia for TLS or Cinder for encrypted volumes, use it.
- **Designate** is DNS as a service: **zones** and **record sets** that it publishes to real DNS servers.

## The diagram

```mermaid
flowchart TB
    T["Heat template"] -->|"creates as one stack"| ST["Stack: 2 VMs + network + LB"]
    C["Client"] -->|"HTTPS"| LB["Octavia load balancer"]
    LB --> M1["Member: VM 1"]
    LB --> M2["Member: VM 2"]
    BB[("Barbican<br/>TLS certificate")] -.->|"read by the listener"| LB
    DS["Designate zone<br/>shop.example.com → LB address"] -.->|"DNS answer"| C
```

## See it for real

Each command needs the service on the cloud and its plugin in the `openstack` client:

```bash
openstack stack list
openstack loadbalancer list
openstack secret list
openstack zone list
```

**Next:** [16. It runs. What now? →](16-the-village-runs.md)
