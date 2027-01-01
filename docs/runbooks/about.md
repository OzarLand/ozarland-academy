---
title: "About these runbooks"
description: "How a VM runbook is built, where its commands run, what the runbooks cover, which pages are wanted next and how to contribute."
---

# About these runbooks

The runbooks are on the [home page](index.md), by symptom and by category. This page says how they are made.

## How a runbook works

Each runbook follows the shared [runbook structure](https://github.com/OzarLand/ozarland/blob/main/docs/conventions/runbook-structure.md):

```mermaid
flowchart LR
    S["👀 Symptom<br/>and impact"] --> Q["🔍 Quick checks<br/><i>read-only</i>"]
    Q --> D["🧩 Diagnosis<br/>and possible causes"]
    D --> R["🛠️ Resolution<br/><i>⚠️ changes state<br/>🛑 destructive</i>"]
    R --> V["✅ Verification"]
    V --> L["📏 Validity<br/>and limits"]
    classDef read fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef change fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef neutral fill:#f3f4f6,stroke:#9ca3af,color:#111827
    class S,D,L neutral
    class Q,V read
    class R change
```

State-changing commands carry ⚠️, destructive ones carry 🛑 with what can be lost and what to check first.

### Where a command runs, and with which privileges

The [runbook structure](https://github.com/OzarLand/ozarland/blob/main/docs/conventions/runbook-structure.md) asks
every runbook to say where a command runs (the controller, a compute node, inside a container) and with which
credentials. Read the line above a block of commands: it says it, for example "On a controller, with admin
credentials" or "On each network node". The same rules apply to every page:

- **`openstack ...` commands** are API calls. They need your OpenStack credentials (admin where the page says so), not
  `sudo`. You can run them from any host that reaches the APIs and has the client and credentials.
- **`docker`, `systemctl` and `ip netns` commands** act on the host that runs the service: the network node, the
  compute node, or the controller, as the page says. The runbooks write them **without `sudo`**. On the lab, the
  `ubuntu` user needs `sudo` for `docker` and `systemctl`: without it, `docker` answers `permission denied while trying
  to connect to the docker API`. Your platform sets its own policy: the
  pages do not say who may run these commands, and do not state the least privilege each one needs.
- **A user in the `docker` group is root-equivalent** on that host
  ([what bootstrap-servers changes](../deploy/operations/bootstrap-servers-what-it-changes-and-its-pitfalls/)). Give
  it with the same care as root.
- **A label line** (`Kolla-Ansible:`, `Any:`) selects the variant for your deployment method, not a host or a user.

If a page does not say where a command runs, treat that as a gap in the page and
[tell us](https://github.com/OzarLand/ozarland-academy/issues/new?template=documentation-proposal.yml).

## Scope

Everything an operator does when an instance misbehaves, from the first symptom to the post-fix checks.

| ✅ In scope | ❌ Out of scope |
|---|---|
| Instances stuck in an unexpected state (`BUILD`, `deleting`, `resizing`, `migrating`, `ERROR`, `SHUTOFF` when it should run, task states that never clear) | Deploying OpenStack: see [kolla-ansible-deployment-patterns](../deploy/) |
| Boot and scheduling failures: `No valid host`, Placement allocation problems, image or flavor issues, boot from volume failures, console not available | Upgrade campaigns |
| Create, delete and migration errors: live and cold migration, resize, evacuation. Shelve and unshelve: no page yet, [wanted](https://github.com/OzarLand/ozarland-academy/issues/new?template=problem-solved.yml) | Storage-backend-only problems |
| Instance networking: no DHCP lease, no metadata, no floating IP connectivity, security group surprises, MTU symptoms as seen from the instance, port binding failures | Control-plane failures (database, message queue, load balancer, Keystone), except where they affect instances: see `recovery/` and `logs/` |
| Volumes: attach and detach failures, stale attachments, volumes stuck `attaching`/`detaching`/`in-use`, boot volume problems. Multi-attach: no page yet, [wanted](https://github.com/OzarLand/ozarland-academy/issues/new?template=problem-solved.yml) | |
| Diagnostics across Nova, Neutron, Glance, Cinder and Placement with the OpenStack CLI, service logs and the hypervisor (libvirt, QEMU) | |
| Recovery after an incident (compute node loss, control plane outage) as it affects instances, and the verifications to run afterwards. Storage outage: no page yet, [wanted](https://github.com/OzarLand/ozarland-academy/issues/new?template=problem-solved.yml) | |

## How content is organised

| Folder | What it holds |
|---|---|
| `lifecycle/` | Stuck states, create, delete, resize |
| `scheduling/` | No valid host, Placement, flavors, images, boot from volume |
| `migration/` | Live and cold migration, moving instances off a host for maintenance |
| `networking/` | Instance connectivity, DHCP, metadata, floating IPs, security groups, port binding |
| `volumes/` | Attach, detach, stale attachments, boot volumes |
| `diagnostics/` | Cross-cutting investigations: what a request traverses, platform-wide failures, clock skew |
| `logs/` | Where the logs are and how to read them: services, infrastructure, hypervisor (see [logs/README.md](logs/index.md)) |
| `recovery/` | After a compute, storage or control plane incident, evacuation; post-incident checks |
| `templates/` | Runbook template |

A page written for one deployment method is welcome; variants for other methods are added by whoever has them.

## Pages wanted next

Candidate runbooks that almost every operator has met and that are not written yet. Each needs a real occurrence
behind it; open a *Problem solved* issue if you have one.

1. Live migration fails: pre-check errors, shared storage assumptions, CPU model mismatch.
2. Floating IP does not answer with ML2/OVN (the ML2/OVS case is in
   [instance unreachable from outside](networking/instance-unreachable-from-outside.md)).
3. Shelve and unshelve: instance stuck in `SHELVED_OFFLOADED`, unshelve fails or lands without its network.
4. Multi-attach volumes: attach refused, or a second instance does not see the volume.
5. Storage outage: what happens to running instances when the volume or image backend goes away, and how to
   recover them afterwards.

## Contributing

| | How |
|:-:|---|
| 💬 | **Ask a question:** [open a Q&A discussion](https://github.com/OzarLand/ozarland/discussions/new?category=q-a) in `ozarland`, where all OzarLand discussions live |
| 🛠️ | **Share a problem you solved:** open an issue with the [*Problem solved* form](https://github.com/OzarLand/ozarland-academy/issues/new?template=problem-solved.yml), or a pull request with a runbook |
| ✅ | **Confirm a runbook in your environment:** open a [*Documentation proposal* issue](https://github.com/OzarLand/ozarland-academy/issues/new?template=documentation-proposal.yml) and choose "I confirmed an existing page in my environment". This is how runbooks become validated |
| ✍️ | **Add or improve a runbook:** copy `templates/runbook.md`, open a pull request |

> [!IMPORTANT]
> Rules that are not optional: no secrets, hostnames, addresses or unredacted logs; flag state-changing and
> destructive commands; say where your solution was observed. Full guide: [CONTRIBUTING.md](CONTRIBUTING.md).

## Part of OzarLand Academy

This module belongs to stage 5, Repair, of the path of [OzarLand Academy](../) and of
[OzarLand](https://github.com/OzarLand/ozarland): *learn, share, operate OpenStack together.* Practise the
most common failures in the [labs in your browser](https://labs.ozarland.com/); the [deployment patterns](../deploy/)
explain how the platform underneath was built; the production guide and the operator skills come next.

## License

All content, documentation and code alike, is licensed under the Apache License 2.0 ([LICENSE](https://github.com/OzarLand/ozarland-academy/blob/main/LICENSE)). Reuse it
freely with attribution. See [licensing](https://github.com/OzarLand/ozarland/blob/main/docs/conventions/licensing.md).

OpenStack is a project of the OpenInfra Foundation community. OzarLand is an independent community initiative.
