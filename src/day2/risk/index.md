---
title: Dangerous operations
description: "The kolla-ansible @release@ operations that can cut a service or a whole cloud, what they do, and how to do them with care."
tags: [risk, limit, recovery, destroy, openvswitch]
quiz:
  - q: "Which of these commands can cut the network of all the instances at once?"
    options: ["<code>reconfigure -t openvswitch</code> without <code>--limit</code>", "<code>genconfig</code>", "<code>pull</code>"]
    answer: 0
    explain: "The virtual switch of each host carries the traffic of its instances. Take the hosts one at a time."
    see: "critical-operations"
---

# Dangerous operations

## Critical operations

These can cut the cloud or lose data. Never start them without a plan and a way back.

| Operation | What can happen | How to do it |
|---|---|---|
| `destroy` | Containers, volumes and data are deleted, on all hosts without `--limit` | Never on a cloud in service. [Read more](../operations/stop-and-destroy.md#destroy) |
| `@recovery@` | All the database nodes stop. A wrong choice of node loses recent data | Only when the cluster is completely down. [Read more](../operations/database-operations.md) |
| `stop` without `--limit` | The whole cloud stops, and MariaDB needs a recovery | Always `--limit`. [Read more](../operations/stop-and-destroy.md) |
<!-- if: yoga+ -->
| `rabbitmq-reset-state` | All the messages and queues are deleted, all the services are disturbed | Only when RabbitMQ cannot be repaired. [Read more](../components/rabbitmq.md) |
<!-- end -->
<!-- if: 2025.1+ -->
| `migrate-container-engine` | All the containers of all the hosts stop. **No confirmation is asked** | As a migration project, tested before |
<!-- end -->
| Restart of `openvswitch_vswitchd` | The network of the instances of the host is cut | One host at a time, instances moved away. [Read more](../components/openvswitch.md) |
| `bootstrap-servers` on hosts in service | Docker can restart, so all the containers of the host | `--limit` on the new hosts only |
| `upgrade` | Everything is recreated, the databases are migrated | In a window, with a tested backup. [Read more](../operations/upgrade.md) |
| Change of the inventory order or of the controllers | The VIP moves, everything restarts | [Read more](../operations/change-control-plane-membership.md) |

## Operations that reach many hosts

| Operation | What can happen | How to do it |
|---|---|---|
| `reconfigure -t nova` or `-t neutron` | All the computes restart their containers together | [In batches](../operations/controlled-batches.md) |
| `deploy` after a complete `pull` | The whole cloud is recreated in one run | Service by service, with a tag |
| A new `enable_<service>` or a new password | Files change in many services | `genconfig` without a tag, look, then apply service by service |
<!-- if: ..2024.2 -->
| Any service tag, when its HAProxy file changes | HAProxy restarts for all the services | `--skip-tags haproxy` when the entry point does not change |
<!-- else -->
| `reconfigure -t haproxy` | All the entry points restart, with all the changes that were waiting | At a quiet time, after `genconfig` |
<!-- end -->
| Restart of RabbitMQ | The services lose their connection for a time | Node by node. Look at the agents afterwards |
| Restart of memcached | Everybody logs in again, Keystone works more for some minutes | One controller at a time |
| A change of `keystone.conf` | Authentication is cut on all controllers together | `deploy-containers -t keystone --limit control01`, then the others |

## Operations with little risk

`genconfig`, `pull`, `prechecks`<!-- if: ..yoga -->, `check`<!-- end -->, `@backup@`, and
[logs, cron and toolbox](../operations/apply-common-changes.md) do not cut the APIs or the instances.

## Five habits that avoid most incidents

1. A second person reads the command before it runs in production.
2. `--limit` on one host first, then on the others.
3. One change at a time. Do not mix an update of images and a change of options.
4. Never two runs of Kolla-Ansible at the same time on one cloud.
5. After an unexpected result, stop and look. Do not run the command again to see.
