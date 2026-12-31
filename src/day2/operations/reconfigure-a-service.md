---
title: Reconfigure a service
description: "Change an option of one OpenStack service with kolla-ansible @release@: write the override, look, apply, check and go back."
tags: [reconfigure, override, haproxy, genconfig]
impact: [writes-config, restarts-on-drift]
quiz:
  - q: "Where do you write a new value for <code>glance-api.conf</code>?"
    options: ["In <code>/etc/kolla/glance-api/glance-api.conf</code> on the controllers", "In <code>/etc/kolla/config/glance/glance-api.conf</code> on the deploy host", "Inside the container"]
    answer: 1
    explain: "Kolla-Ansible merges this file over its own configuration. The two other places are lost at the next run or restart."
    see: "1-write-the-override"
  - q: "How do you undo a configuration change?"
    options: ["<code>kolla-ansible stop</code>", "Put the previous override back and run the same command", "<code>kolla-ansible destroy</code>"]
    answer: 1
    explain: "The configuration always comes from the deploy host: change it there, then apply again."
    see: "5-go-back"
---

# Reconfigure a service

Example with Glance. The steps are the same for Keystone, Heat, Cinder and most services. Nova and Neutron have
[their](reconfigure-nova.md) [own](reconfigure-neutron.md) pages because they reach the computes.

## 1. Write the override

On the deploy host, write only the options you change:

```ini
# /etc/kolla/config/glance/glance-api.conf
[DEFAULT]
workers = 8
```

Kolla-Ansible merges this file over the one it generates. See [where to write an
override](../concepts/configuration-files.md#where-to-write-an-override).

## 2. Look

```bash
kolla-ansible genconfig -i multinode -t glance
grep -n workers /etc/kolla/glance-api/glance-api.conf      # on a controller
docker exec -u root glance_api /usr/local/bin/kolla_set_configs --check; echo $?   # 1 = will restart
```

## 3. Apply

```bash
kolla-ansible reconfigure -i multinode -t glance
```

The service restarts on **all its hosts at about the same time**: count on a short cut of its API. To avoid it, take
the controllers one by one:

```bash
kolla-ansible deploy-containers -i multinode -t glance --limit control01
# check, then control02, then control03
```

## 4. Check

```bash
docker ps --filter name=glance                      # Up, and healthy
tail -50 /var/log/kolla/glance/glance-api.log
openstack image list --limit 1
```

## 5. Go back

Put the previous file back (Git) and run the same commands.

## What else the command does

`reconfigure -t glance` also:

- writes the HAProxy file of Glance;<!-- if: ..2024.2 -->
  if it changed, **HAProxy restarts for all the services**. Add `--skip-tags haproxy` when no port, address or backend
  changes;<!-- else -->
  HAProxy does not restart. If a port, an address or a backend changed, run `kolla-ansible reconfigure -i multinode
  -t haproxy` afterwards;<!-- end -->
- runs the database migration in a short-lived container, which does nothing when the schema is up to date;
- checks the user, the service and the endpoints in Keystone.

It does **not** touch MariaDB, RabbitMQ, memcached, the logs or the other services.

## When one option concerns many services

A password, `enable_<service>`, the debug mode, the address of the VIP: these options are written in the files of many
services. A tag then applies only a part of the change.

1. Run `genconfig` without a tag.
2. See which files changed on a controller, a network node and a compute.
3. Apply service by service, the computes last and in batches.
