---
title: "Compute virtualization: KVM, QEMU, libvirt and nova-compute"
description: "The four layers that turn a Nova request into a running guest: KVM in the kernel, QEMU, libvirt, and nova-compute with its libvirt driver."
tags: [virtualization, kvm, qemu, libvirt, nova, compute]
level: practise
remember:
  - "Four layers, each with one job: KVM runs guest CPUs in the kernel, QEMU emulates the machine around them, libvirt manages QEMU processes, nova-compute decides what to run."
  - "An instance is one QEMU process on the compute host, owned by libvirt; <code>virsh list</code> shows it as a domain named <code>instance-…</code>."
  - "Nova never talks to KVM or QEMU directly: everything goes through libvirt, as XML."
  - "<code>virt_type = kvm</code> uses hardware acceleration; <code>qemu</code> is pure emulation, slow, for nested labs only."
  - "Kolla runs libvirtd and QEMU in the <code>nova_libvirt</code> container; the operators run libvirt on the host as modular daemons."
quiz:
  - q: "Which layer allocates the guest's virtual CPUs onto the host's physical CPUs?"
    options: ["nova-compute", "libvirt", "KVM, in the host kernel"]
    answer: 2
    explain: "KVM is the kernel module that runs guest code on the physical CPU with hardware virtualization; QEMU threads enter it through <code>/dev/kvm</code>."
    see: "the-four-layers"
  - q: "How does nova-compute ask for a new guest?"
    options: ["It runs <code>qemu-system-x86_64</code>", "It hands a domain XML to libvirt", "It writes to <code>/dev/kvm</code>"]
    answer: 1
    explain: "The libvirt driver builds the domain XML, defines it with <code>defineXML</code> and starts it with <code>createWithFlags</code> <span class=\"ev ev-code\">CODE</span>."
    see: "nova-compute-and-its-libvirt-driver"
---

# Compute virtualization: KVM, QEMU, libvirt and nova-compute

Before networks, an instance is a virtual machine on a compute host. This chapter opens the advanced topics because
everything that follows, Open vSwitch included, plugs into what these layers create: a guest with virtual network cards.
It reads Nova `33.0.2` (2026.1) and Kolla-Ansible `22.2.0`.

> [!NOTE]
> **Key answers**
>
> - **Four layers:** KVM, QEMU, libvirt, nova-compute ([The four layers](#the-four-layers)).
> - **One instance, one process:** a `qemu-kvm` process managed by libvirt ([What an instance is on the host](#what-an-instance-is-on-the-host)).
> - **Nova speaks XML to libvirt** ([nova-compute and its libvirt driver](#nova-compute-and-its-libvirt-driver)).
> - **Where it runs:** in containers with Kolla, partly on the host with the operators ([Where each layer runs](#where-each-layer-runs)).

## The four layers

```mermaid
flowchart TB
  API[nova-api, scheduler, conductor] -->|RPC: build this instance| NC[nova-compute<br/>libvirt driver]
  NC -->|domain XML over libvirt API| LV[libvirt daemon]
  LV -->|starts, monitors, migrates| Q[QEMU process<br/>one per instance]
  Q -->|ioctl on /dev/kvm| K[KVM kernel module]
  K --> CPU[(Physical CPU<br/>VT-x / AMD-V)]
```

| Layer | What it is | What it does for an instance |
|---|---|---|
| **KVM** | A Linux kernel module (`kvm`, with `kvm_intel` or `kvm_amd`) exposed as `/dev/kvm` | Runs the guest's instructions directly on the physical CPU using the CPU's virtualization extensions, and traps what the guest may not do. |
| **QEMU** | A userspace program, one process per guest | Emulates the rest of the machine: firmware, disks, network cards (`virtio-net`), consoles. With KVM it asks the kernel to run the vCPUs; without it, it emulates them in software. |
| **libvirt** | A management daemon and API | Turns a domain description (XML) into a QEMU command line, starts and stops the process, handles hot-plug, snapshots and live migration, and reports events. |
| **nova-compute** | The OpenStack service on each compute host | Receives "build this instance" from the control plane, prepares disks and networks, writes the domain XML for libvirt, and reports state back. |

The KVM, QEMU and libvirt rows are background, the same on any Linux host, and carry no label
([Conventions](../../start/conventions.md#background)).

**`virt_type` chooses the bottom layer.** Nova's libvirt driver accepts `kvm` (the default), `qemu`, `lxc` and
`parallels` (`nova/nova/conf/libvirt.py:105-107`) [CODE]; Kolla writes `virt_type = {{ nova_compute_virt_type }}`, `kvm`
by default (`kolla-ansible/ansible/roles/nova-cell/templates/nova.conf.d/libvirt.conf.j2:23`,
`kolla-ansible/ansible/group_vars/all/nova.yml:14`) [CODE]. `qemu` means no hardware acceleration: every guest instruction
is emulated, which is how labs run OpenStack inside VMs that do not expose nested virtualization.

## What an instance is on the host

- **A libvirt domain** named `instance-<hex id>` (`virsh list --all`). Its XML (`virsh dumpxml`) is what Nova generated:
  CPUs, memory, disks, and one `<interface>` per Neutron port.
- **A QEMU process** (`ps -ef | grep qemu`), whose command line is libvirt's translation of that XML.
- **Threads of that process** for each vCPU: the host scheduler sees vCPUs as threads, which is why CPU pinning and
  overcommit are host scheduling questions.
- **Devices on the host** for each virtual NIC: a `tap` interface that QEMU reads and writes. That tap is where the
  [network chapter](../network/linux-building-blocks.md) starts.

## nova-compute and its libvirt driver

nova-compute connects to libvirt with a URI that depends on `virt_type`: `qemu:///system` for `kvm` and `qemu` unless
`connection_uri` is set (`nova/nova/virt/libvirt/driver.py:1440-1444`) [CODE]. Kolla sets it to
`qemu+tcp://<migration address>/system`, or `qemu+tls://...` with `libvirt_tls`
(`kolla-ansible/ansible/roles/nova-cell/templates/nova.conf.d/libvirt.conf.j2:1-9`) [CODE]: nova-compute and libvirtd
live in two containers and talk over the network address used for live migration.

To start a guest the driver uses two libvirt calls: `defineXML` to register the domain
(`nova/nova/virt/libvirt/host.py:1312-1319`) [CODE] and `createWithFlags` to start it, paused when Nova waits for the
network (`nova/nova/virt/libvirt/guest.py:152-159`) [CODE]. The whole sequence is on the
[next page](boot-an-instance.md).

## Where each layer runs

| Layer | Kolla-Ansible 2026.1 | OpenStack operators (data plane node) |
|---|---|---|
| KVM | Host kernel. Kolla installs a udev rule giving `/dev/kvm` to the `qemu` group when `nova_compute_virt_type == 'kvm'` (`kolla-ansible/ansible/roles/nova-cell/templates/99-kolla-kvm.rules.j2:4`, `kolla-ansible/ansible/roles/nova-cell/tasks/config-host.yml:30-38`) [CODE] | Host kernel |
| QEMU | Inside the `nova_libvirt` image (`qemu-kvm` on RPM images, `kolla/docker/nova/nova-libvirt/Dockerfile.j2:16-29`) [CODE] | Host packages, started by libvirt [NOT AVAILABLE: package list not traced] |
| libvirt | Monolithic `libvirtd` in the privileged container `nova_libvirt`, with `/dev`, `/run`, `/lib/modules` and `/sys/fs/cgroup` from the host (`kolla-ansible/ansible/roles/nova-cell/defaults/main.yml:6-13`, `:448-460`) [CODE] | Host packages and modular daemons `virtqemud`, `virtlogd`, `virtnodedevd`, `virtproxyd`, `virtsecretd` (`edpm-ansible/roles/edpm_libvirt/defaults/main.yml:29-34`, `:47-51`) [CODE] |
| nova-compute | Privileged container `nova_compute` (`kolla-ansible/ansible/roles/nova-cell/defaults/main.yml:56-61`) [CODE] | Podman container from `openstack-nova-compute` (`edpm-ansible/roles/edpm_nova/defaults/main.yml:33`) [CODE] |

Consequence with Kolla: restarting `nova_libvirt` restarts the daemon, not the guests: QEMU processes survive a libvirtd
restart by design of libvirt. Whether they survive a restart of the container itself depends on how the container
runtime treats the child processes [NOT AVAILABLE: not traced in this study]; treat it as a change with possible impact
on every instance of the host, as the [Kolla-Ansible Academy](../../../day2/2026.1/components/nova/) does.

## See also

- [From a server create to a running guest](boot-an-instance.md): the same layers in motion.
- [Nova in Kolla-Ansible 2026.1](../../../day2/2026.1/components/nova/) and the
  [Nova deep dive](../../../day2/2026.1/components/nova-deep-dive/).
- [Network virtualization on Linux](../network/linux-building-blocks.md): what happens to the guest's network card.
