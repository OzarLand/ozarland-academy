---
title: Add a compute node
description: "Add a compute to a running cloud with kolla-ansible victoria: prepare, deploy with --limit, check, and remove a compute."
tags: [compute, bootstrap-servers, limit, nova-compute]
impact: [pulls-images, recreates-containers]
quiz:
  - q: "Why use <code>--limit</code> with <code>bootstrap-servers</code>?"
    options: ["To go faster only", "Without it, Docker can restart on the hosts in service", "It is mandatory"]
    answer: 1
    explain: "<code>bootstrap-servers</code> configures Docker. On a host in service a change restarts it, with all its containers."
    see: "2-prepare-and-deploy"
---
<!-- Written by tools/site/day2_render.py: change src/day2/operations/add-a-compute-node.md, not this file. -->

# Add a compute node

The existing computes are not restarted. Allow about an hour for the first one.

## 1. Before

- [ ] Same system, same network interfaces (or their names in the inventory), same time source as the other computes.
- [ ] The deploy host can connect to it with its SSH key.
- [ ] The CPU model is compatible with the other computes, if you want live migration.
- [ ] For Ceph or iSCSI: the host reaches the storage network.
- [ ] The cloud is healthy: the run needs MariaDB, RabbitMQ, Keystone and the Nova API.

Add the host at the **end** of the group `compute` in the inventory.

## 2. Prepare and deploy

```bash
kolla-ansible bootstrap-servers -i multinode --limit compute04
kolla-ansible prechecks         -i multinode --limit compute04
kolla-ansible pull              -i multinode --limit compute04
kolla-ansible deploy            -i multinode --limit compute04
```

> [!WARNING]
> Never forget `--limit` with `bootstrap-servers`: on hosts in service it can restart Docker, so all their containers.

The run also works a little on the first controller (database, discovery of the compute). Nothing restarts there.

## 3. Check

```bash
openstack compute service list --host compute04          # nova-compute, up
openstack network agent list --host compute04            # its agent, alive
openstack resource provider list --name compute04        # known by Placement
openstack server create --image cirros --flavor m1.tiny --network demo-net \
  --availability-zone nova:compute04 test-compute04      # as administrator
```

Check that the instance has an address, answers to `ping`, and can attach a volume. Then try a live migration to this
host and back.

If the compute is `up` but receives no instance:

```bash
docker exec nova_conductor nova-manage cell_v2 discover_hosts --verbose
```

## 4. The names of the hosts

`bootstrap-servers --limit compute04` writes `/etc/hosts` on the **new** host only. The others do not know its name. It
matters for live migration with TLS, which uses names: add the line on the other computes with your usual tool,
or make sure that your DNS answers.

## Remove a compute

```bash
# No new instance on it
openstack compute service set --disable --disable-reason "removed" compute04 nova-compute
# Move the instances, one by one or with a loop
openstack server list --all-projects --host compute04
openstack server migrate --live-migration <server>
```

When the list is empty:

```bash
kolla-ansible stop -i multinode --yes-i-really-really-mean-it --limit compute04
# Then delete its services (ID in the lists)
openstack compute service delete <id>
openstack network agent delete <id>
```

Remove the host from the inventory last.

> [!CAUTION]
> Delete the compute service only when **no instance** is left on the host. Placement would keep wrong data.
