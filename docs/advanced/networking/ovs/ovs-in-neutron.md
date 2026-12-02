---
title: "Open vSwitch in ML2/OVS"
description: "What Neutron's ML2/OVS back end builds with Open vSwitch on a Kolla-Ansible 2026.1 cloud: br-int, br-tun, br-ex, local VLANs, agents and security groups."
tags: [ovs, neutron, ml2-ovs, kolla-ansible, networking]
level: practise
remember:
  - "ML2/OVS is the default of Kolla-Ansible: <code>neutron_plugin_agent: \"openvswitch\"</code>, with VXLAN tenant networks."
  - "On each host <code>br-int</code> carries the ports, <code>br-tun</code> the VXLAN tunnels and <code>br-ex</code> (where needed) the physical network."
  - "Inside <code>br-int</code> each network gets a local VLAN tag, chosen by the agent of that host: the same network can have different tags on two hosts."
  - "Routing, DHCP and metadata are separate agents with namespaces on the network nodes (or on the computes with DVR)."
  - "Kolla's default security group driver is <code>iptables_hybrid</code>: one Linux bridge (<code>qbr</code>) per instance port, between the tap and <code>br-int</code>."
quiz:
  - q: "Two instances of the same network run on two computes. Must their ports carry the same VLAN tag in <code>br-int</code>?"
    options: ["Yes, the tag is the segmentation ID", "No, each agent picks a local tag on its own host", "Only with DVR"]
    answer: 1
    explain: "The agent allocates local tags from its own pool and translates them to the VXLAN VNI on <code>br-tun</code> <span class=\"ev ev-code\">CODE</span>."
    see: "local-vlans-and-tunnels"
  - q: "Which security group driver does Kolla-Ansible 2026.1 configure for the OVS agent?"
    options: ["<code>openvswitch</code> (native OVS firewall)", "<code>iptables_hybrid</code>", "None"]
    answer: 1
    explain: "<code>openvswitch_agent.ini.j2</code> sets <code>OVSHybridIptablesFirewallDriver</code> <span class=\"ev ev-code\">CODE</span>."
    see: "security-groups"
---

# Open vSwitch in ML2/OVS

This page shows what Neutron's ML2/OVS back end does with Open vSwitch, as Kolla-Ansible 2026.1 (`22.2.0`) deploys it
by default. It is the reference point for the [comparison with OVN](../ovn/ovs-vs-ovn.md).

> [!NOTE]
> **Key answers**
>
> - **The default of Kolla-Ansible:** `neutron_plugin_agent: "openvswitch"`, tenant networks in VXLAN
>   ([Defaults](#the-defaults-of-kolla-ansible-20261)).
> - **Three bridges, three roles:** `br-int` for ports, `br-tun` for tunnels, `br-ex` for a physical network
>   ([Bridges](#bridges-on-a-host)).
> - **Local VLANs:** a network has a tag inside `br-int` that is local to each host ([Local VLANs and
>   tunnels](#local-vlans-and-tunnels)).
> - **Agents do the rest:** L3, DHCP and metadata agents with network namespaces ([Agents](#the-agents)).

## The defaults of Kolla-Ansible 2026.1

| Setting | Default | Source |
|---|---|---|
| Back end | `neutron_plugin_agent: "openvswitch"` | `kolla-ansible/ansible/group_vars/all/neutron.yml:25-26` [CODE] |
| Tenant network type | `vxlan` (Geneve only with OVN) | `kolla-ansible/ansible/group_vars/all/neutron.yml:43` [CODE] |
| Tunnels | `tunnel_types = vxlan`, `l2_population = true`, `arp_responder = true` | `kolla-ansible/ansible/roles/neutron/templates/openvswitch_agent.ini.j2:3-5` [CODE] |
| Security groups | `OVSHybridIptablesFirewallDriver` | `kolla-ansible/ansible/roles/neutron/templates/openvswitch_agent.ini.j2:14` [CODE] |
| DVR | off (`enable_neutron_dvr: false`) | `kolla-ansible/ansible/group_vars/all/neutron.yml:7` [CODE] |
| L3 HA | off: `l3_ha = true` is written only when `enable_neutron_agent_ha` is set | `kolla-ansible/ansible/group_vars/all/neutron.yml:10`, `kolla-ansible/ansible/roles/neutron/templates/neutron.conf.j2:38-42` [CODE] |

## Bridges on a host

```mermaid
flowchart TB
  VM[Instance tap] --> QBR[qbr Linux bridge<br/>iptables rules]
  QBR -->|qvb / qvo veth| INT[br-int<br/>local VLAN tags]
  INT -->|patch| TUN[br-tun<br/>VXLAN ports]
  INT -->|patch| EX[br-ex<br/>physical NIC]
  TUN --> NET[(Tunnel network)]
  EX --> PHY[(Provider / external network)]
```

- **`br-int`**, the integration bridge (`neutron/neutron/conf/plugins/ml2/drivers/ovs_conf.py:28`) [CODE]: every
  instance port, DHCP port and router port plugs here.
- **`br-tun`**, the tunnel bridge (`neutron/neutron/conf/plugins/ml2/drivers/ovs_conf.py:36`) [CODE]: one VXLAN port per
  remote host that shares a network, from `local_ip` (`kolla-ansible/ansible/roles/neutron/templates/openvswitch_agent.ini.j2:24`) [CODE].
- **`br-ex`** (or the bridges of `neutron_bridge_name`), mapped to a physical network by `bridge_mappings`. Kolla writes
  that mapping on the network nodes, and on the computes only when DVR or provider networks need it
  (`kolla-ansible/ansible/roles/neutron/templates/openvswitch_agent.ini.j2:17-20`) [CODE].

## Local VLANs and tunnels

Inside `br-int`, the agent isolates networks with VLAN tags that it allocates from its own pool of 1 to 4094
(`neutron/neutron/plugins/ml2/drivers/openvswitch/agent/ovs_neutron_agent.py:181-182`) [CODE]. On `br-tun` the flows
translate that local tag into the VXLAN network identifier of the network, and back. So:

- the same network can carry tag 3 on one compute and tag 7 on another: the tag means nothing outside the host;
- a port that the agent has not wired, or has cut off, carries the agent's "dead" VLAN tag, `DEAD_VLAN_TAG`
  (`neutron/neutron/plugins/ml2/drivers/openvswitch/agent/ovs_neutron_agent.py:516`) [CODE]. The constant is defined
  in neutron-lib, which this study does not read: commonly 4095, but [NOT AVAILABLE] here.

With `l2_population` and `arp_responder`, `br-tun` answers ARP for known ports locally and floods only where needed.

## The agents

Each function is a separate process, in its own Kolla container (`kolla-ansible/ansible/roles/neutron/defaults/main.yml`) [CODE]:

| Function | Container | What it does |
|---|---|---|
| L2 | `neutron_openvswitch_agent` (`:63`) | Programs `br-int`, `br-tun`, `br-ex` with OpenFlow through `ovsdb` and `ovs-ofctl`-like calls |
| DHCP | `neutron_dhcp_agent` (`:86`) | One `dnsmasq` per network, in a `qdhcp-` namespace |
| L3 | `neutron_l3_agent` (`:102`) | One `qrouter-` namespace per router: routing, SNAT, floating IPs |
| Metadata | `neutron_metadata_agent` (`:144`) | Proxy from the router or DHCP namespace to Nova metadata |

The agents talk to `neutron-server` over RabbitMQ: an agent marked down in `openstack network agent list` is first a
messaging question, then an OVS question.

## Security groups

With `iptables_hybrid`, each instance port goes through a Linux bridge `qbr<port>` with a veth pair `qvb<port>` /
`qvo<port>` to `br-int` (`neutron/neutron/agent/linux/iptables_firewall.py:1050-1059`) [CODE]. The rules are iptables
rules on that bridge, not OpenFlow rules. The native `openvswitch` driver would put them into `br-int` as OpenFlow and
conntrack instead, but Kolla does not set it by default.

## Where this matters

- A packet between two instances on two computes crosses: tap, `qbr`, `br-int`, `br-tun`, VXLAN, `br-tun`, `br-int`,
  `qbr`, tap. Each hop is a place to look ([Debug Open vSwitch](../debug/debug-ovs.md)).
- North-south traffic without DVR goes through the L3 agent of the network node that hosts the router.
- The VXLAN encapsulation is subtracted from the MTU of every VXLAN network
  (`neutron/neutron/plugins/ml2/drivers/type_vxlan.py:61-63`) [CODE]; the size of that overhead is a neutron-lib constant
  that this study does not read [NOT AVAILABLE].

## See also

- [Neutron in Kolla-Ansible 2026.1](../../../day2/2026.1/components/neutron/) and
  [Open vSwitch in Kolla-Ansible 2026.1](../../../day2/2026.1/components/openvswitch/).
- [How OVN works](../ovn/architecture.md): what replaces the agents.
