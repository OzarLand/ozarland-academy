# Wallaby study: written (lots 1 to 10)

The Wallaby (Kolla-Ansible 12.x, tag `wallaby-eol`) study is re-studied from the Victoria study and written. Lot 10
marks the release "available" in `academy.toml`, with `docs/day2/wallaby.toml` and the README table. The default
release of the module is unchanged.

## Method

- Sources: kolla-ansible `wallaby-eol` (commit `9090418`, 2023-06-19), kolla `wallaby-eol` (`6c6adfc`), ansible-base
  2.10.17 (the last patch release of the highest minor accepted, `tools/kolla-ansible:58-59`). There is no
  ansible-collection-kolla for this release.
- Each page is re-studied from its Victoria version (`docs/day2/victoria`): same structure and questions. Citations of
  lines that are textually unchanged between `victoria-eol` and `wallaby-eol` (and between Ansible 2.9.27 and
  ansible-base 2.10.17) were carried over mechanically and checked by line identity; the changed lines and the
  change-map items were re-read by hand in the Wallaby sources, or the statement became [NOT AVAILABLE].
- [change-map.md](change-map.md): the cross-cutting changes from Victoria to Wallaby, the impact on each page, the lots
  and the points left for the community to confirm.
- Every page is passed through a citation checker (each `path:line` must exist in the Wallaby trees) and
  `tools/site/check_learning.py`.
- No lab run: what the code does not settle is left for the community to confirm, through an issue on the repository.

## Progress

- Change map written (2026-12-02): X1 to X14, impact table of the 69 pages, ten lots, 9 points for the community.
- Lots 1 to 10 written and committed one by one (2026-12-02). The lots added X15 to X21, findings F18 to F20 and risk
  R26 ([change-map.md](change-map.md), section 5).

## Release steps

Follow CONTRIBUTING.md "Making a release available": `docs/day2/wallaby.toml` with the navigation,
`status = "available"` and `tag = "wallaby-eol"` in `academy.toml`, the README table, then
`make docs-check docs-build STRICT=1` with no error before merging into `main`.
