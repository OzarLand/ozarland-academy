---
title: Apply in batches
description: "How to apply a change to many hosts in small groups with kolla-ansible @release@: genconfig, deploy-containers, --limit and kolla_serial."
tags: [genconfig, deploy-containers, limit, serial]
impact: [writes-config, restarts-on-drift]
quiz:
  - q: "Why use <code>deploy-containers</code> for the batches instead of <code>reconfigure --limit</code>?"
    options: ["It is faster to type", "It only compares and restarts: no database step and no new files", "It never restarts anything"]
    answer: 1
    explain: "The files are already written and checked. Each batch only applies them."
    see: "the-safest-way-write-then-apply"
  - q: "The first compute of the batch does not come back. What do you do?"
    options: ["Continue, it is only one", "Stop, find the cause on that host, then go on", "Run on all hosts to finish sooner"]
    answer: 1
    explain: "The first batch is a test. Going on would copy the problem to the other hosts."
    see: "the-safest-way-write-then-apply"
---

# Apply in batches

By default a run takes all the hosts of a service at once. On computes, network nodes and controllers, go step by step.

## The safest way: write, then apply

```bash
# 1. Write the files everywhere. Nothing restarts.
kolla-ansible genconfig -i multinode -t nova-cell

# 2. Look at the difference on one compute (see "Predict a run")

# 3. Apply on one host, then check it
kolla-ansible deploy-containers -i multinode -t nova-cell --limit compute01
openstack compute service list --host compute01

# 4. Apply on the others, ten at a time
kolla-ansible deploy-containers -i multinode -t nova-cell --limit 'compute[1:10]'
kolla-ansible deploy-containers -i multinode -t nova-cell --limit 'compute[11:20]'
```

`deploy-containers` compares the containers and restarts those that differ. It does nothing else: no database step, no
Keystone step, no HAProxy change.

In `'compute[1:10]'`, `compute` is the inventory group and the count starts at 0. Keep the quotes.

> [!NOTE]
> `-t nova-cell` also writes the files of the conductors and consoles, which live on the controllers. Apply them too:
> `--limit control`.

## Several hosts in one command

<!-- if: ..2024.1 -->
```bash
# reconfigure and upgrade: through the environment
ANSIBLE_SERIAL=10 kolla-ansible reconfigure -i multinode -t nova

# deploy: through an option. deploy and reconfigure run the same tasks.
kolla-ansible deploy -i multinode -t nova -e kolla_serial=10
```

With `reconfigure` and `upgrade`, `-e kolla_serial=10` has no effect: use `ANSIBLE_SERIAL`.
<!-- else -->
```bash
kolla-ansible deploy -i multinode -t nova -e kolla_serial=10
```

Use `deploy`, not `reconfigure`: they run the same tasks, but `reconfigure` and `upgrade` always set the batch size
back to "all hosts". `ANSIBLE_SERIAL` no longer exists.
<!-- end -->

The run goes from one batch to the next by itself. Prefer the first method when you want to check between two batches.

<!-- if: 2024.1+ -->
### Stop at the first failure

```bash
kolla-ansible deploy -i multinode -t nova -e kolla_serial=10 -e kolla_max_fail_percentage=0
```

Without this option, the hosts that fail are put aside and the run continues with the next batch.
<!-- end -->

## What is not split

- **MariaDB and RabbitMQ** have their own order and restart node by node on a cluster of three, whatever you ask.
- **etcd** also has its own order.
- The steps that run once, such as the database migration, run again for each batch. This is harmless.

## A good size

One host first. Then a few. Then groups that your cloud can lose without harm: one rack, or the hosts of one aggregate.
Never put the two network nodes in the same batch, nor two controllers.
