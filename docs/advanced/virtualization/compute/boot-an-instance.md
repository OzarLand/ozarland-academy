---
title: "From a server create to a running guest"
description: "What nova-compute and libvirt do on the compute host when an instance boots: disks, domain XML, VIF plugging, the paused start and the Neutron event."
tags: [virtualization, nova, libvirt, neutron, compute, boot]
level: practise
remember:
  - "On the compute host the libvirt driver prepares the disks, builds the domain XML, plugs the VIFs, then starts the guest."
  - "With KVM, Nova starts the guest paused and waits for Neutron's <code>network-vif-plugged</code> event before resuming it."
  - "The wait lasts <code>vif_plugging_timeout</code>, 300 s by default; with <code>vif_plugging_is_fatal</code> (the default) a timeout fails the boot."
  - "An instance stuck at the end of its build is often a network event that never came, not a hypervisor problem."
quiz:
  - q: "Why does Nova start a KVM guest paused?"
    options: ["To save CPU during boot", "To wait until Neutron reports the port wired before the guest runs", "Because libvirt requires it"]
    answer: 1
    explain: "The driver collects <code>network-vif-plugged</code> events for ports that are down, starts paused when there are any, and resumes once they arrive."
    see: "4-start-paused-wait-for-neutron-resume"
---

# From a server create to a running guest

The [previous page](layers.md) named the layers. This one follows them when `openstack server create` reaches the
compute host chosen by the scheduler, in Nova `33.0.2`. It stops where the network chapter begins: the moment the
guest's virtual card is plugged.

> [!NOTE]
> **Key answers**
>
> - **Five steps on the host:** disks, XML, VIF plugging, paused start, resume ([The sequence](#the-sequence)).
> - **Nova waits for Neutron** with a timeout of 300 s by default ([Step 4](#4-start-paused-wait-for-neutron-resume)).
> - **To look at it:** `virsh` and the nova-compute log ([Inspecting a guest](#inspecting-a-guest)).

## The sequence

```mermaid
sequenceDiagram
  participant C as nova-compute (libvirt driver)
  participant O as os-vif
  participant L as libvirt
  participant Q as QEMU
  participant N as Neutron
  C->>C: 1. create disks (image backend)
  C->>C: 2. build domain XML
  C->>O: 3. plug VIFs (bridge, OVS port)
  C->>L: 4. defineXML, createWithFlags(PAUSED)
  L->>Q: start qemu-kvm, tap devices
  N-->>C: network-vif-plugged (port wired by agent or OVN)
  C->>L: 5. resume
```

The entry point is `spawn()` of the libvirt driver.

### 1. Disks

`_create_image` prepares the instance directory and its disks from the image, locally or in Ceph depending on the image
backend.

### 2. Domain XML

`_get_guest_xml` builds the libvirt description of the guest: CPUs, memory, disks, and one `<interface>` per Neutron port. How each interface is described depends on the port's VIF type,
which Neutron chose: that is the subject of [From the instance NIC to Open vSwitch](../network/from-tap-to-ovs.md).

### 3. Plug the VIFs

Inside `_create_guest_with_network`, the driver calls `plug_vifs` before creating the guest. For Open vSwitch ports the work is done by the os-vif library:
it creates the host-side plumbing (a per-port Linux bridge and veth pair, or an OVS port) that the guest's tap will join.

### 4. Start paused, wait for Neutron, resume

- For `kvm` and `qemu`, with a non-zero timeout, the driver lists the ports that are not active yet and expects one
  `network-vif-plugged` event for each.
- If there is at least one, the guest is created paused: `createWithFlags` with `VIR_DOMAIN_START_PAUSED`.
- When the events arrive, the guest is resumed.
- If they do not arrive within `vif_plugging_timeout`, 300 s by default, and `vif_plugging_is_fatal` is true, the
  default, the guest is powered off and the build fails.

Who sends the event? Neutron, when the port becomes active: with ML2/OVS once the OVS agent has wired the port, with
ML2/OVN once `ovn-controller` has claimed it and the Southbound `Port_Binding` is up
([Data flow of ML2/OVN](../../networking/ovn/ml2-ovn.md#data-flow)).

### 5. Running

The guest boots, its kernel finds a `virtio-net` card, and DHCP and metadata requests leave through the tap. From here,
everything is network virtualization.

## Inspecting a guest

| Question | Kolla-Ansible |
|---|---|
| Which domains run here? | `docker exec nova_libvirt virsh list --all` |
| Which instance is it? | `virsh dumpxml <domain> \| grep -A3 '<nova:'` (Nova metadata in the XML) |
| Which taps does it use? | `virsh domiflist <domain>` |
| What did Nova do? | nova-compute log in the `kolla_logs` volume |

These commands read. `virsh` commands that change a domain (`destroy`, `undefine`, `edit`) act behind Nova's back and
leave its database wrong: use the OpenStack API.

## See also

- [Compute virtualization: the layers](layers.md).
- [Network virtualization on Linux](../network/linux-building-blocks.md).
- [Nova, Kolla-Ansible 2026.1](../../../day2/2026.1/components/nova/).

<details markdown>
<summary><b>Sources</b></summary>

Files and lines read for each section. The trees and their versions are in [Sources and versions](../../reference/sources-and-versions.md).

- **The sequence:** `nova/nova/virt/libvirt/driver.py:4837`, `nova/nova/virt/libvirt/driver.py:4860-4863`, `nova/nova/virt/libvirt/driver.py:4883-4886`, `nova/nova/virt/libvirt/driver.py:8414-8424`, `nova/nova/virt/libvirt/driver.py:8378-8386`, `nova/nova/virt/libvirt/driver.py:8404-8412`, `nova/nova/virt/libvirt/driver.py:8414`, `nova/nova/virt/libvirt/guest.py:152-159`, `nova/nova/virt/libvirt/driver.py:8453-8455`, `nova/nova/conf/compute.py:138-139`, `nova/nova/conf/compute.py:159-160`, `nova/nova/virt/libvirt/driver.py:8428-8440`

</details>
