---
title: Conventions and evidence labels
description: The three evidence labels of the OKD study, the sources and commits it reads, the impact classes of the operation pages and how pages are built.
tags: [evidence, risk]
remember:
  - "<strong>CODE</strong> means shown by the pinned sources, with a <code>repository/path:line</code> citation nearby."
  - "<strong>LAB</strong> means recorded on the one lab of this module, between 2026-11-11 and 2026-11-13, with the date of the run when it matters."
  - "<strong>NOT AVAILABLE</strong> means neither the sources nor a recorded run establish it."
  - "The operators are read at the <code>18-stable</code> build of 2026-11-09 (openstack-operator <code>fdd663b</code>); OKD itself is not read in source."
  - "An impact class says that at least one command of the page has that impact, not that all do."
quiz:
  - q: "What does the evidence label <span class=\"ev ev-lab\">LAB</span> mean?"
    options: ["The sources show it", "It was recorded on the lab of this module, in November 2026", "It holds on every OKD cluster"]
    answer: 1
    explain: "<span class=\"ev ev-lab\">LAB</span> means recorded on the one lab of this module, between 2026-11-11 and 2026-11-13. A number with that label holds for that environment only."
    see: "evidence-labels"
  - q: "A page says a change rolls the pods only when the rendered configuration changes. Which impact class does it carry?"
    options: ["<code>read-only</code>", "<code>restarts-on-drift</code>", "<code>recreates-containers</code>"]
    answer: 1
    explain: "<code>restarts-on-drift</code>: the service operator recomputes a hash of its inputs and the pods roll only when that hash changes <span class=\"ev ev-code\">CODE</span>."
    see: "operation-impact-classes"
  - q: "Which commit of openstack-operator does the study read?"
    options: ["The head of <code>main</code>", "<code>fdd663b</code>, the last <code>18-stable</code> commit before the build of 2026-11-09", "The tag <code>v0.1.0</code>"]
    answer: 1
    explain: "The lab installs the bundle <code>openstack-operator.v0.8.0</code> built on 2026-11-09 08:12 UTC; the last <code>18-stable</code> commit before it is <code>fdd663b</code>, which sets <code>VERSION ?= 0.8.0</code>."
    see: "sources"
---

# Conventions and evidence labels

This page defines the three evidence labels used on every page of the OKD study, the sources it reads, the impact
classes shown on operation pages, and how the pages are built.

> [!NOTE]
> **Key answers**
>
> - **Three labels:** [CODE], shown by the pinned sources with a `repository/path:line` citation nearby; [LAB],
>   recorded on the lab of this module; [NOT AVAILABLE], established by neither ([Evidence labels](#evidence-labels)).
> - **One version:** the OpenStack operators of the `18-stable` branch as built on 2026-11-09 (openstack-operator
>   `fdd663b`, bundle `openstack-operator.v0.8.0`), with OpenStack 2023.1 Antelope images, on OKD
>   `4.22.0-okd-scos.10` ([Sources](#sources)).
> - **An impact class is a "can":** it says that at least one command of the page has that impact
>   ([Operation impact classes](#operation-impact-classes)).
> - **Kubernetes and OKD are not read in source:** what they do is [LAB] when the lab showed it, otherwise
>   [NOT AVAILABLE] ([Method and limits](../reference/method-and-limits.md#limits-of-this-study)).

## Evidence labels

The same three labels are used everywhere, and this is their single definition.

- **[CODE]** shown by the sources of [Sources](#sources), with a citation nearby. A citation is a code span made of the
  short name of the repository, the path in it and the lines: `openstack-operator/internal/openstack/keystone.go:32-39`.
  The prefix `lab/` names the files of the lab itself, under `docs/okd/` of this repository
  (`lab/config/lab.env.example:39`).
- **[LAB]** recorded on the lab of this module: one deployment on one host cloud, run between 2026-11-11 and
  2026-11-14, behind an HTTPS proxy, with one OKD node and one compute node (up to three for a few hours). When the date
  matters it is written in the label: [LAB: 2026-11-12]. A duration, a count or a timing always has this label: the
  code gives none. The records are kept in the [Knowledge base](../reference/knowledge-base/index.md); no new run was made
  for this study, and none is planned.
- **[NOT AVAILABLE]** neither the sources nor a recorded run establish it. Everything with this label is listed by
  topic in [What is not known](../troubleshooting/what-is-not-known.md), for the community to confirm.

A statement can carry two labels: what the code does [CODE], then what the lab showed of it [LAB]. When the two
disagree, the page says so and both stay.

The generic contract of the Kubernetes API (a `get`, `list`, `watch` or `describe` changes no object; a Deployment
replaces its pods when its pod template changes) is not labelled: it is the frame the operators are written for, and
the [Concepts](../concepts/index.md) introduce it.

## Sources

The lab installs the operator catalog pinned by digest in `lab/config/lab.env.example:39`. That catalog installs the
bundle `openstack-operator.v0.8.0`, release `0.8.0-1794211973`: the build timestamp `1794211973` is
2026-11-09 08:12:53 UTC [LAB: 2026-11-11]. The upstream projects publish no tag for `18-stable` (openstack-operator has
only `v0.1.0`), so the study pins commits:

| Short name | Repository | Commit | Date | Why this commit |
|---|---|---|---|---|
| `openstack-operator` | openstack-k8s-operators/openstack-operator | `fdd663b` | 2026-11-09 07:25 | Last commit of `18-stable` before the build; it sets `VERSION ?= 0.8.0` (`openstack-operator/Makefile:6`) |
| `keystone-operator` | openstack-k8s-operators/keystone-operator | `69e4c03` | 2026-11-06 | Pinned by `openstack-operator/go.mod` at `fdd663b` |
| `glance-operator` | openstack-k8s-operators/glance-operator | `ea059e2` | 2026-11-06 | Same |
| `nova-operator` | openstack-k8s-operators/nova-operator | `9258a99` | 2026-11-06 | Same; it also holds the Placement API (`openstack-operator/api/core/v1beta1/openstackcontrolplane_types.go:47`) |
| `neutron-operator` | openstack-k8s-operators/neutron-operator | `456520c` | 2026-11-06 | Same |
| `ovn-operator` | openstack-k8s-operators/ovn-operator | `1048c01` | 2026-11-06 | Same |
| `mariadb-operator` | openstack-k8s-operators/mariadb-operator | `807dc39` | 2026-11-03 | Same |
| `infra-operator` | openstack-k8s-operators/infra-operator | `cd6b239` | 2026-11-03 | Same; it holds RabbitMQ, Memcached, the networks and the DNS (`openstack-operator/api/core/v1beta1/openstackcontrolplane_types.go:30`) |
| `lib-common` | openstack-k8s-operators/lib-common | `3102c1c` | 2026-10-29 | Same |
| `edpm-ansible` | openstack-k8s-operators/edpm-ansible | `d38e6bb` | 2026-10-30 | Last commit of `18-stable` before the build; see the limit below |

The `go.mod` pins the API module of each service operator. The images of the operators are pinned by digest in the same
file of the same commit (`openstack-operator/config/operator/manager_operator_images.yaml:16-55`), and the dependency
bump that the build includes changed both in one commit. That the image of each operator was built from the commit of
its API module is the reading of that bump, not a fact the study could check: the registry was out of reach
[NOT AVAILABLE].

The Ansible run on the compute nodes uses the image `openstack-ansibleee-runner:18-stable-latest`
(`openstack-operator/config/operator/default_images.yaml:16-17`), a moving tag. The study reads `edpm-ansible` at the
last `18-stable` commit before the build; which commit the lab's runner image held is [NOT AVAILABLE].

The OpenStack services run the 2023.1 Antelope images `quay.io/podified-antelope-centos9/*:current-podified`
(`openstack-operator/config/operator/default_images.yaml:172-175`), also a moving tag: the OpenStack code itself is not
read.

## Operation impact classes

An operation page lists its impact classes in its front matter, and the site shows them under the page title. A page
can carry several classes: a class says that at least one command of the page has that impact, not that all do. The
names are the ones of the whole academy; their meaning here is the operator model's:

| Class | Meaning in this module | Support in the sources |
|---|---|---|
| `read-only` | The command reads objects or logs and changes nothing. | `oc get`, `oc describe`, `oc logs` and the read commands of the OpenStack client. The API contract, not the operators. |
| `writes-config` | The command stores a change that takes effect only at a later, separate step. | Editing an `OpenStackDataPlaneNodeSet` only updates its `status.configHash` (`openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:237-245`); Ansible runs only when an `OpenStackDataPlaneDeployment` is created (`openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:301-317`) [CODE]. |
| `restarts-on-drift` | The command can roll pods, only if the rendered configuration changes. | The control plane copies each service template into the service resource (`openstack-operator/internal/openstack/keystone.go:130-138`); the service operator hashes its inputs (`keystone-operator/internal/controller/keystoneapi_controller.go:1997-2015`) and writes the hash into the pod template as `CONFIG_HASH` (`keystone-operator/internal/keystone/deployment.go:83-84`). Same inputs, same hash, no rollout [CODE]. |
| `recreates-containers` | The command replaces pods, or containers on a compute node, whatever the configuration. | Deleting a pod; changing the image of a service, which the control plane writes into the service resource (`openstack-operator/internal/openstack/keystone.go:137`) [CODE]. |
| `pulls-images` | Not used in this module: no operation only downloads images. | — |
| `critical` | The page covers an operation rated Critical in the risk register. | The Severity column of the [Risk register](../risk/risk-register.md#matrix): R14 and R15. |
| `maintenance-window` | The study asks to plan the operation as a maintenance. | The Precautions of the risks that ask for a maintenance or a maintenance window: [R7](../risk/risk-register.md#r7), [R11](../risk/risk-register.md#r11), [R13](../risk/risk-register.md#r13). |
| `recovery` | The page is a backup or recovery procedure. | `GaleraBackup` and `GaleraRestore` (`mariadb-operator/api/v1beta1/galerabackup_types.go`, `mariadb-operator/api/v1beta1/galerarestore_types.go`), etcd restore. |

## How pages are built

- **Every page:** a title, an introduction of one to three sentences, a "Key answers" note when the study has one for
  the page, the body, and a closing "Related" list.
- **Callouts** are the five GitHub alerts: note, tip, important, warning and caution.
- **Commands** are written for the `oc` client of OKD, in the namespace `openstack` unless the command says
  otherwise. `oc` is `kubectl` with OKD additions: every `oc get`, `oc describe` or `oc delete` of this module works with
  `kubectl`.
- **Operation pages:** the impact classes are shown under the title, and the lab evidence of the page is stated under
  its introduction. Most pages follow seven numbered sections: initial symptoms (usually a need), read-only
  investigation, expected observations, root cause (the mechanism), resolution, verification, risks and precautions.
  Risks are cited by number (R1 to R24) and link to the [risk register](../risk/risk-register.md).
- **Lab pages:** the [Installation](../installation/index.md) runs the scripts of the lab; its pages say what each
  script does, with `lab/` citations.

## Command labels

Every command block of the operation, troubleshooting and installation pages carries one label:

| Label | Meaning |
|---|---|
| **[READ-ONLY]** | Reads state. Safe at any time, including during an incident. A read-only block may write a file on the bastion or start a short-lived helper pod (`oc debug node/...`, a privileged pod that lives for the command only); it never changes a lab resource. |
| **[CHANGE]** | Changes the platform in a way that can be reverted. Read the risks of the page first. |
| **[DESTRUCTIVE]** | Deletes data or state that reverting the command does not bring back. |

A label describes the block, not the page: the impact classes of the page sum up its strongest commands.

## Related

- [Method and limits of the study](../reference/method-and-limits.md) — how the sources were read, and what a study of
  one build on one lab cannot say
- [Glossary](../reference/glossary.md) — the terms of the operator model, with the place where each is defined
- [Versions and validation status](../reference/versions-and-validation.md) — what the lab ran, and when
