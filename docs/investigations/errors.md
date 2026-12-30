---
title: "Index by error message"
description: "55 exact OpenStack, libvirt, Ceph, RabbitMQ and Galera messages: what each one usually means, the page to read, the first check."
seo_title: "OpenStack error messages: meaning and first check"
tags: [errors, diagnostics]
hide:
  - navigation
---

# Index by error message

The exact string you are looking at, what it usually means, the first read-only check, and the page that explains it. Messages are quoted as they appear in API responses, service logs, `virsh`, QEMU, Ceph, RabbitMQ and MariaDB; `<…>` stands for a value.

The index is deliberately short on interpretation. An error message tells you where a failure became visible, not where it started; the page it points to is where the investigation is.

## Nova and Placement

| Message, and where it appears | What it usually means | First check | Read this |
|---|---|---|---|
| `No valid host was found. There are not enough hosts available.`<br>server `fault`, nova-scheduler log | No host passed Placement and the filters; the reason is on the hosts or in Placement, not in the scheduler | `openstack allocation candidate list` for the flavor's resources | [No valid host with free capacity](../runbooks/scheduling/no-valid-host-with-free-capacity/), [#03 `hypervisor show`](commands/instance/03-openstack-hypervisor-show.md), [#15 Placement allocations](commands/control-plane/15-placement-allocations.md) |
| `Exceeded maximum number of retries.`<br>server `fault` | The build failed on several hosts in turn; the cause is on the hosts | nova-compute log on each host that tried | [Exceeded maximum number of retries](../runbooks/scheduling/build-fails-exceeded-maximum-number-of-retries/) |
| `Build of instance <uuid> aborted: Failed to allocate the network(s), not rescheduling.`<br>server `fault`, nova-compute log | Nova did not receive `network-vif-plugged` before `vif_plugging_timeout` | `openstack port show <port>` → `binding:vif_type`, `status` | [Stuck in BUILD, waiting for vif-plugged](../runbooks/lifecycle/instance-stuck-in-build-waiting-for-vif-plugged/), [#07 `port show`](commands/network/07-openstack-port-show.md), [#08 `network agent list`](commands/network/08-openstack-network-agent-list.md) |
| `Host '<host>' is not mapped to any cell`<br>nova-api, `openstack server create` | The compute host exists but was never discovered into a cell | `sudo docker exec nova_api nova-manage cell_v2 list_hosts` | [No valid host with free capacity](../runbooks/scheduling/no-valid-host-with-free-capacity/) |
| `Volume <uuid> did not finish being created even after we waited <n> seconds or <n> attempts.`<br>server `fault` | Boot from volume waited for Cinder and gave up | cinder-volume log, backend health | [Boot from volume fails](../runbooks/scheduling/instance-fails-to-boot-from-volume/) |
| `Quota exceeded for <resource>`<br>API response (HTTP 403) | Rejected before any instance exists | `openstack quota show`, `openstack limits show --absolute` | [Boot from volume fails](../runbooks/scheduling/instance-fails-to-boot-from-volume/) |
| `host_status UNKNOWN`<br>`openstack server show` (API ≥ 2.16) | The compute service on the instance's host is not reporting; the instance may or may not be running | `openstack compute service list --host <host>` | [#02 `compute service list`](commands/instance/02-openstack-compute-service-list.md), [#01 `server show`](commands/instance/01-openstack-server-show.md) |
| `Cannot 'unpause' instance <uuid> while it is in vm_state active` (HTTP 409)<br>`openstack server unpause` | The domain is paused by QEMU (I/O error) and Nova never recorded it; resume happens outside Nova | `sudo docker exec nova_libvirt virsh domstate --reason <instance>` on the host | [#04 `virsh domstate --reason`](commands/instance/04-virsh-list-domstate.md), [Ceph full OSD](cases/ceph-full-osd-crush-weights.md) |
| `Compute service of <host> is still in use.` (HTTP 400)<br>`openstack server evacuate` | The compute service is not reported down; evacuation is refused. Forcing it down does not make the host safe to evacuate | BMC power state, `sudo docker exec cinder_volume rbd --id cinder status` watchers | [Compute host failure: fence before you evacuate](../runbooks/recovery/compute-host-failure-fence-before-evacuate/), [Evacuation and fencing](cases/evacuation-fencing-shared-storage.md) |
| `power_state` `SHUTDOWN` / `CRASHED` / `NOSTATE` with `status ACTIVE`<br>`openstack server show` | Nova's periodic sync found the domain in that state; `SHUTDOWN` and `CRASHED` get the instance stopped, `NOSTATE` and `PAUSED` are left alone | `sudo docker exec nova_libvirt virsh list --all` on the host | [#01 `server show`](commands/instance/01-openstack-server-show.md), [#04 `virsh domstate`](commands/instance/04-virsh-list-domstate.md) |
| `Cannot 'get_diagnostics' instance <uuid> while it is in power state <state>` (HTTP 409)<br>`openstack server show --diagnostics` (API ≥ 2.48) | Diagnostics need a running domain; the 409 is information about the domain, not about the guest | `sudo docker exec nova_libvirt virsh domstate --reason` | [#01 `server show`](commands/instance/01-openstack-server-show.md) |
| Consumer with two allocations, or an allocation on a host with no instance<br>`openstack resource provider allocation show`, `nova-manage placement audit` | Leftover of a failed migration or evacuation; capacity counted twice | `sudo docker exec nova_api nova-manage placement audit --verbose` (read-only without `--delete`) | [Placement allocations out of sync](../runbooks/scheduling/placement-allocations-out-of-sync-audit-and-heal/), [#15 Placement allocations](commands/control-plane/15-placement-allocations.md) |

## Neutron, OVS and OVN

| Message, and where it appears | What it usually means | First check | Read this |
|---|---|---|---|
| `binding:vif_type binding_failed`<br>`openstack port show` | No mechanism driver could bind the port on the requested host: agent dead, wrong `binding:host_id`, segment not available on that host | `openstack network agent list --host <host>` | [Port binding failed](../runbooks/networking/port-binding-failed/), [#07 `port show`](commands/network/07-openstack-port-show.md), [#08 `network agent list`](commands/network/08-openstack-network-agent-list.md) |
| `binding:vif_type unbound`<br>`openstack port show` | The port has no host yet; a VM port in this state after boot means Nova never asked, or asked for the wrong host | `binding:host_id` against `OS-EXT-SRV-ATTR:host` | [#07 `port show`](commands/network/07-openstack-port-show.md) |
| Port `status DOWN` with `vif_type ovs`<br>`openstack port show` | The agent (or OVN) has not reported the port up: not plugged, not wired, or the agent's RPC is not reaching the server | `sudo docker exec openvswitch_vswitchd ovs-vsctl --columns=name,tag,external_ids find Port` on the host | [#08 `network agent list`](commands/network/08-openstack-network-agent-list.md), [#09 `ovs-vsctl`, `ovs-ofctl`](commands/network/09-ovs-vsctl-ofctl.md) |
| VLAN `tag 4095` on a port<br>`ovs-vsctl show`, `ovs-vsctl list Port` | The OVS agent put the port on the dead VLAN: it could not map it to a network (unknown network, segmentation missing, agent starting up) | agent log on the host, `sudo docker exec openvswitch_vswitchd ovs-vsctl get Port <tap> external_ids` | [#09 `ovs-vsctl`, `ovs-ofctl`](commands/network/09-ovs-vsctl-ofctl.md) |
| `Port_Binding` with empty `chassis`<br>`ovn-sbctl find Port_Binding` | No chassis claimed the port: `requested_chassis` wrong, ovn-controller not running there, or `ovn-bridge-mappings` missing the segment | `sudo docker exec ovn_sb_db ovn-sbctl --no-leader-only show`, `sudo docker exec openvswitch_vswitchd ovs-vsctl get Open_vSwitch . external_ids` on the host | [#10 `ovn-nbctl`, `ovn-sbctl`](commands/network/10-ovn-nbctl-sbctl.md) |
| `url_helper.py[WARNING]: Calling 'http://169.254.169.254/...' failed`<br>guest console log (cloud-init) | Metadata unreachable from the guest: no route to 169.254.169.254, DHCP namespace or metadata proxy not answering, haproxy not listening | `sudo ip netns exec <ns> ss -lntp` on the node hosting the namespace | [Instance boots without metadata](../runbooks/networking/new-instance-boots-without-metadata/), [#11 `ip netns`](commands/network/11-ip-netns.md), [#06 `console log show`](commands/instance/06-openstack-console-log-show.md) |
| Ping works, SSH hangs after the banner<br>user report | MTU: overlay overhead not subtracted, large packets dropped | `ping -M do -s 1472` from the guest | [Large packets dropped (MTU)](../runbooks/networking/tunnel-mtu-mismatch-large-packets-dropped/) |

## Cinder, os-brick and block devices

| Message, and where it appears | What it usually means | First check | Read this |
|---|---|---|---|
| Volume `attaching` or `detaching` for minutes<br>`openstack volume show` | Cinder or the backend has not answered; the state is a record, not a fact about the disk | `openstack volume service list`, `openstack volume attachment list` (API ≥ 3.27; read its Volume ID column) | [Volume stuck attaching or detaching](../runbooks/volumes/volume-stuck-in-attaching-or-detaching/), [#12 `volume show`](commands/storage/12-openstack-volume-show.md) |
| Volume `error_attaching`<br>`openstack volume show` | The compute host could not connect: iSCSI login, multipath, Ceph keyring or capabilities | os-brick lines in nova-compute on that host | [Volume stuck attaching or detaching](../runbooks/volumes/volume-stuck-in-attaching-or-detaching/), [#13 block devices](commands/storage/13-os-brick-block-devices.md) |
| Volume `error_deleting`<br>`openstack volume list --status error_deleting` | The backend refused or timed out on the delete; the record and the backend object may both still exist | `sudo docker exec cinder_volume rbd --id cinder ls -l <pool>` / backend inventory, cinder-volume log | [Volume stuck deleting](../runbooks/volumes/volume-stuck-in-deleting-or-error-deleting/), [Ceph full OSD](cases/ceph-full-osd-crush-weights.md) |
| HTTP 409 on `volume attachment delete`<br>Cinder API (≥ 3.27) | A Nova instance still uses the attachment; detach from Nova's side, not Cinder's | `openstack server volume list <server>` | [#12 `volume show`](commands/storage/12-openstack-volume-show.md) |
| `failed faulty` on a path<br>`multipath -ll` | A path to the LUN is down on this host; every instance using the map is affected | `sudo docker exec iscsid iscsiadm -m session -P 3`, `sudo dmesg -T` | [#13 block devices](commands/storage/13-os-brick-block-devices.md) |
| `session recovery timed out`<br>`dmesg`, kernel log | An iSCSI session could not be recovered within `node.session.timeo.replacement_timeout`; I/O errors follow | `sudo docker exec iscsid iscsiadm -m session`, storage network | [#13 block devices](commands/storage/13-os-brick-block-devices.md), [#19 the host](commands/control-plane/19-compute-host-as-a-machine.md) |
| `Input/output error` on a guest disk, guest filesystem read-only<br>guest console log, QEMU log | The host lost the path or the backend refused the write; the guest saw it because `rerror=report` | `sudo docker exec nova_libvirt virsh domblkerror <instance>` on the host | [#13 block devices](commands/storage/13-os-brick-block-devices.md), [#05 QEMU log](commands/instance/05-virsh-dumpxml-qemu-log.md) |

## libvirt and QEMU

| Message, and where it appears | What it usually means | First check | Read this |
|---|---|---|---|
| `paused (I/O error)`<br>`virsh domstate --reason` | QEMU paused the guest on a failed write (`werror=enospc` default); the storage path is the cause, the guest is intact | `sudo docker exec nova_libvirt virsh domblkerror <instance>`, then `ceph -s` or the backend | [#04 `virsh domstate --reason`](commands/instance/04-virsh-list-domstate.md), [Ceph full OSD](cases/ceph-full-osd-crush-weights.md) |
| `paused (migrating)`<br>`virsh domstate --reason` | A live migration is in its final phase; not a fault unless it stays | `sudo docker exec nova_libvirt virsh domjobinfo <instance>`, `openstack server migration list` | [#04 `virsh domstate --reason`](commands/instance/04-virsh-list-domstate.md) |
| `shut off (destroyed)`<br>`virsh domstate --reason` | The domain was stopped by libvirt on request: Nova's stop, a sync decision, or an operator | `openstack server event list <server>`; libvirt log `shutting down, reason=` | [#04 `virsh domstate --reason`](commands/instance/04-virsh-list-domstate.md), [#05 QEMU log](commands/instance/05-virsh-dumpxml-qemu-log.md) |
| `shut off (crashed)`<br>`virsh domstate --reason` | QEMU died: a signal, an abort, an OOM kill on the host | QEMU log tail, `sudo dmesg -T \| grep -i 'killed process'` | [#05 QEMU log](commands/instance/05-virsh-dumpxml-qemu-log.md), [#19 the host](commands/control-plane/19-compute-host-as-a-machine.md) |
| `terminating on signal 15 from pid <pid> (/usr/sbin/libvirtd)`<br>QEMU log | A clean stop requested through libvirt; not a crash | who asked libvirt: Nova events, libvirt log | [#05 QEMU log](commands/instance/05-virsh-dumpxml-qemu-log.md) |
| `rbd: … No space left on device`<br>QEMU log | The Ceph cluster or pool refused the write (`OSD_FULL` / `POOL_FULL`) | `ceph -s`, `ceph osd df tree` | [#14 `ceph -s`](commands/storage/14-ceph-status.md), [Ceph full OSD](cases/ceph-full-osd-crush-weights.md) |
| Console `409 Conflict`<br>`openstack console url show`, `console log show` | The instance is not in a state where a console can be attached; information about the domain, not the guest | `sudo docker exec nova_libvirt virsh domstate --reason` | [#06 `console log show`](commands/instance/06-openstack-console-log-show.md) |

## Ceph

| Message, and where it appears | What it usually means | First check | Read this |
|---|---|---|---|
| `OSD_NEARFULL` / `OSD_BACKFILLFULL` / `OSD_FULL`<br>`ceph -s`, `ceph health detail` | One OSD crossed `nearfull_ratio` (0.85), `backfillfull_ratio` (0.90) or `full_ratio` (0.95); a cluster is full when its fullest OSD is | `ceph osd df tree` | [#14 `ceph -s`](commands/storage/14-ceph-status.md), [Ceph full OSD](cases/ceph-full-osd-crush-weights.md) |
| `POOL_FULL` / `pool '<pool>' is full (no space)`<br>`ceph health detail` | Writes to the pool refused; QEMU guests on it pause | `ceph df`, `ceph osd df tree` | [#14 `ceph -s`](commands/storage/14-ceph-status.md) |
| `OSD_DOWN`<br>`ceph -s` | OSDs down; after `mon_osd_down_out_interval` (600 s) they are marked out and recovery starts | `ceph osd tree`, the host (`#19`) | [#14 `ceph -s`](commands/storage/14-ceph-status.md) |
| `PG_AVAILABILITY` / `pgs inactive`<br>`ceph -s` | Some PGs cannot serve I/O; guests on them hang rather than error | `ceph pg dump_stuck` | [#14 `ceph -s`](commands/storage/14-ceph-status.md) |
| `SLOW_OPS`<br>`ceph -s` | Requests older than the threshold on some OSDs; latency in the guests before any error | `ceph health detail`, the named OSDs' hosts | [#14 `ceph -s`](commands/storage/14-ceph-status.md) |
| Watcher from a host that is "down"<br>`rbd status <pool>/<image>` | A client on that host still has the image open: the host is not dead | BMC power state | [Compute host failure: fence before you evacuate](../runbooks/recovery/compute-host-failure-fence-before-evacuate/), [Evacuation and fencing](cases/evacuation-fencing-shared-storage.md), [#13 block devices](commands/storage/13-os-brick-block-devices.md) |

## RabbitMQ and oslo.messaging

| Message, and where it appears | What it usually means | First check | Read this |
|---|---|---|---|
| `MessagingTimeout: Timed out waiting for a reply to message ID <id>`<br>any service log | An RPC call got no reply within `rpc_response_timeout` (60 s): the callee is down, disconnected, or on the other side of a partition | `sudo docker exec rabbitmq rabbitmqctl cluster_status` | [RabbitMQ partitioned or blocked](../runbooks/recovery/rabbitmq-partition-or-alarm-rpc-timeouts/), [#16 `rabbitmqctl cluster_status`](commands/control-plane/16-rabbitmq-cluster-status.md), [RabbitMQ partition](cases/rabbitmq-partition-api-stop.md) |
| `AMQP server on <host>:<port> is unreachable`<br>any service log | The service cannot connect to that node; it will try the next one in `transport_url` | `sudo docker exec rabbitmq rabbitmq-diagnostics check_running`, `check_port_connectivity` | [RabbitMQ partitioned or blocked](../runbooks/recovery/rabbitmq-partition-or-alarm-rpc-timeouts/) |
| `Mnesia(rabbit@<node>): ** ERROR ** mnesia_event got {inconsistent_database, running_partitioned_network, …}`<br>RabbitMQ log (Mnesia era) | The cluster has partitioned; with `cluster_partition_handling = ignore` it will not heal by itself | `sudo docker exec rabbitmq rabbitmqctl cluster_status` → `partitions` | [RabbitMQ partition](cases/rabbitmq-partition-api-stop.md), [#16](commands/control-plane/16-rabbitmq-cluster-status.md) |
| `node rabbit@<node> down: net_tick_timeout`<br>RabbitMQ log | A peer stopped answering the Erlang distribution ticks: network, or a node too busy to answer | `sudo docker exec rabbitmq rabbitmq-diagnostics check_running` on the peer, the network between nodes | [#16 `rabbitmqctl cluster_status`](commands/control-plane/16-rabbitmq-cluster-status.md) |
| Queues with messages and no consumers<br>`rabbitmqctl list_queues name messages consumers` | Whoever should consume is gone or connected to another partition | which service owns the queue; its `compute service list` / `agent list` state | [RabbitMQ partitioned or blocked](../runbooks/recovery/rabbitmq-partition-or-alarm-rpc-timeouts/), [#16](commands/control-plane/16-rabbitmq-cluster-status.md) |

## MariaDB and Galera

| Message, and where it appears | What it usually means | First check | Read this |
|---|---|---|---|
| `WSREP has not yet prepared node for application use`<br>API 500, service log | The node is not `Synced` (joining, donor, or non-Primary) and refuses queries; the load balancer sent traffic to it | `SHOW STATUS LIKE 'wsrep_local_state_comment'` on every node | [Galera lost quorum](../runbooks/recovery/galera-cluster-lost-quorum-database-unavailable/), [#17 `wsrep_%`](commands/control-plane/17-galera-wsrep-status.md) |
| `wsrep_cluster_status non-Primary`<br>`SHOW STATUS` | The node lost quorum; it refuses writes until it rejoins a Primary component | `wsrep_cluster_size` and `wsrep_cluster_state_uuid` on every node | [#17 `wsrep_%`](commands/control-plane/17-galera-wsrep-status.md) |
| `Deadlock found when trying to get lock; try restarting transaction` (error 1213)<br>service log | Certification conflict: the same rows written on several nodes, or a write sent to a non-Primary node; not a classic deadlock | `wsrep_local_cert_failures`, `wsrep_local_bf_aborts`, the load balancer's write target | [#17 `wsrep_%`](commands/control-plane/17-galera-wsrep-status.md) |
| `(pymysql.err.OperationalError) … Lost connection to MySQL server during query`<br>service log | The connection was cut mid-query: node restart, flow-control pause, load-balancer timeout | `wsrep_flow_control_paused`, HAProxy backend status | [MariaDB and Galera logs](../runbooks/logs/reading-mariadb-galera-logs/) |
| `safe_to_bootstrap: 0` on every node after an outage<br>`grastate.dat` | No node is known to be the most advanced; bootstrapping without `--wsrep-recover` risks discarding transactions | `/var/lib/docker/volumes/mariadb/_data/grastate.dat` on each node; then `kolla-ansible mariadb-recovery`, which compares the sequence numbers: read the runbook first | [Galera lost quorum](../runbooks/recovery/galera-cluster-lost-quorum-database-unavailable/), [RabbitMQ partition](cases/rabbitmq-partition-api-stop.md) |

## Keystone

| Message, and where it appears | What it usually means | First check | Read this |
|---|---|---|---|
| `The request you have made requires authentication. (HTTP 401)`<br>any client, service-to-service | Token invalid or not validatable: Fernet keys out of sync, clock skew, memcached | `openstack token issue`, Fernet key checksums per node, `chronyc tracking` | [401 for tokens that should be valid](../runbooks/recovery/keystone-401-for-every-request-fernet-keys-or-clock/) |
| `Policy doesn't allow <rule> to be performed. (HTTP 403)`<br>any client | The token is valid; the policy rejects the action, often after an upgrade | the service's `policy.yaml` and the release notes for the policy defaults | [Keystone and authentication logs](../runbooks/logs/reading-keystone-and-auth-logs/) |

## The host

| Message, and where it appears | What it usually means | First check | Read this |
|---|---|---|---|
| `Out of memory: Killed process <pid> (qemu-kvm)`<br>`dmesg -T`, kernel log | The host OOM killer stopped a guest; overcommit or a host process leak | `free -m`, `openstack hypervisor show`, the instance's `sudo docker exec nova_libvirt virsh domstate --reason` (`crashed`) | [Instance killed by the host OOM killer](../runbooks/lifecycle/instance-shut-off-by-host-oom-killer/), [#19 the host](commands/control-plane/19-compute-host-as-a-machine.md) |
| `rx_missed_errors` / `rx_crc_errors` increasing<br>`ethtool -S <iface>` | The NIC drops frames (ring full) or the link is bad; intermittent loss for every instance on the host | `ip -s link`, `ethtool <iface>` | [Kernel messages on computes](../runbooks/logs/kernel-messages-on-computes/), [#19 the host](commands/control-plane/19-compute-host-as-a-machine.md) |
| Units in `failed` state<br>`systemctl --failed` | A host service did not start or died; if it is `kolla-nova_compute-container`, `kolla-neutron_*`, `kolla-openvswitch_*` or `kolla-nova_libvirt-container`, the OpenStack symptom follows | `sudo journalctl -u <unit> -b`, then the log under `/var/log/kolla/` | [#19 the host](commands/control-plane/19-compute-host-as-a-machine.md) |
| Steal time (`st`) on a pinned instance<br>guest `top`, `/proc/stat` | Something that is not the guest's vCPU runs on its dedicated CPU: host threads, interrupts, the emulator thread | `sudo docker exec nova_libvirt virsh emulatorpin`, `ps -eLo psr,comm` on the host | [CPU steal on pinned instances](../runbooks/migration/cpu-steal-on-pinned-instances/), [CPU pinning and steal time](cases/cpu-pinning-steal-time-live-migration.md) |

## A message is missing?

[Tell us](https://github.com/OzarLand/ozarland-academy/issues/new?template=documentation-proposal.yml): the exact message, where
you saw it, and the page that explains it. One row per message, quoted as it appears.
