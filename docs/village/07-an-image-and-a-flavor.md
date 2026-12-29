---
title: "7. An image and a flavor"
description: "An image is the content of the starting disk; a flavor is the size of the machine. They are two separate things."
remember:
- "An <strong>image</strong> (Glance) is the content of a starting disk, not a running machine."
- "A <strong>flavor</strong> (Nova) is the size of an instance: vCPUs, RAM, disks, extra specs."
- "Creating an instance needs both: the image says what it starts with, the flavor how much it gets."
quiz:
- q: "Which object describes how many vCPUs and how much RAM an instance gets?"
  options:
  - "The image"
  - "The flavor"
  - "The project"
  answer: 1
  explain: "The flavor is the size; the image is the content of the starting disk."
  see: "what-it-is-in-openstack"
- q: "Does uploading an image to Glance start a machine?"
  options:
  - "Yes"
  - "No, an image is only a starting disk content"
  answer: 1
  explain: "An image is a file with properties; nothing runs until Nova creates an instance from it."
  see: "what-it-is-in-openstack"
---

# 7. An image and a flavor

To ask for a virtual machine, you answer two questions.

*What does it start with?* An operating system, perhaps with some software already installed. This is the image. *How
big is it?* So many processors, so much memory, so much disk. This is the flavor. The two are independent: the same image
can start a small machine or a large one, and the same size can run any system.

> [!IMPORTANT]
> **Keep in mind.** An image is not a running instance. A flavor is not an operating system image. And what happens to
> the disk depends on how the instance boots: from a local copy of the image, or from a volume.

## What it is in OpenStack

- **Glance** stores and serves **images**: files that contain the content of a starting disk (an operating system,
  sometimes with software already installed), in a format such as QCOW2 or RAW, with properties.
- A **flavor** is a Nova object that describes the size of an instance: vCPUs, RAM, root disk, ephemeral disk, swap,
  and optional extra specs (for example CPU pinning). It is what the scheduler asks Placement for.
- To create an instance you need both: the image says what it starts with, the flavor how much it gets.

## The diagram

```mermaid
flowchart LR
    G[("Glance<br/>image: ubuntu-24.04")] -->|"content of the starting disk"| I["New instance"]
    F["Nova flavor: m1.small<br/>1 vCPU · 2 GB RAM · 20 GB disk"] -->|"amount of resources"| I
```

## See it for real

```bash
openstack image list
openstack flavor list
```

**On a real host.** The compute does not keep a fresh full copy for each instance: with the default local store it
caches the base image and each instance disk is a `qcow2` overlay on it. Page 9 shows where, with links.

**Next:** [8. The network and its ports →](08-the-network-and-its-attachments.md)
