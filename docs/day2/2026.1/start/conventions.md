---
title: Conventions and evidence labels
description: The two evidence labels of the 2026.1 study, the impact classes shown on operation pages with the sections that support them, and how the pages are built.
tags: [evidence, risk]
remember:
  - "The 2026.1 study rests only on reading source code; nothing was run against a host, and no run is used as evidence."
  - "<strong>CODE</strong> means shown by the 2026.1 sources, with a <code>path:line</code> citation nearby."
  - "<strong>NOT AVAILABLE</strong> means the sources do not establish it."
  - "An impact class says that at least one command of the page has that impact, not that all do."
  - "<code>genconfig</code> can restart containers in three narrow cases: <code>cinder-volume</code> with Huawei XML files, <code>neutron-ovn-vpn-agent</code> when its agent file changes, and the Prometheus node exporter and cAdvisor when their <code>config.json</code> changes. <span class=\"ev ev-code\">CODE</span>"
  - "<code>-t common</code> no longer reaches cron and fluentd in 2026.1: they have their own plays and tags. <span class=\"ev ev-code\">CODE</span>"
quiz:
  - q: "What does the evidence label <span class=\"ev ev-code\">CODE</span> mean?"
    options: ["It was observed during a test run on a host", "It is shown by the 2026.1 sources, with a <code>path:line</code> citation nearby"]
    answer: 1
    explain: "<span class=\"ev ev-code\">CODE</span> means shown by the sources, with a <code>path:line</code> citation nearby. The study rests only on reading source code; nothing was run against a host, and no run is used as evidence."
    see: "evidence-labels"
  - q: "What does the evidence label <span class=\"ev ev-na\">NOT AVAILABLE</span> mean?"
    options: ["The feature does not exist in this release", "The command failed when it was tried", "The sources do not establish it"]
    answer: 2
    explain: "<span class=\"ev ev-na\">NOT AVAILABLE</span> means the sources do not establish it."
    see: "evidence-labels"
  - q: "An operation page carries an impact class. What does that class say?"
    options: ["That at least one command of the page has that impact", "That every command of the page has that impact"]
    answer: 0
    explain: "A page can carry several classes: a class says that at least one command of the page has that impact, not that all do."
    see: "operation-impact-classes"
  - q: "In 2026.1, can <code>genconfig</code> (class <code>writes-config</code>) restart a container?"
    options: ["Never: no task of the config step notifies a handler any more", "In narrow cases: a few config tasks still notify a restart handler that has no guard for <code>kolla_action=config</code>"]
    answer: 1
    explain: "Almost every role stopped notifying handlers from its config step in 2025.1, and most handlers have no <code>kolla_action != \"config\"</code> guard. In 2026.1 three config tasks still notify an unguarded handler: the Cinder Huawei XML files, the <code>neutron_ovn_vpn_agent.ini</code> file, and the <code>config.json</code> of the Prometheus node exporter and cAdvisor <span class=\"ev ev-code\">CODE</span>."
    see: "operation-impact-classes"
---

# Conventions and evidence labels

This page defines the two evidence labels used on every page of the 2026.1 study and the impact classes shown on
operation pages. It also says how the pages are built.

> [!NOTE]
> **Key answers**
>
> - **Two labels only:** [CODE], shown by the 2026.1 sources with a `path:line` citation nearby, and
>   [NOT AVAILABLE], not established by them ([Evidence labels](#evidence-labels)).
> - **An impact class is a "can":** it says that at least one command of the page has that impact
>   ([Operation impact classes](#operation-impact-classes)).
> - **Changed in 2026.1 for `writes-config`:** three config tasks can still restart a container, two of them new
>   (`neutron-ovn-vpn-agent`, the Prometheus node exporter and cAdvisor) [CODE]
>   ([Operation impact classes](#operation-impact-classes)).
> - **Changed in 2026.1 for `read-only`:** `prechecks` now also fails on the default image registry unless
>   `--use-test-images` is given, and `check` in 22.2.0 does not report unhealthy containers [CODE]
>   ([Operation impact classes](#operation-impact-classes)).
> - **Since 2025.1:** the CLI is a Python program, so commands are cited in `kolla_ansible/cli/commands.py`.

## Evidence labels

The same two labels are used everywhere, and this is their single definition. The study rests only on reading source
code; nothing was run against a host, and no run is used as evidence.

- **[CODE]** shown by the sources, with a `path:line` citation nearby: kolla-ansible `22.2.0` (commit `a3badc9`;
  unprefixed paths, relative to `ansible/`, plus `kolla_ansible/...`, `setup.cfg` and `requirements.txt` at the root
  of the repository), the kolla image repository `22.2.0` (commit `c4e2308`) when the path has a `kolla` prefix (e.g. kolla
  `docker/base/set_configs.py:667-688`), ansible-collection-kolla `stable/2026.1` at commit `0662888` (it has no 2026.1 tag) when the
  path has an `ansible-collection-kolla` prefix, the Ansible source when the path has an `ansible-core 2.20.12` prefix or starts
  with `lib/ansible/`, and the `--list-tags` and `--list-tasks` listings in
  [Ansible listings](../reference/listings/index.md) (ansible-core 2.20.12's own parse of the playbooks).
- **[NOT AVAILABLE]** the sources do not establish it.

The fact sheets use the words FACT and NOT AVAILABLE for the same two levels.

Kolla-Ansible 2026.1 requires ansible-core 2.19 or 2.20, 2.19.0 excluded (`requirements.txt:14`,
`ansible-core>=2.19,!=2.19.0,<2.21`; 2025.1 required 2.17 or 2.18). The CLI does not check the version when it runs:
there is no version test in `kolla_ansible/`. The `prechecks` do: they fail outside 2.19 to 2.20
(`roles/prechecks/vars/main.yml:4-5`, `roles/prechecks/tasks/package_checks.yml:22-32`) [CODE]. Only 2.20.12 was read,
so a statement about ansible-core holds for 2.20.12, and what 2.19 does is [NOT AVAILABLE].

## Operation impact classes

An operation page lists its impact classes in its front matter, and the site shows them under the page title. A page
can carry several classes: a class says that at least one command of the page has that impact, not that all do. A class
is used only where the corpus supports it:

| Class | Meaning | Support in the corpus |
|---|---|---|
| `read-only` | The corpus says the command changes nothing. | `prechecks` (`kolla_ansible/cli/commands.py:102-126`, `kolla_action=precheck`): the row "Pre-deployment checks" of [Predict and inspect a run](../operations/predict-a-run.md) and [fact sheet E §5](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#5-ansiblerolesprechecks-kolla-ansible-prechecks). The task files it reaches (`roles/prechecks/tasks/*.yml`, every `roles/*/tasks/precheck.yml`, `roles/service-precheck/tasks/main.yml`, `roles/neutron/tasks/neutron_plugin_agent_check.yml`) use only `wait_for`, `assert`, `fail`, `stat`, `getent`, `group_by`, `set_fact`, `kolla_container_facts` and `command`/`shell` calls that read state, such as `{{ kolla_container_engine }} --version` with `changed_when: false` (`roles/prechecks/tasks/service_checks.yml:9-14`), the RabbitMQ queue listing (`roles/rabbitmq/tasks/precheck.yml:117`) or the HAProxy `show stat` read (`roles/loadbalancer/tasks/precheck.yml:233-239`) [CODE]. **New in 2026.1:** the registry check fails when the images would come from the default `quay.io` namespace `openstack.kolla` unless `--use-test-images` is given (`roles/prechecks/tasks/registry_checks.yml:2-8`, `kolla_ansible/cli/commands.py:105-121`); it only reads variables. The `check` command is read-only too in the same sense: its `service-check` role only reads container facts and fails on a missing or stopped container (`roles/service-check/tasks/main.yml:2-25`). **Changed in 2026.1:** its unhealthy test filters on `value.Status`, which the facts do not carry, so in 22.2.0 it never reports an unhealthy container (`roles/service-check/tasks/main.yml:26-40`; fixed after 22.2.0, see [Known bugs](../troubleshooting/known-bugs-and-limitations.md)) [CODE]. On the same page, `genconfig` writes config (next class), and whether a check-mode run fails or gives partial results is [NOT AVAILABLE]. |
| `writes-config` | The command renders config and restarts no container, except in the cases named here. | `genconfig` (`kolla_action=config`, `kolla_ansible/cli/commands.py:128-140`): row `genconfig` of [Execution flow §4](../concepts/deployment-execution-flow.md#4-action-matrix-what-each-kolla_action-does) and step 1 of the [Pre-execution checklist](../operations/pre-execution-checklist.md). **Since 2025.1:** the config step of almost every role notifies no handler, and most handlers have no `when: kolla_action != "config"` guard (20 guarded handlers in 2026.1, in `roles/etcd`, `roles/loadbalancer`, `roles/nova-cell` and `roles/opensearch`). **Changed in 2026.1:** three config tasks notify an unguarded handler, so `genconfig` can restart these containers [CODE]: `cinder-volume`, when `cinder_backend_huawei` is on and a Huawei XML file changes (`roles/cinder/tasks/config.yml:12-16`, `roles/cinder/tasks/external_huawei.yml:2-11`; handler `roles/cinder/handlers/main.yml:30-45`), as in 2025.1; **new**, `neutron-ovn-vpn-agent`, when its `neutron_ovn_vpn_agent.ini` changes (`roles/neutron/tasks/config.yml:297-310`; handler `roles/neutron/handlers/main.yml:332-348`); and **new**, `prometheus-node-exporter` and `prometheus-cadvisor`, when their `config.json` changes (`roles/prometheus-node-exporters/tasks/config.yml:20-31`; handlers `roles/prometheus-node-exporters/handlers/main.yml:2-27`). The 2025.1 case of `placement-api` with the Apache WSGI provider is gone with that provider. The config tasks of the fake drivers (`roles/neutron/tasks/config-neutron-fake.yml`, `roles/nova-cell/tasks/config-nova-fake.yml`) also notify; they are test drivers and were not traced. |
| `pulls-images` | The command downloads images; running containers do not change. | `pull` never changes running containers [CODE]: every role's `pull.yml` except ceph-rgw's imports `service-images-pull`, whose only task runs `kolla_container` `pull_image` for each enabled container mapped to the host and notifies no handler (`roles/service-images-pull/tasks/main.yml:2-17`); ceph-rgw's is empty. See [Update container images §1.1](../operations/update-container-images.md#11-images), row `pull` of [Execution flow §4](../concepts/deployment-execution-flow.md#4-action-matrix-what-each-kolla_action-does) and [R11](../risk/risk-register.md#r11). |
| `restarts-on-drift` | The command can restart containers, only if drift is detected. | The "Restarts" convention of the [command sections](../operations/index.md#conventions-used-by-the-command-sections) and the definition of [drift](../operations/index.md#drift); the "Containers that can restart" column of [Tags §3](../risk/tags.md#3-what-a-tag-really-executes-master-table). The drift test is `compare_container`, the same for the Docker and the Podman worker (`module_utils/kolla_container_worker.py:61-85`; **changed in 2026.1**, the Podman worker no longer has a `compare_container` of its own, and the shared one lists every difference in `comparison_failures`), run for every role by the shared `service-check-containers` role (`roles/service-check-containers/tasks/main.yml:4-29`) [CODE]. |
| `recreates-containers` | The command recreates containers (stop, rm, create, start) when their image or parameters differ. | The entry "restart vs recreate" of the [Glossary](../reference/glossary.md); [Update container images §2](../operations/update-container-images.md#2-how-image-pulling-and-recreation-work-code); [R12](../risk/risk-register.md#r12). The recreate branch is `module_utils/kolla_docker_worker.py:369-377` (Docker) and `module_utils/kolla_podman_worker.py:617-622` (Podman) [CODE]. |
| `critical` | The page covers an operation rated Critical in the risk register. | The Severity column of the [Risk register](../risk/risk-register.md#matrix). |
| `maintenance-window` | The corpus asks to plan the operation as a maintenance. | The Precautions of the risks that say "Plan as a maintenance" or "Maintenance window" in the [Risk register](../risk/risk-register.md#matrix). |
| `recovery` | The page is a backup or recovery procedure. | `mariadb-backup` and `mariadb-recovery`, two commands of the CLI that run their own playbooks (`kolla_ansible/cli/commands.py:465-511`; `setup.cfg:71-72`; `ansible/mariadb-backup.yml`, `ansible/mariadb-recovery.yml`) [CODE]. **Since 2025.1:** the commands are spelled with a hyphen. **Changed in 2026.1:** the playbooks are spelled with a hyphen too (`kolla_ansible/cli/commands.py:493,507`). See [Database operations](../operations/database-operations.md), [fact sheet E §9](../reference/factsheets/e-host-bootstrap-ops-playbooks.md#9-mariadb-backupyml-and-mariadb-recoveryyml-playbook-level-only) and the rows "backup" and "recovery" of [fact sheet B §1.3](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#13-task-flow-per-kolla_action). |

## How pages are built

- **Every page:** a title, an introduction of one to three sentences, a "Key answers" note when the study has one for
  the page, the body, and a closing "Related" list.
- **Callouts** are the five GitHub alerts: note, tip, important, warning and caution.
- **Commands** are written in the syntax of the Python CLI, the action first: `kolla-ansible <action> <arguments>`
  (`kolla_ansible/cli/commands.py`), as since 2025.1.
- **Operation pages:** the commands come first, in section 1 or directly under the introduction, and follow the
  [conventions of the command sections](../operations/index.md#conventions-used-by-the-command-sections). The impact
  classes are shown under the title. Risks are cited by number and link to the [Risk
  register](../risk/risk-register.md). R25 ("`-t common` believed to reconfigure fluentd/cron") applies again in
  2026.1: the tag `common` is on the `logs` and `kolla_toolbox` plays only, and `cron` and `fluentd` are plays of their
  own with their own tags (`site.yml:84-140`), so `-t common` does not reach them [CODE]. Risks and
  verification steps, when a page has them, are in its last numbered sections.

## Related

- [Method and limits of the study](../reference/method-and-limits.md) — how the sources were read, and the limits of
  a source-only study
- [What is not known](../troubleshooting/what-is-not-known.md) — everything marked [NOT AVAILABLE], by topic
- [Glossary](../reference/glossary.md) — the terms the study uses, with the place where each is defined
- [Operations](../operations/index.md) — the operation pages, each with its impact classes and risks
- [Risk register](../risk/risk-register.md) — the risks, with their likelihood and severity
