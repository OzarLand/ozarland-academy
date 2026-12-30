---
title: "One Command, One Investigation"
description: "Twenty episodes, one command each: what it can tell you during an incident, and what it cannot."
tags: [diagnostics, method]
---

# One Command, One Investigation

Each episode starts from a production symptom and one command, and follows the reasoning of an investigation:

```text
Command → Evidence → Hypothesis → Investigation → Correlation → Decision
```

The command is not the subject: the investigation is. Every episode answers two questions:

- What can this command tell us during an incident?
- What does it **not** tell us?

The twenty episodes follow one VM from end to end, then the control plane behind it.

| Part | You learn to read | Episodes |
|---|---|---|
| [1. The instance, from Nova to the guest](instance/index.md) | Nova, the compute service, libvirt, QEMU, the console | 1 to 6 |
| [2. The network path](network/index.md) | The port, the agents, Open vSwitch, OVN, the namespaces | 7 to 11 |
| [3. The storage path](storage/index.md) | Cinder, the block devices of the host, Ceph | 12 to 14 |
| [4. The control plane, and correlation](control-plane/index.md) | Placement, RabbitMQ, Galera, request IDs, the host | 15 to 20 |

## How an episode is built

1. **Production situation**: a realistic symptom.
2. **The command**, with its safety label and the path it takes through the components.
3. **What the command tells us**: the fields that matter, and why.
4. **What the command does not tell us**: its limits, and the assumptions it invites.
5. **What it lets us hypothesise**: where each observation sends you.
6. **Next investigation**: the next command, read-only whenever possible.
7. **Investigation chain**: the reasoning, drawn.
8. **Production lesson**: one idea.

Each one ends with a **memo**, the same content on one page to keep at hand, the **procedures** to act, and its **sources**.

## Where the commands run

The commands are written for a platform deployed with **Kolla-Ansible 2026.1** and Docker: every service runs in a container, and
writes its log in a file under `/var/log/kolla/`. With Podman, write `podman` in place of `docker`.

| You want | Where | How |
|---|---|---|
| `openstack ...` | A machine with the client, for example the deployment host | `. /etc/kolla/admin-openrc.sh`, then the command |
| `virsh ...` | The compute | `sudo docker exec nova_libvirt virsh ...` |
| `ovs-vsctl`, `ovs-ofctl`, `ovs-appctl` | The compute or network node | `sudo docker exec openvswitch_vswitchd ...` |
| `ovn-nbctl`; `ovn-sbctl` and `ovn-trace` | A controller | `sudo docker exec ovn_nb_db ...`; `sudo docker exec ovn_sb_db ...` |
| `iscsiadm`; `multipath` | The compute | `sudo docker exec iscsid ...`; `sudo docker exec multipathd ...`, where these containers are deployed |
| `rbd ...` | The node that runs `cinder_volume` | `sudo docker exec cinder_volume rbd --id cinder ...` |
| `ceph ...` | An admin node of the Ceph cluster | As written: Kolla-Ansible connects to Ceph, it does not deploy it |
| `rabbitmqctl`, `rabbitmq-diagnostics` | A controller | `sudo docker exec rabbitmq ...` |
| SQL | A controller | `sudo docker exec -it mariadb mariadb -uroot -p`, with `database_password` of `passwords.yml` |
| `nova-manage` | A controller | `sudo docker exec nova_api nova-manage ...` |
| `ip netns`, `ss`, `dmesg`, `ps`, `lsblk` | The host itself | As written, with `sudo` |

The logs, on the node where the service runs:

| Service | Log |
|---|---|
| Nova, Neutron, Cinder, Placement | `/var/log/kolla/<service>/<program>.log`, for example `/var/log/kolla/nova/nova-compute.log` |
| libvirt; one QEMU process | `/var/log/kolla/libvirt/libvirtd.log`; `/var/log/libvirt/qemu/<instance_name>.log` **inside** `nova_libvirt` |
| Open vSwitch and OVN | `/var/log/kolla/openvswitch/` |
| RabbitMQ; MariaDB | `/var/log/kolla/rabbitmq/rabbit@<hostname>.log`; `/var/log/kolla/mariadb/mariadb.log` |

`docker logs` is nearly empty for most services: read the file. A container is a systemd unit, `kolla-<container>-container.service`:
its state is read with `systemctl status`, and a restart, when it is decided, is `systemctl restart` on that unit.

The names come from the code of Kolla-Ansible 22.2.0: the `container_name` and the volumes in the
[role defaults](https://github.com/openstack/kolla-ansible/tree/stable/2026.1/ansible/roles), the unit name in
[`kolla_systemd_worker.py`](https://github.com/openstack/kolla-ansible/blob/stable/2026.1/ansible/module_utils/kolla_systemd_worker.py).
A container exists only if its service is enabled: `multipathd` is off by default, `iscsid` follows the iSCSI backend of Cinder.
More in [Where the OpenStack logs are](../../runbooks/logs/where-openstack-logs-are-and-how-to-read-a-line/).

## Safety labels

| Label | Meaning |
|---|---|
| **READ ONLY** | Reads a state, changes nothing |
| **STATE CHANGING** | Changes a record or a service in a bounded way |
| **POTENTIALLY DISRUPTIVE** | Can stop workloads or lose data |

A command that changes state is never a step of the investigation. When one appears, it comes with its impact and the conditions
under which it must not be run.

> [!IMPORTANT]
> The commands were checked against the documentation and the source code of each project. OzarLand has not run these
> episodes on a lab. Options and output fields change with the release: check them on yours.
