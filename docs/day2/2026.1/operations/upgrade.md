---
title: Upgrade to 2026.1
description: "Upgrade an OpenStack cloud to 2026.1 with Kolla-Ansible: preparation, what changes in this release, order of the steps, checks."
tags: [upgrade, images, prechecks, rabbitmq]
impact: [pulls-images, recreates-containers, maintenance-window, critical]
quiz:
  - q: "Why do you not rely on putting the old images back if the upgrade fails?"
    options: ["The registry deletes them", "The databases have been migrated: the old services may not read them", "It is forbidden"]
    answer: 1
    explain: "A real way back is a backup of the database taken just before, with the old images and the old configuration."
    see: "there-is-no-simple-way-back"
  - q: "After a complete <code>pull</code>, somebody runs <code>deploy</code> instead of <code>upgrade</code>. What happens?"
    options: ["The same thing", "All the containers move to the new version without the steps of an upgrade", "Nothing"]
    answer: 1
    explain: "<code>deploy</code> recreates every container whose image changed, but skips the steps that <code>upgrade</code> adds."
    see: "2-upgrade"
---
<!-- Written by tools/site/day2_render.py: change src/day2/operations/upgrade.md, not this file. -->

# Upgrade to 2026.1

`kolla-ansible upgrade` recreates the containers with the images of the new release and migrates the databases. Plan a
maintenance window: the APIs are cut service by service.

> [!IMPORTANT]
> This page is a summary read in the source code and in the release notes, not tested on a lab. Read the
> [release notes of 2026.1](https://docs.openstack.org/releasenotes/kolla-ansible/2026.1.html), and do the whole
> upgrade on a test platform first.

## What changes in 2026.1

- **The toolbox first.** The steps of the new version need the new `kolla_toolbox`: see the order below.
- **Inventory:** `kolla-toolbox` and `kolla-logs` are renamed `kolla_toolbox` and `kolla_logs`, and Cinder has new
  groups. In the new example, `cinder-volume` and `cinder-backup` are on the controllers and no longer on the storage
  hosts: keep your own layout if your disks are there.
- **Images of `quay.io` are refused** by `prechecks`: use your own registry, or `--use-test-images` for a lab.
- **Octavia** accepts only Valkey for its `jobboard`.
- **RabbitMQ 4.2**, from 4.0 or 4.1 directly.
- **Cinder:** the service `volumev3` leaves the catalogue. Only `block-storage` stays: check your scripts and tools.
- **iSCSI without LVM:** `iscsid` is no longer started on the computes. See
  [known bugs](../troubleshooting/known-bugs-and-limitations.md).
- **On Debian and Ubuntu, every container is recreated** at the first run.
- **Removed:** InfluxDB, Telegraf, Zun and Kuryr. Remove their containers yourself.

You can come from 2025.2, or directly from 2025.1. From 2025.1, read also
[what changes in 2025.2](../../2025.2/operations/upgrade/).

## 1. Prepare

A few days before. Nothing in this step cuts the cloud.

1. **Repair first.** No container down, Galera and RabbitMQ complete, all the agents and computes up.
2. **Save.** The inventory, `/etc/kolla` and the virtual environment of the deploy host.
3. **Install the new version** of Kolla-Ansible in a new virtual environment, with ansible-core 2.19 to 2.20, then run
   `kolla-ansible install-deps`.
4. **Compare the inventory** with the new example `multinode`: groups are added and renamed at almost every release.
5. **Merge the passwords**: new services need new entries.

   ```bash
   cp /etc/kolla/passwords.yml passwords.yml.old
   cp <venv>/share/kolla-ansible/etc_examples/kolla/passwords.yml passwords.yml.new
   kolla-genpwd -p passwords.yml.new
   kolla-mergepwd --old passwords.yml.old --new passwords.yml.new --final /etc/kolla/passwords.yml
   ```

6. **Clean `globals.yml` and `/etc/kolla/config/`**: remove the options that no longer exist, set `openstack_release`
   if you had fixed it.
7. **Download the images**, then **run the prechecks**. Do not go on while they fail.

   ```bash
   kolla-ansible pull -i multinode
   kolla-ansible prechecks -i multinode
   ```

## 2. Upgrade

The day itself:

```bash
# A backup, checked, just before
kolla-ansible mariadb-backup -i multinode

# The toolbox first: the other steps need the new one
kolla-ansible upgrade -i multinode -t kolla_toolbox

# The whole cloud, in the right order
kolla-ansible upgrade -i multinode 2>&1 | tee ~/upgrade-2026.1.log

# The new access files of the administrator
kolla-ansible post-deploy -i multinode
```

The run follows this order: toolbox and logs, load balancer, MariaDB,
RabbitMQ, Keystone, Glance, Cinder, Placement, Open vSwitch or OVN, Nova,
Neutron, then the other services.

> [!CAUTION]
> Between the `pull` and the end of the `upgrade`, do not run `deploy` or `reconfigure`. The new images are on the
> hosts: these commands would recreate the containers without the steps of the upgrade.

If the run stops, repair the cause and start the same command again: it goes on from what is already done.

### Keep the impact small

- `upgrade` cannot be split with `kolla_serial`: it takes all the hosts of a service at once.
- You can go service by service with `-t`, in the order above. Finish all of them in the same window.
- The documentation of Kolla-Ansible advises **against `--limit`** with `upgrade`, because of known bugs with Nova.
- Open vSwitch and `nova_libvirt` are recreated on the computes. If your instances cannot bear a short network cut,
  move them away from the host first, or announce the cut.

## 3. Check

```bash
# No container stopped, restarting or unhealthy
ansible -i multinode baremetal -b -m shell -a \
  "docker ps -a -f status=exited -f status=restarting; docker ps -f health=unhealthy"
# On one host of each kind: the images of the new release
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
openstack compute service list && openstack network agent list && openstack volume service list
openstack server create --image cirros --flavor m1.tiny --network demo-net test-upgrade
```

Then test what your users do: a volume attached, a floating IP, a snapshot, a live migration.

A week later, remove the old images with `prune-images`.

## There is no simple way back

The databases are migrated during the run: putting the old images back is not enough. A real way back is: stop the
services, restore the database backup taken just before, put the old configuration and the old images back. Test it too,
or decide in advance that you will repair forward.
