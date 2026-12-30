---
title: "Investigations"
description: "Learn to investigate an OpenStack incident: twenty commands, six real-world cases, an index of error messages, and a method."
tags: [diagnostics, incident, method]
---

# Investigations

The [VM runbooks](../runbooks/) tell you what to do. This module teaches you to find out what is happening, and to decide.

> [!IMPORTANT]
> **In an incident right now?** Start from the [exact error message](errors.md), or from the
> [symptom in the runbooks](../runbooks/). Read [Before you act](method/before-you-act.md) before any change.

## Four ways in

| You have | Open | You find |
|---|---|---|
| **Time to learn** | [One Command, One Investigation](commands/index.md) | Twenty episodes, one command each: what it proves, what it does not, where to look next |
| **An error message** | [Index by error message](errors.md) | 55 exact messages, what each one usually means, the first check |
| **A decision to make** | [Incident cases](cases/index.md) | Six anonymised incidents: the timeline, the decision, the options that were rejected |
| **A change or a report to write** | [Method](method/index.md) | The questions to ask before a change, and three templates |

## Where to start

1. Read [Principles of an investigation](method/production-troubleshooting.md).
2. Follow the first part of the series, [from Nova to the guest](commands/instance/index.md).
3. Read the [complete investigation](commands/control-plane/20-complete-investigation.md): it uses the commands of the series on one incident.

## From the symptom to the cause

An error message says where a failure became visible. It rarely says where the failure started.

Users see `No valid host was found`, so the scheduler looks guilty. But the scheduler leaves out the compute hosts reported `down`,
and `nova-compute` reports through the message bus. When RabbitMQ is partitioned, healthy hosts look dead and the scheduler
answers correctly with what it knows. The cause is two services away from the message. That incident is told in
[RabbitMQ partition: stopping the APIs](cases/rabbitmq-partition-api-stop.md).

> **What do I know, what do I not know, and what evidence do I need before touching production?**

## Quick reference

Read-only commands, by question. `[cp]` runs with the `openstack` client, `[ctl]` on a controller, `[node]` on a compute or network
node. The commands are written for a platform deployed with Kolla-Ansible: [where each one runs](commands/index.md#where-the-commands-run).

### Scope

| Question | Command |
| --- | --- |
| What else runs on this host? | `[cp] openstack server list --all-projects --host <compute>` |
| How many VMs are in ERROR? | `[cp] openstack server list --all-projects --status ERROR` |
| Are computes and agents reporting? | `[cp] openstack compute service list` · `openstack network agent list` · `openstack volume service list` |

### One VM

More: episodes [01](commands/instance/01-openstack-server-show.md), [04](commands/instance/04-virsh-list-domstate.md), [06](commands/instance/06-openstack-console-log-show.md) and [18](commands/control-plane/18-request-id-log-correlation.md).

| Question | Command |
| --- | --- |
| State, host, fault? | `[cp] openstack server show <vm>` |
| What was done to it, and its request IDs? | `[cp] openstack server event list <vm>` |
| Did the guest boot? | `[cp] openstack console log show <vm>` |
| Its ports and volumes? | `[cp] openstack port list --server <vm>` · `openstack server volume list <vm>` |
| Its libvirt domain name? | `[cp] openstack server show <vm> -c OS-EXT-SRV-ATTR:instance_name` |
| Does the hypervisor agree? | `[node] sudo docker exec nova_libvirt virsh domstate <instance_name>` · `sudo docker exec nova_libvirt virsh domblklist <instance_name>` |
| Live counters? | `[cp] openstack server show --diagnostics <vm>` |

### Scheduling and capacity

More: episodes [03](commands/instance/03-openstack-hypervisor-show.md) and [15](commands/control-plane/15-placement-allocations.md).

| Question | Command |
| --- | --- |
| Could any host take this flavor? | `[cp] openstack allocation candidate list --resource VCPU=<n> --resource MEMORY_MB=<n> --resource DISK_GB=<n>` |
| What does Placement think is used on this host? | `[cp] openstack resource provider usage show <rp-uuid>` |
| Are there orphaned allocations? | `[ctl] sudo docker exec nova_api nova-manage placement audit --verbose` |
| Is this host mapped to a cell? | `[ctl] sudo docker exec nova_api nova-manage cell_v2 list_hosts` |

### Network

More: episodes [07](commands/network/07-openstack-port-show.md) to [11](commands/network/11-ip-netns.md).

| Question | Command |
| --- | --- |
| Is the port bound, and where? | `[cp] openstack port show <port>` |
| Which router hosts this network's gateway? | `[cp] openstack network agent list --router <router> --long` (ML2/OVS) · `[ctl] sudo docker exec ovn_sb_db ovn-sbctl --no-leader-only show` (ML2/OVN) |
| Does traffic leave the VM? | `[node] sudo tcpdump -eni tap<first-11-chars-of-port-id>` |
| Are flows matching? | `[node] sudo docker exec openvswitch_vswitchd ovs-ofctl dump-flows br-int` (twice) |
| Is ovn-controller connected? | `[node] sudo docker exec ovn_controller ovn-appctl -t ovn-controller connection-status` |

### Storage

More: episodes [12](commands/storage/12-openstack-volume-show.md) to [14](commands/storage/14-ceph-status.md).

| Question | Command |
| --- | --- |
| Where is the volume, and to what is it attached? | `[cp] openstack volume show <volume>` |
| Is the backend service up? | `[cp] openstack volume service list` |
| What does QEMU really have open? | `[node] sudo docker exec nova_libvirt virsh domblklist <instance_name>` |
| Are all paths healthy? | `[node] sudo docker exec multipathd multipath -ll` |
| Who holds this RBD image open? | `[ctl] sudo docker exec cinder_volume rbd --id cinder status volumes/volume-<uuid>` |

### Shared components

More: episodes [16](commands/control-plane/16-rabbitmq-cluster-status.md) and [17](commands/control-plane/17-galera-wsrep-status.md), and [401 for tokens that should be valid](../runbooks/recovery/keystone-401-for-every-request-fernet-keys-or-clock/).

| Question | Command |
| --- | --- |
| Is RabbitMQ whole, without partitions or alarms? | `sudo docker exec rabbitmq rabbitmq-diagnostics cluster_status` · `sudo docker exec rabbitmq rabbitmq-diagnostics check_local_alarms` |
| Are messages consumed? | `sudo docker exec rabbitmq rabbitmqctl list_queues -p <vhost> name messages consumers` |
| Is Galera Primary and in sync? | `sudo docker exec -it mariadb mariadb -uroot -p -e "SHOW GLOBAL STATUS LIKE 'wsrep_%';"` |
| Can I get a token? | `openstack token issue` |
| Are Fernet keys identical on all Keystone nodes? | `sudo docker exec keystone_fernet bash -c 'cd /etc/keystone/fernet-keys && sha256sum *'` (compare, never display) |
| Is time synchronised? | `chronyc tracking` |

### Commands that change state

Never run these to find a cause. Each one needs a reason, an owner and a way back.

| Command | Effect |
| --- | --- |
| `openstack server set --state <state> <vm>` | Rewrites the instance record |
| `openstack volume set --state <state> <volume>` | Rewrites the volume record |
| `openstack compute service set --down <host> nova-compute` | Declares a host dead (prerequisite for evacuation: fence first) |
| `openstack server evacuate` / `nova evacuate` | Rebuilds instances elsewhere: fence the source host first |
| `nova-manage cell_v2 discover_hosts` | Maps new hosts into cells |
| `nova-manage placement heal_allocations` / `audit --delete` | Creates or deletes allocations |
| `nova-manage db archive_deleted_rows` / `db purge` | Moves or deletes database rows |
| `rabbitmqctl purge_queue` / `reset` / `forget_cluster_node` | Discards messages or cluster membership |
| `kolla-ansible mariadb-recovery`, `galera_new_cluster`, editing `grastate.dat` | Bootstraps a cluster from one node |
| `systemctl restart kolla-<container>-container.service` | Restarts a service, on one node |
| `kolla-ansible deploy`, `reconfigure`, `upgrade` | Rewrites the configuration and restarts containers |
| `keystone-manage fernet_rotate` | Rotates token keys |

## How much this was checked

The commands and the behaviours were checked against the documentation and the source code of each project; the episodes and the cases
list their sources. OzarLand has not run them on a lab, and no page of this module is a procedure tested in production. The cases are composites of
real situations: names, counts and times are illustrative.

Options and output fields change with the OpenStack release. Check them on yours, and try a command you do not know outside production first.

## Documentation behind these pages

**OpenStack services**

- Nova: [system architecture](https://docs.openstack.org/nova/latest/user/architecture.html) · [cells v2](https://docs.openstack.org/nova/latest/admin/cells.html) · [upgrades](https://docs.openstack.org/nova/latest/admin/upgrades.html) · [API microversion history](https://docs.openstack.org/nova/latest/reference/api-microversion-history.html)
- Nova compute features: [CPU topologies and pinning](https://docs.openstack.org/nova/latest/admin/cpu-topologies.html) · [huge pages](https://docs.openstack.org/nova/latest/admin/huge-pages.html) · [PCI passthrough](https://docs.openstack.org/nova/latest/admin/pci-passthrough.html)
- Nova operations: [live migration configuration](https://docs.openstack.org/nova/latest/admin/configuring-migrations.html) · [evacuate](https://docs.openstack.org/nova/latest/admin/evacuate.html) · [nova-manage](https://docs.openstack.org/nova/latest/cli/nova-manage.html) · [nova-status](https://docs.openstack.org/nova/latest/cli/nova-status.html)
- [Placement](https://docs.openstack.org/placement/latest/) and the [osc-placement client plugin](https://docs.openstack.org/osc-placement/latest/)
- Neutron: [administration guide](https://docs.openstack.org/neutron/latest/admin/) · [OVN](https://docs.openstack.org/neutron/latest/ovn/index.html) · [MTU considerations](https://docs.openstack.org/neutron/latest/admin/config-mtu.html)
- [Cinder administration](https://docs.openstack.org/cinder/latest/admin/)
- Keystone: [Fernet tokens FAQ](https://docs.openstack.org/keystone/latest/admin/fernet-token-faq.html)
- [OpenStack client command reference](https://docs.openstack.org/python-openstackclient/latest/cli/command-list.html)
- [oslo.messaging RabbitMQ driver](https://docs.openstack.org/oslo.messaging/latest/admin/rabbit.html)
- [Large Scale SIG documentation](https://docs.openstack.org/large-scale/)

**Lifecycle and security**

- [OpenStack release series and their status](https://releases.openstack.org/)
- [Stable branch policy](https://docs.openstack.org/project-team-guide/stable-branches.html)
- [Nova release notes](https://docs.openstack.org/releasenotes/nova/)
- [Consistent and secure default RBAC](https://governance.openstack.org/tc/goals/selected/consistent-and-secure-rbac.html)
- [OpenStack Security Advisories](https://security.openstack.org/ossalist.html)

**Shared components**

- Galera: [crash recovery](https://galeracluster.com/library/documentation/crash-recovery.html) · [monitoring the cluster](https://galeracluster.com/library/documentation/monitoring-cluster.html)
- MariaDB: [Galera cluster status variables](https://mariadb.com/kb/en/galera-cluster-status-variables/)
- RabbitMQ: [clustering and network partitions](https://www.rabbitmq.com/docs/partitions) · [quorum queues](https://www.rabbitmq.com/docs/quorum-queues) · [monitoring](https://www.rabbitmq.com/docs/monitoring)
- Ceph: [monitoring a cluster](https://docs.ceph.com/en/latest/rados/operations/monitoring/) · [health checks](https://docs.ceph.com/en/latest/rados/operations/health-checks/) · [placement group states](https://docs.ceph.com/en/latest/rados/operations/pg-states/) · [CRUSH maps](https://docs.ceph.com/en/latest/rados/operations/crush-map/) · [RBD exclusive locks](https://docs.ceph.com/en/latest/rbd/rbd-exclusive-locks/) · [rbd manual](https://docs.ceph.com/en/latest/man/8/rbd/) · [RBD and OpenStack](https://docs.ceph.com/en/latest/rbd/rbd-openstack/)

**Hypervisor and guest**

- libvirt: [virsh manual](https://www.libvirt.org/manpages/virsh.html) · [domain XML format](https://libvirt.org/formatdomain.html) · [logging](https://libvirt.org/logging.html)
- QEMU: [invocation, and the block error policies behind a paused guest](https://www.qemu.org/docs/master/system/invocation.html)

**Network data plane**

- Open vSwitch: [ovs-vsctl](https://www.openvswitch.org/support/dist-docs/ovs-vsctl.8.html) · [ovs-ofctl](https://www.openvswitch.org/support/dist-docs/ovs-ofctl.8.html) · [ovs-vswitchd](https://www.openvswitch.org/support/dist-docs/ovs-vswitchd.8.html)
- OVN: [ovn-nbctl](https://www.ovn.org/support/dist-docs/ovn-nbctl.8.html) · [ovn-sbctl](https://www.ovn.org/support/dist-docs/ovn-sbctl.8.html) · [ovn-trace](https://www.ovn.org/support/dist-docs/ovn-trace.8.html) · [northbound](https://www.ovn.org/support/dist-docs/ovn-nb.5.html) and [southbound](https://www.ovn.org/support/dist-docs/ovn-sb.5.html) database schemas

**The host as a machine**

- Linux kernel: [kernel parameters](https://www.kernel.org/doc/html/latest/admin-guide/kernel-parameters.html) · [huge pages](https://www.kernel.org/doc/html/latest/admin-guide/mm/hugetlbpage.html) · [KSM](https://www.kernel.org/doc/html/latest/admin-guide/mm/ksm.html) · [pressure stall information](https://www.kernel.org/doc/html/latest/accounting/psi.html) · [virtual memory sysctls](https://www.kernel.org/doc/html/latest/admin-guide/sysctl/vm.html)
- Host tools: [journalctl](https://man7.org/linux/man-pages/man1/journalctl.1.html) · [dmesg](https://man7.org/linux/man-pages/man1/dmesg.1.html) · [ip-link](https://man7.org/linux/man-pages/man8/ip-link.8.html) · [ip-netns](https://man7.org/linux/man-pages/man8/ip-netns.8.html) · [ss](https://man7.org/linux/man-pages/man8/ss.8.html) · [chronyc](https://chrony-project.org/doc/4.5/chronyc.html)

## Where it comes from

This module was the *OpenStack Production Guide* of Soufian Zaouam. It is the practical companion of the book
[OpenStack, the Day After Tomorrow](https://book.ozarland.com/), which explains why control over a platform is lost and how to keep it.

A command that is wrong, or that behaves differently on your release?
[Tell us](https://github.com/OzarLand/ozarland-academy/issues/new?template=documentation-proposal.yml), with the source that shows it.

All content is licensed under the Apache License 2.0
([LICENSE](https://github.com/OzarLand/ozarland-academy/blob/main/LICENSE)).
