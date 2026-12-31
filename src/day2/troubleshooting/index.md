---
title: Troubleshooting
description: "Kolla-Ansible @release@ symptoms with their cause and what to do: failed runs, unexpected restarts, changes not applied, broken services."
tags: [troubleshooting, logs, restart, prechecks]
quiz:
  - q: "A container restarts in a loop after a change. What is your first command?"
    options: ["<code>kolla-ansible deploy</code>", "<code>docker logs &lt;container&gt;</code>", "<code>kolla-ansible destroy</code>"]
    answer: 1
    explain: "The last lines give the cause: a missing file, a wrong option, a database that does not answer."
    see: "a-container-does-not-start"
  - q: "Ten computes go down together. What do they have in common?"
    options: ["RabbitMQ, or the network that leads to it", "Their disks", "Horizon"]
    answer: 0
    explain: "Faults that appear together have a shared cause: look at the shared service first."
    see: "a-service-does-not-work"
---

# Troubleshooting

## The first five minutes

```bash
docker ps -a -f status=exited -f status=restarting; docker ps -f health=unhealthy   # what is broken on this host
docker logs --tail 50 <container>                                                   # why it does not start
tail -100 /var/log/kolla/<service>/<file>.log                                       # what the service says
df -h /var/lib/docker /var/log                                                      # is a disk full?
```

Then ask: **what do the broken things share?** Everything broken at once: the VIP, MariaDB, RabbitMQ or Keystone. One
host: that host. One service: its last change.

> [!TIP]
> Do not run `reconfigure` "to repair". If the configuration is right and the database is down, a run makes things
> worse: it restarts services that cannot start again.

## The run failed

| What you see | Usual cause | What to do |
|---|---|---|
| `UNREACHABLE` | The host does not answer to SSH | `ansible -i multinode <host> -m ping`. Take it out with `--limit 'all:!<host>'` |
| The run is blocked at the reading of the facts | One host answers badly: full disk, dead NFS mount | Find it with `ansible -i multinode all -m setup -a gather_subset=min` |
| A `prechecks` task fails | The message says what is wrong: port, group, option | Correct it. Do not skip the prechecks |
<!-- if: xena+ -->
| `'dict object' has no attribute '<group>'`, or an unknown group | The inventory is from an older release | Compare it with the new example `multinode` |
<!-- else -->
| An unknown group | The inventory is from an older release | Compare it with the new example `multinode` |
<!-- end -->
| `... is undefined` for a password | A new entry is missing in `passwords.yml` | [Merge the passwords](../operations/upgrade.md#1-prepare) |
| An image is not found | Wrong tag, registry not reachable, or image not built | `docker pull <image>` on the host shows the real error |
| A task about users, endpoints or the database fails | Keystone, MariaDB or the VIP does not answer | Repair them first, then run again |
| `kolla_toolbox` errors | This container is stopped or too old on the host | [Logs, cron and toolbox](../operations/apply-common-changes.md) |
<!-- if: 2023.1+ -->
| `prechecks` or `deploy` refuses the RabbitMQ version or queues | A version was jumped, or old queues remain | [RabbitMQ](../components/rabbitmq.md) |
<!-- end -->
<!-- if: 2025.1+ -->
| A Nova task fails when it lists the hypervisors | The Nova API is down | Repair the API first: `docker logs nova_api` |
<!-- end -->
| MariaDB: the run says that the cluster is stopped | No database node is running | [Recover the cluster](../operations/database-operations.md#recover-a-cluster-that-is-completely-down) |

After the repair, **run the same command again**. What was already done is not done twice.

## A container does not start

| In `docker logs` | Usual cause | What to do |
|---|---|---|
| `MissingRequiredSource` or a file not found | A file is missing in `/etc/kolla/<container>/` | `genconfig` for this service, and look at your override |
| `Permission denied` | Wrong owner on a file or a volume, often after a manual copy | Put the owner back, or remove the copied file |
| An error of `oslo.config` or a Python trace at the start | A wrong option in an override | Go back to the previous file |
| It waits for the database, then stops | MariaDB or the VIP does not answer | [MariaDB](../components/mariadb.md) |
| `Address already in use` | Another program or an old container uses the port | `ss -ltnp` on the host |

## Something restarted that should not

| What you see | Usual cause |
|---|---|
| Many services restarted on many hosts | A shared value changed: a password, `enable_<service>`, the list of RabbitMQ or memcached hosts, the image tag |
| Everything restarted after a new version of Kolla-Ansible | New templates and default values. It happens once |
<!-- if: ..2024.2 -->
| `nova_libvirt` restarted when only `nova_compute` changed | One changed container restarts all those of the same service on the host |
| HAProxy restarted during `-t keystone` | The HAProxy file of Keystone changed. Use `--skip-tags haproxy` next time |
<!-- end -->
<!-- if: ussuri -->
| `fluentd`, `cron` and `kolla_toolbox` restarted during `-t nova` | In Ussuri, these containers are handled with the first service of each host |
<!-- end -->
| A change from last week was applied today | It was written by `genconfig` and never applied. The next restart took it |
| All the containers of a host restarted | Docker restarted: `journalctl -u docker`. Often `bootstrap-servers` or an update of the package |
| The same container restarts at each run | See [known bugs](known-bugs-and-limitations.md) |

[Predict a run](../operations/predict-a-run.md) avoids most of these surprises.

## My change is not applied

| What you see | Usual cause | What to do |
|---|---|---|
| The option is not in `/etc/kolla/<container>/` | Wrong name or place of the override | See [where to write an override](../concepts/configuration-files.md#where-to-write-an-override) |
| The option is there but has another value | A more precise file wins | Look in `<service>/<host>/` |
| The file is right, the service still uses the old value | The container has not restarted | `deploy-containers -t <service>` |
| The new image is not used | It was not downloaded | `pull`, then `deploy` |
<!-- if: 2025.1+ -->
| A new port or backend does not answer | HAProxy did not restart | `reconfigure -t haproxy` |
<!-- end -->
<!-- if: ussuri -->
| `-t common` changes nothing | This tag does nothing in this release | [Logs, cron and toolbox](../operations/apply-common-changes.md) |
<!-- elif: 2025.2+ -->
| A change of the logs is not applied with `-t common` | This tag no longer covers `fluentd` and `cron` | `-t common,cron,fluentd` |
<!-- end -->
| Nothing changes and the run is very short | The tag does not exist, or `--limit` matches no host of the service | Check the spelling |
| The change disappeared | Someone edited the file on the host, and a run wrote it again | Write it on the deploy host |

## A service does not work

| What you see | Look at | Page |
|---|---|---|
| `503` on all the APIs | HAProxy: are the backends up? | [HAProxy and keepalived](../components/haproxy-keepalived.md) |
| No answer at all on the VIP | keepalived: which host has the address? | [HAProxy and keepalived](../components/haproxy-keepalived.md) |
| `500` on several APIs | MariaDB, then the logs of the service | [MariaDB](../components/mariadb.md) |
| `401`, sometimes yes and sometimes no | The Fernet keys differ between controllers, or the clocks differ | [Keystone](../components/keystone.md) |
| All the computes or agents down | RabbitMQ | [RabbitMQ](../components/rabbitmq.md) |
| One compute down | `nova_compute` on this host | [Nova](../components/nova.md) |
| `No valid host was found` | Computes down, no room, or a filter | [Nova](../components/nova.md) |
| No address, no metadata in the instance | DHCP and metadata agents | [Neutron](../components/neutron.md) |
| Volumes stay in `creating` or `attaching` | `cinder_volume` and the storage | [Cinder](../components/cinder.md) |

For a problem inside an instance, the [VM runbooks](../../../runbooks/) go step by step.

## Ask for help

Give the version of Kolla-Ansible, the exact command, the first error of the run (not the last one) and the end of
`docker logs`. Remove the passwords and the public addresses first.
