---
title: "How Open vSwitch works"
description: "The parts of Open vSwitch an operator meets: ovsdb-server, ovs-vswitchd, the kernel datapath and its flow cache, bridges, ports and OpenFlow tables."
tags: [ovs, openflow, datapath, networking]
level: practise
remember:
  - "Open vSwitch is two daemons and a cache: <code>ovsdb-server</code> keeps the configuration, <code>ovs-vswitchd</code> decides, the kernel datapath forwards."
  - "The first packet of a flow goes up to <code>ovs-vswitchd</code> (an upcall); the next ones are handled in the kernel by the cached flow."
  - "OpenFlow tables are the rules; datapath flows are the cache. Debug the rules with <code>ofproto/trace</code>, the cache with <code>dpctl/dump-flows</code>."
  - "A bridge in <code>secure</code> fail mode forwards nothing on its own when its controller is away."
quiz:
  - q: "Where is the first packet of a new connection decided?"
    options: ["In the kernel datapath", "In <code>ovs-vswitchd</code>, after an upcall", "In <code>ovsdb-server</code>"]
    answer: 1
    explain: "The kernel finds no matching flow and queues the packet to userspace; <code>ovs-vswitchd</code> runs the OpenFlow tables and installs a flow for the next packets."
    see: "the-path-of-a-packet"
  - q: "Which daemon stores the bridges, ports and their options?"
    options: ["<code>ovsdb-server</code>", "<code>ovs-vswitchd</code>", "The kernel module"]
    answer: 0
    explain: "The configuration lives in the <code>Open_vSwitch</code> database served by <code>ovsdb-server</code>; <code>ovs-vswitchd</code> reads it and applies it."
    see: "the-three-parts"
---

# How Open vSwitch works

Open vSwitch (OVS) is the switch that both network back ends of Neutron program: ML2/OVS through its agents, ML2/OVN
through `ovn-controller`. Whatever the back end, a packet of an instance crosses OVS, so this page comes first.

> [!NOTE]
> **Key answers**
>
> - **Three parts:** `ovsdb-server` stores the configuration, `ovs-vswitchd` turns it into forwarding decisions, the
>   kernel datapath forwards packets ([The three parts](#the-three-parts)).
> - **Rules and cache are two things:** OpenFlow tables hold the rules; the datapath holds a cache of decisions, filled
>   on the first packet of each flow ([The path of a packet](#the-path-of-a-packet)).
> - **The controller decides what a bridge does:** with a controller in `secure` fail mode, no controller means no new
>   flows ([Bridges, ports and controllers](#bridges-ports-and-controllers)).
> - **Version read:** Open vSwitch `v3.5.4`, the 3.5 series that Kolla 2026.1 installs on its RPM images
>   ([Sources and versions](../../reference/sources-and-versions.md)).

## The three parts

| Part | What it does | Where it runs in Kolla-Ansible 2026.1 |
|---|---|---|
| `ovsdb-server` | Serves the `Open_vSwitch` database: bridges, ports, interfaces, controllers, and the `external_ids` other programs read (OVN reads its settings there). Clients talk OVSDB over a socket or TCP. | Container `openvswitch_db`, port 6640 |
| `ovs-vswitchd` | Reads the database, creates the datapath ports, holds the OpenFlow tables, answers the controllers, and handles every packet the kernel cannot handle by itself. | Container `openvswitch_vswitchd` |
| Datapath | The fast path. With the default `ovs_datapath: system` it is the `openvswitch` kernel module; with DPDK it is `netdev`, in userspace. | The host kernel: a container cannot ship it |

The datapath is described by its own guide: it implements datapaths (like bridges) with vports (like ports), each with a
flow table that "userspace populates with flows that map from keys based on packet headers and metadata to sets of
actions".

Consequence for an operator: restarting `openvswitch_vswitchd` empties the userspace state (OpenFlow tables included)
until its controllers or agents reprogram it, while the kernel module stays loaded. How long traffic is affected depends
on how quickly the controller reprograms the bridge. It was not measured.

## The path of a packet

```mermaid
flowchart LR
  P[Packet on a vport] --> K{Flow in the<br/>datapath cache?}
  K -- yes --> A[Execute the cached actions<br/>in the kernel]
  K -- no --> U[Upcall to ovs-vswitchd]
  U --> T[Run the OpenFlow tables<br/>table 0, resubmits...]
  T --> I[Install a datapath flow<br/>with a mask]
  I --> A
```

1. **Lookup.** The kernel extracts the flow key of the packet and looks it up in its flow table. "If there is a
   matching flow, it executes the associated actions. If there is no match, it queues the packet to userspace".
2. **Upcall and translation.** `ovs-vswitchd` runs the packet through the OpenFlow tables (the slow path) and computes
   the actions.
3. **Megaflow.** It installs a *wildcarded* flow: a key plus a mask where a `0` bit "will match either a `1` or `0` bit
   of an incoming packet", so that one datapath flow covers many connections. This is what people call megaflows.
4. **Expiry.** Idle datapath flows are removed after at most `max-idle`, 10 000 ms by default, and the datapath holds at
   most `flow-limit` flows, 200 000 by default.

Two practical consequences:

- **`ovs-ofctl dump-flows` and `ovs-appctl dpctl/dump-flows` answer different questions.** The first shows the rules
  (what *should* happen), the second shows the cache (what *did* happen to recent traffic). A rule with a zero packet
  counter can still be right if no packet needed it yet.
- **A flow change does not hit packets already cached until revalidation.** `ovs-vswitchd` revalidates datapath flows
  in the background (`max-revalidator`).

## Bridges, ports and controllers

- **Bridge**: an OpenFlow switch with its own tables. Neutron and OVN create several on one host (`br-int`, `br-ex`,
  and with ML2/OVS `br-tun`).
- **Port and interface**: a port belongs to a bridge and holds one interface (or several for a bond). An interface has
  a type: `system` (a host NIC), `internal` (a host-side interface of the bridge), `patch` (a cable between two bridges),
  `vxlan` or `geneve` (a tunnel endpoint).
- **Patch ports** join bridges without leaving the datapath. They are how `br-int` reaches `br-tun` and `br-ex` in
  ML2/OVS, and how OVN reaches the provider bridges.
- **OpenFlow tables**: numbered tables, entered at table 0, with `resubmit` and `goto_table` to move between them. Neutron's OVS agent and `ovn-controller`
  each lay out their own table numbering.
- **Controller and fail mode**: a bridge can be driven by an OpenFlow controller. In `standalone` fail mode, when the
  controller is silent for three inactivity probes, OVS falls back to a MAC-learning switch; in `secure` mode it "will
  not set up flows on its own when the controller connection fails".
  Kolla-Ansible creates `br-int` with `fail_mode: secure` for OVN.

## What to remember when you debug

- Start from the database (`ovs-vsctl show`): is the port on the right bridge, with the right type and options?
- Then the rules (`ovs-ofctl dump-flows <bridge>`, `ovs-appctl ofproto/trace`): what would a packet do?
- Then the cache (`ovs-appctl dpctl/dump-flows`): what did recent packets do?

The commands, with what each one proves, are in [Debug Open vSwitch](../debug/debug-ovs.md).

## See also

- [Open vSwitch in ML2/OVS](ovs-in-neutron.md): what Neutron's agents put in these bridges.
- [Open vSwitch in Kolla-Ansible 2026.1](../../../day2/2026.1/components/openvswitch/): the role, its containers and
  its risks.
- [How OVN works](../ovn/architecture.md): the same switch, programmed by OVN.

<details markdown>
<summary><b>Sources</b></summary>

Files and lines read for each section. The trees and their versions are in [Sources and versions](../../reference/sources-and-versions.md).

- **The three parts:** `kolla-ansible/ansible/roles/openvswitch/defaults/main.yml:4`, `kolla-ansible/ansible/group_vars/all/openvswitch.yml:14`, `kolla-ansible/ansible/roles/openvswitch/defaults/main.yml:20`, `kolla-ansible/ansible/group_vars/all/openvswitch.yml:5`, `ovs/Documentation/topics/datapath.rst:33-38`
- **The path of a packet:** `ovs/Documentation/topics/datapath.rst:40-44`, `ovs/Documentation/topics/datapath.rst:111-121`, `ovs/vswitchd/vswitch.xml:165-189`, `ovs/vswitchd/vswitch.xml:193-200`
- **Bridges, ports and controllers:** `ovs/Documentation/topics/tracing.rst:42-45`, `ovs/vswitchd/vswitch.xml:1377-1410`, `kolla-ansible/ansible/roles/ovn-controller/tasks/setup-ovs.yml:2-11`

</details>
