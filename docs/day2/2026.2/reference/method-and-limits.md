---
title: Method and limits of the study
description: How the Kolla-Ansible 23.0.0 (2026.2) sources were read, starting from the 2026.1 study, and the limits of the study.
tags: [evidence, unknowns, images]
remember:
  - "The study rests only on reading source code: no runtime or lab result is used, from 2026.1 or from 2026.2."
  - "Citations of unchanged lines were carried over mechanically from the 2026.1 study and checked by line identity; changed lines and the cross-cutting changes were re-read by hand in the 2026.2 sources."
  - "23.0.0 is the only 2026.2 release so far: the study reads that tag; fixes merged on stable/2026.2 after it are named, not studied."
  - "2026.2 is not a SLURP release: it is reached from 2026.1, and the study goes forward from the 2026.1 study by one release."
  - "Only ansible-core 2.21.7 was read: Kolla-Ansible 2026.2 also accepts 2.20, whose behaviour is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
quiz:
  - q: "Was any run against a host used as evidence for the 2026.2 pages?"
    options: ["Yes: the Ansible listings were produced by running the playbooks against a lab", "No: the study rests only on reading source code"]
    answer: 1
    explain: "The only Ansible output used is the ansible-core <code>--list-tags</code>/<code>--list-tasks</code> parse of the playbooks; it runs nothing against a host. No runtime or lab result is used, from 2026.1 or from 2026.2."
    see: "limits-of-this-study"
  - q: "Which Kolla-Ansible code does the 2026.2 study describe?"
    options: ["The tip of the stable/2026.2 branch on the day each page was written", "The 23.0.0 tag, the only 2026.2 release when the study was made", "The 2026.1 code with the 2026.2 release notes applied"]
    answer: 1
    explain: "The study is pinned to the <code>23.0.0</code> tag so that every citation can be checked. Fixes merged on <code>stable/2026.2</code> after that tag are named on the pages that need them, as fixed after 23.0.0."
    see: "sources"
  - q: "Does <code>kolla-ansible upgrade -e kolla_serial=30%</code> upgrade the hosts in batches in 2026.2?"
    options: ["Yes: the user's <code>-e</code> always wins", "No: the CLI adds <code>-e kolla_serial=0</code> after the user's options, and ansible-core keeps the last value"]
    answer: 1
    explain: "As in 2026.1, the CLI puts its own extra vars after the user's <code>-e</code> options, and <code>upgrade</code> always sets <code>kolla_serial=0</code>. ansible-core merges the <code>-e</code> options in order, a later value replacing an earlier one, so the plays see 0 <span class=\"ev ev-code\">CODE</span>. No run has confirmed it."
    see: "limits-of-this-study"
---

# Method and limits of the study

A source-level study of **Kolla-Ansible `23.0.0`**, the 2026.2 (Hibiscus) series (`openstack/kolla-ansible`, tag
`23.0.0`, commit `4b493ef`). It covers how Kolla-Ansible orchestrates an OpenStack platform, what each tag really
executes, how runs scale with the number of compute nodes, and what Kolla-Ansible commands do to a running production
platform.

The pages were re-studied from the 2026.1 study (tag `22.2.0`), forward by one release. Citations of unchanged lines
were carried over mechanically and checked by line identity, the short `:N` citations that follow a full path
included (re-pointed by the same line identity, or by hand where the lines changed); changed lines, the cross-cutting changes between the two
trees and every statement they touch were re-read by hand in the 2026.2 sources. Nothing is taken from later commits of
`stable/2026.2` or from documentation that the code does not confirm. Each conclusion is labelled with its evidence
level: **[CODE]** or **[NOT AVAILABLE]** (see [Evidence labels](../start/conventions.md#evidence-labels)).

> [!NOTE]
> **Key answers**
>
> - **Sources:** kolla-ansible and kolla at the `23.0.0` tag, ansible-collection-kolla on `stable/2026.2` at commit
>   `ab3f6c2`, and ansible-core 2.21.7 ([Sources](#sources)).
> - **Why this tag:** `23.0.0` is the only 2026.2 release so far. Fixes merged after it are named, not studied
>   ([Sources](#sources)).
> - **Forward by one release:** 2026.2 is not a SLURP release; a cloud reaches it from 2026.1 only. The study starts
>   from the 2026.1 study and re-reads what changed between `22.2.0` and `23.0.0` ([Method](#method)).
> - **How the 2026.2 pages were made:** a script carried over every citation whose cited lines are unchanged in the
>   2026.2 file; every other citation, and every statement touched by a change of the map, was re-read by hand
>   ([Method](#method)).
> - **Limits of the study:** source code only and no timings; every statement about data-plane or VM impact is
>   [NOT AVAILABLE]. The points that only a run can settle are listed, among them the Keystone outage during the
>   upgrade and the recreation of every container at the first 2026.2 run
>   ([Limits of this study](#limits-of-this-study)).

## Sources

| Source | Version |
|---|---|
| kolla-ansible | tag `23.0.0` (2026.2 series, commit `4b493ef`, 2026-10-12); `openstack_release: "2026.2"` (`group_vars/all/common.yml:309`) |
| kolla (image repository) | tag `23.0.0` (commit `27e4241`); code name `Hibiscus` (kolla `kolla/common/config.py:40`) |
| ansible-collection-kolla | branch `stable/2026.2` at commit `ab3f6c2` (2026-10-21). The collection has no 2026.2 tag; kolla-ansible's `requirements.yml` pins the branch (`requirements.yml:3-5`), so this is what `kolla-ansible install-deps` installed when the study was made |
| ansible-core | 2.21.7, the last 2.21 release. kolla-ansible requires `ansible-core>=2.20,<2.22` (`requirements.txt:14`); only 2.21.7 was read, so whether 2.20 behaves the same is [NOT AVAILABLE] |

Changed from 2026.1: the 2026.1 study read the `22.2.0` tags (kolla-ansible commit `a3badc9`, kolla `c4e2308`),
ansible-collection-kolla `stable/2026.1` at `0662888` and ansible-core 2.20.12. Those sources were read only to see what
changed, with `diff -r` of the two trees. No statement about 2026.2 rests on them.

**After 23.0.0.** When the study was made, `stable/2026.2` had 12 commits after the tag (at `c0130cc`, 2026-11-23).
They are not part of the study. A few fix behaviour that the pages describe, for example `kolla-ansible check`
missing unhealthy containers; the pages that need them name the commit and say "fixed after 23.0.0"
([Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md)).

## Method

| Phase | What was done |
|---|---|
| 1. Source exploration (earlier studies) | The Ussuri study read the CLI, `site.yml`, `nova.yml`, `gather-facts.yml`, the group variables, the container and toolbox modules, `merge_configs`, filters, and the service roles, plus the kolla image start path and one-shot containers; the 2023.1, 2024.1, 2025.1 and 2026.1 studies re-read them in their own tags. These phases set the structure and the questions of the pages, not their answers |
| 2. Change map | The two trees were diffed in the parts of the code that decide what Day-2 commands do (322 files differ, without docs, release notes and tests). The result is a working map of the cross-cutting changes 2026.1 → 2026.2 (`research/2026.2/change-map.md`, items X1–X18, each with 2026.2 citations, and the items found during the lots), of the 2026.1 pages each change touches, and of the points left for the community to confirm |
| 3. Re-study | Each page starts from its 2026.1 page. Every `path:line` citation was looked up in the 2026.2 sources by a script: a citation whose cited lines are textually unchanged in the same file was carried over with its new line numbers, and checked by line identity only. Every other citation (changed, moved, removed or in a renamed file) was re-read by hand, with the statement that rests on it; so was every statement that a change-map item touches, for example: the `keystone` container renamed `keystone_api` (`roles/keystone/defaults/main.yml:3-11`), the `/etc/localtime` mount replaced by a `TZ` variable (`module_utils/kolla_container_worker.py:726-749`), the Keystone service passwords no longer updated on each run (`group_vars/all/keystone.yml:19`), the Nova aggregates managed from the inventory (`roles/nova-cell/tasks/aggregate.yml:23-51`). A statement that no longer holds says so, with the code; one that could not be re-verified was dropped or labelled [NOT AVAILABLE] |
| 4. Kolla image sources | Re-read in kolla `23.0.0`, where the image tree moved from `docker/` to `kolla/docker/`; `diff -r` against `22.2.0` (the `build-date` label removed from every image, a `files` section in `set_configs.py`, RabbitMQ 4.3). The base images are Rocky Linux 10, Debian trixie and Ubuntu 24.04; CentOS Stream is gone (kolla `kolla/common/config.py:28-30`) |
| 5. Generated material | Regenerated from the 2026.2 tree, not edited by hand: [Generated inventory](generated-inventory.md) (`tools/extract_kolla_inventory.py`), the [Ansible listings](listings/index.md) (ansible-core 2.21.7) and the service cards of the component pages (`tools/service_cards.py`). The 2026.1 output does not carry over |
| 6. Dependency, performance and operational analysis | Kept from 2026.1 where the code is unchanged, re-done where it changed. Risk IDs, finding IDs, question IDs and anchors are kept; an item that no longer holds in 2026.2 keeps its entry and says so, with the code |
| 7. Validation | ansible-core 2.21.7: `--list-tags`/`--list-tasks` listings of the unmodified playbooks ([Ansible listings](listings/index.md)); play and batch semantics read in the ansible-core 2.21.7 source, for example the order in which `-e` options are merged (`lib/ansible/utils/vars.py:182-210`, `:78-89`). Each page is checked by a citation checker that flags citations whose file is missing or whose lines are beyond the end of the cited file in the 2026.2 trees |

## Limits of this study

- **Source code only.** The study rests only on reading source code: kolla-ansible and kolla `23.0.0`,
  ansible-collection-kolla `stable/2026.2` at `ab3f6c2`, and the ansible-core 2.21.7 source. The only Ansible output
  used is its `--list-tags`/`--list-tasks` parse of the playbooks ([Ansible listings](listings/index.md)), produced
  with the `multinode` example inventory, Kolla-Ansible 23.0.0 installed in a virtual environment and the collection on
  the collections path; it runs nothing against a host. The 2026.1 study also evaluated two Jinja conditions with ansible-core 2.20.12 in a local
  playbook on a dummy inventory ([F28](findings.md#f28), [F32](findings.md#f32)); the expressions are unchanged in
  2026.2 and were not evaluated again. The semantics of `kolla_set_configs --check` are read from the
  kolla source ([Kolla images
  §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).
- **No runtime or lab evidence, from either release.** The 2026.1 study used none either. The subjects that only a run
  could settle stay code-only or [NOT AVAILABLE] in 2026.2. They are left for the community to confirm, through an
  [issue on the repository](https://github.com/OzarLand/ozarland-academy/issues):
  - whether `upgrade` or `reconfigure` given `-e kolla_serial=N` really runs unbatched: the CLI adds
    `-e kolla_serial=0` after the user's options (`kolla_ansible/ansible.py:261-266`,
    `kolla_ansible/cli/commands.py:151,300`) and ansible-core keeps the last value (ansible-core 2.21.7
    `lib/ansible/utils/vars.py:182-210`, `:78-89`), so the code says 0 [CODE]; no run has confirmed it
    ([Execution flow §5](../concepts/deployment-execution-flow.md#5-batching-serial-and-its-interaction-with-order));
  - how long the Keystone API is down during the upgrade, when `upgrade` removes the `keystone` container on every
    Keystone host before `keystone_api` starts (`roles/keystone/tasks/upgrade.yml:2-8`): code-only
    ([R36](../risk/risk-register.md#r36));
  - which containers are recreated at the first `deploy` or `reconfigure` with the 2026.2 code: the code says all of
    them, as the `/etc/localtime` mount is gone and a `TZ` variable is added
    (`module_utils/kolla_container_worker.py:742-749`): code-only ([R26](../risk/risk-register.md#r26));
  - the rolling upgrade of RabbitMQ from 4.2 to 4.3 (kolla `kolla/docker/rabbitmq/Dockerfile.j2:29`) on a running
    platform: [NOT AVAILABLE];
  - signal delivery to services behind a shell wrapper that does not `exec` them: [NOT AVAILABLE]
    ([R24](../risk/risk-register.md#r24), [Kolla images §2.6](../concepts/kolla-images.md#26-signals-and-pid-1));
  - libvirt/QEMU and Open vSwitch behaviour across container restarts: [NOT AVAILABLE]
    ([Q1](../troubleshooting/open-questions.md#q1), [Q2](../troubleshooting/open-questions.md#q2),
    [Q3](../troubleshooting/open-questions.md#q3));
  - task-result counts per compute, restart timings and wall time at any number of computes: [NOT AVAILABLE]; only
    work counted from the code is given ([Compute scaling](../concepts/compute-scaling-and-performance.md),
    [Q7](../troubleshooting/open-questions.md#q7));
  - `--limit` fact gathering and `run_once` repeats with `serial`: code-only ([F9](findings.md#f9),
    [F10](findings.md#f10)).
- **There are no timings.** No run is used, so no wall time is known; work can only be counted from the code ([Compute
  scaling](../concepts/compute-scaling-and-performance.md)).
- **No container or VM behaviour is used as evidence.** Every statement about data-plane or VM impact is
  [NOT AVAILABLE].
- **The Podman paths were read in the code only.** `kolla_container_engine: podman` selects the Podman worker
  (`library/kolla_container.py:418-423`). That worker (it now also creates missing bind-mount directories), the `migrate-container-engine`
  playbook and the Podman branches of the roles and of the collection were read; the Podman Python client, Podman
  itself and systemd were not, and no Podman host was used. What they do on a host is [NOT AVAILABLE].
- **The depth of reading varies.** The core services are traced in the pages of the study other than the fact sheets;
  the other roles are covered by the [fact sheets](factsheets/index.md) only.
- **Only one ansible-core version was read.** Kolla-Ansible 2026.2 also accepts ansible-core 2.20
  (`requirements.txt:14`); its behaviour is [NOT AVAILABLE]. ansible-core 2.20.12 was put on disk only to locate the
  2026.1 citations in 2.21.7; no statement rests on it.
- **The galaxy collections were not on disk.** Only ansible-collection-kolla (`openstack.kolla`) was read and put on
  the collections path. `kolla-ansible install-deps` installs both `requirements.yml` and `requirements-core.yml`
  (`kolla_ansible/ansible.py:307-318`); the latter pins galaxy collections such as `community.docker <6` and
  `containers.podman <2` (`requirements-core.yml:18-23`). Their modules were not read, so what they do is
  [NOT AVAILABLE].
- **The kolla image sources were read, not built or run.** From the kolla `23.0.0` repository: the base start path
  (`kolla/docker/base`) and the start scripts of the images listed in [Kolla images](../concepts/kolla-images.md). There is
  still no Swift image and no chrony image. What the scripts do against real services and data is [NOT AVAILABLE].
- **Later fixes are named, not studied.** A fix merged on `stable/2026.2` after `23.0.0` is cited by its commit, with
  the 23.0.0 behaviour it changes; the fixed code was not re-studied.

## Related

- [Conventions and evidence labels](../start/conventions.md) — the definition of [CODE] and [NOT AVAILABLE]
- [What is not known](../troubleshooting/what-is-not-known.md) — everything marked [NOT AVAILABLE], by topic
- [Open questions](../troubleshooting/open-questions.md) — the open questions
- [Technical findings](findings.md) — the headline findings, each with its evidence and its 2026.2 status
- [Per-role fact sheets](factsheets/index.md) — the five fact sheets A–E and how they were checked
- [Ansible listings](listings/index.md) — the `--list-tags` and `--list-tasks` listings used in the validation phase
- [Generated inventory](generated-inventory.md) — the plays and containers generated from the 2026.2 tree
