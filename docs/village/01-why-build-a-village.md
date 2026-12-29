---
title: "1. Why build a cloud?"
description: "A small team needs somewhere to run one web service. What a cloud is: resources shared through services and APIs, with a control plane and a data plane."
remember:
- "OpenStack turns servers, networks and disks into a cloud: people ask for resources through services and their APIs, without touching the hardware."
- "The <strong>control plane</strong> receives requests, decides and keeps records; the <strong>data plane</strong> is where the virtual machines run and their traffic flows."
- "Control plane and data plane are roles, not machines: one server can play both in a lab, and production usually separates them."
quiz:
- q: "Where do the virtual machines of the users actually run?"
  options:
  - "In the control plane"
  - "In the data plane, on the hypervisors"
  - "Inside Keystone"
  answer: 1
  explain: "The data plane is where resources run: hypervisors run the VMs, the virtual network carries their traffic, the storage holds their disks."
  see: "what-it-is-in-openstack"
- q: "Can one server belong to both the control plane and the data plane?"
  options:
  - "Yes, they are roles; a small lab often does it"
  - "No, they must be separate machines"
  answer: 0
  explain: "They are functions. Production usually separates them so that a busy or broken host does not stop the services that take requests."
  see: "what-it-is-in-openstack"
---

# 1. Why build a cloud?

A small team has one web service to run. It could buy a server, wait for it, plug it in and look after it alone. Next
month another team will want the same thing, and ten more after that.

Doing it by hand each time does not scale. A cloud answers this need: teams ask a set of services for what they need,
and get it on hardware that everyone shares. That makes two different jobs. Something has to take the requests, and
something has to run the work.

> [!IMPORTANT]
> **Keep in mind.** A cloud is not one machine in one place. Its services and its resources can be spread over many
> servers and many networks, in one room or in several data centres. The two jobs are roles, not necessarily two
> groups of machines.

## What it is in OpenStack

**OpenStack** is software that turns a set of servers, networks and disks into a **cloud**: people ask for resources
(a virtual machine, a network, a disk) through **services**, each with an **API**, and get them in minutes, without
touching the hardware.

Two words describe these two jobs:

- The **control plane** is the set of services that receive requests, check them, decide and keep records:
  Keystone, Nova's API and scheduler, Neutron's server, Glance, Cinder's API, and the database and message queue
  they rely on.
- The **data plane** is where the resources actually run and the traffic actually flows:
  the hypervisors
  that run virtual machines, the network nodes and virtual switches that carry their traffic, the storage that holds
  their disks.

Both are functions. In a small lab one server can do both; in production they are usually separated so that a busy
or broken machine does not stop the services that take requests.

## The diagram

```mermaid
flowchart LR
    U["You<br/>(a user)"] -->|"request through an API"| CP
    subgraph CP["Control plane"]
        API["Service APIs"]
        DB[("Databases")]
        MQ{{"Message queue"}}
    end
    CP -->|"instructions"| DP
    subgraph DP["Data plane"]
        HV["Hypervisors<br/>run the VMs"]
        NET["Virtual network<br/>carries the traffic"]
        ST["Storage<br/>holds the disks"]
    end
```

A solid arrow is a request or an instruction in the direction shown. The two boxes are roles; one machine can belong
to both.

## See it for real

There is no single command that shows "the cloud". The operator's view is an architecture diagram that says which
machines play which role: controllers, compute nodes, network nodes, storage. The
[Deployment patterns](../deploy/) show several real ones.

**Next:** [2. The services are deployed →](02-the-town-hall-takes-shape.md)
