---
title: "Conventions"
description: "How the advanced topics name their sources, what was not checked, and how commands are marked."
tags: [evidence, conventions]
level: discover
remember:
  - "Each page ends with a folded <strong>Sources</strong> list: the files and lines read, section by section."
  - "No lab run was made for this module. What the sources do not show is said in plain words: not checked, not measured."
  - "Release history and vendor support statements are given with a link to the project or vendor page."
quiz:
  - q: "The Sources list of a page names <code>ovn/ovn-architecture.7.xml:136-140</code>. What does that mean?"
    options: ["The statement was tested on a lab", "The section rests on lines 136 to 140 of that file in the pinned OVN tree", "The statement holds for every OVN version"]
    answer: 1
    explain: "A source names the repository, the path and the lines, in the tree pinned in Sources and versions."
    see: "sources"
---

# Conventions

The pages of the advanced topics are written from source code, at the versions of
[Sources and versions](../reference/sources-and-versions.md). The text stays free of citations; the sources are at the
bottom of each page.

> [!NOTE]
> **Key answers**
>
> - **Sources:** one folded list at the bottom of each page ([Sources](#sources)).
> - **Not checked:** said in plain words; no lab run was made for this module.
> - **Commands:** read-only unless the page says otherwise ([Commands](#commands),
>   [Operation impact classes](#operation-impact-classes)).

## Sources

- Each page ends with a folded **Sources** list. It names, section by section, the files and lines that were read:
  `kolla-ansible/ansible/group_vars/all/neutron.yml:25-26` is the repository, the path in it and the lines.
- Documentation files that ship in a source tree (`ovn/ovn-architecture.7.xml`, `neutron/doc/source/...`) count as
  sources of that tree, at that version.
- What the sources do not show is said in the sentence: "not checked", "not measured". No lab run was made for this
  module.
- History and support statements, such as the release that made a feature the default, are given with a link to the
  project or vendor page that states them.

## Background

Some statements describe how Linux, KVM, QEMU or libvirt work in general: what a tap or a veth pair is, what a network
namespace isolates, that QEMU runs one process per guest, how QEMU copies memory during a live migration. They are the same on any Linux host and in their own
documentation, are not specific to the trees of this module. A page says when a table or a paragraph is background. What OpenStack
or Kolla-Ansible does with these pieces is read in the sources of the page.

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
- Live migration covers the libvirt driver of Nova with Kolla-Ansible.
- Not covered: OVS-DPDK, hardware offload, BGP with OVN, OVN interconnection between clouds, and the migration from
  ML2/OVS to ML2/OVN as a procedure.
