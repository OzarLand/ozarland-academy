---
title: "From the instance NIC to Open vSwitch"
description: "How a guest's network card reaches Open vSwitch: the VIF type chosen by Neutron, os-vif, the hybrid and direct plugs, and why OVS sits in the middle."
tags: [virtualization, networking, nova, os-vif, neutron, ovs]
level: practise
remember:
  - "Neutron chooses how a port is wired when it binds it: the VIF type (<code>ovs</code>) and details such as <code>ovs_hybrid_plug</code>."
  - "Nova turns that into an os-vif object; os-vif builds the host side, libvirt the tap."
  - "Hybrid plug (ML2/OVS with <code>iptables_hybrid</code>): tap → <code>qbr</code> Linux bridge → <code>qvb</code>/<code>qvo</code> veth → <code>br-int</code>."
  - "Direct plug (OVN, or ML2/OVS with the native firewall): the tap is a port of <code>br-int</code>."
  - "Either way, the OVS port carries <code>external_ids:iface-id</code> = the Neutron port ID: that is how the agent or <code>ovn-controller</code> recognizes it."
quiz:
  - q: "Who decides whether a port uses the hybrid plug?"
    options: ["Nova, from <code>nova.conf</code>", "Neutron, in the port binding, from the agent's firewall driver", "libvirt"]
    answer: 1
    explain: "The OVS mechanism driver copies the agent's <code>ovs_hybrid_plug</code> into the binding details, and the agent sets it when its firewall requires it <span class=\"ev ev-code\">CODE</span>."
    see: "1-neutron-chooses-the-wiring"
  - q: "How does the OVS agent or <code>ovn-controller</code> know which Neutron port an OVS interface belongs to?"
    options: ["By its name only", "By <code>external_ids:iface-id</code>, set to the Neutron port ID", "By its MAC address only"]
    answer: 1
    explain: "os-vif writes <code>iface-id</code>, <code>attached-mac</code> and <code>vm-uuid</code> on the interface it creates <span class=\"ev ev-code\">CODE</span>; libvirt does the same through the <code>interfaceid</code> of its virtual port."
    see: "4-the-port-on-br-int"
---

# From the instance NIC to Open vSwitch

The [previous page](linux-building-blocks.md) named the devices. This one follows a guest's network card from the
tap to `br-int`, the Open vSwitch bridge where every OpenStack network meets, in Nova `33.0.2`, os-vif `4.3.1` and
Neutron `28.0.2`. The next chapter, [How Open vSwitch works](../../networking/ovs/architecture.md), starts at `br-int`.

> [!NOTE]
> **Key answers**
>
> - **Three actors:** Neutron chooses, Nova and os-vif build, libvirt creates the tap ([The chain](#the-chain)).
> - **Two shapes:** hybrid plug with a Linux bridge, or direct plug into `br-int` ([Two shapes](#two-shapes-on-the-host)).
> - **Why OVS:** one programmable switch for every network of the host ([Why Open vSwitch](#why-open-vswitch)).

## The chain

```mermaid
sequenceDiagram
  participant NS as neutron-server
  participant NC as nova-compute
  participant OV as os-vif (ovs plugin)
  participant LV as libvirt
  participant OVS as Open vSwitch
  NC->>NS: bind port to this host
  NS-->>NC: vif_type=ovs, vif_details (ovs_hybrid_plug, bridge br-int)
  NC->>NC: build os-vif object (VIFBridge or VIFOpenVSwitch)
  NC->>OV: plug
  OV->>OVS: qbr + veth + qvo port, or the tap port on br-int
  NC->>LV: domain XML with one interface per port
  LV->>LV: create tap, attach it (qbr, or br-int)
  OVS-->>NS: agent or ovn-controller sees iface-id, port goes ACTIVE
```

### 1. Neutron chooses the wiring

When Nova binds a port to a host, the mechanism driver answers with a VIF type and details.

- **ML2/OVS.** The driver copies the agent's `ovs_hybrid_plug` into the details
  (`neutron/neutron/plugins/ml2/drivers/openvswitch/mech_driver/mech_openvswitch.py:185-192`) [CODE]. The agent reports
  it from its firewall driver (`neutron/neutron/plugins/ml2/drivers/openvswitch/agent/ovs_neutron_agent.py:357-358`)
  [CODE], and the `iptables_hybrid` driver, the Kolla default, requires it
  (`neutron/neutron/agent/linux/iptables_firewall.py:1050-1051`) [CODE].
- **ML2/OVN.** The driver answers `ovs` without hybrid plug, with an `ovs_create_tap` detail
  (`neutron/neutron/plugins/ml2/drivers/ovn/mech_driver/mech_driver.py:260-269`) [CODE]. `[ovn] ovs_create_tap` is false
  by default and deprecated since 2026.1 (`neutron/neutron/conf/plugins/ml2/drivers/ovn/ovn_conf.py:248-257`) [CODE].

### 2. Nova builds an os-vif object

`nova/nova/network/os_vif_util.py` turns the binding into an os-vif object [CODE]:

- hybrid plug → `VIFBridge` with a bridge named `qbr<port>` (`nova/nova/network/os_vif_util.py:362-369`, `:68`) [CODE];
- otherwise → `VIFOpenVSwitch` on the bridge Neutron gave, `br-int`, with `create_port` set from `delegate_create`
  (`nova/nova/network/os_vif_util.py:370-380`) [CODE], which Nova sets to true for ports it reads from Neutron
  (`nova/nova/network/neutron.py:3418`) [CODE];
- `create_tap` follows the Neutron detail (`nova/nova/network/os_vif_util.py:336-342`) [CODE].

### 3. os-vif plugs, libvirt creates the tap

The os-vif `ovs` plugin dispatches on the object type (`os-vif/vif_plug_ovs/ovs.py:421-440`) [CODE]:

| Object | os-vif does | libvirt `<interface>` (`nova/nova/virt/libvirt/vif.py`) |
|---|---|---|
| `VIFBridge` | Creates `qbr<port>`, the veth `qvb<port>`/`qvo<port>`, adds `qvb` to `qbr` and `qvo` to `br-int` (`os-vif/vif_plug_ovs/ovs.py:315-337`) [CODE] | `type='bridge'` on `qbr<port>`: libvirt creates the tap and adds it to the Linux bridge (`:454-457`) [CODE] |
| `VIFOpenVSwitch`, `create_port` | Ensures `br-int` and creates the OVS port `tap<port>` (`os-vif/vif_plug_ovs/ovs.py:372-396`) [CODE] | `type='ethernet'`: libvirt creates the tap, whose name matches the port already in OVS (`:459-487`) [CODE] |
| `VIFOpenVSwitch`, `create_tap` | Also creates the tap itself (`os-vif/vif_plug_ovs/ovs.py:236-262`) [CODE] | `type='ethernet'`, `managed='no'`: libvirt uses the existing tap (`:479-483`) [CODE] |
| `VIFOpenVSwitch`, neither | Ensures `br-int` only | `type='bridge'` with `<virtualport type='openvswitch'>` and the port ID: libvirt adds the tap to `br-int` (`:488-492`, `:521-524`) [CODE] |

Nova calls `plug_vifs` before it starts the guest ([Step 3 of the boot](../compute/boot-an-instance.md#3-plug-the-vifs)).

### 4. The port on br-int

The OVS interface carries `external_ids` with `iface-id` (the Neutron port ID), `attached-mac` and `vm-uuid`
(`os-vif/vif_plug_ovs/ovsdb/ovsdb_lib.py:167-170`) [CODE]. That is the link between the two worlds:

- with ML2/OVS, the OVS agent sees the new interface, reads `iface-id`, asks `neutron-server` for the port and programs
  its local VLAN and flows ([Open vSwitch in ML2/OVS](../../networking/ovs/ovs-in-neutron.md));
- with OVN, `ovn-controller` matches `iface-id` to a `Port_Binding` of the Southbound database and claims it
  ([Data flow of ML2/OVN](../../networking/ovn/ml2-ovn.md#data-flow)).

When the port is wired, Neutron sends `network-vif-plugged` and Nova resumes the paused guest
([Step 4 of the boot](../compute/boot-an-instance.md#4-start-paused-wait-for-neutron-resume)).

## Two shapes on the host

```mermaid
flowchart LR
  subgraph hybrid[Hybrid plug: ML2/OVS with iptables_hybrid]
    T1[tap] --> QBR[qbr Linux bridge<br/>iptables]
    QBR --> QVB[qvb] --- QVO[qvo] --> I1[br-int]
  end
  subgraph direct[Direct plug: OVN, or the native OVS firewall]
    T2[tap] --> I2[br-int<br/>OpenFlow and conntrack]
  end
```

The Linux bridge exists only because iptables cannot filter on an OVS port: the hybrid plug puts a Linux bridge, where
iptables works, between the tap and OVS. With OVN, or with the native `openvswitch` firewall of ML2/OVS, security groups
are OpenFlow rules with conntrack in `br-int`, and the extra bridge disappears.

To see which shape a compute uses:

```bash
ip link show master qbr<port prefix>      # hybrid: the tap and qvb are in the Linux bridge
ovs-vsctl port-to-br tap<port prefix>     # direct: answers br-int
ovs-vsctl --columns=name,external_ids find Interface external_ids:iface-id=<port id>
```

With Kolla, `ovs-vsctl` runs in the `openvswitch_vswitchd` container; on an operators data plane node, on the host.

## Why Open vSwitch

A Linux bridge is one flat switch per bridge. A cloud host needs more: many isolated networks on one host, tunnels to
every other host, rules per port, and a controller that changes all of that while guests run. Open vSwitch provides it
as one switch programmed with OpenFlow and configured through a database
([How Open vSwitch works](../../networking/ovs/architecture.md)). Both Neutron back ends that Kolla offers by default,
ML2/OVS and ML2/OVN, use it; they differ in who writes the flows: Neutron agents, or OVN
([Open vSwitch or OVN](../../networking/ovn/ovs-vs-ovn.md)).

## See also

- [Network virtualization on Linux](linux-building-blocks.md).
- [From a server create to a running guest](../compute/boot-an-instance.md).
- [How Open vSwitch works](../../networking/ovs/architecture.md): the next chapter.
