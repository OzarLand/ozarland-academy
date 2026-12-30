---
title: "Part 4: the control plane, and correlation"
description: "Episodes 15 to 20: Placement, RabbitMQ, Galera, request IDs and the host itself, then one complete investigation."
tags: [placement, rabbitmq, mariadb, diagnostics]
---

# Part 4: the control plane, and correlation

The last part leaves the VM. It reads the components that every service depends on, joins their logs with one request ID, looks at the host as a plain Linux machine, and ends with one incident investigated from the alert to the root cause.

| Episode | Command | You start from |
|---|---|---|
| [15 · The allocations nobody sees](15-placement-allocations.md) | `nova-manage placement audit` | `No valid host`, a host "full" after failed migrations |
| [16 · The bus every service trusts](16-rabbitmq-cluster-status.md) | `rabbitmqctl cluster_status` | `MessagingTimeout`, task states stuck everywhere |
| [17 · Three nodes that must agree](17-galera-wsrep-status.md) | `SHOW STATUS LIKE 'wsrep_%'` | Intermittent 500 and 504 from the APIs |
| [18 · One request, six services, one ID](18-request-id-log-correlation.md) | `server event list and request IDs` | An operation failed "somewhere" |
| [19 · The compute node as a machine](19-compute-host-as-a-machine.md) | `dmesg, systemctl, ss: the host` | OpenStack symptoms, a cause on the host |
| [20 · From the alert to the root cause](20-complete-investigation.md) | `A complete investigation` | From the alert to the root cause |

Read them in order the first time: each one starts where the previous one stopped. During an incident, open the one of the command in front of you.

> [!IMPORTANT]
> The commands were checked against the documentation and the source code of each project. OzarLand has not run these
> episodes on a lab. Options and output fields change with the release: check them on yours.
