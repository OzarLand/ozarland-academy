# 2023.2 study: written (lots 1 to 10)

The 2023.2 (Bobcat, Kolla-Ansible 17.x, tag `2023.2-eol`) study is written. Lot 10 marks the release "available" in
`academy.toml`, with `docs/day2/2023.2.toml` and the README table. The default release of the module does not change.

## Method

- Sources: kolla-ansible `2023.2-eol` (commit `94ecb2e`, 2025-04-15), kolla `2023.2-eol` (`00d434e`),
  ansible-collection-kolla `2023.2-eol` (`d0f2345`), ansible-core 2.15.13 (the last 2.15; `tools/kolla-ansible:10-11`
  accepts 2.14 to 2.15).
- Each page is re-studied from its 2023.1 version, forward by one release: same structure and questions. Citations
  whose cited lines are unchanged in the same file of the 2023.2 tree were carried over by a script and checked by
  line identity; citations whose lines differ only by the `kolla_docker` → `kolla_container` rename were carried over
  the same way on a rename-normalised copy of the 2023.1 tree; everything else, and every item of the change map, was
  re-read by hand in the 2023.2 sources.
- [change-map.md](change-map.md): the cross-cutting changes from 2023.1 to 2023.2, the impact on each page, the lots
  and the points left for the community to confirm.
- Every page is passed through a citation checker (each `path:line` must exist in the 2023.2 trees) and
  `tools/site/check_learning.py`.
- No lab run: what the code does not settle is left for the community to confirm, through an issue on the repository.

## Progress

- Change map written: X1 to X17, impact table of the 69 pages, ten lots, 7 points for the community.
- Lots 1 to 10 written. What the lots added is in [change-map.md](change-map.md), section 5: X18 to X22, findings
  F16 and F17, risks R26 to R28, open questions Q15 to Q18.
