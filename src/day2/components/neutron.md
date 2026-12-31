---
title: Neutron
description: "Operate Neutron with Kolla-Ansible @release@: containers, agents, impact of restarts, and how to find why an instance has no network."
tags: [neutron, ovs, ovn, l3-agent, dhcp, metadata]
---

# Neutron

Neutron describes the networks. Open vSwitch or OVN carries the traffic.

| | |
|---|---|
| Tag | `neutron` |
| Overrides | See [Reconfigure Neutron](../operations/reconfigure-neutron.md#1-choose-the-right-file) |
| Logs | `/var/log/kolla/neutron/` |

| Container | Host | Role |
|---|---|---|
| `neutron_server` | Controllers | The API |
<!-- if: 2025.2+ -->
| `neutron_rpc_server`, `neutron_periodic_worker` | Controllers | The dialogue with the agents, the regular tasks |
<!-- end -->
| `neutron_openvswitch_agent` | Network nodes, computes | Connects the instances of the host |
| `neutron_l3_agent` | Network nodes | Routers and floating IPs |
| `neutron_dhcp_agent` | Network nodes | Addresses of the instances |
| `neutron_metadata_agent` | Network nodes | Metadata for cloud-init |
| `neutron_ovn_metadata_agent` | Computes, with OVN | Metadata for cloud-init |

With [OVN](ovn.md), the Open vSwitch, L3 and DHCP agents do not exist: OVN does their work.

<!-- if: ..2024.2 -->
Linux Bridge still exists in this release but is removed in 2025.1. Do not choose it for a new cloud.
<!-- end -->

## What a restart cuts

See [the table of the restarts](../operations/reconfigure-neutron.md#what-a-restart-means-for-the-network). In short:
the server cuts nothing, the agent of a compute should cut nothing, **the L3 agent can cut the routers of its host**.

## Check

```bash
openstack network agent list                       # all alive
ip netns                                           # on a network node: qrouter-… and qdhcp-…
docker exec openvswitch_vswitchd ovs-vsctl show    # no "error" on a port
```

## An instance has no network

Go from the instance to the outside:

1. **The port.** `openstack port list --server <server> --long`: it must be `ACTIVE`. `DOWN` or `binding_failed` means
   that the agent of the compute was not working when the instance started. Repair the agent, then stop and start the
   instance.
2. **The security group.** Does it allow what you test? Without a rule, `ping` is refused.
3. **The address.** Look in the console: `openstack console log show <server>`. No address: see DHCP below.
4. **The router.** On the active network node: `ip netns exec qrouter-<id> ping <address of the instance>`.
5. **The outside.** From the same namespace, `ping` the gateway of the external network.

| What you see | Look at |
|---|---|
| No address on **one** host | The agent of the compute, then the tunnel between the hosts: MTU, firewall (UDP 4789 for VXLAN) |
| No address **anywhere** | `neutron_dhcp_agent`, and its namespaces `qdhcp-…` |
| Address, but no metadata | `neutron_metadata_agent` or `neutron_ovn_metadata_agent`, then the Nova metadata API |
| Private addresses answer, floating IPs do not | `neutron_l3_agent`, `openstack network agent list --router <router> --long` |
| Small packets pass, large ones do not | The MTU: 50 bytes less with VXLAN |

## Move the routers of a network node

Before a maintenance:

```bash
l3=$(openstack network agent list --host network01 --agent-type l3 -f value -c ID)
openstack network agent set --disable $l3
openstack router list --agent $l3
openstack network agent remove router --l3 $l3 <router>
openstack network agent add router --l3 <ID of the other agent> <router>
```

HA routers move by themselves. The others are cut while they move.
