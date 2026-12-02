# 2025.2 study: written (lots 1 to 10)

The 2025.2 (Flamingo, Kolla-Ansible 21.x, tag `21.3.0`) study, re-studied from the 2025.1 study, forward by one
release, is written. Lot 10 marks the release "available" in `academy.toml`, with `docs/day2/2025.2.toml` and the
README table; the default release of the module is unchanged.

## Method

- Sources: kolla-ansible `21.3.0` (commit `50d85c5`, 2026-08-31), kolla `21.3.0` (`7fdda0c`),
  ansible-collection-kolla `stable/2025.2` at `30de60c` (2026-11-23; no 2025.2 tag exists), ansible-core 2.19.15 (the
  last 2.19, the highest minor `requirements.txt:14` accepts). 2025.2 is still maintained, so there is no `-eom` tag:
  the study is pinned to the last point release, and the later fixes of `stable/2025.2` are named, not studied
  ([change-map.md](change-map.md), X19).
- Each page is re-studied from its 2025.1 version: same structure and questions, every statement re-read in the
  2025.2 sources with 2025.2 `path:line` citations, or [NOT AVAILABLE]. Citations whose cited lines are textually
  unchanged were carried over mechanically and checked by line identity; changed lines and the change-map items were
  re-read by hand.
- [change-map.md](change-map.md): the cross-cutting changes from 2025.1 to 2025.2, the impact on each page, the lots
  and the points left for the community to confirm.
- Every page is passed through a citation checker (each `path:line` must exist in the 2025.2 trees) and
  `tools/site/check_learning.py`.
- No lab run: what the code does not settle is left for the community to confirm, through an issue on the repository.

## Progress

- Change map written: X1 to X19, impact table of the 69 pages, ten lots, 11 points for the community.
- Pages carried over (citations of unchanged lines re-pointed mechanically); release identity set.
- Lots 1 to 10 written and committed one by one. The lots added X20 to X22, findings F23 and F24 and risk R34, and
  corrected the inherited F16 and R26 for the step from 2025.1 ([change-map.md](change-map.md), section 5).

## Release steps

Follow CONTRIBUTING.md "Making a release available": `docs/day2/2025.2.toml` with the navigation,
`status = "available"` and `tag = "21.3.0"` in `academy.toml`, the README table, then
`make docs-check docs-build STRICT=1` with no error before merging into `main`.
