# 2024.2 study: written (lots 1 to 10)

The 2024.2 (Dalmatian, Kolla-Ansible 19.x, tag `2024.2-eol`) study is written. Lot 10 marks the release "available"
in `academy.toml`, with `docs/day2/2024.2.toml` and the README table. The default release of the module is unchanged.

## Method

- Sources: kolla-ansible `2024.2-eol` (commit `e3f40c8`, 2026-04-24), kolla `2024.2-eol` (`a77ec9d`),
  ansible-collection-kolla `2024.2-eol` (`73bc3fa`), ansible-core 2.17.14 (the last 2.17, within
  `ansible-core>=2.16,<2.18`, `requirements.txt:14`).
- Each page is re-studied from its 2024.1 version, forward by one release: same structure and questions. Citations of
  lines that are textually unchanged between the 2024.1 and 2024.2 trees were carried over mechanically and checked by
  line identity; every changed line, every removed file and every item of [change-map.md](change-map.md) was re-read
  by hand in the 2024.2 sources, or the statement became [NOT AVAILABLE].
- [change-map.md](change-map.md): the cross-cutting changes from 2024.1 to 2024.2, the impact on each page, the lots
  and the points left for the community to confirm.
- Every page is passed through a citation checker (each `path:line` must exist in the 2024.2 trees) and
  `tools/site/check_learning.py`.
- No lab run: what the code does not settle is left for the community to confirm, through an issue on the repository.

## Progress

- Change map written: X1 to X19, impact table of the 69 pages, ten lots, 8 points for the community.
- Lots 1 to 10 written. The lots added the items of [change-map.md](change-map.md) section 5: findings F18 to F20,
  risks R31 to R34 and open question Q22.

## Release steps

Follow CONTRIBUTING.md "Making a release available": `docs/day2/2024.2.toml` with the navigation,
`status = "available"` and `tag = "2024.2-eol"` in `academy.toml`, the README table, then
`make docs-check docs-build STRICT=1` with no error before merging into `main`.
