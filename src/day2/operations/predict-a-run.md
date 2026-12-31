---
title: Predict a run
description: "How to know before a kolla-ansible run which files will change and which containers will restart, with three commands."
tags: [genconfig, kolla-set-configs, check, restart]
impact: [writes-config]
quiz:
  - q: "<code>kolla_set_configs --check</code> returns 0, but the container restarted during the run. Why?"
    options: ["The check is random", "The image, a volume or an option of the container changed: the check looks at files only", "Docker restarted"]
    answer: 1
    explain: "The check compares the files. An image or an option of the container that changed also causes a restart."
    see: "will-this-container-restart"
  - q: "After <code>genconfig</code> you decide not to apply. What do you do?"
    options: ["Nothing, the files are harmless", "Put the source files back and run <code>genconfig</code> again", "Restart Docker"]
    answer: 1
    explain: "The files are waiting on the hosts: the next restart of the container, for any reason, takes them."
    see: "2-look-at-the-difference"
---

# Predict a run

A container restarts when something differs between what runs and what Kolla-Ansible expects. You can see most
differences before the run.

## 1. Write the files

```bash
# Keep a copy to compare with (on every host)
ansible -i multinode baremetal -b -m shell -a "rm -rf /root/kolla-before && cp -a /etc/kolla /root/kolla-before"

# Write the new files, restart nothing
kolla-ansible genconfig -i multinode -t nova
```

<!-- if: 2026.1+ -->
> [!NOTE]
> Three rare cases still restart a container during `genconfig`: `cinder_volume` with Huawei XML files,
> `neutron_ovn_vpn_agent`, and the Prometheus node exporters.
<!-- end -->

## 2. Look at the difference

```bash
ansible -i multinode baremetal -b -m shell -a "diff -r /root/kolla-before /etc/kolla || true"
```

> [!WARNING]
> The new files are now on the hosts. If a container restarts for another reason (reboot, crash), it takes them. If you
> give up the change, put your source files back and run `genconfig` again. The copy holds passwords: delete it when
> you have finished.

<!-- if: wallaby+ -->
`kolla-ansible reconfigure --check --diff` also exists. It shows part of the changes, but many tasks do not support this
mode: use it as a help, not as a proof.
<!-- end -->

## Will this container restart?

```bash
docker exec -u root nova_compute /usr/local/bin/kolla_set_configs --check; echo "exit code: $?"
```

| Code | Meaning |
|---|---|
| 0 | The files are the same. |
| 1 | The files differ: the next run restarts the container. |
| Other | The check itself failed. Look at the error before you run anything. |

The check looks at the files<!-- if: 2024.2+ --> and the start command<!-- end -->. A container also restarts when one of
these changed:

- its image: compare `docker images` with the tag you are going to use;
- its options: volumes, environment, memory limits, privileges;<!-- if: 2023.1+ -->
- its systemd unit, which usually changes with a new version of Kolla-Ansible.<!-- else -->
- its state: a stopped container is started.<!-- end -->

<!-- if: ..2024.2 -->
Remember that **one** changed container restarts all the containers of the same service on that host.
<!-- else -->
Only the container that changed restarts, not its neighbours.
<!-- end -->

## Which hosts are in the run?

```bash
ansible -i multinode compute --list-hosts
```

[What a tag touches](../risk/tags.md) gives the hosts and containers of each tag.

## The first run after a new version of Kolla-Ansible

Expect restarts even if you changed nothing: a new version brings new templates and new default values. Run `genconfig`
and the comparison right after the change of version, and plan this first run as a change of its own.
<!-- if: 2026.1 -->
In 2026.1, all the containers of Debian and Ubuntu hosts are recreated once.
<!-- elif: 2026.2 -->
In 2026.2, all the containers are recreated once.
<!-- end -->

## Next

- [Apply in batches](controlled-batches.md)
- [How a restart is decided](../concepts/deployment-execution-flow.md#how-a-restart-is-decided)
