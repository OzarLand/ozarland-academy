---
title: Method and limits of the study
description: How the Kolla-Ansible victoria-eol sources were read, re-studied from the Ussuri study, and the limits of a study that rests on source code only.
tags: [evidence, unknowns, images]
remember:
  - "The study rests only on reading source code: kolla-ansible <code>victoria-eol</code>, the kolla image repository <code>victoria-eol</code> and the Ansible 2.9.27 source."
  - "All conclusions come from the Victoria implementation, not from Ussuri or from newer releases."
  - "There are no timings: no run is used, so no wall time is known; work can only be counted from the code."
  - "No container or VM behaviour is used as evidence: every statement about data-plane or VM impact is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
  - "The kolla image sources were read, not built or run: what the scripts do against real services and data is not available. <span class=\"ev ev-na\">NOT AVAILABLE</span>"
quiz:
  - q: "Does the Victoria study use any run against a host as evidence?"
    options: ["Yes: the <code>--list-tasks</code> listings ran the playbook against the hosts", "No: the only Ansible output used is the <code>--list-tags</code>/<code>--list-tasks</code> parse of the playbooks, which runs nothing against a host"]
    answer: 1
    explain: "The study rests only on reading source code: kolla-ansible <code>victoria-eol</code>, the kolla image repository <code>victoria-eol</code>, and the Ansible 2.9.27 source."
    see: "limits-of-this-study"
  - q: "Can you take restart or deploy wall times from this study?"
    options: ["No: no run is used, so no wall time is known; work can only be counted from the code", "Yes, from the performance analysis phase"]
    answer: 0
    explain: "There are no timings. The performance analysis read per-host task chains from the role sources and the <code>--list-tasks</code> listing; it ran nothing."
    see: "limits-of-this-study"
  - q: "Were the kolla images built and run to see what their start scripts do?"
    options: ["Yes, each image was built once for validation", "Only the Nova and Neutron images", "No: the kolla image sources were read, not built or run"]
    answer: 2
    explain: "The base start path and the start scripts of the listed images were read from the kolla <code>victoria-eol</code> repository. What the scripts do against real services and data is <span class=\"ev ev-na\">NOT AVAILABLE</span>."
    see: "limits-of-this-study"
---

# Method and limits of the study

A source-level study of **Kolla-Ansible `victoria-eol`** (`openstack/kolla-ansible`, tag `victoria-eol`, 11.x series,
commit `0ea4146`). It covers how Kolla-Ansible orchestrates an OpenStack platform, what each tag really executes, how
runs scale with the number of compute nodes, and what Kolla-Ansible commands do to a running production platform.

The pages were re-studied from the earlier study of `ussuri-eol`, one release before. All conclusions come from the
Victoria implementation, not from Ussuri or from newer releases. Each one is labelled with its evidence level:
**[CODE]** or **[NOT AVAILABLE]** (see [Evidence labels](../start/conventions.md#evidence-labels)).

> [!NOTE]
> **Key answers**
>
> - **Sources:** kolla-ansible and kolla at `victoria-eol`, and Ansible 2.9.27 ([Sources](#sources)).
> - **How the Victoria pages were made:** citations of lines that are textually unchanged since `ussuri-eol` were
>   carried over mechanically and checked by line identity; the changed lines and the changes between the two releases
>   were re-read by hand in the Victoria sources ([Method](#method)).
> - **Limits of the study:** source code only and no timings; every statement about data-plane or VM impact is
>   [NOT AVAILABLE] ([Limits of this study](#limits-of-this-study)).

## Sources

| Source | Version |
|---|---|
| kolla-ansible | tag `victoria-eol` (11.x series, commit `0ea4146`); `openstack_release: "victoria"` (`ansible/group_vars/all.yml:541`) |
| kolla (image repository) | tag `victoria-eol` (commit `346ac3e`) |
| Ansible | 2.9.27, the last 2.9 release. `tools/kolla-ansible:58-59` accepts 2.9 only (`ANSIBLE_VERSION_MIN=2.9`, `ANSIBLE_VERSION_MAX=2.9`) |

There is no ansible-collection-kolla for this release: `bootstrap-servers` is still the `baremetal` role of
kolla-ansible. The Ussuri sources (kolla-ansible and kolla `ussuri-eol`) were read only to see what changed.

## Method

| Phase | What was done |
|---|---|
| 1. Source exploration (Ussuri study) | Read `tools/kolla-ansible`, `site.yml`, `nova.yml`, `gather-facts.yml`, `group_vars/all.yml`, the `kolla_docker`/`kolla_toolbox` modules, `merge_configs`, filters, and the `common`, `nova`, `nova-cell`, `neutron`, `openvswitch` and service-* helper roles in full, plus the kolla image start path and one-shot containers |
| 2. Change map | The `ussuri-eol` and `victoria-eol` trees of kolla-ansible and kolla were diffed (code only: documentation, release notes and tests excluded; release notes read as pointers). The cross-cutting changes were each checked in the code: `common` as a play of its own, container healthchecks, the HAProxy template and restart order, RabbitMQ and MariaDB image changes, removed roles (`congress`, `mongodb`, `nova-hyperv`), Neutron bootstrap and `ml2_conf.ini` changes |
| 3. Carrying the pages over | The Ussuri pages were copied. A citation was rewritten mechanically only when every cited line is textually unchanged in the same file of the Victoria tree; its line numbers were then checked by line identity. Every other citation (changed lines, removed files, ambiguous relative paths) was listed for a re-study by hand |
| 4. Re-study | The listed citations and the change-map items were re-read in the Victoria sources, by lot, and their prose rewritten; a statement whose evidence is gone was rewritten, removed or marked [NOT AVAILABLE]. Finding, risk and question IDs were kept; an item that no longer holds in Victoria keeps its entry and says so, with the code |
| 5. Generated material | Regenerated from the Victoria tree, not edited by hand: [Generated inventory](generated-inventory.md) (`tools/extract_kolla_inventory.py`), the service cards of the [component pages](../components/index.md) (`tools/service_cards.py`) and the [Ansible listings](listings/index.md) (Ansible 2.9.27) |
| 6. Validation | Every `path:line` citation checked against the Victoria trees; Ansible 2.9.27 `--list-tags`/`--list-tasks` listings of the real playbook ([Ansible listings](listings/index.md)) |

## Limits of this study

- **Source code only.** The study rests only on reading source code: kolla-ansible `victoria-eol`, the kolla image
  repository `victoria-eol`, and the Ansible 2.9.27 source. The only Ansible output used is its
  `--list-tags`/`--list-tasks` parse of the playbooks ([Ansible listings](listings/index.md)), which runs nothing
  against a host. The semantics of `kolla_set_configs --check` are read from the kolla source ([Kolla images
  §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)).
- **There are no timings.** No run is used, so no wall time is known; work can only be counted from the code ([Compute
  scaling](../concepts/compute-scaling-and-performance.md)).
- **No container or VM behaviour is used as evidence.** Every statement about data-plane or VM impact is
  [NOT AVAILABLE].
- **The depth of reading varies.** The core services are traced in the pages of the study other than the fact sheets;
  the other roles are covered by the [fact sheets](factsheets/index.md) only. In Victoria, a statement whose cited
  lines did not change since Ussuri was checked by line identity, not re-derived from scratch.
- **The kolla image sources were read, not built or run.** From the kolla `victoria-eol` repository: the base start path
  (`docker/base`: `Dockerfile.j2`, `start.sh`, `set_configs.py`, `copy_cacerts.sh`, `httpd_setup.sh`, `sudoers`,
  healthcheck scripts) and the start scripts of the images listed in [Kolla images](../concepts/kolla-images.md) (Nova,
  Neutron, Open vSwitch, OVN, Keystone, Glance, Placement, Cinder, Heat, Horizon, Barbican, Octavia, Manila, Swift,
  MariaDB, RabbitMQ, memcached, HAProxy, keepalived incl. `check_alive.sh`, fluentd, cron, kolla-toolbox, chrony,
  iscsid, tgtd). Of the other images only the `ironic-api` bootstrap branch and the `bifrost-deploy` `ENTRYPOINT`/`CMD`
  were read, and every Dockerfile was searched for `HEALTHCHECK` and for `ENTRYPOINT`/`CMD` overrides. What the scripts
  do against real services and data is [NOT AVAILABLE].

## Related

- [Conventions and evidence labels](../start/conventions.md) — the definition of [CODE] and [NOT AVAILABLE]
- [What is not known](../troubleshooting/what-is-not-known.md) — everything marked [NOT AVAILABLE], by topic
- [Open questions](../troubleshooting/open-questions.md) — the open questions
  [Q1–Q14](../troubleshooting/open-questions.md#q1)
- [Technical findings](findings.md) — the seventeen headline findings, each with its evidence
- [Per-role fact sheets](factsheets/index.md) — the five fact sheets and how they were checked
- [Ansible listings](listings/index.md) — the `--list-tags` and `--list-tasks` listings used in the validation phase
