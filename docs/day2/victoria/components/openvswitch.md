---
title: Open vSwitch
description: "Operate Open vSwitch with Kolla-Ansible victoria: why its restart is dangerous, how to do it host by host, and how to look at the ports."
tags: [openvswitch, ovs, compute, network]
---
<!-- Written by tools/site/day2_render.py: change src/day2/components/openvswitch.md, not this file. -->

# Open vSwitch

Open vSwitch is the virtual switch of each network node and of each compute. The traffic of the instances goes through
it.

| | |
|---|---|
| Tag | `openvswitch` |
| Hosts | Network nodes, **all computes** |
| Containers | `openvswitch_vswitchd` (the switch), `openvswitch_db` (its configuration) |
| Logs | `/var/log/kolla/openvswitch/` |

## Its restart is a cut

> [!CAUTION]
> When `openvswitch_vswitchd` restarts, **the instances of the host can lose the network**, and so can the host itself if
> its own network goes through a bridge of Open vSwitch. Never run `-t openvswitch` on all the hosts.

This also happens when the image changes: an upgrade or a `deploy` after a `pull` recreates it.

Host by host:

```bash
# 1. Move the instances away, if you can
openstack compute service set --disable compute01 nova-compute
# 2. Apply
kolla-ansible deploy -i multinode -t openvswitch --limit compute01
# 3. Check: the agent, the ports, an instance
openstack network agent list --host compute01
docker exec openvswitch_vswitchd ovs-vsctl show
# 4. Give the host back
openstack compute service set --enable compute01 nova-compute
```

If the traffic does not come back, restart the network agent of the host: it writes all the rules again.

```bash
docker restart neutron_openvswitch_agent       # with OVN: docker restart ovn_controller
```

For a network node, move the routers before: see
[Neutron](neutron.md#move-the-routers-of-a-network-node).

## Look

```bash
docker exec openvswitch_vswitchd ovs-vsctl show                       # bridges, ports, errors
docker exec openvswitch_vswitchd ovs-ofctl -O OpenFlow13 dump-flows br-int | wc -l    # 0 rules: the agent has a problem
docker exec openvswitch_vswitchd ovs-appctl dpctl/show                # counters of the ports
```

| Bridge | Role |
|---|---|
| `br-int` | Where the instances are connected |
| `br-tun` | Tunnels between the hosts (without OVN) |
| `br-ex` | The external network |

## Faults

| What you see | Look at |
|---|---|
| `could not open network device` on a port | An instance stopped badly, or an interface renamed on the host |
| `br-ex` has no physical port | `neutron_external_interface` is wrong, or the interface changed its name after an update of the system |
| The host lost its network after a run | The interface of the host was given to `br-ex`. Use the console of the machine, and use another interface for the external network |

The [advanced section](../../../advanced/) explains how the packets travel.
