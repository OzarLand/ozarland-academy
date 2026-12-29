---
title: "9. The first instance"
description: "With an image, a flavor and a network, Nova builds an instance on a chosen host. ACTIVE does not mean that the service works."
remember:
- "An instance is created by Nova from an image (or a bootable volume), a flavor and one or more networks."
- "<code>ACTIVE</code> means Nova runs the VM; it does not prove that the guest system or the application works."
- "A disk created from the image on the host is deleted with the instance; a volume can outlive it."
scenarios:
- title: "Deleting an instance to save space"
  situation: "An instance booted from its image. Its owner wants to delete it to free capacity and assumes that the data on its root disk \"will be kept somewhere\"."
  ask: "What would you do?"
  choices:
  - text: "Explain that a disk created from the image is deleted with the instance, and copy the data to a volume or an object store first."
    verdict: "best"
    why: "Only data on a volume (or copied elsewhere) survives the deletion of an instance that booted from an image."
  - text: "Take a snapshot of the instance, then delete it."
    verdict: "risky"
    why: "A snapshot keeps an image of the disk, which can work, but nobody checked that the snapshot is complete or restorable before deleting."
  - text: "Delete it: OpenStack keeps the root disk anyway."
    verdict: "avoid"
    why: "The local root disk is deleted with the instance."
  see: "what-it-is-in-openstack"
quiz:
- q: "<code>openstack server show</code> says <code>ACTIVE</code>. Is the service inside up?"
  options:
  - "Yes, ACTIVE means the application answers"
  - "Not necessarily: check the console log and the service itself"
  answer: 1
  explain: "ACTIVE is Nova's view of the VM. The guest may still be booting, or the application may have failed."
  see: "what-it-is-in-openstack"
- q: "Which three things does <code>server create</code> need in the simplest case?"
  options:
  - "An image, a flavor and a network"
  - "A token, a quota and a router"
  - "A volume, a floating IP and a security group"
  answer: 0
  explain: "Image (what it starts with), flavor (how much it gets) and a network (where it is connected); the rest is optional."
  see: "see-it-for-real"
---

# 9. The first instance

Everything is ready: an image, a flavor, a network, and a token that allows the request. The team can now ask for its first
virtual machine, with one command.

Behind this command, all that you have seen so far works together. Keystone checks the token, the scheduler and Placement
choose a host, Glance provides the image, Neutron connects the port, and Nova starts the machine. The status goes from
`BUILD` to `ACTIVE`. The machine is then powered on. That does not say yet that the system inside has finished starting,
nor that the web service answers.

> [!IMPORTANT]
> **Keep in mind.** `ACTIVE` does not guarantee that the guest operating system or the application works: it only says
> what Nova did. And whether the disk survives the deletion of the instance depends on how it booted: a disk created
> from the image on the host is deleted with the instance; a volume can outlive it.

## What it is in OpenStack

An **instance** (or *server*) is a virtual machine created by **Nova** from:

- an **image** (what the disk starts with) or a bootable volume,
- a **flavor** (how much CPU, memory and disk),
- one or more **networks** or ports (where it is connected),
- optionally a key pair, security groups, user data, and more.

Nova authenticates the request, schedules it (page 6), and asks `nova-compute` on the chosen host to create the
virtual machine with the hypervisor, after Neutron has bound its port and Glance has provided the image. The instance
goes through states such as `BUILD`, then `ACTIVE`, or `ERROR` if something failed.

## The diagram

```mermaid
sequenceDiagram
    participant N as You
    participant NA as Nova API
    participant SC as Scheduler + Placement
    participant NC as nova-compute (chosen host)
    participant GL as Glance
    participant NE as Neutron
    N->>NA: server create (image, flavor, network) + token
    NA-->>N: accepted: status BUILD
    NA->>SC: choose a host (through the conductor)
    SC-->>NC: build here
    NC->>GL: fetch the image
    NC->>NE: bind the port on this host
    NC->>NC: start the VM with the hypervisor
    Note over N,NC: status ACTIVE means the VM runs, the guest may still be booting
```

## See it for real

```bash
openstack server create --image <IMAGE> --flavor <FLAVOR> --network <NET> <SERVER>
openstack server show <SERVER>
openstack console log show <SERVER>
```

`server show` gives the status and the fixed IP; the console log shows whether the guest has finished booting.

**On a real host.** With Kolla-Ansible's default local instance store, the root disk is a file on the compute, in the
`nova_compute` Docker volume: `/var/lib/docker/volumes/nova_compute/_data` on the host. By default it is a `qcow2`
overlay on a base image that is cached there (the `instances/_base` directory), so the compute keeps one cached copy
for the instances it builds from that image. Each instance has its own directory under `instances/`. When that file
system is full, the instances that write are paused while Nova may still show `ACTIVE`. Read-only, as root on the
compute: `df -h /var/lib/docker/volumes/nova_compute/_data` and `du -xsh instances/*` in that directory. With Ceph or a
boot from volume, the disk is not there. To go further:
[Where instance disks live](../deploy/storage/nova-instance-disks-local-ceph-rbd-or-boot-from-volume/) and
[Compute disk full](../runbooks/lifecycle/compute-disk-full-instance-paused/).

**Next:** [10. Reaching it from outside →](10-the-bridge-to-the-outside.md)
