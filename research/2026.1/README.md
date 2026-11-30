# 2026.1 study: written (lots 1 to 10)

The 2026.1 (Gazpacho, Kolla-Ansible 22.x, tag `22.2.0`) study is written. Lot 10 marks the release "available" in
`academy.toml`, with `docs/day2/2026.1.toml` and the README table, and makes it the default release of the module.

## Method

- Sources: kolla-ansible `22.2.0` (commit `a3badc9`, 2026-09-03), kolla `22.2.0` (`c4e2308`),
  ansible-collection-kolla `stable/2026.1` at `0662888` (2026-11-23; no 2026.1 tag exists), ansible-core 2.20.12 (chosen
  in lot 1, within `requirements.txt:14`). 2026.1 is still maintained, so there is no `-eom` tag:
  the study is pinned to the last point release, and the later fixes of `stable/2026.1` are named, not studied
  ([change-map.md](change-map.md), X20).
- Each page is re-studied from its 2025.1 version: same structure and questions, every statement re-read in the
  2026.1 sources with 2026.1 `path:line` citations, or [NOT AVAILABLE]. The study goes straight from 2025.1 to 2026.1
  (both SLURP releases); 2025.2 is not studied.
- [change-map.md](change-map.md): the cross-cutting changes from 2025.1 to 2026.1, the impact on each page, the lots
  and the points left for the community to confirm.
- Every page is passed through a citation checker (each `path:line` must exist in the 2026.1 tree) and
  `tools/site/check_learning.py`.
- No lab run is planned (decision of 2026-11-25): what the code does not settle is left for the community to confirm,
  through an issue on the repository.

## Progress

- Change map written (2026-11-30): X1 to X20, impact table of the 69 pages, ten lots, 18 points for the community.
- Lots 1 to 10 written and committed one by one (2026-11-30). The lots added X21 to X34, findings F23 to F33, risks
  R34 and R35 and open questions Q24 and Q25 ([change-map.md](change-map.md), section 5).

## Release steps

Follow CONTRIBUTING.md "Making a release available": `docs/day2/2026.1.toml` with the navigation,
`status = "available"` and `tag = "22.2.0"` in `academy.toml`, the README table, then
`make docs-check docs-build STRICT=1` with no error before merging into `main`.
