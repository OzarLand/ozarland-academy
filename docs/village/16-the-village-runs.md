---
title: "16. It runs. What now?"
description: "Regions and availability zones, why a name does not prove resilience, and the road to the Quick lab."
remember:
- "A <strong>region</strong> is a separate deployment with its own endpoints, often in another place; Keystone is usually shared."
- "An <strong>availability zone</strong> is a group of hosts inside a region, defined by the operators."
- "A name does not prove resilience: look at the real architecture and test it, starting in a lab."
quiz:
- q: "Two availability zones named <code>north</code> and <code>south</code>: do they fail independently?"
  options:
  - "Yes, that is what an AZ guarantees"
  - "Only if their power, network and storage were built independently"
  answer: 1
  explain: "An AZ is a grouping chosen by the operators; independence comes from the design, not from the label."
  see: "what-it-is-in-openstack"
- q: "Where can you see the regions of a cloud?"
  options:
  - "<code>openstack region list</code> and the endpoints of the catalog"
  - "<code>openstack flavor list</code>"
  answer: 0
  explain: "Each region has its own set of endpoints in the catalog."
  see: "see-it-for-real"
---

# 16. It runs. What now?

The web service now runs on a cloud, with its network, its disk and its rules. A new question comes: what happens if a rack
loses its power, or if a whole room does?

OpenStack can group the hosts in availability zones, and a company can have several regions, often in different places.
These groups help only if they were really built apart. A name does not tell you. You have to look at how they were built,
and test it.

The best place to test is not the production cloud. It is a small one of your own, where you can break things on purpose
and learn to repair them.

> [!IMPORTANT]
> **Keep in mind.** The name of a region or an availability zone is not enough to know its topology or its resilience.
> An availability zone does not by itself guarantee high availability: you have to look at the real architecture and
> the real procedures, and test them.

## What it is in OpenStack

- A **region** is a separate OpenStack deployment with its own endpoints in the catalog, often in another location.
  Regions usually share Keystone; each has its own compute, network and storage services. You choose a region when you
  make a request.
- An **availability zone** (AZ) is a group of hosts inside a region that the operators define, ideally with
  independent power, network or racks. Users can ask for an instance in a given AZ. Compute, block storage and
  networks each have their own notion of AZ.
- High availability comes from the design and from how your service is spread and tested, not from the labels.

## The diagram

```mermaid
flowchart TB
    K["Keystone (shared)<br/>catalog with one set of endpoints per region"]
    K --> R1
    K --> R2
    subgraph R1["Region: region-1"]
        AZ1["AZ: north<br/>hosts 1-10"]
        AZ2["AZ: south<br/>hosts 11-20"]
    end
    subgraph R2["Region: region-2"]
        AZ3["AZ: nova<br/>hosts 1-8"]
    end
```

Whether `north` and `south` fail independently depends on how their power, network and storage were built.

## See it for real

```bash
openstack region list
openstack endpoint list
openstack availability zone list --compute
```

In Horizon, the region selector is at the top of the page when the cloud has several regions.

## Where to go next

You know why each piece of a cloud exists. For an OpenStack of your own, there is the [Quick lab](../lab/): a real, disposable OpenStack in
about an hour, with exercises to break it and repair it. To try a few commands first, with nothing to install, open the
[labs in your browser](https://labs.ozarland.com/).

Further on, the book [*OpenStack, the Day After Tomorrow*](https://book.ozarland.com/) is about the years that follow a
deployment: from a platform nobody fully understands to one a team can run for the long term.

[← Back to Cloud basics](index.md)
