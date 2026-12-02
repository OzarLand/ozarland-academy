# Yoga study: written (lots 1 to 10)

The Yoga (Kolla-Ansible 14.x, tag `yoga-eol`) study is re-studied from the Zed study, **one release later than
Yoga**: the pages are re-studied backwards, removing or rewording what Zed added and putting back what it removed.

## Method

- Sources: kolla-ansible `yoga-eol` (commit `4349d96`, 2024-10-03), kolla `yoga-eol` (`d230b33`),
  ansible-collection-kolla `yoga-eol` (`88bb722`), ansible-core 2.12.10, the last 2.12 release (`tools/kolla-ansible`
  accepts 2.11 to 2.12). A `yoga-eom` tag also exists; `yoga-eol`, the last state of the branch, is the one studied.
- Each page starts from its Zed version. Citations whose cited lines are textually unchanged in the same file of the
  Yoga tree were carried over mechanically and checked by line identity; every other citation, and every item of the
  change map, was re-read by hand in the Yoga sources, with Yoga `path:line` citations, or marked [NOT AVAILABLE].
- [change-map.md](change-map.md): the differences between Zed and Yoga, the impact on each page, the lots and the
  points left for the community to confirm.
- Every page is passed through a citation checker (each `path:line` must exist in the Yoga trees) and
  `tools/site/check_learning.py`.
- No lab run: what the code does not settle is left for the community to confirm, through an issue on the repository.

## Progress

- Change map written (2026-12-02): X1 to X17, impact table of the 69 pages, ten lots, seven points for the community.
- Lots 1 to 10 written and committed one by one (2026-12-02). The lots added X18 to X31 ([change-map.md](change-map.md),
  section 5); no new finding, risk or open question: F1–F15, R1–R25 and Q1–Q14 keep their numbers, and the items that
  do not hold in Yoga say so. Lot 10 marks the release "available" in `academy.toml` with `docs/day2/yoga.toml` and
  the README; the default release of the module is unchanged.

## Release steps

Follow CONTRIBUTING.md "Making a release available": `docs/day2/yoga.toml` with the navigation,
`status = "available"` and `tag = "yoga-eol"` in `academy.toml`, the README table, then
`make docs-check docs-build RELEASE=day2/yoga STRICT=1` with no error before merging into `main`.
