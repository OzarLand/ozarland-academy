---
title: Known bugs and limits
description: "The bugs and limits of Kolla-Ansible yoga that an operator can meet, each with how it shows and how to work around it."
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

Read in the code of the tag `yoga-eol`. A later version of the same series may have corrected some of them.

## A dash in the name of an interface stops the prechecks

If the interface of the external VIP has a dash in its name, such as `br-ex`, `prechecks` fails with an undefined value. Rename
the interface, or check the VIP by hand.

## `-e kolla_serial` has no effect on `reconfigure` and `upgrade`

Use the environment variable `ANSIBLE_SERIAL=N`. See [Apply in batches](../operations/controlled-batches.md).

## A change of memcached options is not seen

The options of memcached are in its start command, which the check does not compare. After the change, restart the
container on each controller: `docker restart memcached`.

## Swift: a new ring is not applied

`reconfigure` copies the new rings and files but does not restart Swift. Restart its containers yourself, host by host.

## `pull` fails with OVS-DPDK

`kolla-ansible pull` stops with an undefined variable on the hosts that use OVS-DPDK. Download these images with
`docker pull`.

## Some passwords are not changed by a run

| Password | What to do |
|---|---|
| `heat_domain_admin_password` | Change it in Keystone first: `openstack user set --domain heat_user_domain --password-prompt heat_domain_admin` |
| `rabbitmq_cluster_cookie` | Do not change it on a cloud in service: the nodes keep the old one and the tools use the new one |
| `database_password` | Change it in MariaDB first, then in the file |
| Passwords of the services in Keystone | Change them in Keystone first: a run does not do it |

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

## Prometheus restarts at every run

It happens when you have files in `/etc/kolla/config/prometheus/extras/`. It is harmless, apart from a short hole in the
curves.

## The `certificates` command is for tests

`kolla-ansible certificates` creates a private authority for a lab. It does not renew its certificates. In production,
use the certificates of your organisation, and watch their end date.
