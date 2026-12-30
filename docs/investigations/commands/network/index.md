---
title: "Part 2: the network path"
description: "Episodes 7 to 11: follow the packet from the Neutron port to the agents, the bridge, OVN, and the namespaces that answer the guest."
tags: [neutron, ovs, ovn, diagnostics]
---

# Part 2: the network path

The guest is healthy and still nobody reaches it. Five commands follow the path of the packet: the port, the agents, the bridge (Open vSwitch or OVN), then the namespaces that serve DHCP, routing and metadata.

| Episode | Command | You start from |
|---|---|---|
| [07 · Bound, plugged, or merely listed?](07-openstack-port-show.md) | `openstack port show` | The address is known, no traffic |
| [08 · Alive is not the same as working](08-openstack-network-agent-list.md) | `openstack network agent list` | Ports `DOWN` on one host, slow DHCP |
| [09 · What the bridge did with the port](09-ovs-vsctl-ofctl.md) | `ovs-vsctl, ovs-ofctl, ofproto/trace` | Port `ACTIVE`, tap present, nothing passes |
| [10 · Intent, binding, and the chassis that answers](10-ovn-nbctl-sbctl.md) | `ovn-nbctl, ovn-sbctl, ovn-trace` | The same symptom, with OVN |
| [11 · Where DHCP, routing and metadata actually live](11-ip-netns.md) | `ip netns` | No address in the VM, metadata unreachable |

Read them in order the first time: each one starts where the previous one stopped. During an incident, open the one of the command in front of you.

> [!IMPORTANT]
> The commands were checked against the documentation and the source code of each project. OzarLand has not run these
> episodes on a lab. Options and output fields change with the release: check them on yours.
