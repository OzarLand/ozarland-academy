---
title: Configuration files
description: "Where the configuration of a Kolla-Ansible @release@ cloud lives, where to write an override, and which file wins."
tags: [globals, override, config-json, passwords]
quiz:
  - q: "The same option is in <code>nova.conf</code> and in <code>nova/compute01/nova.conf</code>. Which value does <code>compute01</code> get?"
    options: ["The one of <code>nova.conf</code>", "The one of the file of the host", "The run fails"]
    answer: 1
    explain: "The files are merged from the most general to the most precise: the last one wins."
    see: "where-to-write-an-override"
---

# Configuration files

## On the deploy host: what you write

| File | Content |
|---|---|
| `/etc/kolla/globals.yml` | The choices of the cloud: addresses, interfaces, services, images |
<!-- if: victoria+ -->
| `/etc/kolla/globals.d/*.yml` | The same, in several files |
<!-- end -->
| `/etc/kolla/passwords.yml` | All the passwords. Encrypt it with Ansible Vault |
| `/etc/kolla/config/` | Your own options for each service: the overrides |
| The inventory (`multinode`) | The hosts and their roles |

**Keep these files in Git.** They are the only source of the configuration, and your way back.

## On each host: what Kolla-Ansible writes

| Place | Content |
|---|---|
| `/etc/kolla/<container>/` | The final files of the container. **Never edit them**: the next run writes them again |
| `/var/log/kolla/<service>/` | The logs |
| Docker volumes | The data: `mariadb`, `rabbitmq`, `glance`, `nova_compute`… |

## Where to write an override

Write only the options you change. Kolla-Ansible adds them to its own file.

| File in `/etc/kolla/config/` | Reaches |
|---|---|
| `global.conf` | All the OpenStack services. Avoid it: everything restarts |
| `<service>.conf`, such as `nova.conf` | All the containers of the service |
| `<service>/<container>.conf`, such as `nova/nova-scheduler.conf` | One kind of container |
| `<service>/<host>/<service>.conf`, such as `nova/compute01/nova.conf` | One host |

When the same option is in several files, the **most precise wins**: from the top to the bottom of this table.

The name of the host is the one of the inventory. A file with a wrong name is ignored without a message: check the
result with `genconfig` and `grep`.

### The files that are not merged

`.ini` and `.conf` files of OpenStack are merged. These are different:

| File | How it works |
|---|---|
| `haproxy/services.d/*.cfg` | Added to the configuration of HAProxy |
| `keystone/domains/keystone.<domain>.conf` | Copied as it is |
<!-- if: 2024.1+ -->
| `horizon/_9999-custom-settings.py` | Copied as it is, after the settings of Horizon |
<!-- else -->
| `horizon/custom_local_settings` | Copied as it is, after the settings of Horizon |
<!-- end -->
| Policies: `<service>/policy.yaml` | Copied as it is |

You can use variables of the inventory in these files, such as `{{ inventory_hostname }}`.

## Common changes in globals.yml

| Option | What it touches |
|---|---|
| `openstack_logging_debug` | All the services, everywhere. Use an override for a single one |
| `enable_<service>` | The new service, and often Horizon, HAProxy, the logs, Nova |
| `kolla_internal_vip_address` | Everything. It is a migration, not a change |
| `docker_registry`, `openstack_tag` | The images of all the containers |
| `network_interface`, `neutron_external_interface` | The network of the hosts. Test it with a console access |

<!-- if: 2023.1+ -->
## Check for mistakes

```bash
kolla-ansible validate-config -i multinode -t nova
```

This command finds options that do not exist or are in the wrong section. The configuration must be applied first. It
can report options that are correct but come from another library: read its answer, do not obey it.
<!-- end -->
