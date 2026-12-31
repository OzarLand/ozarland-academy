---
title: Horizon, Heat, Barbican, Manila
description: "The short operator sheet of Horizon, Heat, Barbican, Manila and similar services with Kolla-Ansible @release@: containers, traps, checks."
tags: [horizon, heat, barbican, manila]
---

# Horizon, Heat, Barbican, Manila

These services run on the controllers and restart without any effect on the instances. Their tag is their name. Follow
[Reconfigure a service](../operations/reconfigure-a-service.md).

## Horizon

The web interface. Container `horizon`, logs in `/var/log/kolla/horizon/`.

<!-- if: 2024.1+ -->
- Your settings go in `/etc/kolla/config/horizon/_9999-custom-settings.py`.
<!-- else -->
- Your settings go in `/etc/kolla/config/horizon/custom_local_settings`.
<!-- end -->
- The sessions are in memcached: its restart logs everybody out.
- Horizon does nothing by itself: when a page shows an error, try the same request with the command `openstack`. If it
  fails too, the problem is in the service, not in Horizon.
- The first start after an update of the image takes longer, because the pages are prepared.
- A page without style, or `403` after the login, often comes from a wrong name in `kolla_external_fqdn` or from TLS.

## Heat

The stacks. Containers `heat_api`, `heat_api_cfn`, `heat_engine`.

- `heat_engine` does the work. If it stops during a stack, the stack stays `IN_PROGRESS`, then fails.
- A blocked stack: `openstack stack failures list --long <stack>`, then `openstack stack cancel <stack>` or delete it.
- Deleting a stack deletes its instances and volumes. Check `openstack stack resource list <stack>` before.
- `heat_domain_admin_password` is not changed by a run: see
  [known bugs](../troubleshooting/known-bugs-and-limitations.md#some-passwords-are-not-changed-by-a-run).

## Barbican

The secrets. Containers `barbican_api`, `barbican_worker`, `barbican_keystone_listener`.

> [!CAUTION]
> `barbican_crypto_key`, in `passwords.yml`, protects all the secrets. If you lose it or change it, **the secrets and the
> encrypted volumes can no longer be read**. Save it apart from the database.

Turning on Barbican also changes the files of Nova and Cinder: apply them to the computes [in
batches](../operations/controlled-batches.md).

## Manila

The shared file systems. Containers `manila_api`, `manila_scheduler`, `manila_share`, `manila_data`.

- `manila_share` works with the storage. Check: `openstack share service list`.
- The shares already mounted do not go through Manila: they continue when it stops, except with the `generic` backend,
  whose server is an instance.

<!-- if: ..2024.2 -->
## Swift

Objects storage. Containers `swift_…` on the storage hosts.

- You create the rings by hand and put them in `/etc/kolla/config/swift/`. Save them: without them, the data cannot be
  found.
- A run copies the new rings but does not restart Swift: restart its containers host by host.
- **Kolla-Ansible removes Swift in 2025.1.** Plan another solution, such as the object storage of Ceph.
<!-- else -->
## Swift

Kolla-Ansible no longer deploys Swift since 2025.1. The containers of an older cloud are not stopped nor updated by any
command. For object storage, use an external Ceph (`enable_ceph_rgw`).
<!-- end -->
