---
title: Update the images
description: "Take new builds of the container images inside the same OpenStack release with kolla-ansible @release@: pull, apply, check, clean."
tags: [images, pull, prune-images, registry]
impact: [pulls-images, recreates-containers]
quiz:
  - q: "You rebuilt the images with the same tag and ran <code>deploy</code>. Nothing changed. Why?"
    options: ["The old image was still on the hosts and <code>deploy</code> did not download the new one", "The build failed", "<code>deploy</code> never changes images"]
    answer: 0
    explain: "Run <code>pull</code> first, then <code>deploy</code>."
    see: "1-download"
  - q: "Can you change <code>openstack_release</code> and run <code>deploy</code> to move to the next release?"
    options: ["Yes", "No: use <code>upgrade</code>, which also migrates the databases in the right order", "Yes, with <code>--limit</code>"]
    answer: 1
    explain: "<code>deploy</code> would recreate all the containers without the steps of an upgrade."
    see: "when-not-to-use-this-page"
---

# Update the images

For a new build inside the **same** OpenStack release: a security fix, a rebuilt image. For a new release, see
[Upgrade](upgrade.md).

## 1. Download

```bash
kolla-ansible pull -i multinode                 # all images, nothing restarts
kolla-ansible pull -i multinode -t nova         # one service
```

Do it the day before: the download is long, and it cuts nothing.

> [!NOTE]
> `deploy` and `reconfigure` download an image only when it is **missing** on the host. With a tag that you build again
> under the same name, only `pull` brings the new version.

Prefer a tag per build (`2026-03-01`, a build number) to a tag that moves. You then know what runs, and going back means
putting the old tag back in `globals.yml`.

## 2. Apply

The container of each new image is removed and created again.

```bash
# Service by service, one controller at a time
kolla-ansible deploy -i multinode -t glance --limit control01

# Computes, in batches
kolla-ansible deploy -i multinode -t nova-cell --limit compute01
kolla-ansible deploy -i multinode -t nova-cell --limit 'compute[1:10]'
```

A good order: a service that few people use, then the APIs, then the computes. Keep Open vSwitch, OVN, MariaDB and
RabbitMQ for a separate window.

> [!CAUTION]
> `kolla-ansible deploy -i multinode` without a tag, after a complete `pull`, recreates the containers of the **whole
> cloud** in one run.

## 3. Check

```bash
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'     # new image, Up, healthy
```

## 4. Clean

A few days later, when you no longer need a way back:

```bash
kolla-ansible prune-images -i multinode --yes-i-really-really-mean-it
```

## When not to use this page

Do not change `openstack_release` or `openstack_tag` to **another OpenStack release** and run `deploy`: every container
would be recreated with the new version, without the preparation and the database steps in the right order. Use
[`upgrade`](upgrade.md).

<!-- if: 2026.1+ -->
## The images of quay.io

`prechecks` now refuses the images of `quay.io/openstack.kolla`: they are made for tests. In production, build your own
images or copy them to your registry, then set `docker_registry` and `docker_namespace`. For a lab, add
`--use-test-images`.
<!-- else -->
## Use your own registry

The public images are rebuilt often and can disappear. In production, keep a copy in your own registry and set
`docker_registry` and `docker_namespace` in `globals.yml`.
<!-- end -->
