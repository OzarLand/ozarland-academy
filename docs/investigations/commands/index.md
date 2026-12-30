---
title: "One Command, One Investigation"
description: "Twenty episodes, one command each: what it can tell you during an incident, and what it cannot."
tags: [diagnostics, method]
---

# One Command, One Investigation

Each episode starts from a production symptom and one command, and follows the reasoning of an investigation:

```text
Command → Evidence → Hypothesis → Investigation → Correlation → Decision
```

The command is not the subject: the investigation is. Every episode answers two questions:

- What can this command tell us during an incident?
- What does it **not** tell us?

The twenty episodes follow one VM from end to end, then the control plane behind it.

| Part | You learn to read | Episodes |
|---|---|---|
| [1. The instance, from Nova to the guest](instance/index.md) | Nova, the compute service, libvirt, QEMU, the console | 1 to 6 |
| [2. The network path](network/index.md) | The port, the agents, Open vSwitch, OVN, the namespaces | 7 to 11 |
| [3. The storage path](storage/index.md) | Cinder, the block devices of the host, Ceph | 12 to 14 |
| [4. The control plane, and correlation](control-plane/index.md) | Placement, RabbitMQ, Galera, request IDs, the host | 15 to 20 |

## How an episode is built

1. **Production situation**: a realistic symptom.
2. **The command**, with its safety label and the path it takes through the components.
3. **What the command tells us**: the fields that matter, and why.
4. **What the command does not tell us**: its limits, and the assumptions it invites.
5. **What it lets us hypothesise**: where each observation sends you.
6. **Next investigation**: the next command, read-only whenever possible.
7. **Investigation chain**: the reasoning, drawn.
8. **Production lesson**: one idea.

Each one ends with a **memo**, the same content on one page to keep at hand, the **procedures** to act, and its **sources**.

## Safety labels

| Label | Meaning |
|---|---|
| **READ ONLY** | Reads a state, changes nothing |
| **STATE CHANGING** | Changes a record or a service in a bounded way |
| **POTENTIALLY DISRUPTIVE** | Can stop workloads or lose data |

A command that changes state is never a step of the investigation. When one appears, it comes with its impact and the conditions
under which it must not be run.

> [!IMPORTANT]
> The commands were checked against the documentation and the source code of each project. OzarLand has not run these
> episodes on a lab. Options and output fields change with the release: check them on yours.
