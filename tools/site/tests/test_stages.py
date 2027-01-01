"""Tests of the place of the Academy on the path of OzarLand (stages.py)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import releases  # noqa: E402
import stages  # noqa: E402


class StagesTest(unittest.TestCase):
    def test_every_module_has_a_stage_and_they_follow_each_other(self) -> None:
        numbers = []
        for module in releases.load_registry(releases.ROOT).modules:
            stage = stages.stage_of(module.id)
            self.assertIsNotNone(stage, module.id)
            numbers.append(stage["number"])
        self.assertEqual(numbers, sorted(numbers))

    def test_the_most_precise_place_is_the_last(self) -> None:
        places = {"https://academy.ozarland.com/lab/exercises/": "repair", "https://academy.ozarland.com/lab/": "deploy"}
        with mock.patch.dict(stages._path()["places"], places):
            self.assertEqual(stages.places("lab"), [{"prefix": "", "stage": "deploy"}, {"prefix": "exercises/", "stage": "repair"}])
        self.assertEqual(stages.places("day2/2026.1"), [{"prefix": "", "stage": "operate"}])

    def test_steps_go_from_one_site_to_another(self) -> None:
        steps = stages.steps("village")
        self.assertEqual([step["step"] for step in steps][:4], [1, 2, 3, 4])
        self.assertEqual(steps[0]["before"]["url"], "https://ozarland.com/understand/")
        neighbours = [step[side]["url"] for step in stages.steps("deploy") for side in ("before", "after")]
        self.assertTrue(any(url.startswith("https://labs.ozarland.com/labs/") for url in neighbours), neighbours)

    def test_every_step_of_the_academy_is_a_page(self) -> None:
        for site in releases.load_registry(releases.ROOT).available:
            docs = releases.ROOT / site.docs_dir
            for step in stages.steps(site.path):
                page = step["page"].rstrip("/")
                found = (docs / page / "index.md").is_file() or (bool(page) and (docs / f"{page}.md").is_file())
                self.assertTrue(found, f"{site.path}/{page}")


if __name__ == "__main__":
    unittest.main()
