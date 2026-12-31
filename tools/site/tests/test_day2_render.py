"""Tests of day2_render.py: conditions, includes, values, and the committed pages."""

from __future__ import annotations

import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import day2_render as render  # noqa: E402
import releases  # noqa: E402

ORDER = ["yoga", "zed", "2023.1", "2023.2", "2024.1"]


class ConditionTest(unittest.TestCase):
    def names(self, condition: str) -> list[str]:
        return [name for name in ORDER if render.in_condition(condition, name, ORDER)]

    def test_forms(self) -> None:
        self.assertEqual(self.names("zed"), ["zed"])
        self.assertEqual(self.names("2023.2+"), ["2023.2", "2024.1"])
        self.assertEqual(self.names("..zed"), ["yoga", "zed"])
        self.assertEqual(self.names("zed..2023.2"), ["zed", "2023.1", "2023.2"])
        self.assertEqual(self.names("yoga, 2024.1"), ["yoga", "2024.1"])

    def test_mistakes(self) -> None:
        for condition in ("2022.1", "2024.1..zed"):
            with self.assertRaises(render.SourceError):
                self.names(condition)


class SelectTest(unittest.TestCase):
    def test_branches(self) -> None:
        text = "a <!-- if: zed -->Z<!-- elif: 2023.1+ -->N<!-- else -->O<!-- end --> b"
        self.assertEqual(render.select(text, "yoga", ORDER), "a O b")
        self.assertEqual(render.select(text, "zed", ORDER), "a Z b")
        self.assertEqual(render.select(text, "2024.1", ORDER), "a N b")

    def test_nested_marks_on_their_own_line(self) -> None:
        text = "- one\n<!-- if: zed+ -->\n- two\n<!-- if: 2024.1 -->\n- three\n<!-- end -->\n<!-- end -->\n- four\n"
        self.assertEqual(render.select(text, "yoga", ORDER), "- one\n- four\n")
        self.assertEqual(render.select(text, "zed", ORDER), "- one\n- two\n- four\n")
        self.assertEqual(render.select(text, "2024.1", ORDER), "- one\n- two\n- three\n- four\n")

    def test_unbalanced(self) -> None:
        for text in ("<!-- if: zed -->a", "a<!-- end -->"):
            with self.assertRaises(render.SourceError):
                render.select(text, "zed", ORDER)


class RenderTest(unittest.TestCase):
    def test_include_and_values(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            (source / "page.md").write_text("On @release@.\n\n<!-- include: part-@release@.md -->\n", encoding="utf-8")
            (source / "part-zed.md").write_text("From @previous@.\n", encoding="utf-8")
            values = {"release": "zed", "previous": "yoga"}
            self.assertEqual(render.render(source, "page.md", "zed", ORDER, values), "On zed.\n\nFrom yoga.\n")
            with self.assertRaises(render.SourceError):
                render.render(source, "page.md", "yoga", ORDER, {**values, "release": "yoga"})


class RepositoryTest(unittest.TestCase):
    def test_pages_are_up_to_date(self) -> None:
        files = render.outputs(releases.ROOT, releases.load_registry(releases.ROOT))
        self.assertEqual(render.stale(releases.ROOT, files), ([], []))

    def test_a_former_page_is_not_a_page(self) -> None:
        source = releases.ROOT / render.SOURCE
        moved = tomllib.loads((source / "redirects.toml").read_text(encoding="utf-8"))
        for old, new in moved.items():
            self.assertTrue(old.endswith("/"), old)
            for path in (old.rstrip("/") + ".md", old + "index.md"):
                self.assertFalse((source / path).exists(), path)
            page = new.partition("#")[0]
            self.assertTrue((source / (page.rstrip("/") + ".md")).exists() or (source / page / "index.md").exists(), new)


if __name__ == "__main__":
    unittest.main()
