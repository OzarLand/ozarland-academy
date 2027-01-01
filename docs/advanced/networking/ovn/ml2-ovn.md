---
title: "Neutron with ML2/OVN"
description: "How Neutron 2026.1 drives OVN: which Neutron object becomes which OVN object, what replaces the agents, and how consistency is kept."
tags: [ovn, neutron, ml2-ovn, kolla-ansible, networking]
level: practise
remember:
  - "ML2/OVN is part of Neutron since Ussuri: no separate networking-ovn package."
  - "Every OVN object Neutron writes is named after the Neutron UUID: <code>neutron-&lt;uuid&gt;</code> for networks and routers, <code>lrp-&lt;port&gt;</code> for router ports, <code>pg_&lt;sg&gt;</code> for security groups."
  - "Neutron writes only the Northbound database; it reads the Southbound one for chassis and bindings."
  - "A periodic task compares Neutron and the Northbound database every 5 minutes and repairs what differs."
  - "The only remaining agent on a compute is the OVN metadata agent."
quiz:
  - q: "A Neutron network has the ID <code>3f2a…</code>. Under which name do you find its logical switch?"
    options: ["<code>3f2a…</code>", "<code>neutron-3f2a…</code>", "<code>ls-3f2a…</code>"]
    answer: 1
    explain: "<code>ovn_name()</code> prefixes the Neutron UUID with <code>neutron-</code>."
    see: "from-neutron-objects-to-ovn-objects"
  - q: "With the default <code>neutron_sync_mode</code>, what does <code>neutron-server</code> do with a difference it finds at startup?"
    options: ["It repairs it", "It logs it", "It refuses to start"]
    answer: 1
    explain: "The default is <code>log</code>: inconsistencies are logged for an administrator to investigate."
    see: "keeping-neutron-and-ovn-consistent"
---

# Neutron with ML2/OVN

ML2/OVN is the OVN mechanism driver of Neutron. It entered the Neutron tree in Ussuri, when the separate
`networking-ovn` project was merged into Neutron
([Ussuri spec](https://specs.openstack.org/openstack/neutron-specs/specs/ussuri/ml2ovs-ovn-convergence.html)). This
page reads Neutron `28.0.2` (2026.1) and the Kolla-Ansible `22.2.0` templates.

> [!NOTE]
> **Key answers**
>
> - **Neutron is the CMS:** it writes the Northbound database and reads the Southbound one
>   ([Data flow](#data-flow)).
> - **Names come from UUIDs:** `neutron-<uuid>`, `lrp-<uuid>`, `cr-lrp-<uuid>`, `provnet-<uuid>`, `pg_<uuid>`
>   ([From Neutron objects to OVN objects](#from-neutron-objects-to-ovn-objects)).
> - **No L2, L3 or DHCP agents:** OVN flows do the work; the OVN metadata agent remains
>   ([What replaces the agents](#what-replaces-the-agents)).
> - **Consistency is a periodic job:** every 300 s ([Keeping Neutron and OVN consistent](#keeping-neutron-and-ovn-consistent)).
> - **In Kolla-Ansible:** `neutron_plugin_agent: "ovn"`, and no migration from an existing ML2/OVS cloud
>   ([In Kolla-Ansible](#in-kolla-ansible-20261)).

## Data flow

```mermaid
sequenceDiagram
  participant U as User / Nova
  participant N as neutron-server (ML2/OVN)
  participant NB as Northbound DB
  participant D as ovn-northd
  participant SB as Southbound DB
  participant C as ovn-controller (compute)
  U->>N: create port, router, security group
  N->>N: write the Neutron database
  N->>NB: write the logical switch port, ACLs...
  NB->>D: change
  D->>SB: logical flows
  C->>SB: claims the port when its VIF appears on br-int
  SB-->>N: Port_Binding up, chassis
  N-->>U: port ACTIVE, vif-plugged event to Nova
  %% narrow:
  %% flowchart TB
  %%   A["1. User or Nova asks neutron-server<br/>for a port, a router, a security group"]
  %%   B["2. neutron-server writes its database,<br/>then the Northbound DB"]
  %%   C["3. ovn-northd turns the change<br/>into logical flows in the Southbound DB"]
  %%   D["4. ovn-controller on the compute claims<br/>the port when its VIF appears on br-int"]
  %%   E["5. neutron-server sees Port_Binding up:<br/>port ACTIVE, vif-plugged event to Nova"]
  %%   A --> B --> C --> D --> E
```

`neutron-server` connects to both databases: `ovn_nb_connection` and `ovn_sb_connection` in `ml2_conf.ini`. Kolla points Neutron at the Southbound
database itself, not at the relays (`ovn_sb_connection_no_relay`).

## From Neutron objects to OVN objects

| Neutron | OVN Northbound | Name |
|---|---|---|
| Network | `Logical_Switch` | `neutron-<network uuid>` |
| Port | `Logical_Switch_Port` | the Neutron port UUID |
| Router | `Logical_Router` | `neutron-<router uuid>` |
| Router interface | `Logical_Router_Port` | `lrp-<port uuid>` |
| Router gateway on a chassis | chassis-redirect port in the Southbound database | `cr-lrp-<port uuid>` |
| Provider network attachment | `localnet` port | `provnet-<network uuid>` |
| Security group | `Port_Group` + ACLs | `pg_<sg uuid>`, dashes replaced by `_` |

The `aka` shown by `ovn-nbctl show` (`switch ... (neutron-<uuid>) (aka kb-demo-net)`) is the Neutron name, stored in
`external_ids`.

## What replaces the agents

| ML2/OVS | ML2/OVN |
|---|---|
| OVS agent programs `br-int` | `ovn-controller` programs `br-int` from the Southbound database |
| L3 agent, `qrouter-` namespaces | Distributed logical routers; SNAT and centralised floating IPs on a gateway chassis |
| DHCP agent, `dnsmasq` | Native DHCP: `ovn-controller` answers DHCP with flows (with gaps, below) |
| Metadata agent | `neutron-ovn-metadata-agent` on every chassis with VIFs: one `ovnmeta-` namespace per network (`ovn_metadata_enabled = true`) |
| `br-tun` with VXLAN | Geneve tunnels created by `ovn-controller` directly on `br-int` |

**Gateway chassis.** Kolla tags every host of the `network` group with `ovn-cms-options=enable-chassis-as-gw`.
Neutron schedules router gateway ports on those chassis with the `leastloaded` scheduler by default.

**Floating IPs.** With `enable_distributed_floating_ip = False`, the Neutron default and the Kolla default
(`neutron_ovn_distributed_fip: false`), floating IP
traffic goes through the gateway chassis. With `True`, the compute hosting the instance does the NAT itself and needs a
bridge on the external network (`computes_need_external_bridge`).

**Optional agents.** Kolla can also deploy the Neutron OVN agent (`neutron_enable_ovn_agent`, off by default) and DHCP agents for cases native DHCP does not cover.

## Keeping Neutron and OVN consistent

Neutron's database is the source of truth; the Northbound database is a projection of it.

- **At startup**, `neutron-server` compares the two according to `[ovn] neutron_sync_mode`: `off`, `log` (the default:
  log the differences), `repair` (create what is missing, remove what Neutron no longer has) or `migrate` (for the move
  from ML2/OVS).
- **Periodically**, `DBInconsistenciesPeriodics` checks resources whose revision differs between Neutron and OVN and
  fixes them, every 300 seconds. Kolla runs these jobs in a separate container,
  `neutron_ovn_maintenance_worker`.
- **On demand**, `neutron-ovn-db-sync-util` runs the same comparison; it accepts only `log` and `repair` (`migrate` runs
  as `repair`).
  Run it in `log` mode first: `repair` writes to the Northbound database.

Consequence: an object deleted by hand in the Northbound database comes back within the periodic interval, and an object
created by hand is removed by a `repair`. Change OVN through the Neutron API.

## Known gaps compared with ML2/OVS

Neutron keeps a list. The ones an operator meets first:

- **DHCP and custom security groups:** DHCP traffic must be allowed explicitly by the security group, unlike ML2/OVS.
- **DNS:** OVN answers instance names itself by spoofing replies from the configured resolvers, over UDP only. This confuses debugging.
- **East-west fragmentation** through an OVN router is not supported.
- **Metering agent** does not work with OVN routers.

## In Kolla-Ansible 2026.1

- Set `neutron_plugin_agent: "ovn"`; `enable_ovn` follows. Tenant networks become Geneve and
  `max_header_size = 38` is written, the minimum OVN needs.
- `ovn-controller` reads its settings from `external_ids` of the local Open vSwitch: `ovn-encap-ip`, `ovn-encap-type=geneve`,
  `ovn-remote`, `ovn-bridge-mappings`.
- **No migration.** On an existing cloud, Kolla-Ansible refuses to change `neutron_plugin_agent` in either direction:
  "Kolla-Ansible does not support this migration operation". Neutron ships its own
  migration tooling (`neutron/tools/ovn_migration/`), which Kolla does not wire in.

## See also

- [How OVN works](architecture.md) and [OVS and OVN compared](ovs-vs-ovn.md).
- [OVN in Kolla-Ansible 2026.1](../../../day2/2026.1/components/ovn/) and
  [Neutron in Kolla-Ansible 2026.1](../../../day2/2026.1/components/neutron/).
- [Debug OVN](../debug/debug-ovn.md).

<details markdown>
<summary><b>Sources</b></summary>

Files and lines read for each section. The trees and their versions are in [Sources and versions](../../reference/sources-and-versions.md).

- **Data flow:** `kolla-ansible/ansible/roles/neutron/templates/ml2_conf.ini.j2:38-40`
- **From Neutron objects to OVN objects:** `neutron/neutron/common/ovn/utils.py:240-246`, `neutron/neutron/common/ovn/constants.py:74`, `neutron/neutron/common/ovn/utils.py:249-257`, `neutron/neutron/common/ovn/constants.py:302`, `neutron/neutron/common/ovn/utils.py:260-263`, `neutron/neutron/common/ovn/utils.py:266-270`, `neutron/neutron/common/ovn/constants.py:73`, `neutron/neutron/common/ovn/utils.py:314-317`
- **What replaces the agents:** `neutron/neutron/common/ovn/constants.py:76`, `kolla-ansible/ansible/roles/neutron/templates/ml2_conf.ini.j2:41`, `kolla-ansible/ansible/roles/ovn-controller/tasks/setup-ovs.yml:25-34`, `kolla-ansible/ansible/inventory/multinode:591-592`, `neutron/neutron/conf/plugins/ml2/drivers/ovn/ovn_conf.py:121-128`, `neutron/neutron/conf/plugins/ml2/drivers/ovn/ovn_conf.py:129-131`, `kolla-ansible/ansible/group_vars/all/neutron.yml:57`, `kolla-ansible/ansible/group_vars/all/neutron.yml:47-52`, `kolla-ansible/ansible/group_vars/all/neutron.yml:21`, `kolla-ansible/doc/source/reference/networking/neutron.rst:261-271`
- **Keeping Neutron and OVN consistent:** `neutron/neutron/conf/plugins/ml2/drivers/ovn/ovn_conf.py:100-120`, `neutron/neutron/plugins/ml2/drivers/ovn/mech_driver/ovsdb/maintenance.py:225`, `neutron/neutron/plugins/ml2/drivers/ovn/mech_driver/ovsdb/maintenance.py:433`, `neutron/neutron/common/ovn/constants.py:289`, `kolla-ansible/ansible/roles/neutron/defaults/main.yml:54`, `neutron/pyproject.toml:327`, `neutron/neutron/cmd/ovn/neutron_ovn_db_sync_util.py:229-241`
- **Known gaps compared with ML2/OVS:** `neutron/doc/source/ovn/gaps.rst:11-67`, `neutron/doc/source/ovn/gaps.rst:11-18`, `neutron/doc/source/ovn/gaps.rst:20-38`, `neutron/doc/source/ovn/gaps.rst:44-48`, `neutron/doc/source/ovn/gaps.rst:50-54`
- **In Kolla-Ansible 2026.1:** `kolla-ansible/ansible/group_vars/all/ovn.yml:2`, `kolla-ansible/ansible/group_vars/all/neutron.yml:40-43`, `kolla-ansible/ansible/roles/neutron/templates/ml2_conf.ini.j2:34-36`, `neutron/neutron/conf/plugins/ml2/drivers/driver_type.py:46-55`, `kolla-ansible/ansible/roles/ovn-controller/tasks/setup-ovs.yml:47-60`, `kolla-ansible/ansible/roles/neutron/tasks/neutron_plugin_agent_check.yml:24-39`

</details>
