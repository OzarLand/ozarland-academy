---
title: Reconfigure Neutron
description: "Change Neutron with kolla-ansible @release@ without losing the network of the instances: files, order of the hosts, checks."
tags: [neutron, ovs, ovn, l3-agent, reconfigure, override]
impact: [writes-config, restarts-on-drift]
quiz:
  - q: "You change an option of the L3 agent. In which order do you apply it?"
    options: ["All the network nodes together", "One network node, check the routers, then the next", "The computes first"]
    answer: 1
    explain: "The other network node keeps the routers working if something goes wrong."
    see: "2-apply-in-the-right-order"
  - q: "Does <code>-t neutron</code> restart Open vSwitch?"
    options: ["Yes, always", "No: Open vSwitch has its own tag", "Only on controllers"]
    answer: 1
    explain: "The switch of the host has the tag <code>openvswitch</code>. Treat it as a separate and more dangerous change."
    see: "what-a-restart-means-for-the-network"
---

# Reconfigure Neutron

## 1. Choose the right file

On the deploy host, in `/etc/kolla/config/`:

| File | Reaches |
|---|---|
| `neutron.conf` | All the Neutron containers, on controllers, network nodes **and computes** |
| `neutron/neutron-server.conf` | The Neutron server only |
<!-- if: ussuri -->
| `neutron/ml2_conf.ini` | The Neutron server **and the Open vSwitch agent of every compute** |
<!-- else -->
| `neutron/ml2_conf.ini` | The Neutron server only |
<!-- end -->
| `neutron/openvswitch_agent.ini` | The Open vSwitch agent, on network nodes and computes |
| `neutron/l3_agent.ini`, `neutron/dhcp_agent.ini` | These agents, on the network nodes |
| `neutron/<host>/<file>` | The same file, on one host only |

For an option of the server, prefer `neutron/neutron-server.conf`: written in `neutron.conf`, it restarts the agents of
all the computes for nothing.

## 2. Apply in the right order

```bash
# Write everywhere, look at the difference
kolla-ansible genconfig -i multinode -t neutron

# Controllers
kolla-ansible deploy-containers -i multinode -t neutron --limit control

# Network nodes, one at a time
kolla-ansible deploy-containers -i multinode -t neutron --limit network01
#   check, wait for the routers, then:
kolla-ansible deploy-containers -i multinode -t neutron --limit network02

# Computes, by groups
kolla-ansible deploy-containers -i multinode -t neutron --limit 'compute[0:9]'
```

> [!WARNING]
> `kolla-ansible reconfigure -i multinode -t neutron` restarts the agents of all the hosts at about the same time,
> both network nodes included.

## What a restart means for the network

| Container | During its restart |
|---|---|
| `neutron_server`<!-- if: 2025.2+ -->, `neutron_rpc_server`<!-- end --> | No network operation: no new instance, no new port. Existing traffic continues |
| `neutron_openvswitch_agent` | New ports of this host wait. Existing flows are meant to stay |
| `neutron_l3_agent` | Routers of this host are no longer updated. **Can cut** floating IPs and routing |
| `neutron_dhcp_agent` | Instances that ask for an address must wait |
| `neutron_metadata_agent` | cloud-init of new instances waits |
<!-- if: ..2025.2 -->
| `neutron_ovn_metadata_agent` | With OVN: cloud-init of new instances of this host waits |
<!-- else -->
| `neutron_ovn_metadata_agent` | With OVN: cloud-init of new instances of this host waits. It may be replaced by `neutron_ovn_agent` |
<!-- end -->

Open vSwitch and OVN are **not** touched by `-t neutron`. They have their own tags, `openvswitch` and `ovn`, and their
restart is more dangerous: see [Open vSwitch](../components/openvswitch.md) and [OVN](../components/ovn.md).

<!-- if: 2025.2+ -->
The L3 and DHCP agents run `keepalived`, `dnsmasq` and similar programs in containers of their own
(`neutron_agents_wrappers`), so that the restart of an agent does not kill them.
<!-- else -->
### Before you restart an L3 agent

- With `enable_neutron_agent_ha: "yes"`, the agent **removes the network namespaces of its routers** when it starts, then
  builds them again. Routers of this host are cut for that time. HA routers move to the other node; the others wait.
- Without this option, namespaces stay, but the programs started by the agent stop with its container.
<!-- end -->

To limit the cut, move the routers away first or make sure they are HA:

```bash
openstack router list --long -c Name -c HA
openstack network agent list --router <router> --long     # which node is active
```

## Check afterwards

```bash
openstack network agent list                    # all alive
ip netns | wc -l                                # on a network node: as many as before
ping <floating IP of a test instance>           # keep it running during the change
openstack server create ... && openstack console log show <server>    # DHCP and metadata work
```

## Frequent mistakes

- **Starting with the computes.** Controllers first: an agent that is newer than its server can fail.
- **Restarting both network nodes in one batch.** Even HA routers need one node alive.
- **Changing `neutron_plugin_agent`** (from Open vSwitch to OVN) as if it were an option. It is a migration project.
- **Changing `neutron_bridge_name` or `neutron_external_interface` on a cloud in service.** This rewires the hosts: test
  it, then do it host by host with a console access to the machine.
