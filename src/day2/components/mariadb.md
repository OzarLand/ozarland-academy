---
title: MariaDB
description: "Operate MariaDB and Galera with Kolla-Ansible @release@: health of the cluster, restarts, a node that is late, a full disk."
tags: [mariadb, galera, proxysql, database]
---

# MariaDB

MariaDB holds the state of the whole cloud. The nodes copy each other with Galera. The cluster needs **more than half**
of its nodes: with three controllers, it survives the loss of one.

| | |
|---|---|
| Tag | `mariadb` |
| Hosts | Controllers |
| Containers | `mariadb`<!-- if: ..2025.1 -->, `mariadb_clustercheck`<!-- if: 2024.2..2025.1 --> without ProxySQL<!-- end --> (tells HAProxy if the node is healthy)<!-- end --> |
| Overrides | `/etc/kolla/config/galera.cnf` |
| Logs | `/var/log/kolla/mariadb/mariadb.log` |
| Data | Docker volume `mariadb` |

The services reach the database through the internal VIP, on port 3306.
<!-- if: ..zed -->
HAProxy sends all the requests to one node; the others wait.
<!-- elif: 2023.1..2024.1 -->
HAProxy sends all the requests to one node; the others wait. ProxySQL can replace it (`enable_proxysql`).
<!-- else -->
ProxySQL receives them and writes to one node; the others wait.
<!-- end -->

## Is the cluster healthy?

```bash
docker exec mariadb @mysql@ -u root -p -e "SHOW STATUS WHERE Variable_name IN
  ('wsrep_cluster_size','wsrep_cluster_status','wsrep_local_state_comment','wsrep_ready')"
```

| Value | Expected |
|---|---|
| `wsrep_cluster_size` | The number of controllers |
| `wsrep_cluster_status` | `Primary` |
| `wsrep_local_state_comment` | `Synced` |
| `wsrep_ready` | `ON` |

The password is `database_password` in `passwords.yml`. Ask **each** node: a node can be alone and believe that all is
well.

## Restarts

<!-- if: ..zed -->
A change restarts the nodes one after the other. The services see short errors.
<!-- else -->
A change restarts the nodes one after the other, whatever the size of the batch. The services see short errors.
<!-- end -->

- Start only with all the nodes `Synced`: with one node already down, the restart of a second one stops the database.
- Never restart two nodes by hand at the same time.

## Faults

| What you see | What to do |
|---|---|
| One node is not `Synced` | Leave it time: it copies the data. Watch `mariadb.log` and the disk |
| One node restarts in a loop | Read the log. Often the disk is full, or the node cannot reach the others on ports 4567, 4568 and 4444 |
| `non-Primary` on all the nodes | The nodes no longer see each other. **Repair the network first**: they often join again alone |
| All the containers are stopped | [Recover the cluster](../operations/database-operations.md#recover-a-cluster-that-is-completely-down) |
| `Too many connections` | Look at who connects: `SHOW PROCESSLIST`. Often a service that restarts in a loop |
| The disk is full | Look at the size of the tables: deleted instances and old tokens grow for years |

## Clean the old lines

Deleted instances stay in the database of Nova. Once a month, on one controller, outside busy hours:

```bash
docker exec nova_conductor nova-manage db archive_deleted_rows --all-cells --until-complete --before "2026-01-01"
```

Make a [backup](../operations/database-operations.md#back-up) before. Cinder and Glance have similar
commands (`cinder-manage db purge`, `glance-manage db purge`).
