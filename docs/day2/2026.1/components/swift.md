---
title: Swift
description: Kolla Ansible has not deployed Swift since 2025.1, and 2026.1 adds nothing back. What a cloud that ran Swift under 2024.1 still carries, and what 2026.1 changes for it.
tags: [swift, upgrade, dependencies, unknowns]
---

# Swift

**Removed in 2025.1, still absent in 2026.1** [CODE]. Kolla Ansible 2025.1 dropped the `swift` role: the release note
says "Support for deploying ``Swift`` has been removed" (release note `remove-swift-5ebd7b5c4a2cb5b7.yaml`). In 22.2.0
there is still no swift play in `site.yml`, no `ansible/roles/swift/` directory and no `enable_swift` under
`group_vars/all/`, and kolla 22.2.0 builds no swift image (no `docker/swift*` directory). The `swift` tag selects no
play ([Tags §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites), row
"removed services"). The 2024.1 study of the role is in the [2024.1 Swift page](../../2024.1/components/swift/).

A cloud upgraded to 2026.1 has gone through 2025.1, so the removal already happened at that step. This page lists what
a cloud that ran Swift under Kolla Ansible 2024.1 may still carry, what 2026.1 changes for it, and what the sources do
not show.

## What the removal did not clean up, and still does not

No 2025.1 or 2026.1 task looks at a deployed Swift [CODE]:

- **No precheck.** No task under `ansible/roles/` tests `enable_swift`, and `prechecks` has no swift check (no match
  for `swift` under `roles/prechecks/` or `group_vars/all/`). Leaving `enable_swift: yes` in `globals.yml` does nothing
  and raises no error.
- **No stop, no removal.** The 15 to 18 swift containers of 2024.1 (`swift_proxy_server`, `swift_rsyncd`, the
  account, container and object servers) are not stopped or removed by any 2025.1 or 2026.1 action, since no play
  targets them ([Tags §3.1](../risk/tags.md#31-per-tag-answers-files-vms-apis-networkingstorage-safety-prerequisites),
  row "removed services"). If nobody removed them, they still run on their 2024.1 images.
- **The HAProxy frontends stay.** The `haproxy-config` role writes `services.d/<name>.cfg` only for the services of
  the role it runs for, and removes nothing (`roles/haproxy-config/tasks/main.yml:2-21`); the haproxy `config.json`
  copies the whole `services.d/` directory (`roles/loadbalancer/templates/haproxy/haproxy.json.j2:17-18`). The
  `swift_api` and `swift_api_external` files written by 2024.1 are therefore still served, pointing at the old proxy
  servers, until the operator deletes them.
- **The Keystone service and endpoints stay.** 2024.1 registered a `swift` service of type `object-store`; no task
  removes it.
- **Logging:** since 2025.1 no fluentd input or logrotate entry lists swift. **Changed in 2026.1:** the unused
  `cron-logrotate-swift.conf.j2` template of 2025.1 is gone too (no file named `*swift*` under `ansible/` outside the
  `ceph-rgw` role).

## Who lost their Swift backend in 2025.1

- **Glance:** the `swift` store was removed with no check; on a cloud whose only store was Swift, the first 2025.1 run
  made `file` the default store, on the first `glance-api` host only ([Glance](glance.md), "Since 2025.1").
- **Cinder backup:** the Swift backup driver branch is gone from `cinder.conf` ([Cinder](cinder.md)); with
  `cinder_backup_driver: swift`, no `backup_driver` line is written.
- **Horizon:** the Swift settings were removed from `_9998-kolla-settings.py` ([Horizon](horizon.md)).

## Object storage in 2026.1

- The only object-store integration left is an external Ceph RadosGW: the `ceph-rgw` role registers a Keystone service
  with the same name and type as the old Swift role, `swift` / `object-store`
  (`roles/ceph-rgw/defaults/main.yml:75-81`).
- Before upgrading a cloud that still has 2024.1 swift containers or frontends, plan their removal, the two HAProxy
  frontend files and the Keystone service as manual steps; 2026.1 does nothing about them.

## Not known

- [NOT AVAILABLE] What Glance does with images whose locations point at the removed `swift` store; whether old swift
  containers keep serving correctly once HAProxy and the rest of the control plane are on 2026.1; what the `ceph-rgw`
  registration does to an existing `swift` service's endpoints. To be confirmed by the community.

## Related

- [Glance](glance.md) — the silent switch to the `file` store in 2025.1
- [Cinder](cinder.md) — the Swift backup driver is gone
- [HAProxy and keepalived](haproxy-keepalived.md) — frontends are not removed when a service disappears
- [Tags](../risk/tags.md) — the `swift` tag selects nothing in 2026.1
- [Components](index.md) — the other component pages
