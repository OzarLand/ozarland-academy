---
title: Run on many computes
description: "Make kolla-ansible 2025.2 runs shorter and safer on clouds with many computes: forks, facts, tags, images and batches."
tags: [compute, scaling, forks, facts, serial]
quiz:
  - q: "A run on 5 computes with <code>--limit</code> still takes long at the beginning. Why?"
    options: ["It downloads images", "It reads the facts of all the hosts of the inventory, one after the other", "Docker is slow"]
    answer: 1
    explain: "Keep the facts in a cache: they are then read once a day instead of at each run."
    see: "3-keep-the-facts"
---
<!-- Written by tools/site/day2_render.py: change src/day2/concepts/compute-scaling-and-performance.md, not this file. -->

# Run on many computes

From about twenty computes, the time of a run and its impact both grow. Five settings help.

## 1. More hosts in parallel

Ansible handles 5 hosts at the same time by default. In the `ansible.cfg` of the deploy host (in the current directory, in
your home directory as `~/.ansible.cfg`, or `/etc/ansible/ansible.cfg`):

```ini
[defaults]
forks = 50

[ssh_connection]
pipelining = True
```

The deploy host needs memory and processors for it: watch it at the first run. The option `--forks` of `kolla-ansible` no longer exists.

`forks` is a speed: how many hosts are handled at the same moment. It does not replace the
[batches](../operations/controlled-batches.md), which limit how many hosts are touched before you can stop.

## 2. The right tag and the right hosts

`-t nova-cell --limit 'compute[0:9]'` is much shorter than a complete run, and touches less.

## 3. Keep the facts

Kolla-Ansible reads the facts of **all** the hosts, even with `--limit`: the files of one host need the addresses of the
others. A cache avoids it:

```ini
[defaults]
gathering = smart
fact_caching = jsonfile
fact_caching_connection = /var/cache/ansible-facts
fact_caching_timeout = 86400
```

Fill it at night with `kolla-ansible gather-facts -i multinode`. After a change of address on a host, empty the cache.

## 4. The images before

Run `pull` the day before. Fifty computes that download at the same time can also fill the network of the registry:
split with `--limit`.

## 5. A host that does not answer

One dead compute slows down each step. Take it out of the run with `--limit 'all:!compute17'`, and note it: it must be
brought up to date before it comes back.

## What is shared by all the computes

Each compute talks to RabbitMQ, to the internal VIP and to the
Nova API. When all of them restart at the same time, these services receive all the connections at once. It is
another reason to work in batches: 10 to 20 computes at a time is a good start, then look at RabbitMQ between two
batches.
