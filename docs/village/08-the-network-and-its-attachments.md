---
title: "8. The network and its ports"
description: "How to create a network, give it a range of addresses, and find the port that attaches a machine to it."
remember:
- "A Neutron <strong>network</strong> is an isolated layer-2 segment, usually private to a project."
- "A <strong>subnet</strong> is a range of IP addresses on that network, with a gateway and DHCP settings."
- "A <strong>port</strong> connects one interface to a network and carries its MAC address and fixed IPs."
quiz:
- q: "Which Neutron object holds the fixed IP of an instance's interface?"
  options:
  - "The network"
  - "The port"
  - "The router"
  answer: 1
  explain: "Each port has a MAC address and one or more fixed IPs from a subnet."
  see: "what-it-is-in-openstack"
- q: "Is a subnet a physical part of the data centre?"
  options:
  - "Yes, a set of cables"
  - "No, it is a logical range of addresses on a network"
  answer: 1
  explain: "Networks, subnets and ports are logical objects; the virtual network carries them wherever the instances run."
  see: "what-it-is-in-openstack"
---

# 8. The network and its ports

A virtual machine without a network is of little use. The team wants a private network for its own machines, separate from
those of the other teams.

Nobody plugs in a cable for this. The network is defined in software: you create it, you give it a range of addresses, and
each machine that joins it gets a connection point with one address from the range. The compute hosts carry this network
for real, wherever the machines happen to run.

> [!IMPORTANT]
> **Keep in mind.** These objects are logical. A subnet is not a cable; a port is an interface attached to a resource,
> not a physical socket. The same network can span many hosts.

## What it is in OpenStack

**Neutron** is the networking service. Its three basic objects:

- A **network** is an isolated layer-2 segment, usually private to a project (built over VXLAN or Geneve tunnels, or
  over a VLAN, depending on the cloud).
- A **subnet** is a range of IP addresses on that network (a CIDR such as `192.168.10.0/24`), with a gateway, DNS
  servers and DHCP settings.
- A **port** is a connection point on a network: it has a MAC address and one or more **fixed IPs** from a subnet. An
  instance gets one port per network it is attached to.

## The diagram

```mermaid
flowchart LR
    N["Network: web-net"] --> S["Subnet: web-subnet<br/>192.168.10.0/24"]
    S --> P["Port<br/>fixed IP 192.168.10.5"]
    P -.->|"attached to"| VM["The future instance"]
```

## See it for real

```bash
openstack network create <NET>
openstack subnet create --network <NET> --subnet-range <CIDR> <SUBNET>
openstack port list
```

**On a real host.** The Academy's default Kolla-Ansible platform uses ML2/OVS (Neutron's Open vSwitch driver, with its
own agents). There, `openstack network create` makes no Linux object by itself: it writes records in Neutron's
database. Objects appear where something uses the network. When an instance starts on a compute, its port is plugged
into the Open vSwitch bridge `br-int` of that compute (a `qvo<port-id prefix>` interface with the iptables firewall
described on page 11). On the network hosts, the DHCP agent runs one `qdhcp-<network-id>` namespace per network. You
can look, read-only, with `ip netns list | grep qdhcp-` on a network host and `ovs-vsctl show` inside the
`openvswitch_db` container. These names are specific to ML2/OVS: ML2/OVN builds logical switches and flows instead.
To go further: [Open vSwitch logs](../runbooks/logs/open-vswitch-logs/) (tap and `qvo` names, how to match them to a
port) and [ML2/OVS versus ML2/OVN](../deploy/comparisons/ml2-ovs-versus-ml2-ovn-with-kolla-ansible/).

**Next:** [9. The first instance →](09-neris-first-house.md)
