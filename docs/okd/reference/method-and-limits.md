---
title: Method and limits of the study
description: How the OKD study was made from the pinned operator sources and the records of one lab, and what such a study cannot say.
tags: [evidence, unknowns]
quiz:
  - q: "Was any new lab run made for this study?"
    options: ["Yes, every page was run again in December 2026", "No: the LAB statements come from the records of November 2026, and the rest is read in the sources"]
    answer: 1
    explain: "No new run was made: what the code does not settle and no record shows is <span class=\"ev ev-na\">NOT AVAILABLE</span>, left for the community to confirm."
    see: "method"
  - q: "Is the OpenStack code of the services (Nova, Neutron…) read by this study?"
    options: ["Yes, at the commit of each operator", "No: the services run moving Antelope images, and only the operators that configure them are read"]
    answer: 1
    explain: "The services run <code>current-podified</code> Antelope images, a moving tag. The study reads the operators, <code>lib-common</code> and <code>edpm-ansible</code>; it does not read the OpenStack services."
    see: "limits-of-this-study"
---

# Method and limits of the study

The OKD module is a study of the OpenStack operators at one build, read in their sources, and of what one lab
recorded when it ran that build. This page says how the pages were made and what a study of this kind cannot say.

> [!NOTE]
> **Key answers**
>
> - **Two kinds of evidence:** the operator sources at the `18-stable` build of 2026-11-09, and the records of the lab
>   runs of 2026-11-11 to 2026-11-13 ([Sources](#sources), [Method](#method)).
> - **No new run:** what neither settles is [NOT AVAILABLE] and left for the community to confirm
>   ([Method](#method)).
> - **Not read:** Kubernetes, OKD, the OpenStack services themselves, and the operators of the services the lab does
>   not deploy ([Limits of this study](#limits-of-this-study)).

## Sources

The repositories, their commits and why each commit was chosen are listed in [Conventions §
Sources](../start/conventions.md#sources): openstack-operator `fdd663b`, the service operators that its `go.mod` pins
(keystone, glance, nova with placement, neutron, ovn, mariadb, infra), `lib-common` and `edpm-ansible`. The lab itself
(Terraform, scripts, manifests) is part of this repository, under `docs/okd/`, and is cited with the prefix `lab/`.

The lab records are the status lines of the pages, [Versions and validation status](../docs/versions.md) and the
entries of the [Knowledge base](../docs/knowledge-base/index.md), written while the lab ran.

## Method

The module was rewritten in the shape of Kolla-Ansible Academy, from the pages of the former lab repository:

1. **Pinning.** The commit of openstack-operator was chosen from the build timestamp of the installed bundle; the
   service operators from its `go.mod`; `edpm-ansible` from the date (see [Conventions §
   Sources](../start/conventions.md#sources)).
2. **Mapping.** Each page of the former module was assigned to a part of the new one (Start, Installation, Concepts,
   Components, Operations, Risk and impact, Troubleshooting, Reference). The map, page by page, is
   `research/okd/change-map.md` at the root of this repository.
3. **Re-reading.** Each statement about what an operator does was searched in the pinned sources and given a
   `repository/path:line` citation, or marked [NOT AVAILABLE]. Each statement about what the lab showed kept its
   record and became [LAB], with its date when it matters.
4. **New pages.** The pages that the former module did not have (components, risk register, technical findings, known
   bugs, generated inventory) were written from the sources, and from the lab records where they exist.
5. **Checks.** Every citation is checked by a script against the pinned trees: the file must exist at that commit and
   the lines must be inside it. The site checks of the academy (`make docs-check docs-build STRICT=1`) run on every page.
6. **No lab run.** No new run was made for this study, and none is planned. A point that needs one is left for the
   community, through an issue on the repository.

The former module also had an upstream contribution workspace (candidate bug reports and documentation fixes for the
operators and OKD). It was removed; the technical facts of its topics are kept as known bugs and open questions, with
their evidence.

## Limits of this study

- **One build.** Everything [CODE] holds for the commits of [Conventions § Sources](../start/conventions.md#sources).
  `18-stable` moved after the build: on 2026-12-01 its head was `f719853`, with three more dependency bumps, a change of
  the default exporter images (`f444ac9`), an RBAC grant for `rabbitmqclusters` (`adc61ed`) and the removal of legacy
  OLM references from the CRDs of the service operators (`9cce3fa`). Those changes are named, not studied. `main` and
  `19.0-beta`, which deploy OpenStack master on CentOS Stream 10, are not studied at all.
- **Moving images.** The service images (`current-podified`) and the Ansible runner image (`18-stable-latest`) are
  moving tags: which OpenStack and `edpm-ansible` code the lab ran is [NOT AVAILABLE] beyond the digests that the lab
  recorded.
- **Not read in source.** Kubernetes, OKD (its installer, the Machine Config Operator, OLM, etcd), cert-manager, MetalLB
  and the RabbitMQ cluster operator are not read. What they do is [LAB] when the lab showed it, [NOT AVAILABLE]
  otherwise. The OpenStack services (Keystone, Nova, Neutron…) are not read either: their configuration is, as the
  operators render it.
- **Services the lab does not deploy.** Cinder, Swift, Horizon, Heat, Barbican, Octavia, Manila, Ironic, Designate,
  Telemetry and Watcher are disabled in the lab. Their operators are not read; the
  [services not deployed](../docs/concepts/05-service-lifecycle-reference.md) are only named.
- **One lab.** Every [LAB] statement comes from one deployment on one host cloud, behind an HTTPS proxy, with KVM on the
  compute node, one OKD node and one Galera replica. A timing is the timing of that lab. High availability, the QEMU
  emulation path, an unclean stop and the OKD upgrade were not run.
- **Configuration of the lab.** Defaults are read in the sources; what the lab sets is read in its manifests
  (`lab/deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl`). A statement about a field the lab does not
  set describes the default only.

## Related

- [Conventions and evidence labels](../start/conventions.md) — the three labels and the pinned sources
- [Versions and validation status](../docs/versions.md) — what the lab ran, item by item
- [Open questions](../docs/knowledge-base/open-questions.md) — what is still open, for the community to confirm
