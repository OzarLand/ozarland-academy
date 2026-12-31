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
| 4 Operate | Kolla-Ansible Academy | Run and change a live OpenStack with Kolla-Ansible: what each command does, what it interrupts, how to recover | [docs/day2/](docs/day2/2026.1/index.md) | available |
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

The day-2 module is a guide for people who run OpenStack with Kolla-Ansible: which command to use for a change, what it
interrupts, how to check the result, what to do when it fails, with a learning journey in five parts for beginners.

There is one guide per release of OpenStack and Kolla-Ansible, with its pages under `docs/day2/<release>/` and its own
site at `day2/<release>/` in the portal:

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

[Adding a release](CONTRIBUTING.md#adding-a-release) says how the next one is added.

### What a guide holds

| Tab | What it holds |
|---|---|
| [Home](docs/day2/2026.1/index.md) | [Find it fast](docs/day2/2026.1/start/find-it-fast.md), [Ten things to know before a production run](docs/day2/2026.1/start/ten-things-to-know.md), the learning journey |
| [Operations](docs/day2/2026.1/operations/index.md) | One page per operation: the command, what it interrupts, the steps, the check, the way back |
| [Troubleshooting](docs/day2/2026.1/troubleshooting/index.md) | Symptoms and what to do, known bugs and their workaround |
| [Components](docs/day2/2026.1/components/index.md) | One page per service: what restarts, where to look, what to be careful with |
| [Risk](docs/day2/2026.1/risk/index.md) | The commands that can hurt, and what a tag really runs |
| [How it works](docs/day2/2026.1/concepts/deployment-execution-flow.md) | What happens during a run, where the configuration lives, many compute nodes |

The fourteen guides come from one source, [src/day2/](src/day2/), where a passage that differs from one release to the
next carries its condition. `make docs-day2` writes the pages of `docs/day2/`: never edit them by hand
([CONTRIBUTING.md](CONTRIBUTING.md#kolla-ansible-academy-day2)).

The facts were checked in the code of each release, at the tag of the table; no lab run was made. Until December 2026
the module was a longer study of the source code, with a citation for each statement: it stays in the history of this
repository (`git show 0608129:docs/day2/2026.1/index.md`).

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
| `make docs-day2` | Writes the pages of the day-2 module, one guide per release, from `src/day2/` |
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

[CONTRIBUTING.md](CONTRIBUTING.md) says where a page goes, how it is built, what belongs in it, how a release
is added and which checks to run before a pull request.

## Tools

- [tools/site/day2_render.py](tools/site/day2_render.py) writes the pages of `docs/day2/` from `src/day2/`
  (`make docs-day2`).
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
