# Victoria study: written (lots 1 to 10)

The Victoria (Kolla-Ansible 11.x, tag `victoria-eol`) study is written. Lot 10 marks the release "available" in
`academy.toml`, with `docs/day2/victoria.toml` and the README table. The default release of the module is unchanged.

## Method

- Sources: kolla-ansible `victoria-eol` (commit `0ea4146`, 2022-12-07), kolla `victoria-eol` (`346ac3e`), Ansible
  2.9.27 (the only minor accepted, `tools/kolla-ansible:58-59`). There is no ansible-collection-kolla for this release.
- Each page is re-studied from its Ussuri version (`docs/day2/ussuri`): same structure and questions. Citations of
  lines that are textually unchanged between `ussuri-eol` and `victoria-eol` were carried over mechanically and checked
  by line identity; the changed lines and the change-map items were re-read by hand in the Victoria sources, or the
  statement became [NOT AVAILABLE].
- [change-map.md](change-map.md): the cross-cutting changes from Ussuri to Victoria, the impact on each page, the lots
  and the points left for the community to confirm.
- Every page is passed through a citation checker (each `path:line` must exist in the Victoria tree) and
  `tools/site/check_learning.py`.
- No lab run: what the code does not settle is left for the community to confirm, through an issue on the repository.

## Progress

- Change map written (2026-12-01): X1 to X15, impact table of the 69 pages, ten lots, 10 points for the community.
- Lots 1 to 10 written (2026-12-01 to 2026-12-02); what they added is in [change-map.md](change-map.md), section 5.

## Release steps

Follow CONTRIBUTING.md "Making a release available": `docs/day2/victoria.toml` with the navigation,
`status = "available"` and `tag = "victoria-eol"` in `academy.toml`, the README table, then
`make docs-check docs-build STRICT=1` with no error before merging into `main`.
