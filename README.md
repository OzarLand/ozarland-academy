# OzarLand Academy

**Learn to run OpenStack, step by step.** Part of [OzarLand](https://github.com/OzarLand/ozarland): *learn, share, operate
OpenStack together.*

OzarLand Academy is the reading side of the [path of OzarLand](https://ozarland.com/), in six stages: Understand, Use,
Deploy, Operate, Repair, Advanced. Each module has its own pages under `docs/<module>/` and its own site in the portal:

| Stage | Module | What it gives you | Sources | Status |
|---|---|---|---|---|
| 1 Understand | Cloud basics | The basic concepts of OpenStack, one need at a time: why each piece of a cloud exists, and what it is called | [docs/village/](docs/village/index.md) | available |
| 3 Deploy | Quick lab | A disposable OpenStack lab on cloud VMs in about an hour, with break-and-repair exercises | [docs/lab/](docs/lab/index.md) | available |
| 3 Deploy | Deployment patterns | Ways to deploy OpenStack with Kolla-Ansible, compared rather than prescribed | [docs/deploy/](docs/deploy/index.md) | available |
| 4 Operate | Kolla-Ansible Academy | Kolla-Ansible Day-2 operations learned from the source code, one study per OpenStack release | [docs/day2/](docs/day2/2024.1/index.md) | available |
| 5 Repair | VM runbooks | Symptom-driven runbooks for instance and hypervisor problems | [docs/runbooks/](docs/runbooks/index.md) | available |
| 5 Repair | Production guide | Visual memos for production: one operational lesson per page | [docs/production/](docs/production/index.md) | available |
| 5 Repair | Investigations | How to find the cause of an incident: twenty commands and what each one proves, six incident cases, an index of error messages, a method | [docs/investigations/](docs/investigations/index.md) | available |
| 6 Advanced | OKD OpenStack lab | OpenStack run by Kubernetes operators on OKD: a reproducible lab for operators who know Kolla-Ansible | [docs/okd/](docs/okd/index.md) | available |
| 6 Advanced | Advanced topics | Deep dives into the mechanisms under OpenStack: compute and network virtualization (KVM, libvirt, Nova, Linux networking), Open vSwitch, OVN, how OKD and the OpenStack operators use OVN, and how to debug them | [docs/advanced/](docs/advanced/index.md) | available |
| 6 Advanced | Operator skills | Nine Agent Skills that make Claude follow a senior OpenStack operator's method, with a validation status for every procedure | [docs/skills/](docs/skills/index.md) | available |

The modules come from separate OzarLand repositories, moved here one at a time with their history: their pages keep
the history of the former repository (`git log --follow docs/<module>/index.md`).

[academy.toml](academy.toml) is the registry that every tool reads: the modules in the order of the path, and the
releases of the day-2 module.

## Claude Code plugin

The [Operator skills](docs/skills/index.md) are also a Claude Code plugin, published by the marketplace of this
repository ([.claude-plugin/marketplace.json](.claude-plugin/marketplace.json)). In Claude Code:

```text
/plugin marketplace add OzarLand/ozarland-academy
/plugin install openstack-operations@openstack-operator-skills
```

The marketplace keeps the name it had in its former repository, so the plugin name does not change.

## Portal

**<https://academy.ozarland.com/>**

The portal is the recommended way to read the academy: its root lists the modules under the stages of the path, and every module (and every
release of the day-2 module) is a site of its own, with its search, its navigation and its "recently updated" list.
The Docs workflow ([.github/workflows/docs.yml](.github/workflows/docs.yml)) rebuilds and publishes it on every push to
`main` that changes the documentation.

The address of the portal comes from one variable of the repository, `SITE_DOMAIN`: empty, the portal is published at
the address above; set to a domain name, at `https://<SITE_DOMAIN>/`. The pages only use relative links, so they do not
change when the address does. [tools/site/README.md](tools/site/README.md#address-of-the-portal) says how to switch.

## Operate: Kolla-Ansible Academy (`day2`)

The day-2 module makes learning Kolla-Ansible easier: it explains what each tag really executes, how runs scale with
the number of compute nodes, and what Kolla-Ansible commands do to a running platform, with a learning journey in five
stages for beginners. The study rests only on reading source code; nothing was run against a host ([Method and limits
of the study](docs/day2/2023.1/reference/method-and-limits.md)).

The module is organised by release of OpenStack and Kolla-Ansible. Each release is a separate study, with its own pages
under `docs/day2/<release>/` and its own site at `day2/<release>/` in the portal. Fourteen releases are studied today,
Ussuri, Victoria, Wallaby, Xena, Yoga, Zed, 2023.1, 2023.2, 2024.1, 2024.2, 2025.1, 2025.2, 2026.1 and 2026.2:

| Release | OpenStack | Kolla-Ansible | Sources |
|---|---|---|---|
| `ussuri` | Ussuri | 10.x, tag `ussuri-eol` | [docs/day2/ussuri/](docs/day2/ussuri/index.md) |
| `victoria` | Victoria | 11.x, tag `victoria-eol` | [docs/day2/victoria/](docs/day2/victoria/index.md) |
| `wallaby` | Wallaby | 12.x, tag `wallaby-eol` | [docs/day2/wallaby/](docs/day2/wallaby/index.md) |
| `xena` | Xena | 13.x, tag `xena-eol` | [docs/day2/xena/](docs/day2/xena/index.md) |
| `yoga` | Yoga | 14.x, tag `yoga-eol` | [docs/day2/yoga/](docs/day2/yoga/index.md) |
| `zed` | Zed | 15.x, tag `zed-eol` | [docs/day2/zed/](docs/day2/zed/index.md) |
| `2023.1` | 2023.1 Antelope | 16.x, tag `2023.1-eol` | [docs/day2/2023.1/](docs/day2/2023.1/index.md) |
| `2023.2` | 2023.2 Bobcat | 17.x, tag `2023.2-eol` | [docs/day2/2023.2/](docs/day2/2023.2/index.md) |
| `2024.1` | 2024.1 Caracal | 18.x, tag `2024.1-eom` | [docs/day2/2024.1/](docs/day2/2024.1/index.md) |
| `2024.2` | 2024.2 Dalmatian | 19.x, tag `2024.2-eol` | [docs/day2/2024.2/](docs/day2/2024.2/index.md) |
| `2025.1` | 2025.1 Epoxy | 20.x, tag `2025.1-eom` | [docs/day2/2025.1/](docs/day2/2025.1/index.md) |
| `2025.2` | 2025.2 Flamingo | 21.x, tag `21.3.0` | [docs/day2/2025.2/](docs/day2/2025.2/index.md) |
| `2026.1` | 2026.1 Gazpacho | 22.x, tag `22.2.0` | [docs/day2/2026.1/](docs/day2/2026.1/index.md) |
| `2026.2` | 2026.2 Hibiscus | 23.x, tag `23.0.0` | [docs/day2/2026.2/](docs/day2/2026.2/index.md) |

The registry also lists the planned releases, from Wallaby (Kolla-Ansible 12.x) onwards. A planned release has no
content: the portal shows it in the release selector as "coming soon" and publishes a single page that says the study
is not available yet. [Adding a release](CONTRIBUTING.md#adding-a-release) says how a release is planned, added or made
available.

This module was published until now as Kolla-Ansible Academy, in the repository `OzarLand/kolla-ansible-academy`; its
history continues here.

### Versions studied: Ussuri

| Component | Version |
|---|---|
| OpenStack release | Ussuri (`openstack_release: "ussuri"`, `ansible/group_vars/all.yml:530`) |
| Kolla-Ansible | 10.x series, the Ussuri series: tag `ussuri-eol`, commit `8a94fe9`. The last numbered release tag of the series in `openstack/kolla-ansible` is `10.4.0`; `ussuri-eol` is a later commit |
| Kolla (images) | tag `ussuri-eol` of `openstack/kolla` |
| Ansible | 2.9.27 |

All conclusions come from the Ussuri implementation, not from newer releases.

### Versions studied: Victoria

| Component | Version |
|---|---|
| OpenStack release | Victoria (`openstack_release: "victoria"`, `ansible/group_vars/all.yml:541`) |
| Kolla-Ansible | 11.x series, the Victoria series: tag `victoria-eol`, commit `0ea4146` (2022-12-07). The last numbered release tag of the series in `openstack/kolla-ansible` is `11.4.0`; `victoria-eol` is a later commit |
| Kolla (images) | tag `victoria-eol` of `openstack/kolla`, commit `346ac3e` |
| Ansible | 2.9.27 (Victoria accepts Ansible 2.9 only) |

The Victoria pages were re-studied from the Ussuri study, one release forward: citations of lines that are textually
unchanged between `ussuri-eol` and `victoria-eol` were carried over mechanically and checked by line identity; the
changed lines and the cross-cutting changes were re-read by hand in the Victoria sources. [Method and
limits](docs/day2/victoria/reference/method-and-limits.md) says what changed, and
[research/victoria/](research/victoria/README.md) holds the change map.

### Versions studied: Wallaby

| Component | Version |
|---|---|
| OpenStack release | Wallaby (`openstack_release: "wallaby"`, `ansible/group_vars/all.yml:543`) |
| Kolla-Ansible | 12.x series: tag `wallaby-eol`, commit `9090418` |
| Kolla (images) | tag `wallaby-eol` of `openstack/kolla`, commit `6c6adfc` |
| ansible-collection-kolla | none: the collection does not exist for this release (`bootstrap-servers` is the `baremetal` role) |
| Ansible | ansible-base 2.10.17 (`tools/kolla-ansible` accepts 2.9 to 2.10) |

The Wallaby pages were re-studied from the Victoria study: citations of lines unchanged between `victoria-eol` and
`wallaby-eol` were carried over mechanically and checked by line identity, and the changed lines and the cross-cutting
changes were re-read by hand; [Method and limits](docs/day2/wallaby/reference/method-and-limits.md) says what changed,
and [research/wallaby/](research/wallaby/README.md) keeps the change map used for the re-study. No lab run was made: the
points that the code does not settle are left for the community to confirm, through an issue.

### Versions studied: Xena

| Component | Version |
|---|---|
| OpenStack release | Xena (`openstack_release: "xena"`, `ansible/group_vars/all.yml:545`) |
| Kolla-Ansible | 13.x series: tag `xena-eol`, commit `1eb757f` |
| Kolla (images) | tag `xena-eol` of `openstack/kolla`, commit `1a4981f` |
| ansible-collection-kolla | none: the collection does not exist for this release (`bootstrap-servers` is the `baremetal` role) |
| Ansible | ansible-core 2.11.12 (`tools/kolla-ansible` accepts 2.10 to 2.11) |

The Xena pages were re-studied backwards from the Yoga study, one release later: citations of lines unchanged between
`yoga-eol` and `xena-eol` were carried over mechanically and checked by line identity, and the changed lines and the
cross-cutting changes were re-read by hand in the Xena sources; [Method and
limits](docs/day2/xena/reference/method-and-limits.md) says what changed, and [research/xena/](research/xena/README.md)
keeps the change map used for the re-study. No lab run was made: the points that the code does not settle are left for
the community to confirm, through an issue.

### Versions studied: Yoga

| Component | Version |
|---|---|
| OpenStack release | Yoga (`openstack_release: "yoga"`, `ansible/group_vars/all.yml:571`) |
| Kolla-Ansible | 14.x series: tag `yoga-eol`, commit `4349d96` (a `yoga-eom` tag, commit `2e552b2`, also exists; `yoga-eol`, the last state of the branch, is studied) |
| Kolla (images) | tag `yoga-eol` of `openstack/kolla`, commit `d230b33` |
| ansible-collection-kolla | tag `yoga-eol`, commit `88bb722` (`requirements.yml` pins the branch `unmaintained/yoga`) |
| Ansible | ansible-core 2.12.10 (`tools/kolla-ansible` accepts 2.11 to 2.12) |

The Yoga pages were re-studied backwards from the Zed study, one release later: citations of unchanged lines were
carried over mechanically and checked by line identity, and the changed lines and the items of the change map were
re-read by hand in the Yoga sources. [Method and limits](docs/day2/yoga/reference/method-and-limits.md) says what
changed, and [research/yoga/](research/yoga/README.md) keeps the change map used for the re-study. No lab run was made:
the points that the code does not settle are left for the community to confirm, through an issue.

### Versions studied: Zed

| Component | Version |
|---|---|
| OpenStack release | Zed (`openstack_release: "zed"`, `ansible/group_vars/all.yml:578`) |
| Kolla-Ansible | 15.x series: tag `zed-eol`, commit `b1527cd` (a `zed-eom` tag also exists; `zed-eol`, the last state of the branch, is the one studied) |
| Kolla (images) | tag `zed-eol` of `openstack/kolla`, commit `ea0bfb6` |
| ansible-collection-kolla | tag `zed-eol`, commit `7802f5f` (`requirements.yml` pins `unmaintained/zed`) |
| Ansible | ansible-core 2.13.13 (`tools/kolla-ansible:10-11` accepts 2.12 to 2.13) |

The Zed pages were re-studied backwards from the 2023.1 study, one release later: citations whose lines are unchanged
in the Zed sources were carried over and checked by line identity, and every other citation and every difference
between the two releases was re-read in the Zed sources. [Method and limits](docs/day2/zed/reference/method-and-limits.md)
says what changed, and [research/zed/](research/zed/README.md) keeps the change map used for the re-study. No lab run
was made: the points that the code does not settle are left for the community to confirm, through an issue.

### Versions studied: 2023.1

| Component | Version |
|---|---|
| OpenStack release | 2023.1 Antelope (`openstack_release: "2023.1"`, `ansible/group_vars/all.yml:578`) |
| Kolla-Ansible | 16.x series: tag `2023.1-eol`, commit `4891a21` |
| Kolla (images) | tag `2023.1-eol` of `openstack/kolla`, commit `de82941` |
| ansible-collection-kolla | tag `2023.1-eol` (`requirements.yml` pins `unmaintained/2023.1`); it holds the `bootstrap-servers` roles |
| Ansible | ansible-core 2.14.18 (`tools/kolla-ansible:10-11` accepts 2.13 to 2.14) |

The 2023.1 pages were re-studied from the Ussuri study: every Ussuri citation was looked up in the 2023.1 sources and
every statement re-checked against them; [Method and limits](docs/day2/2023.1/reference/method-and-limits.md) says what
does not carry over.

### Versions studied: 2023.2

| Component | Version |
|---|---|
| OpenStack release | 2023.2 Bobcat (`openstack_release: "2023.2"`, `ansible/group_vars/all.yml:713`) |
| Kolla-Ansible | 17.x series: tag `2023.2-eol`, commit `94ecb2e` |
| Kolla (images) | tag `2023.2-eol` of `openstack/kolla`, commit `00d434e` |
| ansible-collection-kolla | tag `2023.2-eol`, commit `d0f2345` (`requirements.yml` pins `stable/2023.2`) |
| Ansible | ansible-core 2.15.13 (`tools/kolla-ansible:10-11` accepts 2.14 to 2.15) |

The 2023.2 pages were re-studied from the 2023.1 study, forward by one release: citations of lines that are unchanged in
2023.2 were carried over by a script and checked by line identity, and the changed lines and every item of the change
map were re-read by hand; [Method and limits](docs/day2/2023.2/reference/method-and-limits.md) says what changed, and
[research/2023.2/](research/2023.2/README.md) keeps the change map used for the re-study. No lab run was made: the points
that the code does not settle are left for the community to confirm, through an issue.

### Versions studied: 2024.1

| Component | Version |
|---|---|
| OpenStack release | 2024.1 Caracal (`openstack_release: "2024.1"`, `ansible/group_vars/all.yml:679`) |
| Kolla-Ansible | 18.x series: tag `2024.1-eom`, commit `890396f` |
| Kolla (images) | tag `2024.1-eom` of `openstack/kolla`, commit `ed7a36a` |
| ansible-collection-kolla | tag `2024.1-eom`, commit `82a0f5c` (`requirements.yml` pins `stable/2024.1`) |
| Ansible | ansible-core 2.16.20 (`tools/kolla-ansible:10-11` accepts 2.15 to 2.16) |

The 2024.1 pages were re-studied from the 2023.1 study in the same way: every 2023.1 citation was looked up in the
2024.1 sources and every statement re-checked against them; [Method and limits](docs/day2/2024.1/reference/method-and-limits.md)
says what changed, and [research/2024.1/](research/2024.1/README.md) keeps the change map used for the re-study.

### Versions studied: 2024.2

| Component | Version |
|---|---|
| OpenStack release | 2024.2 Dalmatian (`openstack_release: "2024.2"`, `ansible/group_vars/all.yml:798`) |
| Kolla-Ansible | 19.x series: tag `2024.2-eol`, commit `e3f40c8` |
| Kolla (images) | tag `2024.2-eol` of `openstack/kolla`, commit `a77ec9d` |
| ansible-collection-kolla | tag `2024.2-eol`, commit `73bc3fa` (`requirements.yml` pins `stable/2024.2`) |
| Ansible | ansible-core 2.17.14 (`requirements.txt` accepts 2.16 to 2.17) |

The 2024.2 pages were re-studied from the 2024.1 study: citations of lines unchanged between the two trees were carried
over mechanically and checked by line identity, and every changed line and change-map item was re-read by hand in the
2024.2 sources; [Method and limits](docs/day2/2024.2/reference/method-and-limits.md) says what changed, and
[research/2024.2/](research/2024.2/README.md) keeps the change map used for the re-study. No lab run was made: the
points that the code does not settle are left for the community to confirm, through an issue.

### Versions studied: 2025.1

| Component | Version |
|---|---|
| OpenStack release | 2025.1 Epoxy (`openstack_release: "2025.1"`, `ansible/group_vars/all.yml:795`) |
| Kolla-Ansible | 20.x series: tag `2025.1-eom`, commit `7222f0f` |
| Kolla (images) | tag `2025.1-eom` of `openstack/kolla`, commit `c4b53a2` |
| ansible-collection-kolla | tag `2025.1-eom`, commit `09189c7` (`requirements.yml` pins `stable/2025.1`) |
| Ansible | ansible-core 2.18.20 (`requirements.txt` accepts 2.17 to 2.18) |

The 2025.1 pages were re-studied from the 2024.1 study in the same way: every 2024.1 citation was looked up in the
2025.1 sources and every statement re-checked against them; [Method and limits](docs/day2/2025.1/reference/method-and-limits.md)
says what changed, and [research/2025.1/](research/2025.1/README.md) keeps the change map used for the re-study. No lab
run was made: the points that the code does not settle are left for the community to confirm, through an issue.

### Versions studied: 2025.2

| Component | Version |
|---|---|
| OpenStack release | 2025.2 Flamingo (`openstack_release: "2025.2"`, `ansible/group_vars/all/common.yml:308`) |
| Kolla-Ansible | 21.x series: tag `21.3.0`, commit `50d85c5` (2025.2 is still maintained, so there is no `-eom` tag) |
| Kolla (images) | tag `21.3.0` of `openstack/kolla`, commit `7fdda0c` |
| ansible-collection-kolla | branch `stable/2025.2` at commit `30de60c` (the collection has no 2025.2 tag; `requirements.yml` pins the branch) |
| Ansible | ansible-core 2.19.15 (`requirements.txt` accepts 2.18 to 2.19, except 2.19.0) |

The 2025.2 pages were re-studied from the 2025.1 study in the same way: every 2025.1 citation was looked up in the
2025.2 sources and every statement re-checked against them. [Method and
limits](docs/day2/2025.2/reference/method-and-limits.md) says what changed, and [research/2025.2/](research/2025.2/README.md)
keeps the change map used for the re-study. No lab run was made: the points that the code does not settle are left for
the community to confirm, through an issue.

### Versions studied: 2026.1

The default release of the portal.

| Component | Version |
|---|---|
| OpenStack release | 2026.1 Gazpacho (`openstack_release: "2026.1"`, `ansible/group_vars/all/common.yml:310`) |
| Kolla-Ansible | 22.x series: tag `22.2.0`, commit `a3badc9` (2026.1 is still maintained, so there is no `-eom` tag) |
| Kolla (images) | tag `22.2.0` of `openstack/kolla`, commit `c4e2308` |
| ansible-collection-kolla | branch `stable/2026.1` at commit `0662888` (the collection has no 2026.1 tag; `requirements.yml` pins the branch) |
| Ansible | ansible-core 2.20.12 (`requirements.txt` accepts 2.19.1 to 2.20) |

The 2026.1 pages were re-studied from the 2025.1 study in the same way: every 2025.1 citation was looked up in the
2026.1 sources and every statement re-checked against them; 2025.2 was not studied. [Method and
limits](docs/day2/2026.1/reference/method-and-limits.md) says what changed, and [research/2026.1/](research/2026.1/README.md)
keeps the change map used for the re-study. No lab run was made: the points that the code does not settle are left for
the community to confirm, through an issue.

### Versions studied: 2026.2

| Component | Version |
|---|---|
| OpenStack release | 2026.2 Hibiscus (`openstack_release: "2026.2"`, `ansible/group_vars/all/common.yml:309`) |
| Kolla-Ansible | 23.x series: tag `23.0.0`, commit `4b493ef` (2026.2 is still maintained, so there is no `-eom` tag) |
| Kolla (images) | tag `23.0.0` of `openstack/kolla`, commit `27e4241` |
| ansible-collection-kolla | branch `stable/2026.2` at commit `ab3f6c2` (the collection has no 2026.2 tag; `requirements.yml` pins the branch) |
| Ansible | ansible-core 2.21.7 (`requirements.txt` accepts 2.20 and 2.21) |

The 2026.2 pages were re-studied from the 2026.1 study: citations of unchanged lines were carried over mechanically and
checked by line identity, and the changed lines and the items of the change map were re-read by hand in the 2026.2
sources. [Method and limits](docs/day2/2026.2/reference/method-and-limits.md) says what changed, and
[research/2026.2/](research/2026.2/README.md) keeps the change map used for the re-study. No lab run was made: the
points that the code does not settle are left for the community to confirm, through an issue.

### How the content of a release is organised

The tabs of the Ussuri release:

| Tab | What it holds |
|---|---|
| [Home](docs/day2/ussuri/index.md) | Entry page, [Find it fast](docs/day2/ussuri/start/find-it-fast.md), [Ten things to know before a production run](docs/day2/ussuri/start/ten-things-to-know.md), [Conventions and evidence labels](docs/day2/ussuri/start/conventions.md) |
| [Operations](docs/day2/ussuri/operations/index.md) | One page per Day-2 operation, with its commands, its impact classes and the risks it names |
| [Troubleshooting](docs/day2/ussuri/troubleshooting/index.md) | Symptom index, known bugs and limitations, open questions, what is not known |
| [Components](docs/day2/ussuri/components/index.md) | One page per OpenStack service and per infrastructure component, each ending with its service card |
| [Risk and impact](docs/day2/ussuri/risk/index.md) | The 25 rated risks, what a tag really executes, the tag index |
| [Concepts](docs/day2/ussuri/concepts/index.md) | Repository architecture, deployment execution flow, compute scaling, the kolla images |
| [Reference](docs/day2/ussuri/reference/index.md) | Findings, glossary, generated inventory, per-role fact sheets, Ansible listings, method and limits |

### Evidence labels

- **[CODE]** shown by the sources, with a `path:line` citation nearby.
- **[NOT AVAILABLE]** the sources do not establish it.

The full definition is in [Evidence labels](docs/day2/ussuri/start/conventions.md#evidence-labels).

## Build and check locally

Needed: Python 3.11 or newer, `git`, `make`. Only `make docs-deps` needs the network.

```bash
python3 -m venv .venv     # once; the Makefile uses .venv when it exists, no activation needed
make docs-deps
make docs-check
make docs-build
make docs-serve           # one site, rebuilt on change: http://localhost:8000/ozarland-academy/day2/2024.1/
make docs-preview         # the built portal, every site: http://localhost:8000/ozarland-academy/
```

| Target | What it does |
|---|---|
| `make docs-deps` | Installs the pinned build dependencies (`requirements-docs.txt`) and fetches the vendored Mermaid bundle |
| `make docs-check` | Checks the Markdown sources; no build needed |
| `make docs-build` | Runs the unit tests of `tools/site`, the strict build of every site and of the portal root into `site/`, then the checks on the built portal |
| `make docs-test` | Runs the unit tests of `tools/site` only |
| `make docs-serve` | Serves a live preview of one site |
| `make docs-preview` | Serves the built portal the way GitHub Pages publishes it |
| `make docs-clean` | Removes what the build generates |

`RELEASE=<path>` (such as `day2/2024.1`) limits `docs-check` and `docs-build` to one site and chooses the site of
`docs-serve`. `SITE_DOMAIN=<domain>` builds the portal for that address. `STRICT=1` reports the warnings of the checks
as errors, `PYTHON=<interpreter>` forces an interpreter and `DEV_ADDR=<ip:port>` moves the preview. The rules of the
checks and the CI workflow are described in [tools/site/README.md](tools/site/README.md).

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) says where a page goes, how it is built, which evidence is accepted, how a release
is added and which checks to run before a pull request.

## Tools

- [tools/extract_kolla_inventory.py](tools/extract_kolla_inventory.py) writes the generated inventory of a release of
  the day-2 module ([docs/day2/ussuri/reference/generated-inventory.md](docs/day2/ussuri/reference/generated-inventory.md))
  from a Kolla-Ansible checkout.
- [tools/service_cards.py](tools/service_cards.py) rewrites the service cards of the component pages of a release
  (`docs/day2/ussuri/components/`), between their `GENERATED` markers.
- Both take `--release <id>`; without it they write into the default release of the day-2 module.
- [tools/site/check_content.py](tools/site/check_content.py) runs the content checks of the OzarLand hub on the
  modules that follow its conventions (`make docs-content HUB=<checkout of OzarLand/ozarland>`).
- [tools/site/redirect_site.py](tools/site/redirect_site.py) writes the site that redirects the former address of
  Kolla-Ansible Academy to the module `day2`.
- [tools/site/rewrite_links.py](tools/site/rewrite_links.py) rewrites the links of the pages after a former
  repository is moved into its module ([Moving a repository into a module](CONTRIBUTING.md#moving-a-repository-into-a-module)).
- [tools/site/](tools/site/README.md) holds the site tooling: the registry, the build, the checks, the pre-build step
  and the local Markdown extension.

## Licence

Apache License 2.0, see [LICENSE](LICENSE).
