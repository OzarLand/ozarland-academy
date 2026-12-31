---
title: Known bugs and limits
description: "The bugs and limits of Kolla-Ansible 2026.2 that an operator can meet, each with how it shows and how to work around it."
tags: [bugs, workaround, restart, rabbitmq]
quiz:
  - q: "You disabled a service, but HAProxy still listens on its port. Why?"
    options: ["HAProxy is broken", "Kolla-Ansible never removes the HAProxy file of a disabled service", "The service is still running"]
    answer: 1
    explain: "Remove the file on the hosts of the VIP, then restart HAProxy."
    see: "a-disabled-service-leaves-things-behind"
---
<!-- Written by tools/site/day2_render.py: change src/day2/troubleshooting/known-bugs-and-limitations.md, not this file. -->

# Known bugs and limits

Read in the code of the tag `23.0.0`. A later version of the same series may have corrected some of them.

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

## A container restarts at every run

After you remove a file from the configuration of a container (an option turned off, a deleted certificate), the check
finds a difference at each run. Create the container again once, one host at a time:

```bash
docker rm -f <container>
kolla-ansible deploy-containers -i multinode -t <service> --limit <host>
```

## `kolla_serial` has no effect on `reconfigure` and `upgrade`

Use `deploy -e kolla_serial=N`, or `--limit`. See [Apply in batches](../operations/controlled-batches.md).

## Open vSwitch does not stop cleanly

When its container stops, `openvswitch_vswitchd` is killed instead of being asked to stop. Restart it host by host, with
the instances moved away when you can.

## Some passwords are not changed by a run

| Password | What to do |
|---|---|
| `heat_domain_admin_password` | Change it in Keystone first: `openstack user set --domain heat_user_domain --password-prompt heat_domain_admin` |
| `rabbitmq_cluster_cookie` | Do not change it on a cloud in service: the nodes keep the old one and the tools use the new one |
| `database_password` | Change it in MariaDB first, then in the file |
| Passwords of the services in Keystone | Set `update_keystone_service_user_passwords: true` for the run |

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

## `prometheus_server` restarts at every run

It happens when you have files in `/etc/kolla/config/prometheus/extras/`. It is harmless, apart from a short hole in the
curves.

## The `certificates` command is for tests

`kolla-ansible certificates` creates a private authority for a lab. In production,
use the certificates of your organisation, and watch their end date.
