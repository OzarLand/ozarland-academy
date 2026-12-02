---
title: Ansible listings
description: "ansible-base 2.10.17's own parse of the unmodified Kolla-Ansible wallaby-eol playbooks: the --list-tags and --list-tasks listings and their limits."
tags: [tags, evidence]
---

# Ansible listings

These two files are ansible-base 2.10.17's own parse of the unmodified Kolla-Ansible `wallaby-eol` playbooks. They list
what the playbooks contain; nothing was executed against a host.

| File | Command (from the kolla-ansible checkout, multinode inventory) |
|---|---|
| [list-tags-site.txt](list-tags-site.txt) | `ansible-playbook -i <inventory> ansible/site.yml --list-tags` |
| [list-tasks-nova.txt](list-tasks-nova.txt) | `ansible-playbook -i <inventory> ansible/site.yml --list-tasks -t nova` |

They were regenerated for this study with ansible-base 2.10.17 from the `wallaby-eol` tree. Compared with the Ussuri
listings, the `Apply role common` play appears (play #6, tag `common`), and the `include_tasks` / `Registering common
role has run` lines that the `common` meta dependency added to every nova play are gone.

Limits of these listings, read from the playbooks ([Tags
§2.6](../../risk/tags.md#26---list-tasks-is-not-usable-for-kolla-code)): every role is reached through a dynamic
`include_tasks`, so the listings show the plays and the include tasks, not the tasks inside the included files, and tags
set only inside dynamic includes (e.g. `service-rabbitmq`) do not appear in `--list-tags`.

## Related

- [Tags §2.6](../../risk/tags.md#26---list-tasks-is-not-usable-for-kolla-code) — why `--list-tasks` is not usable for
  Kolla
- [Technical findings](../findings.md) — [F7](../findings.md#f7): `--list-tasks` cannot show what a tag runs
- [Predict and inspect a run](../../operations/predict-a-run.md) — `genconfig` and `kolla_set_configs --check` to see
  what will restart before a run
- [Method and limits of the study](../method-and-limits.md) — the validation phase that produced the listings
