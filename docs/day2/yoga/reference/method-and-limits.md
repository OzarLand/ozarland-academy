---
title: Method and limits of the study
description: How the Kolla-Ansible yoga-eol sources were read, re-studying the later Zed study backwards and re-checking every statement, and the limits of the study.
tags: [evidence, unknowns, images]
remember:
  - "The study rests only on reading source code: no runtime or lab result is used."
  - "The pages start from the Zed study, one release later: citations of unchanged lines were carried over mechanically and checked by line identity; changed lines and the differences between the two releases were re-read by hand in the Yoga sources."
  - "There are no timings: no run is used, so no wall time is known; work can only be counted from the code."
  - "No container or VM behaviour is used as evidence: every statement about data-plane or VM impact is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
  - "The kolla image sources were read, not built or run: what the scripts do against real services and data is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
quiz:
  - q: "Was any run against a host used as evidence for the Yoga pages?"
    options: ["Yes: real-Docker lab experiments confirmed the restart behaviour", "No: the study rests only on reading source code"]
    answer: 1
    explain: "The only Ansible output used is the <code>--list-tags</code>/<code>--list-tasks</code> parse of the playbooks, which runs nothing against a host. No runtime or lab result is used."
    see: "limits-of-this-study"
  - q: "What does the study tell you about the impact of a command on running VMs and the data plane?"
    options: ["Nothing established: every such statement is <span class=\"ev ev-na\">NOT AVAILABLE</span>", "It is measured in lab runs of the Zed study, which carry over to Yoga"]
    answer: 0
    explain: "No container or VM behaviour is used as evidence, so every statement about data-plane or VM impact is <span class=\"ev ev-na\">NOT AVAILABLE</span>. There are no timings either: work can only be counted from the code."
    see: "limits-of-this-study"
  - q: "How were the statements of the Zed study treated for Yoga?"
    options: ["Kept as they were wherever the cited file still exists", "A citation was carried over only when every cited line is unchanged in the same Yoga file; everything else, and every difference between the releases, was re-read by hand", "Every Zed statement was kept, since Yoga is older and Zed only adds features"]
    answer: 1
    explain: "Citations of unchanged lines were carried over mechanically and checked by line identity; changed or removed lines and the differences listed in the change map were re-read in the Yoga sources. Zed also removed things that Yoga still has (ProxySQL is absent, but Elasticsearch, Kibana, Monasca and the Keystone admin port are there), so nothing is assumed from the later release."
    see: "method"
---

# Method and limits of the study

A source-level study of **Kolla-Ansible `yoga-eol`** (`openstack/kolla-ansible`, tag `yoga-eol`, 14.x series, commit
`4349d96`). It covers how Kolla-Ansible orchestrates an OpenStack platform, what each tag really executes, how runs
scale with the number of compute nodes, and what Kolla-Ansible commands do to a running production platform.

The pages were re-studied from the study of `zed-eol`, the **next** release: Yoga is studied backwards, removing or
rewording what Zed added and putting back what Zed removed. Each conclusion is labelled with its evidence level:
**[CODE]** or **[NOT AVAILABLE]** (see [Evidence labels](../start/conventions.md#evidence-labels)).

> [!NOTE]
> **Key answers**
>
> - **Sources:** kolla-ansible, kolla and ansible-collection-kolla at `yoga-eol`, and ansible-core 2.12.10
>   ([Sources](#sources)).
> - **How the Yoga pages were made:** citations of lines that are unchanged in the Yoga tree were carried over
>   mechanically from the Zed study and checked by line identity; changed lines, removed files and the differences
>   between the two releases were re-read by hand in the Yoga sources ([Method](#method)).
> - **Limits of the study:** source code only and no timings; every statement about data-plane or VM impact is
>   [NOT AVAILABLE]. No runtime or lab result is used ([Limits of this study](#limits-of-this-study)).

## Sources

| Source | Version |
|---|---|
| kolla-ansible | tag `yoga-eol` (14.x series, commit `4349d96`, 2024-10-03); `openstack_release: "yoga"` (`group_vars/all.yml:571`). A `yoga-eom` tag (end of maintenance, commit `2e552b2`) also exists; `yoga-eol`, the last state of the branch, is the one studied |
| kolla (image repository) | tag `yoga-eol` (commit `d230b33`) |
| ansible-collection-kolla | tag `yoga-eol` (commit `88bb722`); kolla-ansible's `requirements.yml` pins the `unmaintained/yoga` branch |
| ansible-core | 2.12.10, the last 2.12 release. `tools/kolla-ansible:71-72` accepts 2.11 to 2.12; only 2.12.10 was read, so whether 2.11 behaves the same is [NOT AVAILABLE] |

The Zed sources (kolla-ansible, kolla and ansible-collection-kolla `zed-eol`, ansible-core 2.13.13) were read only to
see what differs. No statement about Yoga rests on them.

## Method

| Phase | What was done |
|---|---|
| 1. Source exploration (earlier studies) | The Ussuri study read the CLI, `site.yml`, `nova.yml`, `gather-facts.yml`, `group_vars/all.yml`, the `kolla_docker`/`kolla_toolbox` modules, `merge_configs`, filters, and the `common`, `nova`, `nova-cell`, `neutron`, `openvswitch` and service-* helper roles in full, plus the kolla image start path and one-shot containers; the 2023.1 and Zed studies re-read them in their own tags. These phases set the structure and the questions of the pages, not their answers |
| 2. Change map | The two tags were diffed (`diff -r` without `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`: 596 entries in kolla-ansible, 283 in kolla, 15 in the collection). The result is a working map of the differences Zed → Yoga (`research/yoga/change-map.md`, items X1–X17, extended to X29 with the differences found while re-reading the pages), of the pages each one touches, and of the points left for the community to confirm |
| 3. Mechanical carry-over | Each Zed `path:line` citation was carried over to the Yoga tree only when every cited line is textually unchanged in the same file (line identity through a line diff of the two files); its line numbers were rewritten. Helper passes then re-pointed short paths to the file the page names, blocks found verbatim elsewhere in the file, and blocks with small text changes, each kept on a review list |
| 4. Re-study | Every citation the carry-over could not settle (929 of 3544: changed, removed or ambiguous) and every item of the change map was re-read by hand in the Yoga sources, and the statement rewritten when the behaviour differs. A statement whose evidence does not exist in Yoga was removed, rewritten or labelled [NOT AVAILABLE]. The main differences were each checked in the code: images are named `<distro>-<install type>-<name>` and tagged `yoga` (`group_vars/all.yml:46-48,573`); there is no ProxySQL and each role includes `haproxy-config`; most plays of `site.yml` still apply their role with `when: enable_<service>` (`site.yml:415-423,480-519`); Elasticsearch, Kibana and Monasca exist; Kolla's own Keystone calls go to the admin endpoint on port 35357, with system scope (`group_vars/all.yml:933-938`). No Yoga role writes a systemd unit for a container: Docker's `unless-stopped` policy keeps them running (`group_vars/all.yml:122`, `module_utils/kolla_docker_worker.py:585-595`); the container engine is Docker only, with no `kolla_container_engine` variable |
| 5. Kolla image sources | Re-read in kolla `yoga-eol` where they differ from `zed-eol`: `set_configs.py` is the same as Zed's (no "defaults state" handling), images exist in `binary` and `source` install types, the RabbitMQ image is RabbitMQ 3.9 with Erlang 25, the kolla-toolbox image installs ansible-core 2.11 |
| 6. Generated material | Regenerated from the Yoga tree, not edited by hand: [Generated inventory](generated-inventory.md) (`tools/extract_kolla_inventory.py`), the service cards of the [component pages](../components/index.md) (`tools/service_cards.py`) and the [Ansible listings](listings/index.md) (ansible-core 2.12.10) |
| 7. Dependency, performance and operational analysis | Re-done on Yoga from the role sources. Risk IDs, finding IDs, question IDs and anchors are kept from the Zed study; an item that does not hold in Yoga keeps its entry and says so, with the code |
| 8. Validation | ansible-core 2.12.10: `--list-tags`/`--list-tasks` listings of the real playbook ([Ansible listings](listings/index.md)); loop-notify, tag inheritance, `run_once` with `serial`, handler and loop semantics read in the ansible-core 2.12.10 source. Each page is checked by a citation checker: every `path:line` must exist in the Yoga trees |

## Limits of this study

- **Source code only.** The study rests only on reading source code: kolla-ansible, kolla and
  ansible-collection-kolla `yoga-eol`, and the ansible-core 2.12.10 source. The only Ansible output used is its
  `--list-tags`/`--list-tasks` parse of the playbooks ([Ansible listings](listings/index.md)), which runs nothing
  against a host. The semantics of `kolla_set_configs --check` are read from the kolla source ([Kolla images
  §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).
- **A mechanical carry-over checks text, not behaviour.** A citation carried over by line identity shows that the
  cited lines are the same in Yoga; the statement built on them was re-read only when the page was flagged by the
  carry-over or by the change map. Unchanged lines in a changed context (another caller, another default) can still
  be missed. The citation checker only proves that each cited line exists in the Yoga trees, not that it holds what the
  page says: the last passes still found and fixed citations whose line numbers pointed at the wrong lines, so some may
  remain. Report them through an [issue on the repository](https://github.com/OzarLand/ozarland-academy/issues).
- **No runtime or lab evidence.** No run, from any release, is used. The subjects that would need one stay code-only or
  [NOT AVAILABLE]:
  - signal delivery to services behind a shell wrapper that does not `exec` them: [NOT AVAILABLE]
    ([R24](../risk/risk-register.md#r24), [Kolla images §2.6](../concepts/kolla-images.md#26-signals-and-pid-1));
  - `kolla_set_configs` and `kolla_docker` behaviour (check exit codes, restart and recreate): code-only
    ([F14](findings.md#f14),
    [Kolla images §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes),
    [F3](findings.md#f3));
  - what the Docker daemon restarts after a host reboot (Yoga relies on the `unless-stopped` policy, not on systemd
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
- **Only one ansible-core version was read.** Kolla-Ansible Yoga also accepts Ansible 2.11
  (`tools/kolla-ansible:71-72`); its behaviour is [NOT AVAILABLE].
- **The kolla image sources were read, not built or run.** From the kolla `yoga-eol` repository: the base start path
  (`docker/base`: `Dockerfile.j2`, `start.sh`, `set_configs.py`, `copy_cacerts.sh`, `httpd_setup.sh`, `sudoers`,
  healthcheck scripts) and the start scripts of the images listed in [Kolla images](../concepts/kolla-images.md) (Nova,
  Neutron, Open vSwitch, OVN, Keystone, Glance, Placement, Cinder, Heat, Horizon, Barbican, Octavia, Manila, Swift,
  MariaDB, RabbitMQ, memcached, HAProxy, keepalived incl. `check_alive.sh`, fluentd, cron, kolla-toolbox, iscsid,
  tgtd; the Ussuri chrony image does not exist in Yoga). Of the other images only the `ironic-api` bootstrap branch
  and the `bifrost-deploy` `ENTRYPOINT`/`CMD` were read, and every Dockerfile was searched for `HEALTHCHECK` and for
  `ENTRYPOINT`/`CMD` overrides. What the scripts do against real services and data is [NOT AVAILABLE].

## Related

- [Conventions and evidence labels](../start/conventions.md) — the definition of [CODE] and [NOT AVAILABLE]
- [What is not known](../troubleshooting/what-is-not-known.md) — everything marked [NOT AVAILABLE], by topic
- [Open questions](../troubleshooting/open-questions.md) — the open questions
  [Q1–Q14](../troubleshooting/open-questions.md#q1)
- [Technical findings](findings.md) — the fifteen headline findings, each with its evidence and its Yoga status
- [Per-role fact sheets](factsheets/index.md) — the five fact sheets and how they were checked
- [Ansible listings](listings/index.md) — the `--list-tags` and `--list-tasks` listings used in the validation phase
