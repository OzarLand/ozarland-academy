---
title: Ten things to know before a production run
description: "The ten behaviours of Kolla-Ansible @release@ that surprise operators most, each with what to do about it."
tags: [reconfigure, restart, limit, serial, haproxy, quiz]
remember:
  - "A configuration change is a full stop and start of the container, never a reload."
  - "<code>reconfigure</code> acts on all the hosts of a service at once unless you split it."
  - "<code>deploy</code> does not download an image that is already on the host: run <code>pull</code> first."
quiz:
  - q: "You change one value of <code>nova.conf</code> for all computes and run <code>reconfigure -t nova</code>. What happens?"
    options: ["The computes reload their configuration one by one", "<code>nova_compute</code> restarts on all computes at about the same time", "Nothing before the next upgrade"]
    answer: 1
    explain: "A change is applied by a restart, and <code>reconfigure</code> takes all the hosts of a play in one batch by default."
    see: "2-reconfigure-acts-on-all-hosts-at-once"
  - q: "The registry has a new build of the same tag. What does <code>deploy</code> do on hosts that already have the image?"
    options: ["It downloads the new build", "It keeps the image that is on the host", "It fails"]
    answer: 1
    explain: "An image that is already on the host is never downloaded again by <code>deploy</code>. Run <code>pull</code> first."
    see: "6-deploy-does-not-download-a-newer-image"
---

# Ten things to know before a production run

## 1. A change is a restart

Kolla-Ansible never reloads a service. When a file of a container changes, the container is stopped and started
again. The service is cut for that time on that host.
<!-- if: ..wallaby -->
The container has **10 seconds** to stop cleanly, whatever `docker_graceful_timeout` says.
<!-- else -->
The container has 60 seconds to stop cleanly (`docker_graceful_timeout`).
<!-- end -->

## 2. `reconfigure` acts on all hosts at once

All the hosts of a service are handled in one batch. A change of `nova.conf` restarts `nova_compute` on every compute
at about the same time. [Split the run](../operations/controlled-batches.md) with `--limit`
<!-- if: ..2024.1 -->
or with the environment variable `ANSIBLE_SERIAL`.
<!-- else -->
or with `deploy -e kolla_serial=N`. `reconfigure -e kolla_serial=N` does not work: the value is ignored.
<!-- end -->

<!-- if: ..2024.2 -->
## 3. One change restarts the neighbours

When one container of a service changes, **all the containers of that service on that host** restart. A change that
concerns only `nova_compute` also restarts `nova_libvirt` and `nova_ssh`.
<!-- else -->
## 3. Only what changed restarts

Only the container that changed restarts, not the other containers of the same service. This is new since 2025.1:
before, a change of `nova_compute` also restarted `nova_libvirt`.
<!-- end -->

## 4. `reconfigure` is not lighter than `deploy`

Both run exactly the same tasks: database migrations, Keystone registration, configuration, restarts. For a light run,
use `genconfig` then `deploy-containers`.

## 5. `--limit` does not limit everything

Some steps run on another host whatever the limit: the database step on the first controller, the discovery of
computes on the first conductor, and the reading of the facts of all hosts.

## 6. `deploy` does not download a newer image

An image already on the host is kept, even when the registry has a newer build with the same tag. Run
`kolla-ansible pull` first. And never change the image tag then run `deploy`: use
[`upgrade`](../operations/upgrade.md).

<!-- if: ..2024.2 -->
## 7. A service tag can restart HAProxy

`reconfigure -t keystone` also writes the HAProxy file of Keystone. If that file changed, HAProxy restarts, for
**all** the services behind it. Add `--skip-tags haproxy` when the entry points do not change.
<!-- else -->
## 7. A service tag does not restart HAProxy

`reconfigure -t keystone` writes the HAProxy file of Keystone but does not apply it. Run
`reconfigure -t haproxy` afterwards when a port, an address or a backend changed.
<!-- end -->

## 8. A global option touches every host

`enable_<service>`, a password, the list of controllers: these values are written in the files of many services.
Enabling one service can restart containers on hosts that will never run it. [Look before you
apply](../operations/predict-a-run.md).

## 9. The order of the inventory matters

The first host of a group has a special role: first Galera node, first conductor, highest keepalived priority. Do not
sort or reorder an inventory in production: the VIP can move and containers can restart.

## 10. `mariadb-recovery` and `stop` cut everything

`@recovery@` stops **all** the database nodes, even healthy ones. It is only for a cluster that is completely down.
`stop` and `destroy` act on every host when you forget `--limit`. See [dangerous operations](../risk/index.md).

## Next

- [Pre-execution checklist](../operations/pre-execution-checklist.md)
- [Predict a run](../operations/predict-a-run.md)
