---
title: Pre-execution checklist
description: "What to check before every kolla-ansible run in production: health of the cloud, scope of the run, way back and stop conditions."
tags: [checklist, genconfig, limit, rabbitmq, mariadb]
impact: [read-only]
quiz:
  - q: "A Galera node has been out of the cluster since this morning. Do you start the planned change of Nova?"
    options: ["Yes, Nova is not MariaDB", "No: repair first, then change", "Yes, but faster"]
    answer: 1
    explain: "A second failure during the run would stop the database. Start only from a healthy cloud."
    see: "1-is-the-cloud-healthy"
  - q: "What gives you a way back after a configuration change?"
    options: ["<code>/etc/kolla/config</code>, <code>globals.yml</code> and the inventory in Git", "The logs", "A second run of the same command"]
    answer: 0
    explain: "Going back means putting the previous files back and running the same command again."
    see: "3-can-you-go-back"
---

# Pre-execution checklist

Ten minutes before every production run.

## 1. Is the cloud healthy?

Repair first, change afterwards.

```bash
# Containers that are stopped, restarting or unhealthy, on all hosts
ansible -i multinode baremetal -b -m shell -a \
  "docker ps -a -f status=exited -f status=restarting; docker ps -f health=unhealthy"

# Galera: cluster size, and state Synced
docker exec mariadb @mysql@ -u root -p -e "SHOW STATUS WHERE Variable_name IN ('wsrep_cluster_size','wsrep_local_state_comment')"

# RabbitMQ: all nodes running, no partition, no alarm
docker exec rabbitmq rabbitmqctl cluster_status

# OpenStack services
openstack compute service list
openstack network agent list
openstack volume service list
```

## 2. Do you know what will change?

- [ ] The files were written with `genconfig` and compared with the old ones.
- [ ] You know which containers will restart, and on which hosts. See [Predict a run](predict-a-run.md).
- [ ] The command has `-t` and, when it makes sense, `--limit`.
- [ ] On computes and network nodes, the run is [split in batches](controlled-batches.md).

## 3. Can you go back?

- [ ] `globals.yml`, `passwords.yml` (encrypted), `/etc/kolla/config/` and the inventory are in Git, and committed.
- [ ] The current images are still on the hosts: do not run `prune-images` before the change is accepted.
- [ ] A recent database backup exists **and you have seen the file**. See [Database operations](database-operations.md).

Putting a file back and running `reconfigure` undoes a configuration change. It does not undo an upgrade: a database
schema does not go back.

## 4. Is it the right moment?

- [ ] No live migration, resize, image upload or volume migration is running on the hosts.
- [ ] Nobody else is running Kolla-Ansible on this cloud.
- [ ] Users are warned if an API will be cut.
- [ ] You run it in `tmux` or `screen`, with the output kept in a file.

```bash
openstack server list --all-projects --status MIGRATING
openstack server list --all-projects --status RESIZE
kolla-ansible reconfigure -i multinode -t glance 2>&1 | tee ~/run-$(date +%F-%H%M).log
```

## 5. When do you stop?

Decide it before you start. Stop the run and look when:

- a host fails on the first batch;
- a container restarts in a loop, or stays `unhealthy` for more than a few minutes;
- an agent or a compute of the batch does not come back.

<!-- if: 2024.1+ -->
To make the run stop by itself, add `-e kolla_max_fail_percentage=0`. Without it, a failed host is put aside and the
run goes on with the others.
<!-- else -->
A host that fails is put aside by Ansible and the run goes on with the others. Read the output during the run, not
only at the end.
<!-- end -->

## Next

- [Predict a run](predict-a-run.md)
- [Dangerous operations](../risk/index.md)
