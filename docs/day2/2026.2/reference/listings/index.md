---
title: Ansible listings
description: "ansible-core 2.20.12's own parse of the unmodified Kolla-Ansible 22.2.0 playbooks: the --list-tags and --list-tasks listings and their limits."
tags: [tags, evidence]
---

# Ansible listings

These two files are ansible-core 2.20.12's own parse of the unmodified Kolla-Ansible `22.2.0` playbooks (commit
`a3badc9`), produced with the `multinode` example inventory, Kolla-Ansible 22.2.0 installed in the virtual environment
and ansible-collection-kolla `stable/2026.1` (commit `0662888`) on the collections path. They list what the playbooks
contain; nothing was executed against a host. They replace the ansible-core 2.18.20 listings of the 2025.1 study,
which do not carry over.

| File | Command (from the kolla-ansible checkout, multinode inventory) |
|---|---|
| [list-tags-site.txt](list-tags-site.txt) | `ansible-playbook -i ansible/inventory/multinode ansible/site.yml --list-tags` |
| [list-tasks-nova.txt](list-tasks-nova.txt) | `ansible-playbook -i ansible/inventory/multinode ansible/site.yml --list-tasks -t nova` |

The commands call `ansible-playbook` directly, so they need neither `/etc/kolla/globals.yml` nor `passwords.yml`. The
`kolla-ansible` CLI has no way to pass `--list-tags`. Its `-lt`/`--list-tasks` option says in its help that it "has no
affect on kolla-ansible" (`kolla_ansible/ansible.py:88-94`), but `build_args` does add `--list-tasks` to the
`ansible-playbook` command line when it is set (`kolla_ansible/ansible.py:240-241`), together with the
`globals.yml` and `passwords.yml` extra-vars files (`kolla_ansible/ansible.py:245-251`). The 2025.1 page said the
listings cannot be produced through the CLI; the code is the same in both releases, so that sentence was too strong.
Whether `kolla-ansible deploy -lt` prints a usable listing on a real deployment is to be confirmed by the community.

Limits of these listings, read from the playbooks ([Tags
§2.6](../../risk/tags.md#26---list-tasks-is-not-usable-for-kolla-code)): every service role is reached through a
dynamic `include_tasks` (or, in the loadbalancer play, a dynamic `include_role`), so the listings show the plays and the
include tasks, not the tasks inside the included files. In `list-tasks-nova.txt` the `Apply role nova` and `Apply role
nova-cell` plays show one `include_tasks` each, and the loadbalancer play two `include_role` lines. Tags set only inside
dynamic includes do not appear in `--list-tags`: `service-rabbitmq` (`roles/service-rabbitmq/tasks/main.yml:7-8`) and
`service-images-pull` (`roles/service-images-pull/tasks/main.yml:17-18`) are in neither file. Both files start with
`Could not match supplied host pattern` warnings for the groups that only `group_by` (`site.yml:8-71`) or the handlers
create at run time, such as `enable_nova_True`, `mariadb_restart` and `rabbitmq_restart`. With ansible-core 2.20 each
warning fits on one line.

What the listings show that changed since 2025.1:

- **69 plays instead of 71.** **Changed in 2026.1:** the single `Apply role common` play is replaced by four plays,
  `Apply role logs` (#5, hosts `kolla_logs`, tags `logs` and `common`), `Apply role kolla_toolbox` (#6, tags
  `kolla_toolbox` and `common`), `Apply role cron` (#7, tag `cron` only) and `Apply role fluentd` (#8, tag `fluentd`
  only); see [Repository architecture §5.1](../../concepts/repository-architecture.md#51-the-common-role-and-the-common_run-guard). The plays of the removed
  services are gone, and `Apply role prometheus-node-exporters` (#21) is new.
- **Play order:** in `list-tasks-nova.txt` the ten Nova plays are plays #38 to #47, after the `openvswitch`,
  `ovs-dpdk`, `ovn-controller` and `ovn-db` plays (#34 to #37); `Apply role valkey` is play #13. The `Apply role
  ceph-rgw` play (#29) now targets the `kolla_toolbox` group, the new name of the `kolla-toolbox` group.
- The order of the tags inside one `TAGS: [...]` list is not stable from one run to the next (the logs play prints
  `logs,common` in `list-tags-site.txt` and `common,logs` in `list-tasks-nova.txt`); only the set of tags carries
  meaning.

## Related

- [Tags §2.6](../../risk/tags.md#26---list-tasks-is-not-usable-for-kolla-code) — why `--list-tasks` is not usable for
  Kolla
- [Technical findings](../findings.md) — [F7](../findings.md#f7): `--list-tasks` cannot show what a tag runs
- [Predict and inspect a run](../../operations/predict-a-run.md) — `genconfig` and `kolla_set_configs --check` to see
  what will restart before a run
- [Method and limits of the study](../method-and-limits.md) — the validation phase that produced the listings
