# Zed study: work in progress

The Zed (Kolla-Ansible 15.x, tag `zed-eol`) study is re-studied from the 2023.1 (Antelope) study, **one release
later than Zed**: the pages are re-studied backwards, removing or rewording what 2023.1 added and putting back what it
removed.

## Method

- Sources: kolla-ansible `zed-eol` (commit `b1527cd`, 2024-10-09), kolla `zed-eol` (`ea0bfb6`),
  ansible-collection-kolla `zed-eol` (`7802f5f`), ansible-core 2.13.13, the last 2.13 release (`tools/kolla-ansible`
  accepts 2.12 to 2.13). A `zed-eom` tag also exists; `zed-eol`, the last state of the branch, is the one studied.
- Each page starts from its 2023.1 version. Citations whose cited lines are textually unchanged in the same file of the
  Zed tree were carried over mechanically and checked by line identity; every other citation, and every item of the
  change map, was re-read by hand in the Zed sources, with Zed `path:line` citations, or marked [NOT AVAILABLE].
- [change-map.md](change-map.md): the differences between 2023.1 and Zed, the impact on each page, the lots and the
  points left for the community to confirm.
- Every page is passed through a citation checker (each `path:line` must exist in the Zed trees) and
  `tools/site/check_learning.py`.
- No lab run: what the code does not settle is left for the community to confirm, through an issue on the repository.

## Progress

- Change map written (2026-12-01): X1 to X16, impact table of the 69 pages, ten lots, eight points for the community.
- Pages carried over mechanically from the 2023.1 study; lots 1 to 10 re-studied (2026-12-02); change map §5
  records X17 to X27. The citation checker reports no problem.
- Release registered: `academy.toml`, README, `docs/day2/zed.toml`.

## Release steps

Follow CONTRIBUTING.md "Making a release available": `docs/day2/zed.toml` with the navigation,
`status = "available"` and `tag = "zed-eol"` in `academy.toml`, the README table, then
`make docs-check docs-build RELEASE=day2/zed STRICT=1` with no error before merging into `main`.
