---
title: Logs, cron and toolbox
description: "Apply a change to fluentd, cron or kolla_toolbox on all hosts with kolla-ansible 2026.2: the tag to use and what it restarts."
tags: [fluentd, cron, kolla-toolbox, logs]
impact: [writes-config, restarts-on-drift]
---
<!-- Written by tools/site/day2_render.py: change src/day2/operations/apply-common-changes.md, not this file. -->

# Logs, cron and toolbox

Three containers run on **every host**:

| Container | Role | If it stops |
|---|---|---|
| `fluentd` | Reads the logs and sends them to the central storage | Logs arrive late |
| `cron` | Rotates the logs in `/var/log/kolla/` | The disk fills up slowly |
| `kolla_toolbox` | Holds the tools used by Kolla-Ansible itself | The next run fails, the cloud continues |

Their restart has no effect on the APIs or on the instances. You can do it during the day.

## Apply a change

```bash
kolla-ansible reconfigure -i multinode -t common,cron,fluentd
```

> [!WARNING]
> `-t common` alone no longer reaches `fluentd` and `cron`: it covers only `kolla_toolbox`. An old script that uses it
> ends without an error and changes nothing in the logs.

The tag of a service, such as `-t nova`, never touches these three containers.

## Add your own log rules

Files in `/etc/kolla/config/fluentd/` on the deploy host:

| Directory | Use |
|---|---|
| `input/` | Read another log file |
| `filter/` | Change or drop messages |
| `format/` | Change the format sent |
| `output/` | Send the logs somewhere else |

The files end with `.conf`. A syntax error stops `fluentd` on every host: try on one host first.

```bash
kolla-ansible reconfigure -i multinode -t common,cron,fluentd --limit compute01
docker logs --tail 20 fluentd
```

## Do not forget them after a new service

Enabling a service adds its logs and their rotation on the hosts. After
`kolla-ansible deploy -t <new service>`, also run the command above. Without it, the logs of the new service are not
collected and never rotated.

## Time on the hosts

Kolla-Ansible does not manage the time: the system must do it.
Check it on all hosts with `timedatectl`: a wrong clock breaks Keystone tokens, Galera and Ceph.
