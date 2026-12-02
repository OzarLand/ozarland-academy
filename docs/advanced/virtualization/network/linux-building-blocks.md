---
title: "Network virtualization on Linux"
description: "The Linux devices that OpenStack networks are made of: tap, veth, Linux bridge, network namespaces, VLAN and overlay tunnels, and where Neutron uses each."
tags: [virtualization, networking, linux, neutron, namespaces]
level: practise
remember:
  - "A <strong>tap</strong> is the host end of a guest's network card: what QEMU writes, the host receives on the tap."
  - "A <strong>veth</strong> pair is a virtual cable: two interfaces, what enters one leaves the other, often across two namespaces."
  - "A <strong>network namespace</strong> is a separate network stack: its own interfaces, routes and iptables. Neutron puts each router and DHCP server in one."
  - "<strong>VLAN</strong> tags separate networks on a shared link; <strong>VXLAN</strong> and <strong>Geneve</strong> carry them inside UDP between hosts, at the cost of MTU."
  - "Open vSwitch replaces the Linux bridge as the switch; the other building blocks stay."
quiz:
  - q: "Where does a Neutron router live with ML2/OVS?"
    options: ["In a VM", "In a network namespace named <code>qrouter-&lt;router id&gt;</code>", "In the OVS kernel module"]
    answer: 1
    explain: "The L3 agent creates one namespace per router with the prefix <code>qrouter-</code> <span class=\"ev ev-code\">CODE</span>."
    see: "network-namespaces"
  - q: "Why is the MTU of a VXLAN or Geneve network smaller than the physical MTU?"
    options: ["Because of a Neutron bug", "Because the tunnel header is carried inside the physical packet", "Because OVS needs room for its flows"]
    answer: 1
    explain: "Neutron subtracts the encapsulation overhead from the MTU of every overlay network <span class=\"ev ev-code\">CODE</span>."
    see: "vlan-vxlan-and-geneve"
---

# Network virtualization on Linux

The [compute chapter](../compute/layers.md) ended with a guest whose network card is a tap on the host. This page names
the other Linux devices an OpenStack network is built from, before the next page puts Open vSwitch in the middle. It
reads Neutron `28.0.2` (2026.1).

> [!NOTE]
> **Key answers**
>
> - **Five building blocks:** tap, veth, bridge, namespace, VLAN or tunnel ([The building blocks](#the-building-blocks)).
> - **Neutron names its devices:** `tap`, `qbr`, `qvb`, `qvo`, `qr-`, `qg-`, and namespaces `qrouter-`, `qdhcp-`,
>   `ovnmeta-` ([Names you will meet](#names-you-will-meet)).
> - **Overlays cost MTU** ([VLAN, VXLAN and Geneve](#vlan-vxlan-and-geneve)).

## The building blocks

What a device is and how the kernel treats it is background, the same on any Linux host, and carries no label
([Conventions](../../start/conventions.md#background)). Where Neutron or os-vif uses it is cited.

| Device | What it is | Where OpenStack uses it |
|---|---|---|
| **tap** | A virtual interface whose other end is a file descriptor held by a program. Frames the program writes appear on the interface, and the reverse. | One per guest NIC: QEMU holds the descriptor, the host sees `tap<port id>`. |
| **veth pair** | Two interfaces joined like a cable. | Between the per-port Linux bridge and `br-int` with the hybrid plug; between `br-int` and the OVN metadata namespace. |
| **Linux bridge** | A software switch in the kernel, with a forwarding table, and iptables hooks when `br_netfilter` is on. | The per-port `qbr` bridge of the hybrid plug, where security groups are iptables rules. |
| **network namespace** | A separate copy of the network stack: interfaces, addresses, routes, iptables, sockets. | One per router, per DHCP server, per OVN metadata network. |
| **VLAN, VXLAN, Geneve** | A tag in the Ethernet header, or a whole frame inside UDP. | Provider networks (VLAN), tenant networks (VXLAN with ML2/OVS, Geneve with OVN). |

```mermaid
flowchart LR
  subgraph guest[Guest]
    ETH[eth0 virtio-net]
  end
  ETH <-->|QEMU| TAP[tap on the host]
  TAP --- SW[Switch: Linux bridge or OVS]
  SW --- VETH[veth or internal port]
  VETH --- NS[Namespace qrouter- / qdhcp-]
  SW --- TUN[VLAN on a NIC, or VXLAN / Geneve tunnel]
  TUN --- WIRE[(Physical network)]
```

## The tap, the guest's cable end

Nova names the tap `tap` followed by the beginning of the Neutron port ID, cut to 14 characters
(`nova/nova/network/neutron.py:3396-3397`, `nova/nova/network/model.py:193`) [CODE]. So the port ID tells you the tap:

```bash
openstack port list --server <server> -c ID        # 3f1c9a2e-77b4-...
ip link show tap3f1c9a2e-77                       # on the compute host
```

Libvirt or os-vif creates the tap when the guest is defined; the [next page](from-tap-to-ovs.md) shows which one, and
where the tap is plugged.

## veth pairs and internal ports

A veth pair links two places that cannot share an interface: a Linux bridge and an OVS bridge, or the host and a
namespace. os-vif creates one per port in the hybrid plug (`os-vif/vif_plug_ovs/linux_net.py:72`) [CODE], and the OVN
metadata agent one per network, between `br-int` and its namespace (`neutron/neutron/agent/ovn/metadata/agent.py:779-782`) [CODE].

Router and DHCP ports with ML2/OVS do not use veth by default: `ovs_use_veth` is false
(`neutron/neutron/conf/agent/common.py:33-34`) [CODE], so the agent creates an OVS internal port and moves it into the
namespace (`neutron/neutron/agent/linux/interface.py:402-416`, `:425-428`) [CODE]. An internal port is an interface that OVS itself
provides.

## Network namespaces

Neutron gives each network function its own stack, so that two projects can use the same addresses:

| Namespace | Owner | Source |
|---|---|---|
| `qrouter-<router id>` | L3 agent, one per router | `neutron/neutron/agent/l3/namespaces.py:25` [CODE] |
| `qdhcp-<network id>` | DHCP agent, one per network with DHCP | `neutron/neutron/agent/linux/dhcp.py:55` [CODE] |
| `snat-<router id>` | L3 agent, DVR only | `neutron/neutron/agent/l3/dvr_snat_ns.py:20` [CODE] |
| `fip-<external network id>` | L3 agent, DVR only | `neutron/neutron/agent/l3/dvr_fip_ns.py:36` [CODE] |
| `ovnmeta-<network>` | OVN metadata agent, on each compute | `neutron/neutron/common/ovn/constants.py:76` [CODE] |

Inside a router namespace, interfaces start with `qr-` toward project networks and `qg-` toward the external network
(`neutron/neutron/agent/l3/namespaces.py:26-27`) [CODE]. With OVN there are no `qrouter-` or `qdhcp-` namespaces: routing
and DHCP become OpenFlow in OVS ([How OVN works](../../networking/ovn/architecture.md)).

```bash
ip netns                                   # list the namespaces of the host
ip netns exec qrouter-<router id> ip addr  # look inside one (read-only)
```

With Kolla these commands run in the agent's container or on the host, since the namespaces are shared with the host
[NOT AVAILABLE: the Kolla mount options for `/run/netns` are not traced in this study].

## VLAN, VXLAN and Geneve

- **VLAN** adds a 4-byte tag with a 12-bit ID to the Ethernet frame. Neutron uses it for provider networks, and ML2/OVS
  uses it inside `br-int` as a local tag ([Local VLANs](../../networking/ovs/ovs-in-neutron.md#local-vlans-and-tunnels)).
- **VXLAN** carries a whole Ethernet frame inside UDP, with a 24-bit network identifier (VNI): the default tenant type of
  Kolla with ML2/OVS. Kolla adds `geneve` to the type drivers only with OVN
  (`kolla-ansible/ansible/group_vars/all/neutron.yml:40`) [CODE].
- **Geneve** does the same with an extensible header, which OVN uses to carry the logical ports of the packet.

An overlay header lives inside the physical packet, so Neutron lowers the MTU of every overlay network: VXLAN by its
overhead (`neutron/neutron/plugins/ml2/drivers/type_vxlan.py:61-63`) [CODE], Geneve by `max_header_size`, 30 bytes by
default (`neutron/neutron/plugins/ml2/drivers/type_geneve.py:38`, `:62-64`,
`neutron/neutron/conf/plugins/ml2/drivers/driver_type.py:46-52`) [CODE]. A guest that ignores the MTU given by DHCP
sends frames that do not fit: the classic "ping works, SSH hangs".

## Names you will meet

| Name | Device | Created by |
|---|---|---|
| `tap<port>` | Tap of a guest NIC | libvirt, or os-vif when it creates the tap |
| `qbr<port>` | Per-port Linux bridge (hybrid plug) | os-vif (`os-vif/vif_plug_ovs/ovs.py:549`) [CODE] |
| `qvb<port>` / `qvo<port>` | veth pair, bridge side / OVS side | os-vif (`os-vif/vif_plug_ovs/ovs.py:137-139`) [CODE] |
| `qr-`, `qg-` | Router ports in `qrouter-` | L3 agent |
| `tap<port>` in `qdhcp-` | DHCP port | DHCP agent |

All are cut to 14 characters (`os-vif/vif_plug_ovs/ovs.py:53`) [CODE], so the port ID prefix is the key.

## See also

- [From the instance NIC to Open vSwitch](from-tap-to-ovs.md): where the tap is plugged.
- [How Open vSwitch works](../../networking/ovs/architecture.md).
- [Neutron in Kolla-Ansible 2026.1](../../../day2/2026.1/components/neutron/).
