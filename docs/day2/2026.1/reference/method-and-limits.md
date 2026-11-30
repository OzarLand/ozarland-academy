---
title: Method and limits of the study
description: How the Kolla-Ansible 22.2.0 (2026.1) sources were read, starting from the 2025.1 study and re-checking every statement, and the limits of the study.
tags: [evidence, unknowns, images]
remember:
  - "The study rests only on reading source code: no runtime or lab result is used, from 2025.1 or from 2026.1."
  - "Every statement was re-checked against the 2026.1 sources; nothing is carried over from 2025.1, from 2025.2, from later commits of stable/2026.1 or from documentation the code does not confirm."
  - "2026.1 is still maintained, so there is no -eom tag: the study reads the 22.2.0 point release; fixes merged on stable/2026.1 after it are named, not studied."
  - "The study goes straight from 2025.1 to 2026.1, two SLURP releases; 2025.2 was not studied."
  - "Only ansible-core 2.20.12 was read: Kolla-Ansible 2026.1 also accepts 2.19 (except 2.19.0), whose behaviour is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
quiz:
  - q: "Was any run against a host used as evidence for the 2026.1 pages?"
    options: ["Yes: the Ansible listings were produced by running the playbooks against a lab", "No: the study rests only on reading source code"]
    answer: 1
    explain: "The only Ansible output used is the ansible-core 2.20.12 <code>--list-tags</code>/<code>--list-tasks</code> parse of the playbooks, and two Jinja conditions evaluated in a local playbook on a dummy inventory (F28, F32); none of it runs against a host. No runtime or lab result is used, from 2025.1 or from 2026.1."
    see: "limits-of-this-study"
  - q: "Which Kolla-Ansible code does the 2026.1 study describe?"
    options: ["The tip of the stable/2026.1 branch on the day each page was written", "The 22.2.0 tag, the last point release of 2026.1 when the study was made", "The first 2026.1 release, 22.0.0"]
    answer: 1
    explain: "2026.1 is still maintained and has no <code>-eom</code> tag. The study is pinned to the <code>22.2.0</code> tag so that every citation can be checked. Fixes merged on <code>stable/2026.1</code> after that tag are named on the pages that need them, as fixed after 22.2.0."
    see: "sources"
  - q: "Does <code>kolla-ansible upgrade -e kolla_serial=30%</code> upgrade the hosts in batches in 2026.1?"
    options: ["Yes: the user's <code>-e</code> always wins", "No: the CLI adds <code>-e kolla_serial=0</code> after the user's options, and ansible-core keeps the last value"]
    answer: 1
    explain: "As in 2025.1, the CLI puts its own extra vars after the user's <code>-e</code> options, and <code>upgrade</code> always sets <code>kolla_serial=0</code>. ansible-core 2.20.12 merges the <code>-e</code> options in order, a later value replacing an earlier one, so the plays see 0 <span class=\"ev ev-code\">CODE</span>. No run has confirmed it."
    see: "limits-of-this-study"
---

# Method and limits of the study

A source-level study of **Kolla-Ansible `22.2.0`**, the 2026.1 (Gazpacho) series (`openstack/kolla-ansible`, tag
`22.2.0`, commit `a3badc9`). It covers how Kolla-Ansible orchestrates an OpenStack platform, what each tag really
executes, how runs scale with the number of compute nodes, and what Kolla-Ansible commands do to a running production
platform.

The pages were re-studied from the earlier study of `2025.1-eom`: every 2025.1 citation was looked up in the 2026.1
sources and every statement was re-read there. Nothing is carried over from 2025.1, from 2025.2, from later commits of
`stable/2026.1` or from documentation that the code does not confirm. Each conclusion is labelled with its evidence
level: **[CODE]** or **[NOT AVAILABLE]** (see [Evidence labels](../start/conventions.md#evidence-labels)).

> [!NOTE]
> **Key answers**
>
> - **Sources:** kolla-ansible and kolla at the `22.2.0` tag, ansible-collection-kolla on `stable/2026.1` at commit
>   `0662888`, and ansible-core 2.20.12 ([Sources](#sources)).
> - **Why a point release:** 2026.1 is still maintained, so it has no `-eom` tag. The study is pinned to the last
>   point release, `22.2.0`; fixes merged after it are named, not studied ([Sources](#sources)).
> - **2025.2 was skipped:** 2025.1 and 2026.1 are both SLURP releases, so an upgrade may skip 2025.2, and the study
>   does the same. The changes of 2025.2 are part of what changed between the two studied trees ([Method](#method)).
> - **How the 2026.1 pages were made:** each 2025.1 page gave the structure and the questions; each of its
>   `path:line` citations was looked up in the 2026.1 sources and every statement was re-read there, guided by a map of
>   the changes between the two trees ([Method](#method)).
> - **Limits of the study:** source code only and no timings; every statement about data-plane or VM impact is
>   [NOT AVAILABLE]. The points that only a run can settle are listed, among them what an upgrade does with a 2025.1
>   inventory ([Limits of this study](#limits-of-this-study)).

## Sources

| Source | Version |
|---|---|
| kolla-ansible | tag `22.2.0` (2026.1 series, commit `a3badc9`, 2026-09-03); `openstack_release: "2026.1"` (`group_vars/all/common.yml:310`) |
| kolla (image repository) | tag `22.2.0` (commit `c4e2308`) |
| ansible-collection-kolla | branch `stable/2026.1` at commit `0662888` (2026-11-23). The collection has no 2026.1 tag; kolla-ansible's `requirements.yml` pins the branch (`requirements.yml:3-5`), so this is what `kolla-ansible install-deps` installed when the study was made |
| ansible-core | 2.20.12, the last 2.20 release. kolla-ansible requires `ansible-core>=2.19,!=2.19.0,<2.21` (`requirements.txt:14`); only 2.20.12 was read, so whether 2.19 behaves the same is [NOT AVAILABLE] |

Changed from 2025.1: the 2025.1 study read the `2025.1-eom` tags (kolla-ansible commit `7222f0f`, kolla `c4b53a2`,
collection `09189c7`) and ansible-core 2.18.20. Those sources, and ansible-core 2.18.20, were read only to see what
changed, mostly with `git diff` of the two tags. No statement about 2026.1 rests on them.

**After 22.2.0.** When the study was made, `stable/2026.1` had 50 commits after the tag (at `67b91cb`, 2026-11-30).
They are not part of the study. A few fix behaviour that the pages describe, for example `kolla-ansible check`
missing unhealthy containers; the pages that need them name the commit and say "fixed after 22.2.0"
([Known bugs and limitations](../troubleshooting/known-bugs-and-limitations.md)).

## Method

| Phase | What was done |
|---|---|
| 1. Source exploration (earlier studies) | The Ussuri study read the CLI, `site.yml`, `nova.yml`, `gather-facts.yml`, the group variables, the container and toolbox modules, `merge_configs`, filters, and the `common`, `nova`, `nova-cell`, `neutron`, `openvswitch` and service-* helper roles in full, plus the kolla image start path and one-shot containers; the 2023.1, 2024.1 and 2025.1 studies re-read them in their own tags. These phases set the structure and the questions of the pages, not their answers |
| 2. Change map | Before the pages were written, the two tags were diffed in the parts of the code that decide what Day-2 commands do (1481 files changed under `ansible/`). The result is a working map of the cross-cutting changes 2025.1 → 2026.1 (`research/2026.1/change-map.md`, items X1–X20, each with 2026.1 citations, and one item per lot after that), of the 2025.1 pages each change touches, and of the points left for the community to confirm. It is used as a map only: every statement of a page is re-verified in the 2026.1 code |
| 3. Re-study | Each page starts from its 2025.1 page for its structure and its questions, never for its answers. Every 2025.1 `path:line` citation was looked up in the 2026.1 sources: a script searched the cited text in the 2026.1 file (or in the file that replaced it) and proposed the new lines; every proposal that was not an exact match, and every citation it could not place, was re-read by hand. Every statement was re-read there too, since the same lines do not prove the same behaviour. A statement that no longer holds says so, with the code; one that could not be re-verified was dropped or labelled [NOT AVAILABLE]. The main structural changes were each checked in the code, for example: the defaults moved from `group_vars/all.yml` to 52 files under `group_vars/all/`, so the 488 citations of the old file needed a new target; the `common` role is split into `logs`, `kolla_toolbox`, `cron` and `fluentd` (`site.yml:84-140`); the `kolla_toolbox` module now runs `ansible-runner` inside the container (`library/kolla_toolbox.py:355-419`); ProxySQL is the only database load balancer (`group_vars/all/proxysql.yml:2`, `group_vars/all/mariadb.yml:41`); every API runs under uWSGI |
| 4. Kolla image sources | Re-read in kolla `22.2.0`: the base start path and the start scripts of the images listed in [Kolla images §1](../concepts/kolla-images.md#1-scope-and-method), with `git diff` of `docker/base` against `2025.1-eom` (`set_configs.py` +22 lines: a `directories` key in `config.json`). The base images move to Rocky Linux 10, CentOS Stream 10 and Debian trixie (kolla `kolla/common/config.py:28-31`) |
| 5. Generated material | Regenerated from the 2026.1 tree, not edited by hand: [Generated inventory](generated-inventory.md) (`tools/extract_kolla_inventory.py`; 69 plays, 154 containers), the [Ansible listings](listings/index.md) (ansible-core 2.20.12) and the service cards of the component pages (`tools/service_cards.py`, run with the `multinode` inventory parsed by ansible-core 2.20.12). The 2025.1 listings, ansible-core 2.18.20 output, do not carry over |
| 6. Dependency, performance and operational analysis | Re-done on 2026.1 from the role sources. Risk IDs, finding IDs, question IDs and anchors are kept; an item that no longer holds in 2026.1 keeps its entry and says so, with the code |
| 7. Validation | ansible-core 2.20.12: `--list-tags`/`--list-tasks` listings of the unmodified playbooks ([Ansible listings](listings/index.md)); play and batch semantics read in the ansible-core 2.20.12 source, for example the order in which `-e` options are merged (`lib/ansible/utils/vars.py:182-210`, `:78-89`). Each page is checked by a citation checker that flags line ranges beyond the end of the cited file; each flagged citation was corrected against the 2026.1 file |

## Limits of this study

- **Source code only.** The study rests only on reading source code: kolla-ansible and kolla `22.2.0`,
  ansible-collection-kolla `stable/2026.1` at `0662888`, and the ansible-core 2.20.12 source. The only Ansible output
  used is its `--list-tags`/`--list-tasks` parse of the playbooks ([Ansible listings](listings/index.md)), produced
  with the `multinode` example inventory, Kolla-Ansible 22.2.0 installed in a virtual environment and the collection on
  the collections path; it runs nothing against a host. Two Jinja conditions were also evaluated with ansible-core
  2.20.12 in a local playbook on a dummy inventory, to settle how the engine reads them: the `iscsid` expression
  ([F28](findings.md#f28)) and the `| bool` test on the cell settings ([F32](findings.md#f32)); that touches no host
  and no cloud. The semantics of `kolla_set_configs --check` are read from the
  kolla source ([Kolla images
  §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).
- **No runtime or lab evidence, from either release.** The 2025.1 study used none either. The subjects that only a run
  could settle stay code-only or [NOT AVAILABLE] in 2026.1. They are left for the community to confirm, through an
  [issue on the repository](https://github.com/OzarLand/ozarland-academy/issues):
  - whether `upgrade` or `reconfigure` given `-e kolla_serial=N` really runs unbatched: the CLI adds
    `-e kolla_serial=0` after the user's options (`kolla_ansible/ansible.py:261-266`,
    `kolla_ansible/cli/commands.py:151,300`) and ansible-core keeps the last value (ansible-core 2.20.12
    `lib/ansible/utils/vars.py:182-210`, `:78-89`), so the code says 0 [CODE]; no run has confirmed it
    ([Execution flow §5](../concepts/deployment-execution-flow.md#5-batching-serial-and-its-interaction-with-order));
  - what an upgrade does with a 2025.1 inventory, where the groups `kolla-logs` and `kolla-toolbox` have their old
    names: the `logs` and `kolla_toolbox` plays then match no host (`site.yml:84-112`) and no precheck reports it, so
    the next task that uses the `kolla_toolbox` module may fail on the 2025.1 toolbox image
    (`library/kolla_toolbox.py:369-376`): code-only ([F23](findings.md#f23), [Q24](../troubleshooting/open-questions.md#q24));
  - which containers restart at the first `deploy` or `reconfigure` after an upgrade from 2025.1, when many rendered
    files change (for example the RabbitMQ prefetch, `group_vars/all/common.yml:297`): code-only
    ([Q20](../troubleshooting/open-questions.md#q20), [R26](../risk/risk-register.md#r26));
  - the rolling upgrade of MariaDB from 10.11 to 11.4 (kolla `docker/mariadb-server/Dockerfile.j2:46`) and the move of
    the API services from Apache to uWSGI on a running platform: [NOT AVAILABLE];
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
  (`library/kolla_container.py:411-416`). That worker (changed by 33 lines since 2025.1), the `migrate-container-engine`
  playbook and the Podman branches of the roles and of the collection were read; the Podman Python client, Podman
  itself and systemd were not, and no Podman host was used. What they do on a host is [NOT AVAILABLE].
- **The depth of reading varies.** The core services are traced in the pages of the study other than the fact sheets;
  the other roles are covered by the [fact sheets](factsheets/index.md) only.
- **Only one ansible-core version was read.** Kolla-Ansible 2026.1 also accepts ansible-core 2.19 from 2.19.1
  (`requirements.txt:14`); its behaviour is [NOT AVAILABLE]. ansible-core 2.18.20 was put on disk only to locate the
  2025.1 citations in 2.20.12; no statement rests on it.
- **The galaxy collections were not on disk.** Only ansible-collection-kolla (`openstack.kolla`) was read and put on
  the collections path. `kolla-ansible install-deps` installs both `requirements.yml` and `requirements-core.yml`
  (`kolla_ansible/ansible.py:307-318`); the latter pins galaxy collections such as `community.docker <5` and
  `containers.podman <2` (`requirements-core.yml:18-23`). Their modules were not read, so what they do is
  [NOT AVAILABLE].
- **The kolla image sources were read, not built or run.** From the kolla `22.2.0` repository: the base start path
  (`docker/base`) and the start scripts of the images listed in [Kolla images](../concepts/kolla-images.md). There is
  still no Swift image and no chrony image. What the scripts do against real services and data is [NOT AVAILABLE].
- **Later fixes are named, not studied.** A fix merged on `stable/2026.1` after `22.2.0` is cited by its commit, with
  the 22.2.0 behaviour it changes; the fixed code was not re-studied.

## Related

- [Conventions and evidence labels](../start/conventions.md) — the definition of [CODE] and [NOT AVAILABLE]
- [What is not known](../troubleshooting/what-is-not-known.md) — everything marked [NOT AVAILABLE], by topic
- [Open questions](../troubleshooting/open-questions.md) — the open questions
- [Technical findings](findings.md) — the headline findings, each with its evidence and its 2026.1 status
- [Per-role fact sheets](factsheets/index.md) — the five fact sheets A–E and how they were checked
- [Ansible listings](listings/index.md) — the `--list-tags` and `--list-tasks` listings used in the validation phase
- [Generated inventory](generated-inventory.md) — the plays and containers generated from the 2026.1 tree
