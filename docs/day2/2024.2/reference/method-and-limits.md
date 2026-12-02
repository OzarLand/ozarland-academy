---
title: Method and limits of the study
description: How the Kolla-Ansible 2024.2-eol pages were made from the 2024.1 study, which citations were carried over mechanically and which statements were re-read by hand, and the limits of the study.
tags: [evidence, unknowns, images]
remember:
  - "The study rests only on reading source code: no runtime or lab result is used, from 2024.1 or from 2024.2."
  - "Citations of unchanged lines were carried over mechanically from the 2024.1 study and checked by line identity; changed lines and the change-map items X1–X19 were re-read by hand in the 2024.2 code."
  - "There are no timings: no run is used, so no wall time is known; work can only be counted from the code."
  - "The Podman paths were read in the code only; how Podman and systemd behave on a host is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
  - "Only ansible-core 2.17.14 was read: Kolla-Ansible 2024.2 also accepts 2.16, whose behaviour with these playbooks was not re-read. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
quiz:
  - q: "Was any run against a host used as evidence for the 2024.2 pages?"
    options: ["Yes: the Ansible listings were produced by running the playbooks against a lab", "No: the study rests only on reading source code"]
    answer: 1
    explain: "The only Ansible output used is the ansible-core 2.17.14 <code>--list-tags</code>/<code>--list-tasks</code> parse of the playbooks, which runs nothing against a host. No runtime or lab result is used, from 2024.1 or from 2024.2."
    see: "limits-of-this-study"
  - q: "What does the study tell you about how a deployment with <code>kolla_container_engine: podman</code> behaves on a host?"
    options: ["Only what the code of the Podman worker and the roles says; behaviour on a host is <span class=\"ev ev-na\">NOT AVAILABLE</span>", "It is the same as Docker, since both workers share the drift test"]
    answer: 0
    explain: "The Podman paths were read in Kolla-Ansible's own code only. The Podman Python client and the <code>containers.podman</code> collection were not on disk, and nothing was run, so what Podman and systemd do on a host is <span class=\"ev ev-na\">NOT AVAILABLE</span>."
    see: "limits-of-this-study"
  - q: "How were the citations of the 2024.1 study treated for 2024.2?"
    options: ["Every citation was kept as it was", "A citation was carried over mechanically only when every cited line is textually unchanged in the same file of the 2024.2 tree; every other citation, and the statements touched by the change map, were re-read by hand", "Every statement was re-read by hand and nothing was carried over"]
    answer: 1
    explain: "A tool re-pointed the citations whose cited lines are identical in the 2024.2 file and listed all the others. Those, and every statement touched by the change map items X1–X19, were re-read in the 2024.2 code. Identical lines do not prove identical behaviour, which is why the change map was read first: it lists the changes around unchanged lines (callers, defaults, the CLI) that can change what they mean."
    see: "method"
---

# Method and limits of the study

A source-level study of **Kolla-Ansible `2024.2-eol`** (`openstack/kolla-ansible`, tag `2024.2-eol`, 19.x series,
commit `e3f40c8`). It covers how Kolla-Ansible orchestrates an OpenStack platform, what each tag really executes, how
runs scale with the number of compute nodes, and what Kolla-Ansible commands do to a running production platform.

The pages were re-studied forward from the study of `2024.1-eom` (OpenStack 2024.1 Caracal). Citations of unchanged
lines were carried over mechanically from the 2024.1 study and checked by line identity; changed lines and the items
of the change map were re-read by hand in the 2024.2 code. Nothing is taken from newer releases or from documentation
that the code does not confirm. Each conclusion is labelled with its evidence level: **[CODE]** or **[NOT AVAILABLE]**
(see [Evidence labels](../start/conventions.md#evidence-labels)).

> [!NOTE]
> **Key answers**
>
> - **Sources:** kolla-ansible, kolla and ansible-collection-kolla at `2024.2-eol`, and ansible-core 2.17.14
>   ([Sources](#sources)).
> - **How the 2024.2 pages were made:** each 2024.1 page was copied; a citation was re-pointed mechanically when every
>   cited line is textually unchanged in the same file of the 2024.2 tree, and every other citation was re-read by
>   hand. The statements touched by the change map (`research/2024.2/change-map.md`, X1–X19) were re-read by hand
>   ([Method](#method)).
> - **Limits of the study:** source code only and no timings; every statement about data-plane or VM impact is
>   [NOT AVAILABLE]. The Podman paths were read in the code only, and ansible-core 2.16 was not read
>   ([Limits of this study](#limits-of-this-study)).

## Sources

| Source | Version |
|---|---|
| kolla-ansible | tag `2024.2-eol` (19.x series, commit `e3f40c8`); `openstack_release: "2024.2"` (`group_vars/all.yml:798`) |
| kolla (image repository) | tag `2024.2-eol` (commit `a77ec9d`) |
| ansible-collection-kolla | tag `2024.2-eol` (commit `73bc3fa`); kolla-ansible's `requirements.yml:5` pins the `stable/2024.2` branch |
| ansible-core | 2.17.14, the last patch release of the highest minor that `requirements.txt:14` (`ansible-core>=2.16,<2.18`) accepts; 2.16 was not read, so whether it behaves the same is [NOT AVAILABLE] |

Changed from 2024.1: the 2024.1 study read the `2024.1-eom` tags (kolla-ansible, kolla and ansible-collection-kolla)
and ansible-core 2.16.20. Those trees were read only to see what changed, with `diff -r` of the two trees. No statement
about 2024.2 rests on them.

## Method

| Phase | What was done |
|---|---|
| 1. Source exploration (earlier studies) | The Ussuri study read `tools/kolla-ansible`, `site.yml`, `nova.yml`, `gather-facts.yml`, `group_vars/all.yml`, the container and toolbox modules, `merge_configs`, filters, and the `common`, `nova`, `nova-cell`, `neutron`, `openvswitch` and service-* helper roles in full, plus the kolla image start path and one-shot containers; the 2023.1 and 2024.1 studies re-read them in their trees. These phases set the structure and the questions of the pages |
| 2. Change map | Before the pages were touched, the 2024.1-eom and 2024.2-eol trees were diffed (`diff -r`, without `.git`, `doc`, `releasenotes`, `tests` and `zuul.d`). The result is the map of cross-cutting changes 2024.1 → 2024.2 (`research/2024.2/change-map.md`, items X1–X19, each with 2024.2 citations) and of the pages each change touches. The largest items: the `kolla-ansible` command is a Python program (`kolla_ansible/cli/commands.py`) instead of the Bash script `tools/kolla-ansible`, and `kolla_serial` is always passed as 0 by `upgrade` and `reconfigure` (X1, X2); ProxySQL is on by default (X7); fluentd without td-agent and without the image-label read (X9); Open vSwitch without its start templates (X10) |
| 3. Mechanical carry-over | A tool copied the 2024.1 pages and re-pointed a `path:line` citation only when every cited line is textually unchanged in the same file of the 2024.2 tree; the new line numbers come from that identity. Every other citation (cited lines changed, moved, ambiguous or gone: 935 entries) was listed and not touched |
| 4. Re-study by hand | Each listed citation was read in the 2024.2 file and re-pointed, and its statement was corrected when the behaviour changed. Every page touched by a change-map item was re-read for that item, lot by lot. A statement that no longer holds says so, with the code; one that could not be re-verified was dropped or labelled [NOT AVAILABLE]. Statements whose citations were carried over mechanically and that no change-map item touches were not re-read one by one: line identity, plus the change map of what changed around those lines, is their check |
| 5. Kolla image sources | Re-read in kolla `2024.2-eol` where the change map points: `docker/base/set_configs.py` (the new command comparison of `--check`), the Open vSwitch, fluentd, HAProxy, ProxySQL, MariaDB and kolla-toolbox images, with `diff -r` against `2024.1-eom` |
| 6. Generated material | Regenerated from the 2024.2 tree, not edited by hand: [Generated inventory](generated-inventory.md) (`tools/extract_kolla_inventory.py`; 71 plays, 158 containers), the [Ansible listings](listings/index.md) (ansible-core 2.17.14) and the service cards of the component pages (`tools/service_cards.py`, run with the `multinode` inventory parsed by ansible-core 2.17.14: 22 cards in 20 pages). The 2024.1 listings, ansible-core 2.16.20 output, do not carry over |
| 7. Dependency, performance and operational analysis | Risk IDs, finding IDs, question IDs and anchors are kept from 2024.1; an item that no longer holds in 2024.2 keeps its entry and says so, with the code. New items take the next free numbers and are listed in section 5 of the change map |
| 8. Validation | ansible-core 2.17.14: `--list-tags`/`--list-tasks` listings of the unmodified playbooks ([Ansible listings](listings/index.md)). Each page is checked by a citation checker that flags missing files and line ranges beyond the end of the cited file in the 2024.2 trees |

## Limits of this study

- **Source code only.** The study rests only on reading source code: kolla-ansible, kolla and
  ansible-collection-kolla `2024.2-eol`, and the ansible-core 2.17.14 source. The only Ansible output used is its
  `--list-tags`/`--list-tasks` parse of the playbooks ([Ansible listings](listings/index.md)), produced with the
  `multinode` example inventory, Kolla-Ansible 2024.2 installed in a virtual environment and ansible-collection-kolla
  `2024.2-eol` on the collections path; it runs nothing against a host. The semantics of `kolla_set_configs --check`
  are read from the kolla source ([Kolla images
  §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).
- **Carried-over statements rest on line identity.** A statement whose citations were carried over mechanically and
  that no change-map item touches was not re-read word by word in 2024.2. If its meaning depends on code that changed
  outside the cited lines and outside the change map, the study can miss it; such cases are to be confirmed by the
  community.
- **No runtime or lab evidence, from either release.** The subjects that only a run could settle stay code-only or
  [NOT AVAILABLE] in 2024.2:
  - signal delivery to services behind a shell wrapper that does not `exec` them: [NOT AVAILABLE]
    ([R24](../risk/risk-register.md#r24), [Kolla images §2.6](../concepts/kolla-images.md#26-signals-and-pid-1));
  - `kolla_set_configs` and `kolla_container` behaviour (check exit codes, restart and recreate): code-only
    ([F14](findings.md#f14),
    [Kolla images §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes),
    [F3](findings.md#f3));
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
  (`library/kolla_container.py:415-420`), which talks to the Podman socket through the Podman Python client
  (`module_utils/kolla_podman_worker.py:21,73`). That worker and the Podman branches of the roles were read; the Podman
  Python client, Podman itself and systemd were not, and no Podman host was used. What they do on a host is
  [NOT AVAILABLE].
- **The depth of reading varies.** The core services are traced in the pages of the study other than the fact sheets;
  the other roles are covered by the [fact sheets](factsheets/index.md) only.
- **Only one ansible-core version was read.** Kolla-Ansible 2024.2 also accepts ansible-core 2.16
  (`requirements.txt:14`); its behaviour with these playbooks was not re-read for 2024.2 and is [NOT AVAILABLE].
- **The galaxy collections were not on disk.** Only ansible-collection-kolla (`openstack.kolla`) was read and put on
  the collections path. `kolla-ansible install-deps` also installs `requirements-core.yml`
  (`kolla_ansible/ansible.py:307-318`), which pins galaxy collections such as `community.docker` and
  `containers.podman`. Their modules were not read, so what they do is [NOT AVAILABLE].
- **The kolla image sources were read, not built or run.** What the start scripts do against real services and data is
  [NOT AVAILABLE].

## Related

- [Conventions and evidence labels](../start/conventions.md) — the definition of [CODE] and [NOT AVAILABLE]
- [What is not known](../troubleshooting/what-is-not-known.md) — everything marked [NOT AVAILABLE], by topic
- [Open questions](../troubleshooting/open-questions.md) — the open questions Q1–Q22
- [Technical findings](findings.md) — the headline findings, each with its evidence and its 2024.2 status
- [Per-role fact sheets](factsheets/index.md) — the five fact sheets A–E and how they were checked
- [Ansible listings](listings/index.md) — the `--list-tags` and `--list-tasks` listings used in the validation phase
- [Generated inventory](generated-inventory.md) — the plays and containers generated from the 2024.2 tree
