---
title: "Part 1: the instance, from nova to the guest"
description: "Episodes 1 to 6: follow one unreachable VM from the record of Nova to its hypervisor, its QEMU process and its own console."
tags: [nova, libvirt, diagnostics]
---

# Part 1: the instance, from nova to the guest

A VM is reported unreachable. Nova says `ACTIVE`. Six commands go down one layer at a time, from the record of Nova to the console of the guest, and each one says where the next question is.

| Episode | Command | You start from |
|---|---|---|
| [01 · What Nova thinks it knows](01-openstack-server-show.md) | `openstack server show` | A VM reported unreachable, a restart requested |
| [02 · Is anyone listening on that host?](02-openstack-compute-service-list.md) | `openstack compute service list` | `host_status UNKNOWN`, several VMs of one host unreachable |
| [03 · The capacity Nova remembers](03-openstack-hypervisor-show.md) | `openstack hypervisor show` | `No valid host`, while capacity exists |
| [04 · Asking the hypervisor](04-virsh-list-domstate.md) | `virsh domstate --reason` | Nova says `ACTIVE`, the VM does not answer |
| [05 · What QEMU was asked to run](05-virsh-dumpxml-qemu-log.md) | `virsh dumpxml and the QEMU log` | The domain is "running", the VM is frozen or QEMU is gone |
| [06 · The guest's side of the story](06-openstack-console-log-show.md) | `openstack console log show` | The domain is healthy, the VM is unreachable |

Read them in order the first time: each one starts where the previous one stopped. During an incident, open the one of the command in front of you.

> [!IMPORTANT]
> The commands were checked against the documentation and the source code of each project. OzarLand has not run these
> episodes on a lab. Options and output fields change with the release: check them on yours.
