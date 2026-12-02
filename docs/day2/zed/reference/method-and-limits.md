---
title: Method and limits of the study
description: How the Kolla-Ansible zed-eol sources were read, re-studying the later 2023.1 study backwards and re-checking every statement, and the limits of the study.
tags: [evidence, unknowns, images]
remember:
  - "The study rests only on reading source code: no runtime or lab result is used."
  - "The pages start from the 2023.1 study, one release later: citations of unchanged lines were carried over mechanically and checked by line identity; changed lines and the differences between the two releases were re-read by hand in the Zed sources."
  - "There are no timings: no run is used, so no wall time is known; work can only be counted from the code."
  - "No container or VM behaviour is used as evidence: every statement about data-plane or VM impact is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
  - "The kolla image sources were read, not built or run: what the scripts do against real services and data is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
quiz:
  - q: "Was any run against a host used as evidence for the Zed pages?"
    options: ["Yes: real-Docker lab experiments confirmed the restart behaviour", "No: the study rests only on reading source code"]
    answer: 1
    explain: "The only Ansible output used is the <code>--list-tags</code>/<code>--list-tasks</code> parse of the playbooks, which runs nothing against a host. No runtime or lab result is used."
    see: "limits-of-this-study"
  - q: "What does the study tell you about the impact of a command on running VMs and the data plane?"
    options: ["Nothing established: every such statement is <span class=\"ev ev-na\">NOT AVAILABLE</span>", "It is measured in lab runs of the 2023.1 study, which carry over to Zed"]
    answer: 0
    explain: "No container or VM behaviour is used as evidence, so every statement about data-plane or VM impact is <span class=\"ev ev-na\">NOT AVAILABLE</span>. There are no timings either: work can only be counted from the code."
    see: "limits-of-this-study"
  - q: "How were the statements of the 2023.1 study treated for Zed?"
    options: ["Kept as they were wherever the cited file still exists", "A citation was carried over only when every cited line is unchanged in the same Zed file; everything else, and every difference between the releases, was re-read by hand", "Every 2023.1 statement was kept, since Zed is older and 2023.1 only adds features"]
    answer: 1
    explain: "Citations of unchanged lines were carried over mechanically and checked by line identity; changed or removed lines and the differences listed in the change map were re-read in the Zed sources. 2023.1 also removed things that Zed still has, so nothing is assumed from the later release."
    see: "method"
---

# Method and limits of the study

A source-level study of **Kolla-Ansible `zed-eol`** (`openstack/kolla-ansible`, tag `zed-eol`, 15.x series, commit
`b1527cd`). It covers how Kolla-Ansible orchestrates an OpenStack platform, what each tag really executes, how runs
scale with the number of compute nodes, and what Kolla-Ansible commands do to a running production platform.

The pages were re-studied from the study of `2023.1-eol`, the **next** release: Zed is studied backwards, removing or
rewording what 2023.1 added and putting back what 2023.1 removed. Each conclusion is labelled with its evidence level:
**[CODE]** or **[NOT AVAILABLE]** (see [Evidence labels](../start/conventions.md#evidence-labels)).

> [!NOTE]
> **Key answers**
>
> - **Sources:** kolla-ansible, kolla and ansible-collection-kolla at `zed-eol`, and ansible-core 2.13.13
>   ([Sources](#sources)).
> - **How the Zed pages were made:** citations of lines that are unchanged in the Zed tree were carried over
>   mechanically from the 2023.1 study and checked by line identity; changed lines, removed files and the differences
>   between the two releases were re-read by hand in the Zed sources ([Method](#method)).
> - **Limits of the study:** source code only and no timings; every statement about data-plane or VM impact is
>   [NOT AVAILABLE]. No runtime or lab result is used ([Limits of this study](#limits-of-this-study)).

## Sources

| Source | Version |
|---|---|
| kolla-ansible | tag `zed-eol` (15.x series, commit `b1527cd`, 2024-10-09); `openstack_release: "zed"` (`group_vars/all.yml:578`). A `zed-eom` tag (end of maintenance) also exists; `zed-eol`, the last state of the branch, is the one studied |
| kolla (image repository) | tag `zed-eol` (commit `ea0bfb6`) |
| ansible-collection-kolla | tag `zed-eol` (commit `7802f5f`); kolla-ansible's `requirements.yml` pins the `unmaintained/zed` branch |
| ansible-core | 2.13.13, the last 2.13 release. `tools/kolla-ansible:10-11` accepts 2.12 to 2.13; only 2.13.13 was read, so whether 2.12 behaves the same is [NOT AVAILABLE] |

The 2023.1 sources (kolla-ansible, kolla and ansible-collection-kolla `2023.1-eol`, ansible-core 2.14.18) were read only
to see what differs. No statement about Zed rests on them.

## Method

| Phase | What was done |
|---|---|
| 1. Source exploration (earlier studies) | The Ussuri study read the CLI, `site.yml`, `nova.yml`, `gather-facts.yml`, `group_vars/all.yml`, the `kolla_docker`/`kolla_toolbox` modules, `merge_configs`, filters, and the `common`, `nova`, `nova-cell`, `neutron`, `openvswitch` and service-* helper roles in full, plus the kolla image start path and one-shot containers; the 2023.1 study re-read them in its own tag. These phases set the structure and the questions of the pages, not their answers |
| 2. Change map | The two tags were diffed (`diff -r` without `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`: 296 entries in kolla-ansible, 67 in kolla, 20 in the collection). The result is a working map of the differences 2023.1 → Zed (`research/zed/change-map.md`, items X1–X16), of the pages each one touches, and of the points left for the community to confirm |
| 3. Mechanical carry-over | Each 2023.1 `path:line` citation was carried over to the Zed tree only when every cited line is textually unchanged in the same file (line identity through a line diff of the two files); its line numbers were rewritten. Helper passes then re-pointed short paths to the file the page names, blocks found verbatim elsewhere in the file, and blocks with small text changes, each kept on a review list |
| 4. Re-study | Every citation the carry-over could not settle (910 of 3577: changed, removed or ambiguous) and every item of the change map was re-read by hand in the Zed sources, and the statement rewritten when the behaviour differs. A statement whose evidence does not exist in Zed was removed, rewritten or labelled [NOT AVAILABLE]. The main differences were each checked in the code: containers are not wrapped in systemd units, Docker's `unless-stopped` policy keeps them running (`group_vars/all.yml:125`, `module_utils/kolla_docker_worker.py:583-593`); MariaDB and RabbitMQ are plain plays of `site.yml` whose handlers restart the nodes (`site.yml:383-390,443-480`); there is no `validate-config` command; Skydive exists and Skyline does not; Kolla's own Keystone calls use system scope (`group_vars/all.yml:895-900`). The container engine is Docker only (`kolla_container_engine` defaults to `docker`, `group_vars/all.yml:100`) |
| 5. Kolla image sources | Re-read in kolla `zed-eol` where they differ from `2023.1-eol`: `set_configs.py` has no "defaults state" handling, the RabbitMQ image is RabbitMQ 3.10 with Erlang 25, the kolla-toolbox image installs ansible-core 2.13 |
| 6. Generated material | Regenerated from the Zed tree, not edited by hand: [Generated inventory](generated-inventory.md) (`tools/extract_kolla_inventory.py`), the service cards of the [component pages](../components/index.md) (`tools/service_cards.py`) and the [Ansible listings](listings/index.md) (ansible-core 2.13.13) |
| 7. Dependency, performance and operational analysis | Re-done on Zed from the role sources. Risk IDs, finding IDs, question IDs and anchors are kept from the 2023.1 study; an item that does not hold in Zed keeps its entry and says so, with the code |
| 8. Validation | ansible-core 2.13.13: `--list-tags`/`--list-tasks` listings of the real playbook ([Ansible listings](listings/index.md)); loop-notify, tag inheritance, `run_once` with `serial`, handler and loop semantics read in the ansible-core 2.13.13 source. Each page is checked by a citation checker: every `path:line` must exist in the Zed trees |

## Limits of this study

- **Source code only.** The study rests only on reading source code: kolla-ansible, kolla and
  ansible-collection-kolla `zed-eol`, and the ansible-core 2.13.13 source. The only Ansible output used is its
  `--list-tags`/`--list-tasks` parse of the playbooks ([Ansible listings](listings/index.md)), which runs nothing
  against a host. The semantics of `kolla_set_configs --check` are read from the kolla source ([Kolla images
  §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).
- **A mechanical carry-over checks text, not behaviour.** A citation carried over by line identity shows that the
  cited lines are the same in Zed; the statement built on them was re-read only when the page was flagged by the
  carry-over or by the change map. Unchanged lines in a changed context (another caller, another default) can still
  be missed; report them through an [issue on the repository](https://github.com/OzarLand/ozarland-academy/issues).
- **No runtime or lab evidence.** No run, from any release, is used. The subjects that would need one stay code-only or
  [NOT AVAILABLE]:
  - signal delivery to services behind a shell wrapper that does not `exec` them: [NOT AVAILABLE]
    ([R24](../risk/risk-register.md#r24), [Kolla images §2.6](../concepts/kolla-images.md#26-signals-and-pid-1));
  - `kolla_set_configs` and `kolla_docker` behaviour (check exit codes, restart and recreate): code-only
    ([F14](findings.md#f14),
    [Kolla images §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes),
    [F3](findings.md#f3));
  - what the Docker daemon restarts after a host reboot (Zed relies on the `unless-stopped` policy, not on systemd
    units): [NOT AVAILABLE];
  - libvirt/QEMU and Open vSwitch behaviour across container restarts: [NOT AVAILABLE]
    ([Q1](../troubleshooting/open-questions.md#q1), [Q2](../troubleshooting/open-questions.md#q2),
    [Q3](../troubleshooting/open-questions.md#q3));
  - task-result counts per compute, restart timings and wall time at 3, 10 and 30 computes: [NOT AVAILABLE]; only work
    counted from the code is given ([Compute scaling](../concepts/compute-scaling-and-performance.md),
    [Q7](../troubleshooting/open-questions.md#q7));
  - `--limit` fact gathering and `run_once` repeats with `serial`: code-only ([F9](findings.md#f9),
    [F10](findings.md#f10)).
- **There are no timings.** No run is used, so no wall time is known; work can only be counted from the code ([Compute
  scaling](../concepts/compute-scaling-and-performance.md)).
- **No container or VM behaviour is used as evidence.** Every statement about data-plane or VM impact is
  [NOT AVAILABLE].
- **The depth of reading varies.** The core services are traced in the pages of the study other than the fact sheets;
  the other roles are covered by the [fact sheets](factsheets/index.md) only.
- **Only one ansible-core version was read.** Kolla-Ansible Zed also accepts Ansible 2.12
  (`tools/kolla-ansible:10-11`); its behaviour is [NOT AVAILABLE].
- **The kolla image sources were read, not built or run.** From the kolla `zed-eol` repository: the base start path
  (`docker/base`: `Dockerfile.j2`, `start.sh`, `set_configs.py`, `copy_cacerts.sh`, `httpd_setup.sh`, `sudoers`,
  healthcheck scripts) and the start scripts of the images listed in [Kolla images](../concepts/kolla-images.md) (Nova,
  Neutron, Open vSwitch, OVN, Keystone, Glance, Placement, Cinder, Heat, Horizon, Barbican, Octavia, Manila, Swift,
  MariaDB, RabbitMQ, memcached, HAProxy, keepalived incl. `check_alive.sh`, fluentd, cron, kolla-toolbox, iscsid,
  tgtd; the Ussuri chrony image does not exist in Zed). Of the other images only the `ironic-api` bootstrap branch
  and the `bifrost-deploy` `ENTRYPOINT`/`CMD` were read, and every Dockerfile was searched for `HEALTHCHECK` and for
  `ENTRYPOINT`/`CMD` overrides. What the scripts do against real services and data is [NOT AVAILABLE].

## Related

- [Conventions and evidence labels](../start/conventions.md) — the definition of [CODE] and [NOT AVAILABLE]
- [What is not known](../troubleshooting/what-is-not-known.md) — everything marked [NOT AVAILABLE], by topic
- [Open questions](../troubleshooting/open-questions.md) — the open questions
  [Q1–Q14](../troubleshooting/open-questions.md#q1)
- [Technical findings](findings.md) — the fifteen headline findings, each with its evidence and its Zed status
- [Per-role fact sheets](factsheets/index.md) — the five fact sheets and how they were checked
- [Ansible listings](listings/index.md) — the `--list-tags` and `--list-tasks` listings used in the validation phase
