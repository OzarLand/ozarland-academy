# Change map: former OKD module → study in the Kolla-Ansible Academy shape

Working document, not a site page. Each row is a page of the former module (after lot 1) and where it goes. Every
statement that moves is re-read: operator behaviour in the pinned sources ([README.md](README.md)), lab results kept
as [LAB] with their date.

## 1. Page map

| Former page (`docs/okd/`) | Target (`docs/okd/`) | Lot | Notes |
|---|---|---|---|
| `index.md` | `index.md` | 10 | Rewritten as the home page of the study (cards, what is new, version) |
| `docs/index.md` | `start/learning-journey.md, start/find-it-fast.md` | 10 | Reading paths become the learning journey; the task table becomes Find it fast |
| `docs/architecture.md` | `installation/architecture.md` | 9 | Labels; manifests cited with `lab/` |
| `docs/prerequisites.md` | `installation/prerequisites.md` | 9 | Labels |
| `docs/versions.md` | `reference/versions-and-validation.md` | 10 | Kept as the record of what the lab ran; points to the conventions for the pinned sources |
| `docs/concepts/index.md` | `concepts/index.md` | 3 | Hub in the Kolla shape |
| `docs/concepts/01-from-kolla-to-operators.md` | `concepts/from-kolla-to-operators.md` | 3 | Podified images are Kolla images (`kolla_start`, `config.json`) |
| `docs/concepts/02-kubernetes-building-blocks.md` | `concepts/kubernetes-building-blocks.md` | 3 | Key answers, quiz |
| `docs/concepts/03-operators-crds-and-reconciliation.md` | `concepts/operators-crds-and-reconciliation.md` | 3 | Reconcile of the control plane read in source |
| `docs/concepts/04-configuration-secrets-and-data.md` | `concepts/configuration-secrets-and-data.md` | 3 | Input hash, `custom.conf`, `defaultConfigOverwrite` |
| `docs/concepts/05-service-lifecycle-reference.md` | `concepts/service-lifecycle-reference.md` | 3 | Per service: resources, jobs, hashes |
| `docs/concepts/06-control-plane-and-data-plane.md` | `concepts/control-plane-and-data-plane.md` | 3 | NodeSet and Deployment read in source |
| `docs/concepts/07-okd-in-brief.md` | `concepts/okd-in-brief.md` | 3 | OKD is not read in source: LAB or NOT AVAILABLE |
| (new) | `concepts/reconciliation-flow.md` | 3 | Counterpart of deployment-execution-flow: order of the control plane reconcile, infrastructure-only stage, minor update order |
| `docs/installation/*.md (8)` | `installation/*.md` | 9 | Labels, `lab/` citations |
| `docs/operations/index.md` | `operations/index.md` | 7 | Catalogue with impact classes; Lifecycle merged in |
| `docs/operations/01-inspect-service-status.md` | `operations/inspect-service-status.md` | 7 |  |
| `docs/operations/02-logs.md` | `operations/logs.md` | 7 |  |
| `docs/operations/03-restart-a-service.md` | `operations/restart-a-service.md` | 7 |  |
| `docs/operations/04-change-service-configuration.md` | `operations/reconfigure-a-service.md` | 7 | Counterpart of reconfigure-a-service |
| `docs/operations/05-enable-a-service.md` | `operations/enable-a-service.md` | 7 | Disable deletes the service resource, not the database |
| `docs/operations/06-scale-a-service.md` | `operations/scale-a-service.md` | 7 |  |
| `docs/operations/07-passwords-and-secrets.md` | `operations/passwords-and-secrets.md` | 7 |  |
| `docs/operations/08-dataplane-changes.md` | `operations/dataplane-changes.md` | 7 |  |
| `docs/operations/09-safe-change-checklist.md` | `operations/pre-execution-checklist.md` | 7 | Counterpart of the pre-execution checklist |
| (new) | `operations/predict-a-change.md` | 7 | Counterpart of predict-a-run: what a field change triggers before it is applied |
| `docs/lifecycle/01-openstack-version-and-minor-update.md` | `operations/update-openstack.md` | 7 | Counterpart of update-container-images |
| `docs/lifecycle/02-operator-upgrade.md` | `operations/upgrade-the-operators.md` | 7 |  |
| `docs/lifecycle/05-backup-and-restore.md` | `operations/backup-and-restore.md` | 7 | Counterpart of database-operations |
| `docs/lifecycle/06-okd-maintenance-impact.md` | `operations/okd-node-maintenance.md` | 7 |  |
| `docs/lifecycle/07-okd-upgrade.md` | `operations/okd-upgrade.md` | 7 |  |
| `docs/lifecycle/index.md` | `(merged into operations/index.md)` | 7 |  |
| `docs/knowledge-base/cheat-sheet.md` | `operations/command-quick-lookup.md` | 7 |  |
| `docs/lifecycle/03-failed-upgrade.md` | `troubleshooting/failed-update.md` | 9 |  |
| `docs/lifecycle/04-rollback-limitations.md` | `risk/rollback-limitations.md` | 8 |  |
| `docs/troubleshooting/*.md (11)` | `troubleshooting/*.md` | 9 | Symptom index in the Kolla shape |
| `docs/knowledge-base/open-questions.md` | `troubleshooting/open-questions.md` | 9 | Q numbers |
| (new) | `troubleshooting/known-bugs-and-limitations.md` | 9 | Known limitations of versions.md, facts of ten former contribution topics |
| (new) | `troubleshooting/what-is-not-known.md` | 9 | Everything NOT AVAILABLE, by topic |
| (new) | `components/*.md` | 4–6 | One page per component with its card: openstack-operator, Keystone, Glance, Placement, Nova, Neutron, OVN, Galera, RabbitMQ, Memcached, data plane, OKD platform, services not deployed, dependencies |
| (new) | `risk/risk-register.md, risk/field-impact.md, risk/small-change-large-workload.md` | 8 | Counterparts of the risk register, tags and small-change-large-workload |
| (new) | `reference/findings.md` | 10 | F numbers |
| (new) | `reference/generated-inventory.md` | 10 | Generated from the CRDs of the pinned commits |
| (new) | `reference/glossary.md, reference/method-and-limits.md, start/conventions.md` | 2 |  |
| (new) | `start/ten-things-to-know.md` | 10 |  |
| `docs/knowledge-base/*.md (17 others)` | `reference/knowledge-base/*.md` | 10 | Kept as the lab records, linked from the components |
| `contributions/ (19), CONTRIBUTING.md, docs/publication-readiness.md` | `removed` | 1 | Facts of topics 01–06 and 08–11 kept as known bugs (lot 9) |

## 2. Lots

| Lot | Content | State |
|---|---|---|
| 1 | Removal of the contribution workspace | done 2026-12-01 |
| 2 | Sources, LAB label, change map, conventions, method, glossary | done 2026-12-01 |
| 3 | Concepts | done 2026-12-01 |
| 4 | Components A: openstack-operator, Galera, RabbitMQ, Memcached, OVN, dependencies | done 2026-12-01 |
| 5 | Components B: Keystone, Glance, Placement, Nova, Neutron, services not deployed | done 2026-12-01 |
| 6 | Components C: data plane, OKD platform, components index (the index table replaces separate fact sheets) | done 2026-12-01 |
| 7 | Operations (with Lifecycle and the cheat sheet), predict-a-change, command labels in the conventions | done 2026-12-01 |
| 8 | Risk and impact: risk register R1–R24, field impact, small change large workload, rollback limitations | done 2026-12-01 |
| 9 | Troubleshooting and Installation, known bugs and limitations, open questions (Q1–Q52), what is not known | done 2026-12-01 |
| 10 | Home, Start, Reference, navigation, checks, pull request | done 2026-12-01; the old addresses are not redirected |

## 3. Facts of the former contribution topics

| Topic | Fact kept | Goes to |
|---|---|---|
| 01 | `GaleraBackup` retention never deletes a backup file | Known bugs, Galera |
| 02 | Galera backup and restore scripts lose `set -e`; a failed restore exits 0 | Known bugs, Galera |
| 03 | Certificates of a removed data plane node stay after scale-in | Known bugs, data plane |
| 04 | `edpm_bootstrap` hides a failed package installation (fixed on `main`, not on `18-stable`) | Known bugs, data plane |
| 05 | OVN agents of the compute node disconnected up to 15 minutes after a control-plane DNS outage | Known bugs, OVN |
| 06 | Agent health checks: the metadata check can pass while the agent is cut off; nothing acts on unhealthy | Known bugs, data plane |
| 08 | The annotation needed to delete a running data plane deployment is not documented | Known bugs, data plane |
| 09 | Scale-in: follow-up deployment, second agent and leftovers | Operations, add or remove a compute node |
| 10 | infra-operator crash-loops without the `FRRConfiguration` CRD | Known bugs, OKD platform |
| 11 | A 4.22 cluster says "No updates available" while a path to 5.0 exists | Known bugs, OKD upgrade |

Topics 07, 12, 13 and the rejected findings were about upstream documentation or OKD issue triage; they are not kept.
