---
title: "Open questions"
description: "What the lab campaigns observed but could not explain, defaults that need a decision, what was not tested, and what drills have settled."
tags: [open-questions, lab, not-tested, defaults]
---

# Open questions

What the campaigns of 2026-11-12 (OpenStack administration, OKD
administration, restore and scale-out drills, node maintenance) and the
drills of 2026-11-13 (three compute nodes, etcd restore) observed without
being able to explain, and what they could not test. Each question has a number, Q1 to Q52, that the other pages cite; the lab dates are those of the campaigns [LAB: 2026-11-12] [LAB: 2026-11-13].

> [!NOTE]
> **Key answers**
>
> - Four lists: what was seen and not explained, defaults that deserve a decision, what was not tested, and what
>   has been settled since (kept here for the pointer to the evidence and for what remains open).
> - Each item says what is known, so that the next person starts from facts.
> - Settled by a drill since the first campaigns: host discovery, live migration between nodes, gateway failover
>   with three chassis, database restore, MachineConfig roll, etcd restore.

## Observed but not explained

- **Q1. Stale hash in the NodeSet status.** After the ConfigMap
  `nova-extra-config` was deleted and a new deployment had run,
  `.status.configMapHashes` of the NodeSet still listed it. Whether
  anything ever cleans it is unknown.
- **Q2. Notification queues without consumer.** `notifications.info` and
  `barbican_notifications.info` hold messages that nothing reads (270
  ready messages in the morning, 282 at 12:44 UTC, 141 in each queue:
  about two messages per hour on an idle lab). What emits them at that
  rate and the right fix (disable notifications in Keystone, or deploy a
  consumer) are open.
- **Q3. Queues left by replaced pods.** Each replaced Neutron pod leaves
  three empty quorum queues named after the old pod, with no expiry and
  no policy. The supported way to remove them (or to make Neutron use
  stable queue names) is not known.
- **Q4. Router address black-holed after a planned gateway move.** With the
  chassis address mapping the data plane deployment sets on every node
  (`ovn-chassis-mac-mappings`), the new gateway node announces the
  router address with the chassis address as Ethernet source, the lab
  network keeps delivering to the previous node, and source NAT is cut
  for minutes. Removing the mapping on the gateway node repairs it at
  once. See
  [why the router address stops answering](../reference/knowledge-base/dataplane-scale-out-and-migration.md#why-does-the-router-address-stop-answering-after-a-planned-gateway-move).
  Not established: whether the mapping can be left out through the
  NodeSet variables, what removing it costs (it exists for distributed
  routing on VLAN networks, the lab uses a flat one), and whether a
  network that filters source addresses behaves the same.
- **Q5. Gateway moved without a lost ping during the first scale-in.** On
  2026-11-12 the router address did not lose a ping when the gateway
  left a node whose agents were deleted, although the mapping was in
  place. The stopped node kept its flows and most likely kept answering;
  not verified.
- **Q6. Certificates of a removed node.** The `Certificate` objects and
  Secrets of the node removed from the NodeSet were still present after
  the next deployment; they were deleted by hand. Whether the operator
  ever removes them is unknown.
- **Q7. `server migrate --live-migration --wait` reports "Complete"** for a
  migration that failed; not checked against a newer client.
- **Q8. Image files without a record in the Glance store**: three files of
  194 kB, older than the restore drills, match no active image. Probably
  left by images deleted while the file could not be removed, or by a
  test; not traced.
- **Q9. An instance that comes back after a cell restore stays `ACTIVE`**:
  no domain exists on the compute node, yet the periodic power-state
  synchronisation did not change its state in five minutes.
- **Q10. `restore_galera` exits with 0 after a failed file**, and its cleanup
  trap contains a malformed variable reference; whether this is fixed
  upstream after 18-stable was not checked.
- **Q11. OVN controller and metadata agent stay disconnected for up to 15
  minutes after a restart of the OKD node.** Both fail to open
  `ssl:ovsdbserver-sb.openstack.svc:6642` (`connect: Address family
  not supported by protocol` every 8 seconds for the controller) and
  keep failing after `getent hosts` on the same node resolves the name
  again. On 2026-11-14 they were left alone and reconnected by
  themselves 15 and 16 minutes after their start, more than nine
  minutes after the DNS service and the database were back; the
  earlier "never reconnect" rested on observations cut short by a
  manual restart after 8 to 15 minutes
  ([tally](../operations/okd-node-maintenance.md#4-explanation-what-recovers-by-itself-and-in-which-order)).
  Established by reading the code on 2026-11-14: the error text only
  means "the name did not resolve", and the OVS library asks its
  resolver library again at every attempt. **Established on
  2026-11-14** with three provoked six-minute DNS outages and a
  capture on the compute node: the resolver library (libunbound)
  marks the only nameserver as down and does not ask it again for 900
  seconds (`infra-host-ttl`), counted from the first failed query,
  which the negative-TTL file shipped for the agents does not change.
  A long-running agent that loses its connection during the outage
  therefore waits the full 15 minutes (904 s measured). With
  `infra-keep-probing: yes` or `infra-host-ttl: 60` added to the
  Unbound file of both agents on the node, the same outage ended with
  a reconnection within a minute; both settings were then removed.
  Still open: the side effects of each setting (the controller of
  OVN 24.03 blocks its main loop for minutes while it resolves),
  several nameservers, other outage lengths, and setting it through
  the NodeSet variables.
- **Q12. The node shutdown takes 2 min 30 with a silent gap of 84 seconds**,
  and the journal of the previous boot shows `kubepods-burstable.slice:
  A process of this unit has been killed by the OOM killer` near the
  end. Which scope holds the shutdown and why the OOM killer runs then
  was not traced.
- **Q13. The machine config controller waits about 2 min 30 for its leader
  lease** after each reboot although it is the only candidate; the
  lease is not released at shutdown. Harmless, but it delays the
  `Updated` status of the pool by more than a minute.
- **Q14. The kube-apiserver rolled a new static pod revision a few minutes
  after each reboot** (`configmap/kubelet-serving-ca has changed`),
  closing the API for some seconds. Whether this is tied to the reboot
  or to the certificate rotation of the first day was not established.

## Defaults that deserve a decision

- **Q15. No requests or limits on OpenStack pods** (all `BestEffort` except
  RabbitMQ). The `resources` field works (tried on Placement), but which
  values to set for each service on a single node is undecided.
- **Q16. memcached memory limit** of about 9.9 GB with no pod limit on a node
  of 31 GB.
- **Q17. Debug logging by default** in Nova and Placement, and DEBUG in the
  OVN metadata agent on the compute node. Turning it off works per
  service on the control plane (tried on the Nova API); whether to do it
  everywhere, and how on the data plane, is undecided.
- **Q18. Slow query log off and 128 MB InnoDB buffer pool** in Galera. The way
  to change them through the Galera resource was not tried.
- **Q19. 512 MB of reserved host memory** on a compute node whose own
  processes use about 1.5 GB.
- **Q20. Local volumes do not enforce their size**: every claim reports the
  usage of the whole node filesystem, and the platform's volume alerts
  only cover the `openshift-*`, `kube-*` and `default` namespaces. One
  full claim fills the disk that etcd uses; which alert to add for
  `/var` is undecided.
- **Q21. System reservation of 1 GiB** for kubelet while the host services
  (`system.slice`) used 3.9 to 4.4 GiB on 2026-11-12 (page cache
  included; 9.9 GiB ten minutes after the boot of 2026-11-14, of which
  1.5 GiB cannot be reclaimed): the scheduler believes it has about
  3 GiB more than it has. The value to set (a MachineConfig-level change, one
  reboot) is undecided.
- **Q22. Memory requests far from real use**: the 22 operator pods request
  6 GiB and use 1.4, RabbitMQ requests 4 GiB and uses 0.3, while Galera
  requests nothing and is first in line for the OOM killer. Which
  operators can be switched off with `operatorOverrides` on this
  topology, and which requests to give Galera, are open.
- **Q23. No PodDisruptionBudget, ResourceQuota, LimitRange or NetworkPolicy**
  in the `openstack` namespace. Harmless with one node and one tenant of
  the cluster; to be decided before a multi-node or shared cluster.
  Whether the operators create budgets by themselves for Galera and
  RabbitMQ with several replicas could not be checked on this
  single-replica lab.
- **Q24. Monitoring is not durable and nobody is told**: Prometheus keeps 15
  days in an `emptyDir` (lost with the pod), Alertmanager has no
  receiver, and no OpenStack target is scraped.
- **Q25. Read-only users can read Route TLS private keys** (`view` on Routes
  includes `spec.tls.key`), and no aggregated role exists for the
  OpenStack resource types (one was written and removed in the access
  file). Whether to ship such a role with the lab is undecided.
- **Q26. Audit log retention of about 10 hours** (2.3 GiB): too short to
  answer "who changed this yesterday". Forwarding or a larger size is
  undecided.
- **Q27. Node time follows the bastion and four public pool servers**; a
  production platform would list internal sources only.
- **Q28. `shutdownGracePeriod` is 0** on the node: pods are not stopped in
  order at node shutdown. Measured on two planned reboots
  ([entry](../reference/knowledge-base/okd-node-maintenance.md#how-do-i-apply-a-machineconfig-on-the-single-node-and-what-happens-step-by-step)):
  RabbitMQ is killed in the first second, the shutdown still takes
  2 min 30 because systemd waits for container scopes, and Galera and
  RabbitMQ recovered alone both times. Whether to set a grace period
  (a `KubeletConfig`, one reboot) to make the stop ordered and shorter
  is undecided.
- **Q29. Nothing restarts the OVN agents of the compute nodes** after a
  restart of the OKD node, and nothing alerts on it. A habit (restart
  both services after any node restart) is documented; a systemd
  watchdog or a health check that restarts the container is undecided.
- **Q30. Data plane Jobs have no time-to-live** and each deployment object
  keeps its Jobs for ever; a retention habit (keep the last successful
  one per node set) is suggested, not enforced.
- **Q31. The community catalog is still enabled** and polled every four
  hours although nothing is installed from it.

## Not tested

- **Q32. Token validation across a Fernet rotation.** The rotation itself
  was observed on 2026-11-12 at 21:01 UTC (see the
  [entry](../reference/knowledge-base/openstack-service-administration.md#how-do-i-watch-a-fernet-rotation-and-check-that-issued-tokens-survive-it)),
  but the watcher that validated two tokens every 2 minutes had stopped
  11 minutes earlier. The previous primary key is kept as a secondary
  key, so tokens are expected to survive; it was not measured. The
  resource has no supported manual trigger.
- **Q33. `soft-anti-affinity` server groups** and **unshelve when the node is
  full**: mentioned in the entries, not provoked.
- **Q34. Volumes**: no Cinder on the lab; boot from volume, attach and volume
  snapshots are not covered.
- **Q35. Outbound Internet access from instances**: not available on the lab;
  SNAT was verified up to the control-plane gateway only.
- **Q36. Manual restore from a `mysqldump --all-databases` file**: imported
  on a scratch server only, never into a live instance.
- **Q37. Purge or deletion of RabbitMQ queues**: not executed.
- **Q38. Telemetry operator and user-workload monitoring**: resource types are
  present, nothing is deployed; the memory cost on a single node is
  unknown. Which of the two should scrape the RabbitMQ and OVN exporters
  is open.
- **Q39. A real node drain**: never executed (a drain of the only node is an
  outage); evaluated with a server-side dry run
  ([entry](../reference/knowledge-base/okd-node-maintenance.md#what-would-a-drain-really-evict-here-and-which-poddisruptionbudgets-exist)).
- **Q40. The whereabouts reconciler**: no CronJob or controller cleaning
  leaked addresses was found; a leak was cleaned by hand. Whether the
  node-level reconciler ever runs here was not observed.
- **Q41. An InstallPlan for a newer operator bundle**: the catalog is now
  pinned by digest, so no upgrade proposal was seen; approving one is
  covered by the lifecycle guide, not replayed here.
- **Q42. A real out-of-memory situation on the node** (node-level, not one
  container limit): the kill order is deduced from `oom_score_adj`, not
  provoked.
- **Q43. Other files in `defaultConfigOverwrite`**: only `policy.yaml` was
  tried, on Placement.
- **Q44. Setting quotas of block storage, load balancers or DNS**: services
  not deployed.

## Settled, with what remains open

These items were open after the first campaigns and have an answer now.
Each one points to the entry that holds the evidence and says what is
still unknown.

- **Q45. Catalog endpoint repair delay — mostly settled.** A deleted Keystone
  endpoint was not recreated until the `KeystoneEndpoint` resource was
  touched. The second campaign read the operator logs over 11 hours:
  operators reconcile on events only, four of them logged nothing at all
  after their start, and the hourly `KeystoneAPI` reconcile is triggered
  by the `keystone-cron` Job, not by a timer (see
  [when operators reconcile](../reference/knowledge-base/okd-olm-and-operators.md#how-do-i-read-an-operators-logs-and-when-do-operators-actually-reconcile)).
  A restart of the operator is a full pass. What remains open: whether a
  resynchronisation longer than 11 hours exists.
- **Q46. Host discovery: settled.** The operator did not run discovery after
  a deployment that added a node; the mapping comes from the
  `discover_hosts` call at the end of the lab script. See
  [who maps a new compute node](../reference/knowledge-base/dataplane-scale-out-and-migration.md#who-maps-a-new-compute-node-to-the-cell).
  What remains open: which change of the NodeSet or of Nova makes the
  operator create its own discovery Job again.
- **Q47. Hypervisor hostname versus service host: settled.** The difference
  breaks live migration without shared storage, because the disk copy
  targets the node's own host name; fixed with
  `live_migration_inbound_addr`. See
  [why live migration failed](../reference/knowledge-base/dataplane-scale-out-and-migration.md#why-does-live-migration-fail-with-address-resolution-failed).
  What remains open: deploying nodes whose operating-system host name is
  already the control-plane FQDN, which would remove the difference, was
  not tried.
- **Q48. Live migration, evacuation, resize to another host**: executed on
  2026-11-12 with a temporary second node, see
  [Data plane scale-out, migration and scale-in](../reference/knowledge-base/dataplane-scale-out-and-migration.md).
  Not covered: live migration under memory pressure (auto-converge,
  post-copy), instances with several disks or a config drive, a node
  lost without a clean shutdown, a larger disk than 1 GB.
- **Q49. Gateway failover**: settled on 2026-11-13. With two chassis the
  survivor does not take over; with three the next priority took over
  in 3.3 s and the returning node preempted (15.8 s). Done with the
  chassis address mapping removed; the failover with the mapping in
  place was not measured. Not tested: a node lost without a clean
  power-off of its virtual machine, several routers, traffic of a real
  workload.
- **Q50. Database restore under real conditions**: the restore was executed
  on both instances
  ([drills](../reference/knowledge-base/backup-and-restore-drills.md)), but on an idle lab with one
  Galera replica. Not known: the effect of API writes arriving during the
  restore (the services stay connected), the behaviour with three
  replicas, a restore after a database password rotation (the grants
  file brings old passwords back), and whether new ports become ACTIVE
  after a restore that follows a replacement of the Neutron pod.
- **Q51. MachineConfig roll**: executed twice on 2026-11-12 (apply and
  removal of one file), see
  [OKD node maintenance](../reference/knowledge-base/okd-node-maintenance.md). Not covered: a
  change of kernel arguments or of the kubelet configuration
  (`KubeletConfig`), a change that the node disruption policies apply
  without reboot, a roll that fails half-way (pool `Degraded`), a
  restart of kubelet or CRI-O alone, and an unclean stop of the node.
- **Q52. etcd restore**: executed once on a snapshot one minute old
  ([entry](../reference/knowledge-base/backup-and-restore-drills.md#how-do-i-restore-etcd-on-the-single-node-and-what-really-happens)).
  Open: why kubelet needs five minutes to take the restore pod after the
  script ends (repeated timeouts deleting the mirror pod), whether the
  etcd operator would have replaced the restore pod by itself with more
  patience (it was given six minutes after etcd served again), the
  `ETCD_ETCDCTL_RESTORE` mode, and a restore across real changes (old
  snapshot, rotated certificates or passwords, added node).

## How to close a question

Run the experiment on the lab, add or correct the entry in the topic
file with the observed output and its date, then remove the item here in
the same commit. If part of the question stays open, move the item to
the "settled" list with a link to the entry and the remaining unknowns.

## Related

- [Known bugs and limitations](known-bugs-and-limitations.md) — what the sources explain
- [What is not known](what-is-not-known.md) — every [NOT AVAILABLE] of the study, by topic
- [Knowledge base](../reference/knowledge-base/index.md) — the lab records behind each question
