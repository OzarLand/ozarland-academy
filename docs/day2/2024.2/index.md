---
template: home.html
title: Kolla-Ansible operator guide
description: "Operator guide to Kolla-Ansible for OpenStack 2024.2 Dalmatian: what each command does to a running cloud, and how to change it safely."
tags: [reconfigure, deploy, upgrade, troubleshooting]
---
<!-- Written by tools/site/day2_render.py: change src/day2/index.md, not this file. -->

# Kolla-Ansible operator guide

## Start from what you need

<div class="grid cards" markdown>

- **[I am about to run a command](operations/index.md)**

    ---

    One page per operation: the command, what restarts, the precautions and the checks afterwards.

- **[A run did something unexpected](troubleshooting/index.md)**

    ---

    Symptoms with their cause and what to do, and the known bugs of this release.

- **[How dangerous is this change?](risk/index.md)**

    ---

    The operations that can cut a service or a whole cloud, and how to do them with care.

- **[I am going to upgrade](operations/upgrade.md)**

    ---

    The order of the steps, and what changes when you arrive in 2024.2.

- **[I work on one component](components/index.md)**

    ---

    Nova, Neutron, MariaDB, RabbitMQ…: containers, files, what a restart does, how to check.

- **[I want to understand a run](concepts/deployment-execution-flow.md)**

    ---

    What happens between the command and the restart of a container.

</div>

New to Kolla-Ansible? Follow the [learning journey](start/learning-journey.md), or read the [ten things to know before
a production run](start/ten-things-to-know.md).

## The five rules to keep

1. A configuration change is applied by a **full restart** of the container. Nothing is reloaded.
2. Write first, look, then apply: `genconfig`, compare the files, then `deploy-containers` host by host.
3. `--limit` chooses the hosts, `-t` chooses the services. Use both.
4. `reconfigure` acts on **all hosts at once** by default. Split it on computes and network nodes.
5. Take the hosts of MariaDB, RabbitMQ and HAProxy **one at a time**: the next one only when the last one is healthy.

## About this guide

It covers Kolla-Ansible 19.x, the version for OpenStack 2024.2 Dalmatian. The behaviour it describes was read in
the source code of the tag `2024.2-eol`; it was **not run on a lab**. Try a procedure on a test platform before production,
and [tell us](https://github.com/OzarLand/ozarland-academy/issues) when reality differs.

The commands use the example inventory `multinode`. Containers are managed with Docker by default;
with Podman, replace `docker` with `podman`.
