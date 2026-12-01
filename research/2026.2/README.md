# 2026.2 study: written (lots 1 to 10)

The 2026.2 (Hibiscus, Kolla-Ansible 23.x, tag `23.0.0`) study is written. Lot 10 marks the release "available" in
`academy.toml`, with `docs/day2/2026.2.toml` and the README table. The default release of the module stays 2026.1.

## Method

- Sources: kolla-ansible `23.0.0` (commit `4b493ef`, 2026-10-12), kolla `23.0.0` (`27e4241`),
  ansible-collection-kolla `stable/2026.2` at `ab3f6c2` (2026-10-21; no 2026.2 tag exists), ansible-core 2.21.7 (the
  last patch of the highest minor accepted by `requirements.txt:14`). `23.0.0` is the only release of the series so
  far: the study is pinned to it, and the later fixes of `stable/2026.2` are named, not studied
  ([change-map.md](change-map.md), X17 and X18).
- Each page is re-studied from its 2026.1 version, forward by one release. Citations of unchanged lines were carried
  over mechanically and checked by line identity; changed lines and the change-map items were re-read by hand in the
  2026.2 sources, or marked [NOT AVAILABLE].
- [change-map.md](change-map.md): the cross-cutting changes from 2026.1 to 2026.2, the impact on each page, the lots
  and the points left for the community to confirm.
- Every page is passed through a citation checker (each `path:line` must exist in the 2026.2 trees) and
  `tools/site/check_learning.py`.
- No lab run: what the code does not settle is left for the community to confirm, through an issue on the repository.

## Progress

- Change map written (2026-12-01): X1 to X18, impact table of the 69 pages, ten lots, 11 points for the community.
- Lots 1 to 10 written and committed (2026-12-01); what they added is in [change-map.md](change-map.md), section 5.

## Release steps

Follow CONTRIBUTING.md "Making a release available": `docs/day2/2026.2.toml` with the navigation,
`status = "available"` and `tag = "23.0.0"` in `academy.toml`, the README table, then
`make docs-check docs-build STRICT=1` with no error before merging into `main`.
