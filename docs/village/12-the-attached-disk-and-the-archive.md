---
title: "12. A disk that stays, and an object store"
description: "Cinder volumes are attached to a machine like a disk; Swift objects are stored and fetched through an API."
remember:
- "Cinder provides <strong>volumes</strong>: block devices attached to an instance and seen as a disk."
- "A volume lives on its own: it can be detached, attached elsewhere, snapshotted, and deleted separately."
- "Swift stores <strong>objects</strong> in containers, read and written through an HTTP API; an object is not a mounted disk."
quiz:
- q: "You want a disk that survives when the instance is rebuilt. What fits?"
  options:
  - "A Cinder volume"
  - "A Swift object"
  - "A larger flavor"
  answer: 0
  explain: "A volume exists independently of the instance and can be attached to the new one."
  see: "what-it-is-in-openstack"
- q: "How does an application read a Swift object?"
  options:
  - "Through the HTTP API of Swift"
  - "By mounting it as /dev/vdb"
  answer: 0
  explain: "Objects are read and written whole through an API; they are not block devices."
  see: "what-it-is-in-openstack"
---

# 12. A disk that stays, and an object store

The web service keeps data, and this data must not disappear with the machine.

OpenStack offers two kinds of storage for this. A volume is a disk that you attach to a machine: if the machine is
rebuilt, you attach the same volume to the new one. An object store keeps files, such as backups, that you send and fetch
by name through an API, from anywhere. A database wants the first. A nightly backup fits the second.

> [!IMPORTANT]
> **Keep in mind.** A volume can be deleted on its own, and it does not automatically survive every kind of deletion
> (deleting a volume deletes its data). A Swift object is not a disk mounted in the instance: it is read and written
> through an HTTP API, from anywhere that can reach it.

## What it is in OpenStack

- **Cinder** provides **block storage**: **volumes** that are attached to an instance and appear to its operating
  system as a disk (`/dev/vdb`). A volume exists independently of the instance, can be detached and attached
  elsewhere, snapshotted or backed up. The data lives on a storage back end such as Ceph, LVM or a storage array.
- **Swift** provides **object storage**: an **account** holds **containers**, which hold **objects** (files with
  metadata). Objects are written and read whole, through an API, and Swift replicates them across its storage nodes.

## The diagram

```mermaid
flowchart LR
    subgraph Block["Block storage (Cinder)"]
        VOL[("Volume 10 GB")]
    end
    subgraph Object["Object storage (Swift)"]
        ACC["Account"] --> CON["Container: backups"] --> OBJ["Object: db-2026-11-21.tar"]
    end
    VM["Your instance"] ---|"attached: seen as /dev/vdb"| VOL
    APP["Any client with a token"] -->|"HTTP PUT / GET"| OBJ
```

## See it for real

```bash
openstack volume create --size 10 <VOL>
openstack server add volume <SERVER> <VOL>
openstack container create <CONTAINER>
openstack object create <CONTAINER> <FILE>
```

The last two need Swift on the cloud and the Swift client support of the `openstack` client.

**Next:** [13. Three ways to ask →](13-three-windows.md)
