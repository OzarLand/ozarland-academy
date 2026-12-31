---
title: What happens during a run
description: "From the kolla-ansible command to the restart of a container in @release@: order of the services, steps of each one, and how a restart is decided."
tags: [reconfigure, deploy, handlers, config-json]
remember:
  - "A run handles the services one after the other, in a fixed order."
  - "For each service: write the files, compare the containers, run the database step, restart what differs."
  - "Inside the container, the files are copied again at each start."
quiz:
  - q: "You edit a file directly in a running container. What happens at its next restart?"
    options: ["The change stays", "The file is replaced by the one of <code>/etc/kolla/&lt;container&gt;/</code>", "The container does not start"]
    answer: 1
    explain: "At each start, <code>kolla_set_configs</code> copies the files of the host into the container."
    see: "what-happens-at-the-start-of-a-container"
  - q: "Which command applies the files already written, and nothing else?"
    options: ["<code>deploy-containers</code>", "<code>deploy</code>", "<code>genconfig</code>"]
    answer: 0
    explain: "It only compares the containers with what is expected and restarts those that differ."
    see: "what-each-command-does"
---

# What happens during a run

```mermaid
flowchart TB
  A["kolla-ansible reconfigure -t glance"] --> B["Read the inventory, globals.yml and passwords.yml"]
  B --> C["Write the files in /etc/kolla/ on each host"]
  C --> D["Compare the containers with what is expected"]
  D -->|same| E["Nothing restarts"]
  D -->|different| F["The container is stopped and started"]
```

`kolla-ansible` is a small program that launches Ansible with the right playbook. All the decisions come from your
files on the deploy host. Kolla-Ansible keeps no memory of the last run.

## The order of the services

1. The checks and the facts of the hosts.
<!-- if: ussuri -->
2. HAProxy and keepalived. `fluentd`, `cron` and `kolla_toolbox` are handled with the first service of each host.
<!-- elif: 2026.2 -->
2. `kolla_toolbox`, `cron`, `fluentd`.
<!-- else -->
2. `fluentd`, `cron`, `kolla_toolbox`, then <!-- if: ..wallaby -->HAProxy<!-- else -->the load balancer (HAProxy, keepalived)<!-- end -->.
<!-- end -->
<!-- if: 2026.2 -->
3. The bases: MariaDB, the load balancer, memcached, RabbitMQ, etcd.
<!-- else -->
3. The bases: MariaDB, memcached, RabbitMQ, etcd.
<!-- end -->
4. Keystone, then Glance, Cinder, Placement.
<!-- if: ..2024.1 -->
5. Nova, then Open vSwitch or OVN, then Neutron.
<!-- else -->
5. Open vSwitch or OVN, then Nova, then Neutron.
<!-- end -->
6. The other services: Heat, Horizon, Octavia…

With `-t`, only the chosen services run, still in this order. Kolla-Ansible does not check that the services they need
are working: with `-t nova`, it is up to you to know that RabbitMQ is healthy.

## What one service does

1. It registers its user and its endpoints in Keystone.
2. It writes its files in `/etc/kolla/<container>/` on its hosts.
3. It compares each container with what is expected.
4. It creates or migrates its database, in a short-lived container on one host.
5. It restarts the containers that differ, on all the hosts of the batch.

If the run stops between 2 and 5, the files are written but not applied. Run the same command again.

<!-- if: 2026.1+ -->
The output of the run tells which containers will restart, and why.
<!-- end -->

## How a restart is decided

A container is restarted when at least one of these is true:

| Difference | Result |
|---|---|
| A configuration file changed | Restart |
| The image changed | The container is removed and created again |
| A volume, a variable or a limit changed | The container is removed and created again |
<!-- if: 2023.1+ -->
| The systemd unit changed | Restart |
<!-- end -->
| The container is stopped or missing | It is started or created |

<!-- if: ..2024.2 -->
> [!IMPORTANT]
> When one container of a service differs, **all** the containers of this service on this host restart. A change of
> `nova_compute` also restarts `nova_libvirt` and `nova_ssh`.
<!-- else -->
Each container is judged alone: its neighbours do not restart.
<!-- end -->

There is no reload: a restart is a complete stop, then a start.

## What each command does

| Command | Writes files | Restarts | Database and Keystone steps |
|---|---|---|---|
| `genconfig` | Yes | No | No |
| `deploy-containers` | No | Yes, if different | No |
| `deploy`, `reconfigure` | Yes | Yes, if different | Yes |
| `upgrade` | Yes | Yes | Yes, with the migrations of the new release |
| `pull` | No | No | No |

## What happens at the start of a container

1. `kolla_set_configs` reads `config.json`, copies the files of `/etc/kolla/<container>/` to their place and sets their
   owner.
2. A small script prepares the service, if needed.
3. The command written in `config.json` starts.

What you must remember from it:

- A change made **inside** a container is lost at its next restart.
- A file written by `genconfig` is taken at the next restart, **whatever its cause**, a reboot included.
- A container that restarts in a loop just after a change often has a missing file or a wrong option:
  `docker logs <container>` shows it in the last lines.

## Next

- [Predict a run](../operations/predict-a-run.md)
- [Configuration files](configuration-files.md)
