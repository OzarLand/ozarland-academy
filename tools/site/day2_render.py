#!/usr/bin/env python3
"""Write the pages of Kolla-Ansible Academy from one common source.

The operator guide of the module ``day2`` says the same things for every
release, except where Kolla-Ansible changed. It is therefore written once, in
``src/day2/``, and this script writes the pages of each release of
``academy.toml`` in ``docs/day2/<release>/``, with their settings in
``docs/day2/<release>.toml``. The result is committed: the pages can be read on
GitHub and their dates come from their own history.

    python3 tools/site/day2_render.py            write the pages
    python3 tools/site/day2_render.py --check    fail when a page is not up to date

The source is Markdown with a few marks, all HTML comments:

    <!-- if: 2025.1+ -->…<!-- elif: 2024.1..2024.2 -->…<!-- else -->…<!-- end -->
        kept for some releases only. A condition is a release, a range
        (``2025.1+``, ``..2024.2``, ``zed..2024.1``, both ends included) or
        several of them separated by commas. Marks may be nested, and may sit
        inside a line or alone on their own line, which then disappears.
    <!-- include: upgrade/2026.1.md -->
        the text of another file, relative to src/day2/. A missing file is an
        error.
    @name@
        a value of the release: ``@release@``, ``@openstack@``, ``@tag@``,
        ``@kolla_ansible@``, ``@previous@`` and those of src/day2/vars.toml.

``_site.toml`` is the source of the settings of each release (its navigation).
A page that is empty for a release is not written, and must then be left out of
the navigation of that release. Files whose name starts with ``_`` and those of
``upgrade/`` are not pages.

Standard library only.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import releases  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MODULE = "day2"
SOURCE = Path("src") / MODULE
VARS = "vars.toml"
SETTINGS = "_site.toml"
#: Directories of the source that hold text to include, not pages.
PARTS = ("upgrade",)

_MARK = re.compile(r"<!-- (if: [^>]*?|elif: [^>]*?|else|end) -->")
_MARK_LINE = re.compile(r"^[ \t]*((?:<!-- (?:if: [^>]*?|elif: [^>]*?|else|end) -->)+)[ \t]*\n", re.MULTILINE)
_INCLUDE = re.compile(r"^<!-- include: (\S+) -->\n", re.MULTILINE)
_VAR = re.compile(r"@([a-z][a-z0-9_]*)@")


class SourceError(Exception):
    """A mistake in the source, with the file it is in."""


def in_condition(condition: str, release: str, order: list[str]) -> bool:
    """Whether `release` is one of the releases that `condition` names."""

    def index(name: str) -> int:
        if name not in order:
            raise SourceError(f"unknown release `{name}` in the condition `{condition}`")
        return order.index(name)

    here = index(release)
    found = False
    for part in (part.strip() for part in condition.split(",")):
        if part.endswith("+"):
            found |= here >= index(part[:-1])
        elif part.count("..") == 1:
            first, last = part.split("..")
            low = index(first) if first else 0
            high = index(last) if last else len(order) - 1
            if low > high:
                raise SourceError(f"the range `{part}` is empty")
            found |= low <= here <= high
        else:
            found |= here == index(part)
    return found


def select(text: str, release: str, order: list[str]) -> str:
    """The text without the parts that belong to other releases."""
    text = _MARK_LINE.sub(lambda match: match.group(1), text)
    out: list[str] = []
    # One [kept now, a branch was already kept, parent kept] per open `if`.
    stack: list[list[bool]] = []
    position = 0
    for match in _MARK.finditer(text):
        if all(level[0] for level in stack):
            out.append(text[position : match.start()])
        position = match.end()
        word, _, condition = match.group(1).partition(": ")
        if word == "if":
            kept = in_condition(condition, release, order)
            stack.append([kept, kept])
            continue
        if not stack:
            raise SourceError(f"`{word}` without `if`")
        if word == "end":
            stack.pop()
        else:
            kept = not stack[-1][1] and (word == "else" or in_condition(condition, release, order))
            stack[-1] = [kept, stack[-1][1] or kept or word == "else"]
    if stack:
        raise SourceError("an `if` has no `end`")
    out.append(text[position:])
    # A removed block leaves the blank lines that were around it.
    return re.sub(r"\n{3,}", "\n\n", "".join(out))


def variables(source: Path, registry: releases.Registry, release: releases.Release) -> dict[str, str]:
    order = [item.id for item in registry.module(MODULE).releases]
    position = order.index(release.id)
    values = {
        "release": release.id,
        "openstack": release.openstack,
        "kolla_ansible": release.kolla_ansible,
        "tag": release.tag,
        "previous": order[position - 1] if position else "",
    }
    with (source / VARS).open("rb") as file:
        table = tomllib.load(file)
    for name, choices in table.items():
        found = [value for condition, value in choices.items() if in_condition(condition, release.id, order)]
        if len(found) != 1:
            raise SourceError(f"{VARS}: `{name}` has {len(found)} values for {release.id}, it needs one")
        values[name] = found[0]
    return values


def render(source: Path, rel: str, release: str, order: list[str], values: dict[str, str]) -> str:
    """The text of one file of the source for one release."""

    def include(match: re.Match[str]) -> str:
        part = source / match.group(1)
        if not part.is_file():
            raise SourceError(f"no file {match.group(1)} to include")
        return part.read_text(encoding="utf-8")

    def value(match: re.Match[str]) -> str:
        if match.group(1) not in values:
            raise SourceError(f"unknown value `{match.group(0)}`")
        return values[match.group(1)]

    try:
        text = (source / rel).read_text(encoding="utf-8")
        text = _INCLUDE.sub(include, select(_VAR.sub(value, text), release, order))
        text = select(_VAR.sub(value, text), release, order)
    except SourceError as error:
        raise SourceError(f"{SOURCE}/{rel} ({release}): {error}") from None
    return text.strip("\n") + "\n" if text.strip() else ""


def page_sources(source: Path) -> list[str]:
    """The pages of the source, as paths relative to it."""
    found = []
    for path in sorted(source.rglob("*.md")):
        rel = path.relative_to(source)
        if rel.parts[0] not in PARTS and not rel.name.startswith("_"):
            found.append(rel.as_posix())
    return found


def note(rel: str) -> str:
    return f"<!-- Written by tools/site/day2_render.py: change src/{MODULE}/{rel}, not this file. -->\n"


def outputs(root: Path, registry: releases.Registry) -> dict[str, str]:
    """Every file to write, as path from the root of the repository -> text."""
    source = root / SOURCE
    module = registry.module(MODULE)
    order = [item.id for item in module.releases]
    files: dict[str, str] = {}
    for release in module.releases:
        if not release.available:
            continue
        values = variables(source, registry, release)
        for rel in page_sources(source):
            text = render(source, rel, release.id, order, values)
            if not text:
                continue
            end = text.find("\n---\n", 4)
            if not text.startswith("---\n") or end == -1:
                raise SourceError(f"{SOURCE}/{rel}: no front matter")
            files[f"docs/{MODULE}/{release.id}/{rel}"] = text[: end + 5] + note(rel) + text[end + 5 :]
        files[f"docs/{MODULE}/{release.id}.toml"] = render(source, SETTINGS, release.id, order, values)
    return files


def stale(root: Path, files: dict[str, str]) -> tuple[list[str], list[str]]:
    """The files to write, and the files that no source gives any more."""
    changed = [
        path
        for path, text in files.items()
        if not (root / path).is_file() or (root / path).read_text(encoding="utf-8") != text
    ]
    base = root / "docs" / MODULE
    extra = [
        path.relative_to(root).as_posix()
        for path in sorted(base.glob("*/**/*"))
        # assets/data/ is written by the build (prebuild.py) and git-ignored.
        if path.is_file() and "assets" not in path.parts and path.relative_to(root).as_posix() not in files
    ]
    return changed, extra


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="write nothing, fail when a page is not up to date")
    args = parser.parse_args(argv)
    try:
        files = outputs(ROOT, releases.load_registry(ROOT))
    except SourceError as error:
        print(f"day2_render: {error}", file=sys.stderr)
        return 1
    changed, extra = stale(ROOT, files)
    if args.check:
        for path in changed:
            print(f"{path}: not up to date with src/{MODULE}/, run python3 tools/site/day2_render.py", file=sys.stderr)
        for path in extra:
            print(f"{path}: no page of src/{MODULE}/ gives this file", file=sys.stderr)
        print(f"day2_render: {len(files)} files, {len(changed) + len(extra)} not up to date")
        return 1 if changed or extra else 0
    for path in changed:
        (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / path).write_text(files[path], encoding="utf-8")
    for path in extra:
        (ROOT / path).unlink()
    for directory in sorted((ROOT / "docs" / MODULE).glob("*/**/"), reverse=True):
        if not any(directory.iterdir()):
            directory.rmdir()
    print(f"day2_render: {len(files)} files, {len(changed)} written, {len(extra)} removed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
