---
title: Method and limits of the study
description: How the Kolla-Ansible 2023.2-eol sources were read, starting from the 2023.1 study and re-checking every statement, and the limits of the study.
tags: [evidence, unknowns, images]
remember:
  - "The study rests only on reading source code: no runtime or lab result is used, from 2023.1 or from 2023.2."
  - "Citations of lines that are unchanged since 2023.1 were carried over by a script and checked by line identity; changed lines, and every item of the map of changes, were re-read by hand in the 2023.2 sources."
  - "There are no timings: no run is used, so no wall time is known; work can only be counted from the code."
  - "No container or VM behaviour is used as evidence: every statement about data-plane or VM impact is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
  - "Only ansible-core 2.15.13 was read: Kolla-Ansible 2023.2 also accepts 2.14, whose behaviour is not available in this study. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
quiz:
  - q: "Was any run against a host used as evidence for the 2023.2 pages?"
    options: ["Yes: the Ansible listings were produced by running the playbooks against a lab", "No: the study rests only on reading source code"]
    answer: 1
    explain: "The only Ansible output used is the ansible-core 2.15.13 <code>--list-tags</code>/<code>--list-tasks</code> parse of the playbooks, which runs nothing against a host. No runtime or lab result is used, from 2023.1 or from 2023.2."
    see: "limits-of-this-study"
  - q: "A 2023.1 page cites lines that are the same, character for character, in the 2023.2 file. What did the study do with that citation?"
    options: ["Carried it over with the new line numbers, after a script checked that the cited lines are unchanged", "Re-derived it from scratch, ignoring the 2023.1 page", "Kept the 2023.1 line numbers"]
    answer: 0
    explain: "A script carried such citations over, checking line identity in the same file of the 2023.2 tree. Everything else, changed lines and every item of the change map, was re-read by hand. Unchanged lines do not always prove unchanged behaviour when the code around them changed, which is why the change map lists what moved."
    see: "method"
  - q: "What does the study tell you about how a deployment with <code>kolla_container_engine: podman</code> behaves on a host?"
    options: ["Only what the code of the Podman worker and the roles says; behaviour on a host is <span class=\"ev ev-na\">NOT AVAILABLE</span>", "It is the same as Docker, since both workers share the drift test"]
    answer: 0
    explain: "The Podman paths, new in 2023.2, were read in Kolla-Ansible's own code only. The Podman Python client and the <code>containers.podman</code> collection were not on disk, and nothing was run, so what Podman and systemd do on a host is <span class=\"ev ev-na\">NOT AVAILABLE</span>."
    see: "limits-of-this-study"
---

# Method and limits of the study

A source-level study of **Kolla-Ansible `2023.2-eol`**, the 2023.2 (Bobcat) series (`openstack/kolla-ansible`, tag
`2023.2-eol`, 17.x series, commit `94ecb2e`). It covers how Kolla-Ansible orchestrates an OpenStack platform, what
each tag really executes, how runs scale with the number of compute nodes, and what Kolla-Ansible commands do to a
running production platform.

The pages were re-studied from the earlier study of `2023.1-eol`, forward by one release. Nothing is carried over from
2023.1, from later releases or from documentation that the code does not confirm, except citations of lines that are
unchanged in the 2023.2 tree, as described under [Method](#method). Each conclusion is labelled with its evidence
level: **[CODE]** or **[NOT AVAILABLE]** (see [Evidence labels](../start/conventions.md#evidence-labels)).

> [!NOTE]
> **Key answers**
>
> - **Sources:** kolla-ansible, kolla and ansible-collection-kolla at the `2023.2-eol` tag, and ansible-core 2.15.13
>   ([Sources](#sources)).
> - **How the 2023.2 pages were made:** each 2023.1 page gave the structure and the questions. Citations of unchanged
>   lines were carried over by a script and checked by line identity; changed lines and every item of a map of the
>   changes between the two trees were re-read by hand ([Method](#method)).
> - **Limits of the study:** source code only and no timings; every statement about data-plane or VM impact is
>   [NOT AVAILABLE]. The Podman paths, new in 2023.2, were read in the code only ([Limits of this
>   study](#limits-of-this-study)).

## Sources

| Source | Version |
|---|---|
| kolla-ansible | tag `2023.2-eol` (17.x series, commit `94ecb2e`, 2025-04-15); `openstack_release: "2023.2"` (`group_vars/all.yml:713`) |
| kolla (image repository) | tag `2023.2-eol` (commit `00d434e`) |
| ansible-collection-kolla | tag `2023.2-eol` (commit `d0f2345`); kolla-ansible's `requirements.yml` pins the `stable/2023.2` branch (`requirements.yml:2-5`) |
| ansible-core | 2.15.13, the last 2.15 release. `tools/kolla-ansible:10-11` accepts 2.14 to 2.15; only 2.15.13 was read, so whether 2.14 behaves the same is [NOT AVAILABLE] |

Changed from 2023.1: the 2023.1 study read the `2023.1-eol` tags (kolla-ansible commit `4891a21`, kolla `de82941`,
collection `aa0a0da`) and ansible-core 2.14.18. Those sources were read only to see what changed. No statement about
2023.2 rests on them.

## Method

| Phase | What was done |
|---|---|
| 1. Source exploration (earlier studies) | The Ussuri study read the CLI, `site.yml`, `nova.yml`, `gather-facts.yml`, the group variables, the container and toolbox modules, `merge_configs`, filters, and the `common`, `nova`, `nova-cell`, `neutron`, `openvswitch` and service-* helper roles in full, plus the kolla image start path and one-shot containers; the 2023.1 study re-read them in its own tag. These phases set the structure and the questions of the pages, not their answers |
| 2. Change map | Before the pages were written, the two tags were diffed in the parts of the code that decide what Day-2 commands do (393 entries under `diff -r`, excluding docs, release notes and tests; 178 files of `ansible/` differ once the `kolla_docker` → `kolla_container` rename is set aside). The result is a working map of the cross-cutting changes 2023.1 → 2023.2 (`research/2023.2/change-map.md`, items X1–X17, each with 2023.2 citations), of the 2023.1 pages each change touches, and of the points left for the community to confirm |
| 3. Re-study | Each page starts from its 2023.1 page. Citations whose cited lines are textually unchanged in the same file of the 2023.2 tree were carried over by a script, which rewrote only the line numbers; citations whose lines differ only by the module rename were carried over the same way on a copy of the 2023.1 tree where `kolla_docker` reads `kolla_container`. Those citations were checked by line identity, not re-read one by one. Every other citation (changed, removed, moved or ambiguous lines) was re-read by hand in the 2023.2 sources, and so was every statement touched by an item of the change map. A statement that no longer holds says so, with the code; one that could not be re-verified was dropped or labelled [NOT AVAILABLE]. The main changes checked in the code: the `kolla_docker` module became `kolla_container`, with a Podman worker (`library/kolla_container.py:410-421`); the systemd unit template names the engine (`module_utils/kolla_systemd_worker.py:20-39`); RabbitMQ quorum queues are on by default (`group_vars/all.yml:268`); the etcd handlers restart members one group at a time; Let's Encrypt and the single external frontend were added to the loadbalancer; the Monasca, Kafka, Storm and Zookeeper roles are gone |
| 4. Kolla image sources | Re-read in kolla `2023.2-eol`: the base start path and the start scripts of the images listed in [Kolla images §1](../concepts/kolla-images.md#1-scope-and-method). `docker/base/set_configs.py` and `docker/base/start.sh` are byte-identical to 2023.1; the Debian base moves to bookworm (kolla `kolla/common/config.py:28`) |
| 5. Generated material | Regenerated from the 2023.2 tree, not edited by hand: [Generated inventory](generated-inventory.md) (`tools/extract_kolla_inventory.py`; 80 plays, 179 containers), the [Ansible listings](listings/index.md) (ansible-core 2.15.13) and the service cards of the component pages (`tools/service_cards.py`, run with the `multinode` inventory parsed by ansible-core 2.15.13). The 2023.1 listings, ansible-core 2.14.18 output, do not carry over |
| 6. Dependency, performance and operational analysis | Re-done on 2023.2 from the role sources. Risk IDs, finding IDs, question IDs and anchors are kept; an item that no longer holds in 2023.2 keeps its entry and says so, with the code; new items take the next free numbers |
| 7. Validation | ansible-core 2.15.13: `--list-tags`/`--list-tasks` listings of the unmodified playbooks ([Ansible listings](listings/index.md)); loop-notify, handler notification (saved per host and matched to a handler when the handlers run, new in 2.15), tag inheritance and `run_once` with `serial` read in the ansible-core 2.15.13 source. Each page is checked by a citation checker that flags any cited file missing from the 2023.2 trees or any line beyond its end |

## Limits of this study

- **Source code only.** The study rests only on reading source code: kolla-ansible, kolla and
  ansible-collection-kolla `2023.2-eol`, and the ansible-core 2.15.13 source. The only Ansible output used is its
  `--list-tags`/`--list-tasks` parse of the playbooks ([Ansible listings](listings/index.md)), produced with the
  `multinode` example inventory, Kolla-Ansible 2023.2 installed in a virtual environment and the collection on the
  collections path; it runs nothing against a host. The semantics of `kolla_set_configs --check` are read from the
  kolla source ([Kolla images
  §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).
- **Carried-over citations were checked by line identity.** A citation whose lines did not change was carried over by
  a script; the statement it supports was re-read when the change map or a changed neighbouring line pointed to it. A
  behaviour that changed without any change in the cited lines (for example through a variable defined elsewhere) is
  covered only as far as the change map found it.
- **No runtime or lab evidence, from either release.** The 2023.1 study used none either. The subjects that only a run
  could settle stay code-only or [NOT AVAILABLE] in 2023.2. They are left for the community to confirm, through an
  [issue on the repository](https://github.com/OzarLand/ozarland-academy/issues):
  - what `kolla-ansible prechecks` and an upgrade do on a 2023.1 cloud that kept the RabbitMQ defaults, now that
    quorum queues are on by default (`group_vars/all.yml:268`): code-only ([F17](findings.md#f17),
    [R27](../risk/risk-register.md#r27), [Q16](../troubleshooting/open-questions.md#q16));
  - which containers restart at the first `deploy` or `reconfigure` after the upgrade, because the systemd unit
    template changed (`module_utils/kolla_systemd_worker.py:20-39`): code-only ([F16](findings.md#f16),
    [R26](../risk/risk-register.md#r26));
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
  (`library/kolla_container.py:410-421`), new in 2023.2. That worker and the Podman branches of the roles and of the
  collection were read; the Podman Python client, Podman itself and systemd were not, and no Podman host was used.
  What they do on a host is [NOT AVAILABLE] ([Q15](../troubleshooting/open-questions.md#q15)).
- **The depth of reading varies.** The core services are traced in the pages of the study other than the fact sheets;
  the other roles are covered by the [fact sheets](factsheets/index.md) only.
- **Only one ansible-core version was read.** Kolla-Ansible 2023.2 also accepts ansible-core 2.14
  (`tools/kolla-ansible:10-11`); its behaviour is [NOT AVAILABLE] in this study. ansible-core 2.14.18 was put on disk
  only to locate the 2023.1 citations in 2.15.13; no statement rests on it.
- **The galaxy collections were not on disk.** Only ansible-collection-kolla (`openstack.kolla`) was read and put on
  the collections path. `kolla-ansible install-deps` also installs `requirements-core.yml` when the `ansible` package
  is absent (`tools/kolla-ansible:131-139`); it pins galaxy collections such as `community.docker <4` and
  `containers.podman <2` (`requirements-core.yml:15-20`). Their modules were not read, so what they do is
  [NOT AVAILABLE].
- **The kolla image sources were read, not built or run.** From the kolla `2023.2-eol` repository: the base start path
  (`docker/base`: `Dockerfile.j2`, `start.sh`, `set_configs.py`, `copy_cacerts.sh`, `httpd_setup.sh`, `sudoers`,
  healthcheck scripts) and the start scripts of the images listed in [Kolla images](../concepts/kolla-images.md). There
  is no chrony image. What the scripts do against real services and data is [NOT AVAILABLE].

## Related

- [Conventions and evidence labels](../start/conventions.md) — the definition of [CODE] and [NOT AVAILABLE]
- [What is not known](../troubleshooting/what-is-not-known.md) — everything marked [NOT AVAILABLE], by topic
- [Open questions](../troubleshooting/open-questions.md) — the open questions
  [Q1–Q18](../troubleshooting/open-questions.md#q1)
- [Technical findings](findings.md) — the seventeen headline findings, each with its evidence and its 2023.2 status
- [Per-role fact sheets](factsheets/index.md) — the five fact sheets and how they were checked
- [Ansible listings](listings/index.md) — the `--list-tags` and `--list-tasks` listings used in the validation phase
