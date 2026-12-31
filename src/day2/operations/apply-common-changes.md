---
title: Logs, cron and toolbox
description: "Apply a change to fluentd, cron or kolla_toolbox on all hosts with kolla-ansible @release@: the tag to use and what it restarts."
tags: [fluentd, cron, kolla-toolbox, logs]
impact: [writes-config, restarts-on-drift]
---

# Logs, cron and toolbox

Three containers run on **every host**:

| Container | Role | If it stops |
|---|---|---|
| `fluentd` | Reads the logs and sends them to the central storage | Logs arrive late |
| `cron` | Rotates the logs in `/var/log/kolla/` | The disk fills up slowly |
| `kolla_toolbox` | Holds the tools used by Kolla-Ansible itself | The next run fails, the cloud continues |

Their restart has no effect on the APIs or on the instances. You can do it during the day.

## Apply a change

<!-- if: ussuri -->
In Ussuri these containers have no tag of their own: `-t common` does nothing. They are handled at the beginning of the
first service that runs on each host. To reach all the hosts, use the tag of a service that is everywhere:

```bash
kolla-ansible reconfigure -i multinode -t chrony
```

This works when `enable_chrony` is on, which is the default. The side effect: any service tag can also restart
`fluentd`, `cron` and `kolla_toolbox` if their files changed.
<!-- elif: ..2025.1 -->
```bash
kolla-ansible reconfigure -i multinode -t common
```

The tag of a service, such as `-t nova`, never touches these three containers.
<!-- else -->
```bash
kolla-ansible reconfigure -i multinode -t common,cron,fluentd
```

> [!WARNING]
> `-t common` alone no longer reaches `fluentd` and `cron`: it covers only `kolla_toolbox`. An old script that uses it
> ends without an error and changes nothing in the logs.

The tag of a service, such as `-t nova`, never touches these three containers.
<!-- end -->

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
kolla-ansible reconfigure -i multinode <!-- if: ussuri -->-t chrony<!-- else -->-t @common_tags@<!-- end --> --limit compute01
docker logs --tail 20 fluentd
```

## Do not forget them after a new service

Enabling a service adds its logs and their rotation on the hosts. After
`kolla-ansible deploy -t <new service>`, also run the command above. Without it, the logs of the new service are not
collected and never rotated.

<!-- if: ..victoria -->
## Time on the hosts

Kolla-Ansible also runs `chrony` in a container by default. Do not run it beside the `chronyd` of the system: two
programs would set the clock of the host. A wrong clock breaks Keystone tokens, Galera and Ceph.
<!-- else -->
## Time on the hosts

<!-- if: wallaby -->
Kolla-Ansible no longer runs `chrony` by default: the system must do it. After an upgrade from Victoria, remove the old
container with `kolla-ansible chrony-cleanup -i multinode`.
<!-- else -->
Kolla-Ansible does not manage the time: the system must do it.
<!-- end -->
Check it on all hosts with `timedatectl`: a wrong clock breaks Keystone tokens, Galera and Ceph.
<!-- end -->
