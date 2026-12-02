---
title: Method and limits of the study
description: How the Kolla-Ansible 21.3.0 sources were read, starting from the 2025.1 study, and the limits of the study.
tags: [evidence, unknowns, images]
remember:
  - "The study rests only on reading source code: no runtime or lab result is used, from 2025.1 or from 2025.2."
  - "Citations of unchanged lines were carried over mechanically from the 2025.1 study and checked by line identity; changed lines and the changes between the two releases were re-read by hand."
  - "The study goes forward from 2025.1 by one release; 2025.2 is not a SLURP release."
  - "There are no timings: no run is used, so no wall time is known; work can only be counted from the code."
  - "Only ansible-core 2.19.15 was read: Kolla-Ansible 2025.2 also accepts 2.18, whose behaviour is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
quiz:
  - q: "Was any run against a host used as evidence for the 2025.2 pages?"
    options: ["Yes: the Ansible listings were produced by running the playbooks against a lab", "No: the study rests only on reading source code"]
    answer: 1
    explain: "The only Ansible output used is the ansible-core 2.19.15 <code>--list-tags</code>/<code>--list-tasks</code> parse of the playbooks, which runs nothing against a host. No runtime or lab result is used, from 2025.1 or from 2025.2."
    see: "limits-of-this-study"
  - q: "Does <code>kolla-ansible upgrade -e kolla_serial=30%</code> upgrade the hosts in batches in 2025.2?"
    options: ["Yes: the user's <code>-e</code> always wins", "No: the CLI adds <code>-e kolla_serial=0</code> after the user's options, and ansible-core keeps the last value"]
    answer: 1
    explain: "The CLI puts its own extra vars after the user's <code>-e</code> options, and <code>upgrade</code> always sets <code>kolla_serial=0</code>. ansible-core merges the <code>-e</code> options in order, a later value replacing an earlier one, so the plays see 0 <span class=\"ev ev-code\">CODE</span>. No run has confirmed it."
    see: "limits-of-this-study"
  - q: "How were the citations of the 2025.1 study treated for 2025.2?"
    options: ["Kept when the cited file still exists", "Carried over mechanically only when every cited line is textually unchanged; every other citation, and every page touched by a change between the releases, was re-read by hand", "Every statement was re-run on a lab"]
    answer: 1
    explain: "A tool carried a citation over only when each cited line is unchanged in the same file of the 2025.2 tree (line identity). Changed lines, removed files and the changes listed in the change map were re-read by hand in the 2025.2 sources."
    see: "method"
---

# Method and limits of the study

A source-level study of **Kolla-Ansible `21.3.0`** (`openstack/kolla-ansible`, tag `21.3.0`, 21.x series,
commit `50d85c5`), the last point release of 2025.2 (Flamingo). It covers how Kolla-Ansible orchestrates an OpenStack
platform, what each tag really executes, how runs scale with the number of compute nodes, and what Kolla-Ansible
commands do to a running production platform.

The pages were re-studied from the 2025.1 study (`2025.1-eom`), forward by one release. Each conclusion is labelled
with its evidence level: **[CODE]** or **[NOT AVAILABLE]** (see [Evidence labels](../start/conventions.md#evidence-labels)).

> [!NOTE]
> **Key answers**
>
> - **Sources:** kolla-ansible and kolla at `21.3.0`, ansible-collection-kolla `stable/2025.2` at `30de60c`, and
>   ansible-core 2.19.15 ([Sources](#sources)).
> - **Pinned to the last point release:** 2025.2 is still maintained, so it has no `-eom` tag. Fixes merged on
>   `stable/2025.2` after `21.3.0` are named where they matter, not studied ([Sources](#sources)).
> - **How the 2025.2 pages were made:** citations of unchanged lines were carried over mechanically from the 2025.1
>   study and checked by line identity; changed lines, removed files and the changes between the two releases were
>   re-read by hand ([Method](#method)).
> - **Limits of the study:** source code only and no timings; every statement about data-plane or VM impact is
>   [NOT AVAILABLE] ([Limits of this study](#limits-of-this-study)).

## Sources

| Source | Version |
|---|---|
| kolla-ansible | tag `21.3.0` (21.x series, commit `50d85c5`, 2026-08-31); `openstack_release: "2025.2"` (`group_vars/all/common.yml:308`) |
| kolla (image repository) | tag `21.3.0` (commit `7fdda0c`) |
| ansible-collection-kolla | no 2025.2 tag; kolla-ansible's `requirements.yml` pins the `stable/2025.2` branch, read at commit `30de60c` (2026-11-23) |
| ansible-core | 2.19.15, the last 2.19. kolla-ansible requires `ansible-core>=2.18,!=2.19.0,<2.20` (`requirements.txt:14`); only 2.19.15 was read, so whether 2.18 behaves the same is [NOT AVAILABLE] |

Compared with: the 2025.1 study read the `2025.1-eom` tags (kolla-ansible commit `7222f0f`, kolla `c4b53a2`, collection
`09189c7`) and ansible-core 2.18.20. Those sources were read only to see what changed, with `diff` of the two trees. No
statement about 2025.2 rests on them. `2025.1-eom` (2026-10-22) is later than `21.3.0` (2026-08-31): a few fixes
backported to 2025.1 after August 2026 are not in 21.3.0, and the pages do not carry them over. `stable/2025.2` has 24
commits after `21.3.0`; the operator-visible fixes among them are named, not studied (change map X19).

## Method

| Phase | What was done |
|---|---|
| 1. Source exploration (earlier studies) | The Ussuri study read the CLI, `site.yml`, `nova.yml`, `gather-facts.yml`, the group variables, the container and toolbox modules, `merge_configs`, filters, and the `common`, `nova`, `nova-cell`, `neutron`, `openvswitch` and service-* helper roles in full, plus the kolla image start path and one-shot containers; the 2023.1, 2024.1 and 2025.1 studies re-read them in their own tags. These phases set the structure and the questions of the pages |
| 2. Change map | The two trees were diffed (`diff -r`, without `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`) in the parts of the code that decide what Day-2 commands do. The result is a working map of the cross-cutting changes 2025.1 → 2025.2 (`research/2025.2/change-map.md`, items X1–X19, each with 2025.2 citations), of the 2025.1 pages each change touches, and of the points that need a run |
| 3. Mechanical carry-over | A tool carried each `path:line` citation of the 2025.1 pages over to the 2025.2 tree only when every cited line is textually unchanged in the same file (line identity), or found unchanged and unique at another place (another line of the same file, one of the `group_vars/all/*.yml` files that replace `group_vars/all.yml`, or a moved file with the same name). About 78 % of the citations were carried over this way. Unchanged lines do not prove unchanged behaviour: the change-map items were then applied to every page they touch |
| 4. Re-study by hand | Every other citation (changed lines, removed files, ambiguous paths) was looked up and re-read in the 2025.2 sources, and the statement fixed when the behaviour changed; a statement whose evidence is gone was rewritten, removed or labelled [NOT AVAILABLE]. The release identity (tags, versions, `openstack_release`, quizzes) was replaced on every page. Finding, risk and question IDs are kept; an item that does not hold in 2025.2 says so, and new items take the next free numbers |
| 5. Kolla image sources | Re-read in kolla `21.3.0` where the image start path or a start script changed (MariaDB moved to `docker/mariadb-server`, RabbitMQ to one `docker/rabbitmq` directory, Rocky Linux 10 base) |
| 6. Generated material | Regenerated from the 2025.2 tree, not edited by hand: [Generated inventory](generated-inventory.md) (`tools/extract_kolla_inventory.py`), the [Ansible listings](listings/index.md) and the service cards of the component pages (`tools/service_cards.py`) |
| 7. Validation | Each page is passed through a citation checker (every `path:line` must exist in the 2025.2 trees, within the length of the cited file) and the site checks (`tools/site/check_docs.py`, `tools/site/check_learning.py`) |

## Limits of this study

- **Source code only.** The study rests only on reading source code: kolla-ansible, kolla and
  ansible-collection-kolla `stable/2025.2`, and the ansible-core 2.19.15 source. The only Ansible output used is its
  `--list-tags`/`--list-tasks` parse of the playbooks ([Ansible listings](listings/index.md)), produced with the
  `multinode` example inventory, Kolla-Ansible 2025.2 installed in a virtual environment and ansible-collection-kolla
  `21.3.0` on the collections path; it runs nothing against a host. The semantics of `kolla_set_configs --check`
  are read from the kolla source ([Kolla images
  §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).
- **No runtime or lab evidence, from either release.** The 2025.1 study used none either. The subjects that only a run
  could settle stay code-only or [NOT AVAILABLE] in 2025.2:
  - whether `upgrade` or `reconfigure` given `-e kolla_serial=N` really runs unbatched: the CLI adds
    `-e kolla_serial=0` after the user's options (`kolla_ansible/ansible.py:261-266`,
    `kolla_ansible/cli/commands.py:136,278`) and ansible-core keeps the last value (ansible-core 2.19.15
    `lib/ansible/utils/vars.py:78-89, :182-212`), so the code says 0 [CODE]; no run has confirmed it
    ([Execution flow §5](../concepts/deployment-execution-flow.md#5-batching-serial-and-its-interaction-with-order));
  - which containers restart at the first `deploy` or `reconfigure` after an upgrade from 2025.1, when the images move
    to a new base (Rocky Linux 10, MariaDB 11.4, RabbitMQ 4.1) and several roles move to uWSGI: code-only
    ([F3](findings.md#f3), [F14](findings.md#f14));
  - the rolling upgrade of Galera from MariaDB 10.11 to 11.4, with the SST switched to `rsync` during the run
    (`roles/mariadb/tasks/upgrade.yml:2-22`), and the removal of the HAProxy path to MariaDB (ProxySQL only,
    `group_vars/all/mariadb.yml:32`, `group_vars/all/proxysql.yml:2`): [NOT AVAILABLE];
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
  (`library/kolla_container.py:411-416`). That worker, the
  `migrate-container-engine` playbook and the Podman branches of the roles were read; the Podman Python client, Podman
  itself and systemd were not, and no Podman host was used. What they do on a host is [NOT AVAILABLE].
- **The depth of reading varies.** The core services are traced in the pages of the study other than the fact sheets;
  the other roles are covered by the [fact sheets](factsheets/index.md) only.
- **Only one ansible-core version was read.** Kolla-Ansible 2025.2 also accepts ansible-core 2.18
  (`requirements.txt:14`); its behaviour is [NOT AVAILABLE]. ansible-core 2.18.20 was put on disk only to locate the
  2025.1 citations in 2.19.15; no statement rests on it.
- **The galaxy collections were not on disk.** Only ansible-collection-kolla (`openstack.kolla`) was read and put on
  the collections path. `kolla-ansible install-deps` installs both `requirements.yml` and `requirements-core.yml`
  (`kolla_ansible/ansible.py:307-318`); the latter pins galaxy collections such as `community.docker <5` and
  `containers.podman <2` (`requirements-core.yml:18-23`). Their modules were not read, so what they do is
  [NOT AVAILABLE].
- **The kolla image sources were read, not built or run.** From the kolla `21.3.0` repository: the base start path
  (`docker/base`) and the start scripts of the images listed in [Kolla images](../concepts/kolla-images.md). There is
  no Swift image any more (no `docker/swift` directory) and still no chrony image. What the scripts do against real
  services and data is [NOT AVAILABLE].

## Related

- [Conventions and evidence labels](../start/conventions.md) — the definition of [CODE] and [NOT AVAILABLE]
- [What is not known](../troubleshooting/what-is-not-known.md) — everything marked [NOT AVAILABLE], by topic
- [Open questions](../troubleshooting/open-questions.md) — the open questions
- [Technical findings](findings.md) — the headline findings, each with its evidence and its 2025.2 status
- [Per-role fact sheets](factsheets/index.md) — the five fact sheets A–E and how they were checked
- [Ansible listings](listings/index.md) — the `--list-tags` and `--list-tasks` listings used in the validation phase
- [Generated inventory](generated-inventory.md) — the plays and containers generated from the 2025.2 tree
