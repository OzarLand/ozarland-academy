---
title: Command quick lookup
description: "The kolla-ansible 2026.2 commands an operator uses, with the ones that look, the ones that change and the ones that cut."
tags: [commands, tags, limit]
---
<!-- Written by tools/site/day2_render.py: change src/day2/operations/command-quick-lookup.md, not this file. -->

# Command quick lookup

The options come **after** the command: `kolla-ansible reconfigure -i multinode -t nova`.

## Look

| Command | What it does |
|---|---|
| `kolla-ansible prechecks -i multinode` | Checks the hosts and the options before a deployment or an upgrade |
| `kolla-ansible check -i multinode` | Tells which containers are missing or stopped |
| `kolla-ansible validate-config -i multinode -t nova` | Finds unknown or misplaced options in the files of the services |

> [!WARNING]
> `check` does not report the containers that are `unhealthy`. Look at `docker ps` too.

## Write or download, without a restart

| Command | What it does |
|---|---|
| `kolla-ansible genconfig -i multinode -t <service>` | Writes the configuration files |
| `kolla-ansible pull -i multinode -t <service>` | Downloads the images |
| `kolla-ansible post-deploy -i multinode` | Writes the administrator's access files in `/etc/kolla/` |
| `kolla-ansible install-deps` | Installs the Ansible collections on the deploy host |

## Change

| Command | What it does |
|---|---|
| `kolla-ansible deploy-containers -i multinode -t <service> --limit <hosts>` | Applies the files already written |
| `kolla-ansible reconfigure -i multinode -t <service>` | Writes and applies |
| `kolla-ansible deploy -i multinode -t <service>` | Same tasks as `reconfigure` |
| `kolla-ansible upgrade -i multinode` | Moves to a new OpenStack release |
| `kolla-ansible bootstrap-servers -i multinode --limit <new host>` | Prepares a host. On a host in service it can restart Docker, so all its containers |

## By service

| To change | Tag |
|---|---|
| The Nova API and scheduler, no compute | `-t nova-api` |
| The computes and conductors | `-t nova-cell` |
| All of Nova | `-t nova` |
| Neutron server and agents | `-t neutron` |
| The entry points and the VIP | `-t haproxy` |
| Logs, log rotation, toolbox | `-t common,cron,fluentd` |
| One service | `-t keystone`, `-t glance`, `-t cinder`, `-t heat`, `-t horizon`… |

[What a tag touches](../risk/tags.md) gives the details.

## Databases and messages

| Command | What it does |
|---|---|
| `kolla-ansible mariadb-backup -i multinode` | Backs up MariaDB, if the option was enabled before |
| `kolla-ansible mariadb-recovery -i multinode` | **Stops all the nodes**, then restarts a cluster that was completely down |
| `kolla-ansible rabbitmq-reset-state -i multinode` | **Empties RabbitMQ.** For a cluster that cannot be repaired |

## Stop and remove

These commands ask for `--yes-i-really-really-mean-it`.

| Command | What it does |
|---|---|
| `kolla-ansible stop -i multinode --limit <host>` | Stops the containers of the host |
| `kolla-ansible prune-images -i multinode` | Removes the images that are no longer used |
| `kolla-ansible destroy -i multinode` | **Deletes the containers, the volumes and the data** |

## Useful on a host

```bash
docker ps -a --filter status=exited            # containers that are stopped
docker logs --tail 50 nova_compute             # why a container does not start
tail -f /var/log/kolla/nova/nova-compute.log   # the log of the service
systemctl status kolla-nova_compute-container.service
```
