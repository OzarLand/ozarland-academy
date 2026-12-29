---
title: "4. Projects and quotas"
description: "A project is the scope that owns resources; a quota is a limit on what the project may use, not a reservation."
remember:
- "A <strong>project</strong> owns resources and is the scope in which users get roles."
- "A <strong>quota</strong> is a ceiling on what a project may use, per resource type."
- "A quota is not a reservation: a project can have room in its quota while the cloud itself is full."
scenarios:
- title: "Planning capacity from the quotas"
  situation: "Each of 20 projects has a quota of 100 vCPUs. A colleague concludes that the cloud is sized for 2,000 vCPUs \"because that is what the quotas allow\"."
  ask: "What would you do?"
  choices:
  - text: "Compare the quotas with the real capacity of the hypervisors and with actual usage, and say that quotas are ceilings, not reservations."
    verdict: "best"
    why: "Quotas limit each project; they do not reserve capacity. The sum of quotas often exceeds what the hosts can run, on purpose."
  - text: "Lower every quota so that their sum matches the capacity."
    verdict: "risky"
    why: "It can make sense on some clouds, but it wastes capacity when projects do not all use their full quota; it is a policy choice, not a fix."
  - text: "Accept the conclusion: the quotas describe the size of the cloud."
    verdict: "avoid"
    why: "A quota is not a reservation and says nothing about how many vCPUs the hosts really provide."
  see: "what-it-is-in-openstack"
quiz:
- q: "A project has a quota of 10 instances and uses 2. Is a 3rd instance guaranteed?"
  options:
  - "Yes, the quota reserves room for it"
  - "No: the quota allows it, but the cloud must also have free capacity"
  answer: 1
  explain: "The quota only says what the project may ask for. Whether a request succeeds also depends on the free capacity of the cloud."
  see: "what-it-is-in-openstack"
---

# 4. Projects and quotas

Several teams share the cloud. Their machines, networks and disks must not be mixed up, and one team must not be able
to use everything.

So each team works in a project. All that it creates belongs to this project, and several people can work in the same
one. The project also has limits: so many machines, so many processors, so much memory, so much disk. This is the most
the team may ask for. Whether there is room when it asks depends on what the cloud has left.

> [!IMPORTANT]
> **Keep in mind.** A project does not reserve a physical server or a guaranteed share of the capacity. A quota is a
> ceiling on what the project may use, not a reservation: two projects can each have room left in their quota while
> the cloud itself is full.

## What it is in OpenStack

- A **project** (once called a *tenant*) is the unit of ownership and access. Resources belong to a project; users get
  roles on a project. It lives in a **domain**, which groups projects and users.
- A **quota** is a limit per project and per resource type: instances, vCPUs, RAM, volumes, gigabytes, floating IPs,
  networks, ports… Each service enforces its own quotas.
- Neither of them says anything about *where* the resources run. The scheduler decides that, later, for each request.

## The diagram

```mermaid
flowchart TB
    D["Domain"] --> P["Project: web-team"]
    U["User: alex"] -.->|"role: member"| P
    P --> R1["Instances"]
    P --> R2["Networks, ports"]
    P --> R3["Volumes"]
    Q["Quota of the project<br/>(ceilings, not reservations)"] -.->|"limits"| P
```

A dotted line is an association or a setting; a solid line is ownership.

## See it for real

```bash
openstack project show <PROJECT>
openstack quota show <PROJECT>
```

`quota show` gives the limits; whether there is room for a request depends on the cloud's free capacity too.

**Next:** [5. The servers that run the machines →](05-the-shared-fields.md)
