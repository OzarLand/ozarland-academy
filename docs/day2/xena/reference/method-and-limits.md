---
title: Method and limits of the study
description: How the Kolla-Ansible xena-eol sources were read, re-studying the later Yoga study backwards and re-checking every statement, and the limits of the study.
tags: [evidence, unknowns, images]
remember:
  - "The study rests only on reading source code: no runtime or lab result is used."
  - "The pages start from the Yoga study, one release later: citations of unchanged lines were carried over mechanically and checked by line identity; changed lines and the differences between the two releases were re-read by hand in the Xena sources."
  - "There are no timings: no run is used, so no wall time is known; work can only be counted from the code."
  - "No container or VM behaviour is used as evidence: every statement about data-plane or VM impact is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
  - "The kolla image sources were read, not built or run: what the scripts do against real services and data is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
quiz:
  - q: "Was any run against a host used as evidence for the Xena pages?"
    options: ["Yes: real-Docker lab experiments confirmed the restart behaviour", "No: the study rests only on reading source code"]
    answer: 1
    explain: "The only Ansible output used is the <code>--list-tags</code>/<code>--list-tasks</code> parse of the playbooks, which runs nothing against a host. No runtime or lab result is used."
    see: "limits-of-this-study"
  - q: "What does the study tell you about the impact of a command on running VMs and the data plane?"
    options: ["Nothing established: every such statement is <span class=\"ev ev-na\">NOT AVAILABLE</span>", "It is measured in lab runs of the Yoga study, which carry over to Xena"]
    answer: 0
    explain: "No container or VM behaviour is used as evidence, so every statement about data-plane or VM impact is <span class=\"ev ev-na\">NOT AVAILABLE</span>. There are no timings either: work can only be counted from the code."
    see: "limits-of-this-study"
  - q: "How were the statements of the Yoga study treated for Xena?"
    options: ["Kept as they were wherever the cited file still exists", "A citation was carried over only when every cited line is unchanged in the same Xena file; everything else, and every difference between the releases, was re-read by hand", "Every Yoga statement was kept, since Xena is older and Yoga only adds features"]
    answer: 1
    explain: "Citations of unchanged lines were carried over mechanically and checked by line identity; changed or removed lines and the differences listed in the change map were re-read in the Xena sources. Yoga also removed things that Xena still has (every service registers an admin endpoint, libvirt always runs in a container, the host bootstrap is a kolla-ansible role, not a collection), so nothing is assumed from the later release."
    see: "method"
---

# Method and limits of the study

A source-level study of **Kolla-Ansible `xena-eol`** (`openstack/kolla-ansible`, tag `xena-eol`, 13.x series, commit
`1eb757f`). It covers how Kolla-Ansible orchestrates an OpenStack platform, what each tag really executes, how runs
scale with the number of compute nodes, and what Kolla-Ansible commands do to a running production platform.

The pages were re-studied from the study of `yoga-eol`, the **next** release: Xena is studied backwards, removing or
rewording what Yoga added and putting back what Yoga removed. Each conclusion is labelled with its evidence level:
**[CODE]** or **[NOT AVAILABLE]** (see [Evidence labels](../start/conventions.md#evidence-labels)).

> [!NOTE]
> **Key answers**
>
> - **Sources:** kolla-ansible and kolla at `xena-eol`, and ansible-core 2.11.12 ([Sources](#sources)).
>   ansible-collection-kolla does not exist for Xena.
> - **How the Xena pages were made:** citations of lines that are unchanged in the Xena tree were carried over
>   mechanically from the Yoga study and checked by line identity; changed lines, removed files and the differences
>   between the two releases were re-read by hand in the Xena sources ([Method](#method)).
> - **Limits of the study:** source code only and no timings; every statement about data-plane or VM impact is
>   [NOT AVAILABLE]. No runtime or lab result is used ([Limits of this study](#limits-of-this-study)).

## Sources

| Source | Version |
|---|---|
| kolla-ansible | tag `xena-eol` (13.x series, commit `1eb757f`, 2023-09-08); `openstack_release: "xena"` (`group_vars/all.yml:545`); `xena-eol` is the last state of `stable/xena` |
| kolla (image repository) | tag `xena-eol` (commit `1a4981f`) |
| ansible-collection-kolla | does not exist for Xena: kolla-ansible has no `requirements.yml`, and `bootstrap-servers` applies kolla-ansible's own `baremetal` role (`ansible/kolla-host.yml:9`) |
| ansible-core | 2.11.12, the last 2.11 release. `tools/kolla-ansible:58-59` accepts 2.10 (ansible-base) to 2.11; only 2.11.12 was read, so whether 2.10 behaves the same is [NOT AVAILABLE] |

The Yoga sources (kolla-ansible, kolla and ansible-collection-kolla `yoga-eol`, ansible-core 2.12.10) were read only to
see what differs. No statement about Xena rests on them.

## Method

| Phase | What was done |
|---|---|
| 1. Source exploration (earlier studies) | The Ussuri study read the CLI, `site.yml`, `nova.yml`, `gather-facts.yml`, `group_vars/all.yml`, the `kolla_docker`/`kolla_toolbox` modules, `merge_configs`, filters, and the `common`, `nova`, `nova-cell`, `neutron`, `openvswitch` and service-* helper roles in full, plus the kolla image start path and one-shot containers; the 2023.1, Zed and Yoga studies re-read them in their own tags. These phases set the structure and the questions of the pages, not their answers |
| 2. Change map | The two tags were diffed (`diff -r` without `.git`, `doc`, `releasenotes`, `tests`, `zuul.d`: 252 entries in kolla-ansible, 86 in kolla). The result is a working map of the differences Yoga → Xena (`research/xena/change-map.md`, items X1–X18, extended to X@@ with the differences found while re-reading the pages), of the pages each one touches, and of the points left for the community to confirm |
| 3. Mechanical carry-over | Each Yoga `path:line` citation was carried over to the Xena tree only when every cited line is textually unchanged in the same file (line identity through a line diff of the two files); its line numbers were rewritten. Helper passes then re-pointed short paths to the file the page names, blocks found verbatim elsewhere in the file, and blocks with small text changes, each kept on a review list |
| 4. Re-study | Every citation the carry-over could not settle (635 of 3580: changed, removed or ambiguous) and every item of the change map was re-read by hand in the Xena sources, and the statement rewritten when the behaviour differs. A statement whose evidence does not exist in Xena was removed, rewritten or labelled [NOT AVAILABLE]. The main differences were each checked in the code: images are named `<distro>-<install type>-<name>` and tagged `xena` (`group_vars/all.yml:46-48,547`); there is no ProxySQL and each role includes `haproxy-config`; most plays of `site.yml` still apply their role with `when: enable_<service>` (`site.yml:409-417,474-513`); Elasticsearch, Kibana and Monasca exist and OpenSearch does not; Kolla's own Keystone calls go to the admin endpoint on port 35357, with system scope (`group_vars/all.yml:899-904`), and `openstack_interface` is `admin` (`group_vars/all.yml:576`); the host bootstrap is kolla-ansible's own `baremetal` role (`ansible/kolla-host.yml:9`); `nova-libvirt` always runs in a container. No Xena role writes a systemd unit for a container: Docker's `unless-stopped` policy keeps them running (`group_vars/all.yml:122`, `ansible/library/kolla_docker.py:826-836`); the container engine is Docker only, with no `kolla_container_engine` variable |
| 5. Kolla image sources | Re-read in kolla `xena-eol` where they differ from `yoga-eol`: `set_configs.py` differs from Yoga's only in how `_cmp_file` treats an optional source (no "defaults state" handling), images exist in `binary` and `source` install types for CentOS Stream 8, Debian and Ubuntu (no Rocky), the RabbitMQ image is RabbitMQ 3.9 with Erlang 25 (kolla `docker/rabbitmq/Dockerfile.j2:23-25`), the kolla-toolbox image installs ansible-core 2.11 (kolla `docker/kolla-toolbox/Dockerfile.j2:79`) |
| 6. Generated material | Regenerated from the Xena tree, not edited by hand: [Generated inventory](generated-inventory.md) (`tools/extract_kolla_inventory.py`), the service cards of the [component pages](../components/index.md) (`tools/service_cards.py`) and the [Ansible listings](listings/index.md) (ansible-core 2.11.12) |
| 7. Dependency, performance and operational analysis | Re-done on Xena from the role sources. Risk IDs, finding IDs, question IDs and anchors are kept from the Yoga study; an item that does not hold in Xena keeps its entry and says so, with the code |
| 8. Validation | ansible-core 2.11.12: `--list-tags`/`--list-tasks` listings of the real playbook ([Ansible listings](listings/index.md)); loop-notify, tag inheritance, `run_once` with `serial`, handler and loop semantics read in the ansible-core 2.11.12 source. Each page is checked by a citation checker: every `path:line` must exist in the Xena trees |

## Limits of this study

- **Source code only.** The study rests only on reading source code: kolla-ansible and kolla `xena-eol`, and the
  ansible-core 2.11.12 source. The only Ansible output used is its
  `--list-tags`/`--list-tasks` parse of the playbooks ([Ansible listings](listings/index.md)), which runs nothing
  against a host. The semantics of `kolla_set_configs --check` are read from the kolla source ([Kolla images
  §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).
- **A mechanical carry-over checks text, not behaviour.** A citation carried over by line identity shows that the
  cited lines are the same in Xena; the statement built on them was re-read only when the page was flagged by the
  carry-over or by the change map. Unchanged lines in a changed context (another caller, another default) can still
  be missed. The citation checker only proves that each cited line exists in the Xena trees, not that it holds what the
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
  - what the Docker daemon restarts after a host reboot (Xena relies on the `unless-stopped` policy, not on systemd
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
- **Only one ansible-core version was read.** Kolla-Ansible Xena also accepts Ansible 2.10
  (`tools/kolla-ansible:58-59`); its behaviour is [NOT AVAILABLE].
- **The kolla image sources were read, not built or run.** From the kolla `xena-eol` repository: the base start path
  (`docker/base`: `Dockerfile.j2`, `start.sh`, `set_configs.py`, `copy_cacerts.sh`, `httpd_setup.sh`, `sudoers`,
  healthcheck scripts) and the start scripts of the images listed in [Kolla images](../concepts/kolla-images.md) (Nova,
  Neutron, Open vSwitch, OVN, Keystone, Glance, Placement, Cinder, Heat, Horizon, Barbican, Octavia, Manila, Swift,
  MariaDB, RabbitMQ, memcached, HAProxy, keepalived incl. `check_alive.sh`, fluentd, cron, kolla-toolbox, iscsid,
  tgtd; the Ussuri chrony image does not exist in Xena). Of the other images only the `ironic-api` bootstrap branch
  and the `bifrost-deploy` `ENTRYPOINT`/`CMD` were read, and every Dockerfile was searched for `HEALTHCHECK` and for
  `ENTRYPOINT`/`CMD` overrides. What the scripts do against real services and data is [NOT AVAILABLE].

## Related

- [Conventions and evidence labels](../start/conventions.md) — the definition of [CODE] and [NOT AVAILABLE]
- [What is not known](../troubleshooting/what-is-not-known.md) — everything marked [NOT AVAILABLE], by topic
- [Open questions](../troubleshooting/open-questions.md) — the open questions
  [Q1–Q14](../troubleshooting/open-questions.md#q1)
- [Technical findings](findings.md) — the fifteen headline findings, each with its evidence and its Xena status
- [Per-role fact sheets](factsheets/index.md) — the five fact sheets and how they were checked
- [Ansible listings](listings/index.md) — the `--list-tags` and `--list-tasks` listings used in the validation phase
