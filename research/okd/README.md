# OKD study: rewrite of the OKD module in the shape of Kolla-Ansible Academy

Working notes, not a site page. The OKD module (`docs/okd/`) was the history of the former repository
OzarLand/okd-openstack-lab: a lab, its records, and an upstream contribution workspace. This study rewrites it in the
shape, tone and evidence rules of Kolla-Ansible Academy (`docs/day2/<release>/`), on the build that the lab runs.

## Method

- Sources: openstack-operator `18-stable` at `fdd663b` (2026-11-09 07:25 UTC), the last commit before the build
  `0.8.0-1794211973` (2026-11-09 08:12 UTC) of the bundle `openstack-operator.v0.8.0` that the lab installs from the
  catalog pinned in `docs/okd/config/lab.env.example:39`. Service operators at the commit of their API module in
  `go.mod` of `fdd663b`: keystone `69e4c03`, glance `ea059e2`, nova `9258a99` (with placement), neutron `456520c`, ovn
  `1048c01`, mariadb `807dc39`, infra `cd6b239`, lib-common `3102c1c`. `edpm-ansible` `18-stable` at `d38e6bb`, the
  last commit before the build (the runner image tag `18-stable-latest` moves). The registry (quay.io) was out of reach,
  so the image digests could not be mapped to commits.
- Upstream publishes no tag for `18-stable` (only `v0.1.0`); `main` and `19.0-beta` are not studied.
- Evidence labels: [CODE] with `repository/path:line` citations (prefix `lab/` for `docs/okd/`), [LAB] for the
  records of the lab runs of 2026-11-11 to 2026-11-13, [NOT AVAILABLE]. `LAB` is a new chip of the portal
  (`tools/site/portal_mdx/evidence.py`).
- No lab run: what neither the code nor a record settles is left for the community to confirm.
- Every page passes a citation checker (each `repository/path:line` must exist in the pinned tree) and
  `make docs-check docs-build STRICT=1`.

## Decisions (2026-12-01)

- Module stays single (`/okd/`), the version is stated on the home page and in the method page.
- The upstream contribution workspace is removed (lot 1); the technical facts of ten of its topics become known bugs.
- The lab records stay, labelled [LAB] with their date.

## Progress

See [change-map.md](change-map.md) for the page map and the lots.
