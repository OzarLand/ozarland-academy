---
title: "About the production guide"
description: "How the memos of the production guide are organised, how to build them and how to contribute."
---

# About the production guide

The memos are on the [home page](index.md). This page says how they are made.

## How content is organised

Content and presentation are separate. A memo is a small YAML file; the look comes from one template.

```text
categories/<category>/<slug>.yml   the source of a memo: its text, its diagram, its runbook, its LinkedIn kit
categories/<category>/<slug>.md    generated: the memo's page
templates/                         the template (memo.cjs), its styles (memo.css), the design tokens (tokens.css),
                                   and memo.yml, the starting point of a new memo
assets/                            vendored fonts and icons, the OzarLand mark
scripts/                           build.cjs (validate, render, generate), new-memo.cjs
dist/                              the exported images, 1080 × 1350, ready to post
LINKEDIN.md                        generated: every post title, caption and hashtag set in one place
DESIGN.md                          the visual identity and the rules of the template
```

## Build it yourself

Requires Node.js 20 or later.

In the directory of this module, `docs/production/` of the repository of OzarLand Academy:

```bash
npm ci
```

```bash
npx playwright install chromium
```

```bash
npm run build
```

The build validates every memo, checks each runbook reference against the VM runbooks, `docs/runbooks/` next to this module
(the path, and that the status and release printed on the memo are the runbook's own), renders the images and
regenerates the pages, this catalog and `LINKEDIN.md`. It fails if a text is over its length budget or if anything
does not fit the canvas: the template never shrinks text to make it fit.

| Command | What it does |
|---|---|
| `npm run new -- <category> <slug>` | Creates a new memo source from the template, with the next number |
| `npm run build -- --only <slug>` | Renders one memo while you write it |
| `npm run validate` | Checks content and runbook references, renders nothing |
| `npm run build -- --scale 2` | Exports at 2160 × 2700 (not committed) |
| `npm run build -- --runbooks <dir>` | Checks the runbook references against another directory than `../runbooks` (the VM runbooks of this repository) |

## Contributing

| | How |
|:-:|---|
| 🐛 | **Something is wrong, or your platform behaves differently:** [open an issue](https://github.com/OzarLand/ozarland-academy/issues/new). If the runbook is wrong too, the correction belongs [there first](https://github.com/OzarLand/ozarland-academy/issues/new?template=documentation-proposal.yml) |
| 💡 | **Propose a memo:** open an issue with the situation, the lesson and the runbook it would rest on |
| ✍️ | **Write a memo:** `npm run new`, fill in the YAML, build, open a pull request. No design tool needed |
| 🧱 | **No runbook for your lesson?** Share the problem you solved with the [*Problem solved* form](https://github.com/OzarLand/ozarland-academy/issues/new?template=problem-solved.yml) first, for a runbook. The memo follows |
| 💬 | **A question:** [start a discussion](https://github.com/OzarLand/ozarland/discussions/new?category=q-a) in `ozarland`, where all OzarLand discussions live |

> [!IMPORTANT]
> Rules that are not optional: every statement is backed by a runbook; the first checks are read-only;
> state-changing and destructive actions are flagged; the memo says where it was observed; no secrets, hostnames or
> addresses. Full guide: [CONTRIBUTING.md](CONTRIBUTING.md). Design rules: [DESIGN.md](https://github.com/OzarLand/ozarland-academy/blob/main/docs/production/DESIGN.md).

## Part of OzarLand Academy

This module belongs to stage 5, Repair, of the path of [OzarLand Academy](../) and of
[OzarLand](https://github.com/OzarLand/ozarland): *learn, share, operate OpenStack together.* Each memo comes
from a page of the [VM runbooks](../runbooks/); the [deployment patterns](../deploy/) and
[Kolla-Ansible operator guide](../day2/) explain the platform underneath. After it, the path goes on with the
[operator skills](../skills/).

## License

All content, documentation and code alike, is licensed under the Apache License 2.0 ([LICENSE](https://github.com/OzarLand/ozarland-academy/blob/main/LICENSE)). Reuse it
freely with attribution. See [licensing](https://github.com/OzarLand/ozarland/blob/main/docs/conventions/licensing.md).
The vendored fonts and icons keep their own licences: see [assets/index.md](https://github.com/OzarLand/ozarland-academy/blob/main/docs/production/assets/index.md).

OpenStack is a project of the OpenInfra Foundation community. OzarLand is an independent community initiative.
