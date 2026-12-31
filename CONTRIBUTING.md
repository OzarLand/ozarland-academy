# Contributing

> **Looking for the quick way?** To confirm that a page worked on your platform, fix an error or propose a page:
>
> - VM runbooks: [docs/runbooks/CONTRIBUTING.md](docs/runbooks/CONTRIBUTING.md) (three ways to help, from the smallest)
> - Deployment patterns: [docs/deploy/CONTRIBUTING.md](docs/deploy/CONTRIBUTING.md)
> - Quick lab: [docs/lab/CONTRIBUTING.md](docs/lab/CONTRIBUTING.md)
> - Production guide: [docs/production/CONTRIBUTING.md](docs/production/CONTRIBUTING.md)
> - Investigations: every command is checked on a primary source, cited in the *Sources* of the page, and carries its
>   safety label (READ ONLY, STATE CHANGING, POTENTIALLY DISRUPTIVE). A memo is changed in `docs/investigations/memos/NN-memo.json`,
>   then rendered with `node docs/investigations/memos/render.cjs NN`
> - Operator skills: [docs/skills/CONTRIBUTING.md](docs/skills/CONTRIBUTING.md)
>
> The rest of this page is for the day-2 module, Kolla-Ansible Academy, and for the tooling of the portal.

OzarLand Academy is one learning path made of modules, listed in [academy.toml](academy.toml). The portal is generated
from the Markdown under `docs/`: one directory and one site per module (`docs/<module>/`), and for the day-2 module,
Kolla-Ansible Academy, one per release (`docs/day2/<release>/`).

The pages of the day-2 module come from a common source, `src/day2/`: see
[Kolla-Ansible Academy](#kolla-ansible-academy-day2). The other modules have their own rules, in the pages of the module
([Quick lab](docs/lab/CONTRIBUTING.md), [Deployment patterns](docs/deploy/CONTRIBUTING.md),
[VM runbooks](docs/runbooks/CONTRIBUTING.md), [Production guide](docs/production/CONTRIBUTING.md)); Deployment
patterns and VM runbooks also follow the content conventions of the OzarLand hub, checked by `make docs-content`, and
the pages of the Production guide are generated from its memo sources by its own build (`docs/production/`, Node); every
module follows the rules on links below and the checks of [Before a pull request](#before-a-pull-request). How a former
repository becomes a module is at the end: [Moving a repository into a module](#moving-a-repository-into-a-module).

A link to a page of another module or of another release is not a link to its `.md` file: each site is built on its
own. Write the address of the page relative to the file, ending with `/`, for example
`[Upgrade to 2025.2](../../2025.2/operations/upgrade/)` from `docs/day2/2026.1/operations/`. Never write the address of
the portal in full: the pages must work at any address. `check_docs.py` checks both (rules `link-site` and
`link-site-address`).

## Kolla-Ansible Academy (`day2`)

### What belongs in it

The reader runs a live platform and has a change to make or a fault to repair. A page earns its place when it helps
that reader decide or act:

- the command, what it interrupts and for whom, the steps, the check, the way back;
- a symptom, its likely cause, what to do;
- a mechanism, only when knowing it changes what the operator does.

Leave out what only a developer of Kolla-Ansible needs: file and line numbers, lists of tasks, variables nobody sets,
inventories of the code. If a sentence can go without changing what the reader does, it goes.

Check every fact in the code of the releases it is written for, at the tags of `academy.toml`, and put the reference in
the pull request, not in the page. What nobody has run on a platform is not presented as tested.

### One source, fourteen guides

`src/day2/` holds each page once. `make docs-day2` writes the pages and the settings of every available release in
`docs/day2/`; both are committed, and `make docs-check` fails when they differ. **Never edit a page of `docs/day2/` by
hand.**

| In `src/day2/` | What it is |
|---|---|
| `start/`, `operations/`, `troubleshooting/`, `components/`, `risk/`, `concepts/`, `reference/` | The pages, at the address they have in a release |
| `upgrade/<release>.md` | What is special about the upgrade to that release, included by `operations/upgrade.md` |
| `_site.toml` | The description and the navigation of a release |
| `vars.toml` | The values that change with the release, written `@name@` in a page |
| `redirects.toml` | Pages that no longer exist, and the page that answers the same need |

A passage that is not true for every release carries its condition, on lines of its own or inside a line:

```text
<!-- if: 2025.1+ -->
For 2025.1 and later.
<!-- elif: zed..2024.2 -->
From Zed to 2024.2.
<!-- else -->
Before Zed.
<!-- end -->
```

A condition is a release (`2024.1`), a range (`yoga..2023.1`, `..zed`), "this one and later" (`2025.1+`), or several of
them separated by commas. [tools/site/day2_render.py](tools/site/day2_render.py) describes the syntax. A page that is
empty for a release is not written.

A new page is also added to the `nav` of `_site.toml` and to the hub of its tab (`index.md`). When a page is removed or
renamed, add its former address to `redirects.toml`.

### Front matter of a page

`title` and `description` (at most 160 characters) are required. `tags` are lowercase names of components and
mechanisms. `impact`, for operation pages, uses the classes explained in [Operation impact
classes](docs/day2/2026.1/operations/index.md#operation-impact-classes).

## Writing rules

- English, plain and short sentences. Prose is wrapped at 120 columns; table rows are not wrapped.
- **Links** between pages are relative and end in `.md`, with a `#anchor` when they point to a section. They stay
  inside the directory of the site and point to a file, not to a directory or to the published URL.
- **Anchors** are those of github.com: the heading in lowercase, every character that is not a letter, a digit, an
  underscore, a hyphen or a space dropped, each space replaced by a hyphen; a repeated heading gets `-1`, `-2`. The
  site is configured to produce the same anchors. Other pages link to the existing headings: renaming a heading breaks
  those links, and `make docs-check` reports them.
- **Callouts** are GitHub alerts only: `> [!NOTE]`, `> [!TIP]`, `> [!IMPORTANT]`, `> [!WARNING]`, `> [!CAUTION]`, with
  the marker alone on the first line of the blockquote.
- **Fenced code** always has a language: `bash`, `yaml`, `jinja`, `python`, `text` or `mermaid`.
- **Diagrams** are `mermaid` code blocks. The Mermaid bundle is vendored: it is not committed, `make docs-deps`
  downloads the pinned version and verifies its checksum, and the site loads it only on pages that contain a diagram.
  Version, checksums and the update procedure are in
  [overrides/assets/vendor/mermaid/README.md](overrides/assets/vendor/mermaid/README.md).

## Adding a release

The releases are listed in [academy.toml](academy.toml), one `[[module.release]]` block each, under the block of the
module `day2`.

1. **Read what changed** between the two tags of `openstack/kolla-ansible`: release notes, `group_vars`, the handlers
   and tasks of the roles, `site.yml`, the command line. A condition such as `2025.1+` includes the new release
   without a word: go through the pages with the changes at hand, and correct those that are no longer true.
2. **Add its block** in `academy.toml`, in order, and its values in `src/day2/vars.toml`:

   ```toml
   [[module.release]]
   id = "2026.2"
   status = "available"
   openstack = "2026.2 Hibiscus"
   kolla_ansible = "23.x"
   tag = "23.0.0"
   ```

3. **Write** `src/day2/upgrade/<id>.md`: what to know before upgrading to it.
4. **Add the release to the table** of [README.md](README.md#operate-kolla-ansible-academy-day2). A unit test compares
   the table with `academy.toml`.
5. **Render, check and build:** `make docs-day2`, `make docs-check STRICT=1`, `make docs-build STRICT=1`, then
   `make docs-preview`.

A release can also be announced before its pages exist: a block with `status = "planned"`, without `tag`. The portal then
lists it under "Coming soon" and publishes one generated page for it (`overrides/planned.html`).

To take a release offline, set its status back to `planned`, or remove its block, and remove `docs/day2/<id>/`,
`docs/day2/<id>.toml` and its row in the table of `README.md`. `default` of the module may be changed to any available
release: the home of the module then opens that release.

## Before a pull request

```bash
python3 -m venv .venv     # once
make docs-deps            # once, and after a change of requirements-docs.txt
make docs-check           # the Markdown sources of every site: front matter, links, anchors, callouts, nav
make docs-build           # unit tests, strict build into site/, checks on the built portal
make docs-serve           # live preview of one site, to read the page as the site shows it
```

A change to the lab of the OKD module (its scripts, manifests and Terraform under `docs/okd/`) also passes
`make -C docs/okd lint` (ShellCheck, yamllint, ruff, the offline rendering of the templates, `terraform fmt` and
`validate`), which [.github/workflows/okd-lab.yml](.github/workflows/okd-lab.yml) runs on every pull request that
changes `docs/okd/`.

`make docs-check STRICT=1` and `make docs-build STRICT=1` report the warnings as errors (for example a missing
`description`). The rules of both checks are listed in [tools/site/README.md](tools/site/README.md).

The workflow [.github/workflows/docs.yml](.github/workflows/docs.yml) runs on every pull request that changes `docs/`, `src/`,
`overrides/`, `tools/site/`, `academy.toml`, `zensical.base.toml`, `requirements-docs.txt`, `Makefile`, `README.md`,
`CONTRIBUTING.md` or the workflow itself. It runs `make docs-deps`, `make docs-check STRICT=1` and `make docs-build STRICT=1`. A pull
request is never deployed: its built portal is uploaded as the artifact `site`, kept 7 days. On `main`, the same build is
followed by the deployment to GitHub Pages.

## Learning journey and levels

The beginner path of each release ("Your learning journey") is defined once, in
`[project.extra.journey]` of `zensical.base.toml`: five parts, each with its pages (URL and title) and a goal. Every release must have the pages it lists. The template `overrides/journey.html` shows the stages;
`overrides/main.html` adds, on every page it lists, the journey bar under the title, and at the end the "Mark this page
as read" box with the previous and next steps. The progress is kept in the reader's browser only
(`overrides/assets/javascripts/learning.js`).

Every page shows a level (Discover, Practise or Master), taken from its section in `[project.extra.journey.levels]`.
A page can set another one in its front matter: `level: discover`, `practise` or `master`.

## Definitions on hover and quizzes

**Definitions.** The first time a term of the glossary appears on a page, the reader can hover, focus or click it to
see its meaning and the page to read. The data is generated at build time from the table of
`reference/glossary.md` (`tools/site/glossary.py`, written to `docs/day2/<id>/assets/data/glossary.json`, which
is git-ignored): to add or fix a definition, edit the glossary row. A term in lower-case words ("drift", "one-shot
container") is matched in the text; any other term, the parts in parentheses and the everyday words listed in
`EVERYDAY_WORDS` of `glossary.py` ("restart"), only as a whole code span.

**Quizzes.** A page can end with a "Check yourself" block: a `quiz` list in its front matter.

```yaml
quiz:
  - q: "How is a configuration change applied to a running container?"
    options: ["The service reloads its configuration", "By a full stop and start"]
    answer: 1                    # index of the right option, from 0
    explain: "Restates what the section establishes; inline HTML such as <code> is allowed."
    see: "43-the-config--check--handler-pattern"   # anchor of the section on this page (optional)
```

A quiz only restates what the page already establishes, and `see` points to the section
that gives it (check_site checks the anchor); leave `see` out on a page without sections. Every page of the learning
journey has a quiz, except the lookup pages (glossary, find it fast, command quick lookup). An answer that
differs between releases carries a condition, like the rest of the page.

The score counts the first choice of each question. `learning.js` keeps the best score of each page in the reader's
browser (`kolla-ansible-academy:quiz:<release>`); the journey page shows it next to the page, with a "Continue where you
left off" link (`overrides/partials/resume.html`, also on the release home) to the first page not yet marked as read.
"Reset my progress" forgets both.

`make docs-check` runs `tools/site/check_learning.py`, which checks the shape of all these blocks (answers, one `best`
choice, allowed inline HTML, `see` targets): see [tools/site/README.md](tools/site/README.md#learning-blocks-check_learningpy).

**To remember.** A page of the journey can end with a `remember` list in its front matter: 3 to 5 short sentences, the
takeaways a reader would note before a production run, each restating the page. They are
rendered after the page, before the scenarios and the quiz, with a button that copies them as plain text.

```yaml
remember:
  - "A tag never restricts which hosts a play targets: use <code>--limit</code> for that."
```

**Scenarios.** Before the quiz, a page can hold "What would you do?": a `scenarios` list in its front matter, each a
situation from a real platform with three possible actions.

```yaml
scenarios:
  - title: "Short title of the situation"
    situation: "Two to four sentences, in the second person."
    ask: "What would you do?"
    choices:
      - text: "One action"
        verdict: "risky"
        why: "Why, restating the page."
      - text: "Another action"
        verdict: "best"
        why: "..."
      - text: "A third action"
        verdict: "avoid"
        why: "..."
    see: "anchor-of-a-section"
```

Exactly one choice is `best`; the others are `risky` (works, with a risk the page describes) or `avoid` (contradicted
by the page). The situation may be invented, the technical facts may not: every `why` restates the page, and a destructive action on production is never the best choice. Scenarios are optional.

**Final challenge of a stage.** The front matter of `src/day2/start/learning-journey.md` holds `challenges`, a quiz
per stage id of `extra.journey` (`discover`, `understand`, `practise`, `judge`, `master`). It has the format of a page
quiz, except that `see` is the path of the page that gives the answer, from the root of the release
(`risk/tags/#see-the-tags`). The questions cover the whole stage, at least three of its pages, and do not
repeat the quizzes of the pages. A stage is complete once its pages are marked as read and its challenge has
all answers but one right on the first try (`learning.js`, key `kolla-ansible-academy:challenge:<release>`); the
journey is complete when every stage is.

## Moving a repository into a module

The single modules of [academy.toml](academy.toml) come from former OzarLand repositories, moved here one at a time
with their history, in the order of the path. One pull request per repository:

1. In a throwaway clone of the former repository, rewrite its history with
   [git filter-repo](https://github.com/newren/git-filter-repo): leave out the files this repository already has
   (`LICENSE`, `CODE_OF_CONDUCT.md`, `.gitignore`, `.github/`), rename every `README.md` to `index.md`, and move every
   path under `docs/<module>/`:

   ```bash
   git filter-repo --invert-paths --path LICENSE --path CODE_OF_CONDUCT.md --path .gitignore --path .github/
   git filter-repo --filename-callback '
   if filename == b"README.md" or filename.endswith(b"/README.md"):
       filename = filename[:-len(b"README.md")] + b"index.md"
   return b"docs/<module>/" + filename
   '
   ```

2. Here, on a branch: fetch that clone and merge it with `git merge --allow-unrelated-histories --no-ff`. The pages
   keep their history (`git log --follow docs/<module>/index.md`).
3. Set `status = "available"` for the module in academy.toml and write `docs/<module>.toml` (`site_description`,
   `nav`).
4. Run `python3 tools/site/rewrite_links.py`, read what it would change, then run it with `--apply`. It rewrites the
   links to `README.md`, to the files left out, and the absolute links to the former repositories whose module is
   available: in every module, so that a module moved earlier now links to this one. Commands in code blocks, such as
   `git clone`, are updated by hand.
5. Give each page a front matter with `title` and `description`, and fit the home page into the portal: no badges, no
   "OzarLand home" link, no table of the former repositories.
6. Copy the issue forms of the former repository into `.github/ISSUE_TEMPLATE/` (prefixed with the module when the
   name is not shared, such as `lab-failed.yml`, and listed in `FORM_RENAMES` of rewrite_links.py when renamed):
   the former repository is archived, and an archived repository takes no new issue. rewrite_links.py sends the
   links that open an issue there to this repository.
7. If the former repository ran the content checker of the hub, add the module to `MODULES` in
   [tools/site/check_content.py](tools/site/check_content.py).
8. `make docs-check STRICT=1`, `make docs-content` and `make docs-build STRICT=1`, then the pull request. The former repository is archived
   after the portal is published, with a README that points to the module.

