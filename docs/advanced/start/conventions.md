---
title: "Conventions and evidence labels"
description: "The evidence labels of the advanced topics, how source citations are written, how commands are marked, and the rule for history and vendor statements."
tags: [evidence, conventions]
level: discover
remember:
  - "<strong>CODE</strong> means shown by a pinned source tree, documentation files of that tree included, with a <code>repository/path:line</code> citation nearby."
  - "<strong>LAB</strong> means recorded on the OKD lab of this academy in November 2026; no new run was made for this module."
  - "<strong>NOT AVAILABLE</strong> means neither the sources nor a recorded run establish it."
  - "Release history and vendor support statements are given with a link to the project or vendor page, without a label."
quiz:
  - q: "A page cites <code>ovn/ovn-architecture.7.xml:136-140</code> with <span class=\"ev ev-code\">CODE</span>. What does that mean?"
    options: ["The statement was tested on a lab", "The statement is shown by lines 136 to 140 of that file in the pinned OVN tree", "The statement holds for every OVN version"]
    answer: 1
    explain: "A citation names the repository, the path and the lines, in the tree pinned in Sources and versions."
    see: "evidence-labels"
---

# Conventions and evidence labels

The advanced topics follow the rules of the rest of the academy: every statement an operator could act on says where it
comes from.

> [!NOTE]
> **Key answers**
>
> - **Three labels:** [CODE], [LAB], [NOT AVAILABLE] ([Evidence labels](#evidence-labels)); general Linux
>   background carries none ([Background](#background)).
> - **Citations:** `repository/path:line`, in the trees of [Sources and versions](../reference/sources-and-versions.md).
> - **Commands:** read-only unless the page says otherwise ([Commands](#commands),
>   [Operation impact classes](#operation-impact-classes)).

## Evidence labels

- **[CODE]** shown by the sources, with a citation nearby. A citation is a code span made of the short name of the
  repository, the path in it and the lines: `kolla-ansible/ansible/group_vars/all/neutron.yml:25-26`. Documentation files
  that ship in a source tree (`ovn/ovn-architecture.7.xml`, `neutron/doc/source/...`, `ovn-kubernetes/docs/...`) count as
  sources of that tree, at that version.
- **[LAB]** recorded on the [OKD lab](../../okd/start/conventions/#evidence-labels) of this academy, between 2026-11-11
  and 2026-11-14, with the date when it matters: [LAB: 2026-11-12]. Each one links to the record. No run was made for
  this module.
- **[NOT AVAILABLE]** neither the sources nor a recorded run establish it. The note in the label says what is missing.

History and support statements, such as "OVN-Kubernetes is the default since OpenShift 4.12" or "RHOSO 18 supports ML2/OVN",
are about products, not code. They are given with a link to the project or vendor page that states them, and without a
label.

## Background

Some statements describe how Linux, KVM, QEMU or libvirt work in general: what a tap or a veth pair is, what a network
namespace isolates, that QEMU runs one process per guest, how QEMU copies memory during a live migration. They are the same on any Linux host and in their own
documentation, are not specific to the trees of this module, and carry no label. A page says when a table or a
paragraph is background. As soon as a statement says what OpenStack, Kolla-Ansible or the operators do with these
pieces, it carries a label and a citation.

## Commands

- Commands are shown without the container prefix when the page says where they run.
- The debugging pages carry the impact class `read-only`: every command in them reads. A command that changes something
  (`ovs-tcpdump`, `neutron-ovn-db-sync-util` in `repair` mode) is named as a change in the text, and is not part of a
  procedure.
- Angle brackets mark what you replace: `<port id>`.

## Operation impact classes

A page with commands lists its impact classes in its front matter, and the site shows them under the title. The names
are those of the whole academy. This module uses one:

| Class | Meaning in this module |
|---|---|
| `read-only` | Every command of the procedure reads state or logs and changes nothing. A command that would change something is named as a change in the text and is not a step. |

## Scope

- Two chapters on virtualization, compute and network, a topic on live migration, then Open vSwitch and OVN. The
  section is built to receive other topics.
- Live migration covers the libvirt driver of Nova with Kolla-Ansible; the operators' way of setting the same options
  is not covered.
- Not covered: OVS-DPDK, hardware offload, BGP with OVN, OVN interconnection between clouds, and the migration from
  ML2/OVS to ML2/OVN as a procedure.
