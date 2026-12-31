---
title: Known bugs and limits
description: "The bugs and limits of Kolla-Ansible @release@ that an operator can meet, each with how it shows and how to work around it."
tags: [bugs, workaround, restart, rabbitmq]
quiz:
  - q: "You disabled a service, but HAProxy still listens on its port. Why?"
    options: ["HAProxy is broken", "Kolla-Ansible never removes the HAProxy file of a disabled service", "The service is still running"]
    answer: 1
    explain: "Remove the file on the hosts of the VIP, then restart HAProxy."
    see: "a-disabled-service-leaves-things-behind"
---

# Known bugs and limits

Read in the code of the tag `@tag@`. A later version of the same series may have corrected some of them.

<!-- if: ussuri -->
## `-t common` does nothing

`fluentd`, `cron` and `kolla_toolbox` are handled with the other services. Use `-t chrony` to reach all the hosts. See
[Logs, cron and toolbox](../operations/apply-common-changes.md).

## The upgrade forgets some databases of Neutron

`upgrade` does not migrate the database of `neutron-dynamic-routing`. If you use it, run `kolla-ansible deploy -t neutron`
after the upgrade.

## Octavia loses its administrator role after an upgrade

`upgrade` removes the admin role of the user `octavia`. If Octavia can no longer create amphorae, give it back in its
project.
<!-- end -->

<!-- if: ..wallaby -->
## Containers have only 10 seconds to stop

`docker_graceful_timeout` is ignored: after 10 seconds, Docker kills the container. For MariaDB, stop it cleanly before
a change:

```bash
docker stop --time 120 mariadb
```
<!-- end -->

<!-- if: yoga -->
## A dash in the name of an interface stops the prechecks

If the interface of the external VIP has a dash in its name, such as `br-ex`, `prechecks` fails with an undefined value. Rename
the interface, or check the VIP by hand.
<!-- end -->

<!-- if: 2026.1 -->
## `enable_letsencrypt: true` breaks the renewal of the certificates

With `true` without quotes, HAProxy does not receive the route used by Let's Encrypt. Write `enable_letsencrypt: "yes"`,
then `reconfigure -t haproxy`. Corrected in 2026.2.

## iSCSI volumes no longer attach

With an iSCSI backend and **no** LVM backend, `iscsid` is no longer deployed on the computes. Ask for it:

```yaml
# /etc/kolla/globals.yml
enable_iscsid_for_cinder: true
```

Then `kolla-ansible deploy -i multinode -t iscsi`, before any restart of a compute.

## Cinder with LVM and another backend

When LVM and Ceph are used together, `cinder_volume` can stop on the storage hosts because its Ceph files are missing.
Put these hosts in the groups `cinder-volume` and `cinder-backup` too.
<!-- end -->

<!-- if: 2026.2 -->
## One availability zone option removes hosts from the aggregates

As soon as one compute has `nova_compute_availability_zone`, each `deploy` sets the list of the hosts of **every**
availability zone. The hosts added by hand are removed. Before you use it, write the zone of all the computes in the
inventory.

## iSCSI volumes without LVM

As in 2026.1, `iscsid` is not deployed on the computes when an iSCSI backend is used without LVM. Set
`enable_iscsid_for_cinder: true` in `globals.yml`.

## `opensearch_address` is ignored by the logs

`fluentd` always sends the logs to the hosts of the group `opensearch`. For an external server, write your own file in
`/etc/kolla/config/fluentd/output/`.
<!-- end -->

<!-- if: 2025.2+ -->
## Nova keeps an old RabbitMQ or database address

When the address or the password of RabbitMQ or of the database changes, the record of the cell in Nova is **not**
updated. Computes look alive, but new requests are lost. After such a change:

```bash
docker exec nova_conductor nova-manage cell_v2 list_cells --verbose      # which address is recorded?
docker exec nova_conductor nova-manage cell_v2 update_cell --cell_uuid <uuid>
```

Without other options, `update_cell` takes the addresses of the `nova.conf` of the container.

## `kolla-ansible check` does not see unhealthy containers

It reports only missing or stopped containers. Also run `docker ps -f health=unhealthy` on the hosts.
<!-- end -->

<!-- if: 2025.2 -->
## Your templates for libvirt are ignored

The files `qemu.conf.j2` and `libvirtd.conf.j2` of `/etc/kolla/config/nova/` are not used in this version. Check the
result in `/etc/kolla/nova-libvirt/` on a compute.
<!-- end -->

<!-- if: 2025.1+ -->
## A container restarts at every run

After you remove a file from the configuration of a container (an option turned off, a deleted certificate), the check
finds a difference at each run. Create the container again once, one host at a time:

```bash
docker rm -f <container>
kolla-ansible deploy-containers -i multinode -t <service> --limit <host>
```
<!-- end -->

<!-- if: 2024.2+ -->
## `kolla_serial` has no effect on `reconfigure` and `upgrade`

Use `deploy -e kolla_serial=N`, or `--limit`. See [Apply in batches](../operations/controlled-batches.md).

## Open vSwitch does not stop cleanly

When its container stops, `openvswitch_vswitchd` is killed instead of being asked to stop. Restart it host by host, with
the instances moved away when you can.
<!-- end -->

<!-- if: 2024.2..2025.1 -->
## The message about `rabbitmq-upgrade`

When the RabbitMQ version check fails, it tells you to run `kolla-ansible rabbitmq-upgrade`. This command no longer
exists. See [RabbitMQ](../components/rabbitmq.md).
<!-- end -->

<!-- if: ..2024.1 -->
## `-e kolla_serial` has no effect on `reconfigure` and `upgrade`

Use the environment variable `ANSIBLE_SERIAL=N`. See [Apply in batches](../operations/controlled-batches.md).

## A change of memcached options is not seen

The options of memcached are in its start command, which the check does not compare. After the change, restart the
container on each controller: `docker restart memcached`.
<!-- end -->

<!-- if: ..2024.2 -->
## Swift: a new ring is not applied

`reconfigure` copies the new rings and files but does not restart Swift. Restart its containers yourself, host by host.
<!-- end -->

<!-- if: ..yoga -->
## `pull` fails with OVS-DPDK

`kolla-ansible pull` stops with an undefined variable on the hosts that use OVS-DPDK. Download these images with
`docker pull`.
<!-- end -->

## Some passwords are not changed by a run

| Password | What to do |
|---|---|
| `heat_domain_admin_password` | Change it in Keystone first: `openstack user set --domain heat_user_domain --password-prompt heat_domain_admin` |
| `rabbitmq_cluster_cookie` | Do not change it on a cloud in service: the nodes keep the old one and the tools use the new one |
| `database_password` | Change it in MariaDB first, then in the file |
<!-- if: 2026.2 -->
| Passwords of the services in Keystone | Set `update_keystone_service_user_passwords: true` for the run |
<!-- elif: ..yoga -->
| Passwords of the services in Keystone | Change them in Keystone first: a run does not do it |
<!-- end -->

## A disabled service leaves things behind

With `enable_<service>: "no"`, Kolla-Ansible forgets the service but removes nothing. Do it by hand:

```bash
docker rm -f <containers of the service>                       # on each host
rm /etc/kolla/haproxy/services.d/<service>*.cfg                # on the hosts of the VIP
kolla-ansible reconfigure -i multinode -t haproxy
openstack endpoint list --service <service>                    # then: openstack endpoint delete <id>
```

## A controller that was down keeps old Fernet keys

The copy of the keys stops at the first controller that does not answer: those after it do not receive them either.
After a long stop of a controller, see [Keystone](../components/keystone.md#tokens-refused-only-sometimes).

<!-- if: 2025.1+ -->
## `prometheus_server` restarts at every run
<!-- else -->
## Prometheus restarts at every run
<!-- end -->

It happens when you have files in `/etc/kolla/config/prometheus/extras/`. It is harmless, apart from a short hole in the
curves.

## The `certificates` command is for tests

`kolla-ansible certificates` creates a private authority for a lab.<!-- if: ..2025.2 --> It does not renew its certificates.<!-- end --> In production,
use the certificates of your organisation, and watch their end date.
