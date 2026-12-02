---
title: "OVS and OVN compared"
description: "ML2/OVS and ML2/OVN side by side: control plane, agents, routing, DHCP, metadata, tunnels, limits, and what changes for an operator."
tags: [ovs, ovn, ml2-ovs, ml2-ovn, comparison, networking]
level: practise
remember:
  - "OVS is the switch; OVN is a control plane for that switch. ML2/OVS and ML2/OVN both use OVS, they differ in who programs it."
  - "ML2/OVS: agents and RabbitMQ, namespaces, VXLAN. ML2/OVN: OVSDB databases, flows everywhere, Geneve."
  - "With OVN the state lives in two more databases that must stay healthy and consistent with Neutron's."
  - "Kolla-Ansible keeps ML2/OVS by default and does not migrate an existing cloud from one to the other."
quiz:
  - q: "Which statement is true?"
    options: ["OVN replaces Open vSwitch", "OVN programs Open vSwitch through <code>ovn-controller</code>", "ML2/OVS does not use OpenFlow"]
    answer: 1
    explain: "<code>ovn-controller</code> drives the local <code>ovs-vswitchd</code> as an OpenFlow controller <span class=\"ev ev-code\">CODE</span>; ML2/OVS's agent also programs OpenFlow."
    see: "the-short-answer"
  - q: "Your Kolla-Ansible cloud runs ML2/OVS. You set <code>neutron_plugin_agent: \"ovn\"</code> and reconfigure. What happens?"
    options: ["Kolla migrates the networks", "The Neutron precheck fails: migration is not supported", "Both back ends run side by side"]
    answer: 1
    explain: "<code>neutron_plugin_agent_check.yml</code> asserts that the setting matches the containers already deployed <span class=\"ev ev-code\">CODE</span>."
    see: "what-changes-for-an-operator"
---

# OVS and OVN compared

The question "OVS or OVN?" mixes two levels. Open vSwitch is the virtual switch on every host. OVN is a network
control plane that programs it. Neutron has two back ends built on Open vSwitch: **ML2/OVS**, where Neutron's own agents
program the switch, and **ML2/OVN**, where OVN does. This page compares the two back ends.

> [!NOTE]
> **Key answers**
>
> - **Same switch, different brain** ([The short answer](#the-short-answer)).
> - **Side by side:** control plane, L3, DHCP, metadata, tunnels, security groups ([Comparison table](#comparison-table)).
> - **For an operator:** fewer agents, two more databases, other tools, other failure modes
>   ([What changes for an operator](#what-changes-for-an-operator)).
> - **Kolla-Ansible:** ML2/OVS by default, no migration path in the tool ([Kolla-Ansible's position](#kolla-ansibles-position)).

## The short answer

```mermaid
flowchart LR
  subgraph ML2/OVS
    NS1[neutron-server] -->|RabbitMQ RPC| A1[OVS agent<br/>L3 agent<br/>DHCP agent<br/>metadata agent]
    A1 -->|OpenFlow, iptables,<br/>namespaces| S1[Open vSwitch]
  end
  subgraph ML2/OVN
    NS2[neutron-server] -->|OVSDB| NB[(NB)] --> ND[ovn-northd] --> SB[(SB)]
    SB --> OC[ovn-controller] -->|OpenFlow| S2[Open vSwitch]
  end
```

In both, the forwarding is done by the same Open vSwitch datapath ([How Open vSwitch works](../ovs/architecture.md)).
The difference is above it: RPC messages to per-host agents that keep namespaces and processes, or a declarative model in
databases compiled into flows ([How OVN works](architecture.md)).

## Comparison table

| Topic | ML2/OVS (Kolla default) | ML2/OVN |
|---|---|---|
| Control channel | RabbitMQ RPC between `neutron-server` and agents | OVSDB: Neutron writes NB; chassis read SB |
| State outside Neutron's database | In each agent's memory and on each host | In the NB and SB databases (RAFT clusters) |
| L2 programming | `neutron-openvswitch-agent` | `ovn-controller` |
| Bridges | `br-int`, `br-tun`, `br-ex` | `br-int`, `br-ex` (no `br-tun`) |
| Routing | L3 agent, `qrouter-` namespaces on network nodes; DVR optional | Distributed logical routers; gateway chassis for SNAT and centralised FIPs |
| DHCP | DHCP agent, `dnsmasq` per network | Native, flows in `ovn-controller` |
| Metadata | Metadata agent with the router or DHCP namespace | OVN metadata agent on each chassis, `ovnmeta-` namespace |
| Security groups (Kolla) | `iptables_hybrid`: Linux bridge per port | OVN ACLs on port groups, conntrack in OVS |
| Tenant tunnels (Kolla) | VXLAN | Geneve, UDP 6081 |
| MTU of tenant networks | VXLAN overhead subtracted | Geneve overhead with `max_header_size = 38` |
| Main tools | `ovs-vsctl`, `ovs-ofctl`, `ip netns`, `iptables` | `ovn-nbctl`, `ovn-sbctl`, `ovn-trace`, plus the OVS tools |

Sources: the Kolla templates and Neutron code cited in [Open vSwitch in ML2/OVS](../ovs/ovs-in-neutron.md) and
[Neutron with ML2/OVN](ml2-ovn.md) [CODE].

## What changes for an operator

**Fewer moving parts on each host.** A compute with ML2/OVN runs `ovn_controller` and `neutron_ovn_metadata_agent`
(`kolla-ansible/ansible/roles/ovn-controller/defaults/main.yml:4`, `kolla-ansible/ansible/roles/neutron/defaults/main.yml:158`) [CODE],
not an L2 agent plus namespaces for every router and network on network nodes.

**More central state.** The NB and SB databases become critical: a Southbound database without a leader stops new
changes everywhere, and a Northbound database that drifts from Neutron needs the sync tools
([Keeping Neutron and OVN consistent](ml2-ovn.md#keeping-neutron-and-ovn-consistent)). Their health is read with
`cluster/status`, not with `openstack network agent list`.

**Agents are a view.** `openstack network agent list` with ML2/OVN shows chassis registered in the Southbound database,
not processes that report over RabbitMQ. Neutron's troubleshooting guide notes that stale rows there come from chassis
that were not stopped cleanly (`neutron/doc/source/admin/ovn/troubleshooting.rst:49-57`) [CODE].

**Routing changes place.** East-west traffic no longer goes through a network node. North-south traffic goes through
the gateway chassis that hosts the router's `cr-lrp` port, or stays on the compute with distributed floating IPs.

**Different gaps.** ML2/OVN does not cover everything ML2/OVS does: DHCP with custom security groups, DNS behaviour,
east-west fragmentation, metering ([Known gaps](ml2-ovn.md#known-gaps-compared-with-ml2ovs)).

**Debugging is by simulation.** `ovn-trace` simulates a packet through the logical pipeline from the Southbound database,
before looking at OpenFlow; with ML2/OVS one follows the packet through bridges and namespaces
([Debugging method](../debug/method.md)).

## Kolla-Ansible's position

- The default stays `neutron_plugin_agent: "openvswitch"`; the only other valid value is `ovn`
  (`kolla-ansible/ansible/group_vars/all/neutron.yml:25-26`) [CODE].
- Some features need OVN: the Octavia OVN provider driver agent is enabled only with OVN
  (`kolla-ansible/ansible/group_vars/all/octavia.yml:3`) [CODE].
- A deployed cloud cannot be switched by Kolla-Ansible: its Neutron precheck fails if the setting does not match the
  containers or volumes already present, in both directions
  (`kolla-ansible/ansible/roles/neutron/tasks/neutron_plugin_agent_check.yml:24-39`) [CODE]. A migration is a project
  of its own, with Neutron's tooling (`neutron/tools/ovn_migration/`) [CODE] and outside what this module documents.

Elsewhere the choice is already made: the OpenStack operators on OpenShift and OKD support ML2/OVN only
([OVN in the OpenStack operators](../kubernetes/ovn-in-openstack-operators.md)).

## Choosing, in one paragraph

ML2/OVS is simpler to reason about host by host and is what most Kolla-Ansible material, including this academy's lab,
assumes. ML2/OVN removes the agent sprawl and distributes routing, at the cost of two clustered databases to operate and
new tools to learn. Neither is "faster" in general: this study has no measurement to offer [NOT AVAILABLE].

## See also

- [Open vSwitch in ML2/OVS](../ovs/ovs-in-neutron.md) and [Neutron with ML2/OVN](ml2-ovn.md).
- [Deployment patterns](../../../deploy/): the module that compares deployment choices.
