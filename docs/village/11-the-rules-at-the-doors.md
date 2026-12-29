---
title: "11. What may enter: security groups"
description: "Security groups filter the traffic at each port. Allow only what the service needs."
remember:
- "A security group is a set of rules applied to ports; anything not allowed is dropped."
- "Rules are stateful: replies to an allowed connection go back without an extra rule."
- "Open only what the service needs, from the narrowest source possible."
scenarios:
- title: "Remote login"
  situation: "A colleague needs SSH to the instance. A quick fix would be a rule allowing TCP 22 from 0.0.0.0/0."
  ask: "What would you do?"
  choices:
  - text: "Allow TCP 22 only from the colleague's own address, and write down why."
    verdict: "best"
    why: "It gives access without exposing SSH to the whole Internet."
  - text: "Allow TCP 22 from 0.0.0.0/0 for a day, then remove it."
    verdict: "risky"
    why: "Temporary rules are often forgotten, and exposed SSH is scanned within minutes."
  - text: "Allow all TCP ports from 0.0.0.0/0 so nobody has to ask again."
    verdict: "avoid"
    why: "Every open port is a way in for someone else."
  see: "what-it-is-in-openstack"
quiz:
- q: "Incoming HTTPS is allowed by a rule. Do the replies need an egress rule?"
  options:
  - "Yes, every direction needs its rule"
  - "No, security groups are stateful"
  answer: 1
  explain: "Replies to an allowed connection are allowed automatically."
  see: "what-it-is-in-openstack"
- q: "Where are security group rules applied?"
  options:
  - "On each port"
  - "On the router only"
  - "On the physical switch"
  answer: 0
  explain: "They apply to the ports of the instances, wherever those run."
  see: "what-it-is-in-openstack"
---

# 11. What may enter: security groups

The machine has a public address. By default, it can reach the outside, and nobody outside can reach it.

The team needs two openings: the web traffic of its service, for everyone, and remote login, for its own address only. So it
adds exactly two rules. Opening everything would be simpler, but every open port is a way in for someone else. Open what
the service needs, and write down why.

> [!IMPORTANT]
> **Keep in mind.** Security groups are not a separate appliance. They are rules applied to each port by the virtual
> network. A rule that is too broad (for example SSH open to `0.0.0.0/0`) can expose a service to the whole Internet.

## What it is in OpenStack

- A **security group** is a named set of **rules** applied to the **ports** of instances. Each port can have several
  groups.
- Each rule allows traffic: a direction (ingress or egress), a protocol, a port range, and a remote source (an IP
  range or another security group). Anything not allowed is dropped.
- They are **stateful**: if an incoming connection is allowed, its replies go out without an extra rule, and the
  other way round.
- The `default` group of a project allows all outgoing traffic and incoming traffic only from members of the same
  group.

## The diagram

```mermaid
flowchart LR
    V["Visitor on the Internet"] -->|"TCP 443"| SG
    A["Your address 198.51.100.7"] -->|"TCP 22"| SG
    X["Anyone else"] -->|"TCP 22"| SG
    subgraph SG["Security group of the port"]
        R1["allow ingress TCP 443 from 0.0.0.0/0"]
        R2["allow ingress TCP 22 from 198.51.100.7/32"]
    end
    SG -->|"allowed"| P["Port of the instance"]
    SG -.->|"dropped: no rule"| D["✕"]
```

## See it for real

```bash
openstack security group list
openstack security group rule list <SG>
openstack security group rule create --protocol tcp --dst-port 443 --remote-ip 0.0.0.0/0 <SG>
```

**On a real host.** Who applies the rules depends on the driver. With Kolla-Ansible 2026.1 and ML2/OVS, the Open
vSwitch agent on the compute writes them as iptables chains named after the port id (`neutron-openvswi-i<id>` for
incoming traffic, `-o<id>` for outgoing); each instance port has a Linux bridge `qbr…` between the instance and
`br-int`. With ML2/OVN, the rules are OVN access lists turned into flows. Read-only, on the compute:
`sudo docker exec -u root neutron_openvswitch_agent iptables-save | grep <first 10 characters of the port id>`. To go
further: [Security group rules not applied](../runbooks/networking/security-group-rules-not-applied/), section "Where
the rules are enforced".

**Next:** [12. A disk that stays, and an object store →](12-the-attached-disk-and-the-archive.md)
