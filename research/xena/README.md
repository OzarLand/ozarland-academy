# Xena study

The Xena (Kolla-Ansible 13.x, tag `xena-eol`) study is re-studied from the Yoga study, **one release later than
Xena**: the pages are re-studied backwards, removing or rewording what Yoga added and putting back what it removed.

## Method

- Sources: kolla-ansible `xena-eol` (commit `1eb757f`, 2023-09-08), kolla `xena-eol` (`1a4981f`), ansible-core
  2.11.12, the last 2.11 release (`tools/kolla-ansible` accepts 2.10 to 2.11). ansible-collection-kolla does not exist for
  Xena: kolla-ansible has no `requirements.yml` and bootstraps hosts with its own `baremetal` role.
- Each page starts from its Yoga version. Citations whose cited lines are textually unchanged in the same file of the
  Xena tree were carried over mechanically and checked by line identity; every other citation, and every item of the
  change map, was re-read by hand in the Xena sources, with Xena `path:line` citations, or marked [NOT AVAILABLE].
- [change-map.md](change-map.md): the differences between Yoga and Xena, the impact on each page, the lots and the
  points left for the community to confirm.
- Every page is passed through a citation checker (each `path:line` must exist in the Xena trees) and
  `tools/site/check_learning.py`.
- No lab run: what the code does not settle is left for the community to confirm, through an issue on the repository.

## Progress

- Change map written (2026-12-02): X1 to X18, impact table of the 69 pages, ten lots, five points for the community.
- Lots 1 to 10 done (2026-12-02): every page re-read; X19 to X21 added in change-map section 5; citation checker:
  0 problems over 3617 citations. Release registered: `academy.toml` (`available`, `xena-eol`), README, `docs/day2/xena.toml`.

## Release steps

Follow CONTRIBUTING.md "Making a release available": `docs/day2/xena.toml` with the navigation,
`status = "available"` and `tag = "xena-eol"` in `academy.toml`, the README table, then
`make docs-check docs-build RELEASE=day2/xena STRICT=1` with no error before merging into `main`.
