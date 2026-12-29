"""The path of OzarLand: six stages, from the first concept to the advanced
subjects, across its five sites. The Academy holds a part of its steps.

path.json (here) and overrides/assets/stylesheets/bar.css are copies of
site/path.json and site/assets/bar.css of OzarLand/ozarland: change them there
first, then copy them. The addresses of path.json are those of the published
sites, whatever the address of the portal that is being built.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

HOME = "https://ozarland.com/"
ACADEMY = "https://academy.ozarland.com/"


@lru_cache(maxsize=1)
def _path() -> dict:
    return json.loads(Path(__file__).with_name("path.json").read_text(encoding="utf-8"))


def stages() -> list[dict[str, object]]:
    data = _path()
    return [
        {"id": s["id"], "name": s["name"], "about": s["about"], "number": number, "url": f"{HOME}{s['id']}/"}
        for number, s in enumerate([*data["stages"], data["advanced"]], 1)
    ]


def places(site_path: str) -> list[dict[str, str]]:
    """Stages of the addresses under a site: `prefix` in the site ("" for the
    whole site) and `stage`, the most precise prefix last."""
    base = f"{ACADEMY}{site_path}/"
    found = []
    for prefix, stage in _path()["places"].items():
        if prefix.startswith(base):
            found.append({"prefix": prefix[len(base) :], "stage": stage})
        elif base.startswith(prefix) and prefix != ACADEMY:
            found.append({"prefix": "", "stage": stage})
    return sorted(found, key=lambda place: len(place["prefix"]))


def stage_of(module_id: str) -> dict[str, object] | None:
    """The stage of a module, None for a module that path.json does not place."""
    whole = [place["stage"] for place in places(module_id) if not place["prefix"]]
    return next((s for s in stages() if whole and s["id"] == whole[-1]), None)


def steps(site_path: str) -> list[dict[str, object]]:
    """The pages of a site that are steps of the path: `page` (address in the
    site), stage, `step` of `of`, and the steps `before` and `after`, which
    can be on another site."""
    base = f"{ACADEMY}{site_path}/"
    every = stages()
    data = _path()
    lines = [(every[at], [t for group in s["groups"] for t in group["steps"]]) for at, s in enumerate(data["stages"])]
    lines += [(every[-1], subject.get("steps", [])) for subject in data["advanced"]["subjects"]]

    def named(step: dict) -> dict[str, str]:
        return {"title": f"Lab: {step['title']}" if step["kind"] == "lab" else step["title"], "url": step["url"]}

    def whole(stage: dict) -> dict[str, str]:
        return {"title": f"Stage {stage['number']}, {stage['name']}", "url": str(stage["url"])}

    found = []
    for stage, line in lines:
        for at, step in enumerate(line):
            if not step["url"].startswith(base):
                continue
            following = every[int(stage["number"])] if int(stage["number"]) < len(every) else stage
            found.append(
                {
                    "page": step["url"][len(base) :],
                    "stage": stage["id"],
                    "step": at + 1,
                    "of": len(line),
                    "before": named(line[at - 1]) if at else whole(stage),
                    "after": named(line[at + 1]) if at + 1 < len(line) else whole(following),
                }
            )
    return found
