---
title: "Cloud basics"
description: "The basic concepts of OpenStack, one need at a time: why each piece of a cloud exists, and what it is called."
---

# Cloud basics

**Before the lab, the ideas.** A small team has one web service to run, and nowhere to run it. The sixteen pages of this
stop follow that need from the first question to a working cloud. On the way, you meet each piece of OpenStack at the
moment it becomes necessary: who may ask for what, where a machine runs, how it is reached, where its data lives, and what
keeps the whole thing running.

[The sixteen pages](#the-sixteen-pages) · [Who does what](#who-does-what) · [How to read a page](#how-to-read-a-page) ·
[In which order to read the Academy](#in-which-order-to-read-the-academy)

> [!NOTE]
> **For complete beginners.** No OpenStack, Linux or networking experience is needed. Each page takes about ten
> minutes, so the sixteen pages are a little under three hours in all. Short on time? Pages 1, 3, 5 and 9 give
> the main picture. The commands are there to show what the real thing looks like; you will run them yourself in the
> [Quick lab](../lab/), the next stop.

## The sixteen pages

| | Page | What you learn |
|:-:|---|---|
| 1 | [Why build a cloud?](01-why-build-a-village.md) | What a cloud is; control plane and data plane |
| 2 | [The services are deployed](02-the-town-hall-takes-shape.md) | Deploying the services with Kolla-Ansible |
| 3 | [Who may ask for what](03-the-register-and-the-passes.md) | Keystone: identity, roles, tokens, the catalog |
| 4 | [Projects and quotas](04-neris-file.md) | Projects and quotas |
| 5 | [The servers that run the machines](05-the-shared-fields.md) | Compute hosts and hypervisors |
| 6 | [Choosing a host](06-the-resource-register.md) | Placement and the Nova scheduler |
| 7 | [An image and a flavor](07-an-image-and-a-flavor.md) | Glance images and Nova flavors |
| 8 | [The network and its ports](08-the-network-and-its-attachments.md) | Neutron networks, subnets and ports |
| 9 | [The first instance](09-neris-first-house.md) | Creating an instance with Nova |
| 10 | [Reaching it from outside](10-the-bridge-to-the-outside.md) | Routers and floating IPs |
| 11 | [What may enter: security groups](11-the-rules-at-the-doors.md) | Security groups |
| 12 | [A disk that stays, and an object store](12-the-attached-disk-and-the-archive.md) | Cinder volumes and Swift objects |
| 13 | [Three ways to ask](13-three-windows.md) | Horizon, the CLI and the APIs |
| 14 | [Behind the APIs](14-behind-the-town-hall.md) | The message queue and the databases |
| 15 | [Four more services](15-the-specialised-workshops.md) | Heat, Octavia, Barbican, Designate |
| 16 | [It runs. What now?](16-the-village-runs.md) | Regions, availability zones, and the road to the lab |

Read them in order the first time: each page uses what the previous ones built.

## Who does what

Keep this table open while you read. Each line says what a service does, and where its work stops.

| Service | Looks after | In one sentence |
|---|---|---|
| **Keystone** | Identity | The token opens a scope; the role says what is allowed in it. |
| **Kolla-Ansible** | Deployment | It sets up the services on the hosts before any project asks for anything. |
| **Nova** | Virtual machines | From an image, a flavor and a network, it has the machine created on a host. |
| **Nova scheduler** | The choice of a host | It keeps a host that fits the constraints and the policies. |
| **Placement** | The inventory | It describes the resources that are counted; it does not choose the host on its own. |
| **Glance** | Images | It provides the content of a starting disk, not a machine that is already running. |
| **Neutron** | Networks | The network is logical; the port attaches an interface to a resource. |
| **Cinder** | Block volumes | A volume attaches to a machine, and has a life cycle of its own. |
| **Swift** | Objects | An object is fetched through an API; it is not a mounted disk. |
| **Horizon** | The dashboard | It helps you make the request; the service answers behind the API. |
| **RabbitMQ** | Messages | It carries messages between services, not the traffic of the machines. |
| **MariaDB** | The state of the services | It describes what exists; it does not hold the disks of the machines. |
| **Heat** | Orchestration | A template describes linked resources that are built together. |
| **Octavia** | Load balancing | It sends connections to the members it was given. |
| **Barbican** | Secrets | A secret is protected by the policies and the back end of the cloud. |
| **Designate** | DNS | A zone and its records give DNS answers. |

## How to read a page

Each page has the same parts:

1. **The need**: what the team wants to do, and the question it raises.
2. **Keep in mind**: the mistake people often make. Read it even when the need felt obvious.
3. **What it is in OpenStack**: the real objects and services, in plain words.
4. **The diagram**: how they work together.
5. **See it for real**: the command or the screen that shows it. Some commands need operator (admin) rights; the page
   says so.

## In which order to read the Academy

The order of the stops is the one on the [home page of the Academy](../): these basics (stop 0), then 1 Quick lab,
2 Deployment patterns, 3 Kolla-Ansible Academy, 4 VM runbooks, 5 Production guide, 6 OKD OpenStack lab,
7 Advanced topics and 8 Operator skills. Each stop is also made to be entered from the one before it, but you may go straight to the
one you need.

- **Basics, then lab.** Read the pages in order, then do the lab. In the lab you meet pages of later stops, because the exercises
  repair what they break with a runbook of stop 4 (exercises 10 and 11 use pages of stop 2). Open them when the
  exercise tells you to, at that step, and not before: the [exercises page](../lab/exercises/) says how.
- **The newcomer path.** It is not a stop of the Academy. It is five short pages in the
  [OzarLand hub](https://github.com/OzarLand/ozarland/tree/main/newcomers), and the hub itself places it after this
  stop. The lab says it explains the vocabulary "as you go": read it beside the lab, whenever a word is new.
- **The rest.** Stops 2 to 8 go deeper on what the lab only used. You can read them in the order of the home page, or start from
  the question you have.
- **Which OpenStack release each stop was observed on** is not the same for all stops: the table "What each stop was observed on" on the
  [home page of the Academy](../) lists it.
