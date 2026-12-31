---
title: Database operations
description: "Back up, restore and recover MariaDB with kolla-ansible @release@: enable the backup, check it, and restart a cluster that is down."
tags: [mariadb, galera, backup, recovery]
impact: [recovery, critical]
quiz:
  - q: "When do you use <code>@recovery@</code>?"
    options: ["When one node is late", "Only when no node of the cluster works any more", "Before each upgrade"]
    answer: 1
    explain: "It stops all the nodes and starts a new cluster from one of them."
    see: "recover-a-cluster-that-is-completely-down"
  - q: "The backup command ended without an error. Is the backup there?"
    options: ["Yes, always", "Look in the volume: without <code>enable_mariabackup</code> the command does nothing", "Yes, if Galera is synchronised"]
    answer: 1
    explain: "The option is off by default, and the command says nothing about it."
    see: "back-up"
---

# Database operations

## Back up

**Once**, enable the backup. It is off by default:

```yaml
# /etc/kolla/globals.yml
enable_mariabackup: "yes"
```

```bash
kolla-ansible reconfigure -i multinode -t mariadb      # restarts MariaDB, node by node
```

**Each time:**

```bash
kolla-ansible @backup@ -i multinode                  # full
kolla-ansible @backup@ -i multinode --incremental    # changes since the last full one
```

The database stays available. The files are in the Docker volume `mariadb_backup` of the first database host:

```bash
ls -lhR /var/lib/docker/volumes/mariadb_backup/_data
```

> [!WARNING]
> - Without `enable_mariabackup`, the command ends **without an error and without a backup**. Always look at the file.
> - The backup is on the same machine as the database. **Copy it somewhere else**, with `/etc/kolla/passwords.yml`.
> - Kolla-Ansible does not plan backups: put the command in `cron`, and watch the age of the last file.

<!-- if: 2025.1 -->
After an upgrade to 2025.1, make a full backup before the first incremental one: the names of the files changed.
<!-- end -->

## Restore

There is no command: it is done by hand, and the whole cloud is stopped meanwhile. Follow the
[procedure of Kolla-Ansible](https://docs.openstack.org/kolla-ansible/@release@/admin/mariadb-backup-and-restore.html).
In short: prepare the backup in a temporary container on the first node, stop MariaDB on all the nodes, replace the data
of the first one, then start the cluster from it:

```bash
kolla-ansible @recovery@ -i multinode -e mariadb_recover_inventory_name=control01
```

Do it once on a test platform. A backup that was never restored is only a hope.

## One node is down

Do **not** use the recovery. The two other nodes work, and the third one catches up when it starts:

```bash
<!-- if: 2023.1+ -->
systemctl start kolla-mariadb-container    # on the failed node
<!-- else -->
docker start mariadb                       # on the failed node
<!-- end -->
tail -f /var/log/kolla/mariadb/mariadb.log
docker exec mariadb @mysql@ -u root -p -e "SHOW STATUS LIKE 'wsrep_local_state_comment'"    # Synced
```

If it cannot join, look at the free space and at the network between the nodes before anything else.

## Recover a cluster that is completely down

For example after a power cut: all the containers are stopped or restart in a loop, and no node answers.

> [!CAUTION]
> `@recovery@` **stops MariaDB on all the nodes**, even those that work, and starts again from a single one. Used on a
> cluster that still answers, it causes the outage it should repair.

1. Check on **each** node that no one works: `SHOW STATUS LIKE 'wsrep_cluster_status'` gives no `Primary`.
2. Keep a copy of the data: `cp -a /var/lib/docker/volumes/mariadb/_data /root/mariadb-save` on each node, containers
   stopped.
3. Run the recovery. It looks for the node with the most recent data and starts from it:

   ```bash
   kolla-ansible @recovery@ -i multinode
   ```

4. Check that the size of the cluster is right and that each node is `Synced`.
5. Look at the services: those that lost the database for a long time may need a restart.

If you know which node is the most recent, name it: `-e mariadb_recover_inventory_name=control02`. Be sure: the data of
the others is replaced by its own.

## Change a MariaDB option

Write it in `/etc/kolla/config/galera.cnf`, then `kolla-ansible reconfigure -i multinode -t mariadb`. The nodes restart
one by one. Do not start before the cluster has all its nodes.
