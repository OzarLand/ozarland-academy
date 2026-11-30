---
title: Repository architecture
description: "How Kolla-Ansible 2026.1 is built: the Python CLI, site.yml, role anatomy, the shared check-containers step, custom modules and the collection."
tags: [deploy, reconfigure, genconfig, handlers, kolla-set-configs, serial, images, inventory, docker, podman, check]
remember:
  - "<code>reconfigure</code> is <code>deploy</code>: it re-runs Keystone registration, DB creation and the bootstrap (DB sync) container of most services. <span class=\"ev ev-code\">CODE</span>"
  - "Since 2025.1: a container restarts only when the shared check-containers step finds it different (image, parameters, <code>kolla_set_configs --check</code>, systemd unit), and only that container's handler is notified. <span class=\"ev ev-code\">CODE</span>"
  - "A config change is applied by a full stop/start, never a reload; the stop timeout is the 60 s of <code>docker_graceful_timeout</code>, written into each container's systemd unit. <span class=\"ev ev-code\">CODE</span>"
  - "<code>deploy</code> and <code>reconfigure</code> pull an image only if it is absent locally; a rebuilt image pushed under the same tag takes an explicit <code>pull</code>. <span class=\"ev ev-code\">CODE</span>"
  - "Since 2025.1: <code>ANSIBLE_SERIAL</code> is gone, and <code>reconfigure</code> and <code>upgrade</code> add <code>-e kolla_serial=0</code> after your own <code>-e</code> options. <span class=\"ev ev-code\">CODE</span>"
  - "New in 2026.1: the <code>common</code> role is split into four plays, <code>logs</code>, <code>kolla_toolbox</code>, <code>cron</code> and <code>fluentd</code>; the <code>common</code> tag reaches only the first two. <span class=\"ev ev-code\">CODE</span>"
  - "New in 2026.1: the <code>kolla_toolbox</code> module runs <code>ansible-runner</code> inside the toolbox container, so it needs the 2026.1 toolbox image. <span class=\"ev ev-code\">CODE</span>"
quiz:
  - q: "In 2026.1, what decides whether a running container is restarted by <code>deploy</code> or <code>reconfigure</code>?"
    options: ["The config task that wrote a changed file notifies the restart handler", "The shared check-containers step: it compares each container and notifies only the handlers of the containers that differ"]
    answer: 1
    explain: "The config step of almost every role notifies no handler. <code>service-check-containers</code> runs <code>compare_container</code> for each enabled container and notifies <code>Restart &lt;service&gt; container</code> only for those reported changed; in 2026.1 it also prints which handlers it notifies <span class=\"ev ev-code\">CODE</span>."
    see: "43-the-config--check--handler-pattern"
  - q: "A rebuilt image is pushed under the same tag. Does <code>reconfigure</code> use it?"
    options: ["Yes, <code>reconfigure</code> always pulls the images", "No: <code>deploy</code> and <code>reconfigure</code> pull an image only if it is absent locally"]
    answer: 1
    explain: "Using the rebuilt image takes an explicit <code>pull</code>; after it, the new image ID makes the next compare recreate the container <span class=\"ev ev-code\">CODE</span>."
    see: "6-custom-modules--container-lifecycle-via-kolla_container"
  - q: "How long does Kolla-Ansible wait when it stops a container?"
    options: ["10 s", "60 s, the value of <code>docker_graceful_timeout</code>", "It does not wait"]
    answer: 1
    explain: "The 60 s of <code>docker_graceful_timeout</code> reaches the module through <code>docker_common_options</code> and is written into each container's systemd unit (<code>stop -t 60</code>) <span class=\"ev ev-code\">CODE</span>."
    see: "6-custom-modules--container-lifecycle-via-kolla_container"
  - q: "You run <code>kolla-ansible reconfigure -e kolla_serial=1</code>. How many hosts does each play take at once?"
    options: ["One: <code>-e kolla_serial=1</code> sets the batch size", "All of them: the CLI adds <code>-e kolla_serial=0</code> after your options, and the last <code>-e</code> wins"]
    answer: 1
    explain: "<code>Reconfigure</code> sets <code>kolla_serial</code> to the constant 0, and the command's own extra vars are placed after the user's; ansible-core merges <code>-e</code> options in order, so the later value replaces yours <span class=\"ev ev-code\">CODE</span>."
    see: "2-from-cli-to-ansible-playbook"
  - q: "In 2026.1, which plays does <code>kolla-ansible reconfigure -t common</code> run?"
    options: ["The four plays that replace the old common role: logs, kolla_toolbox, cron and fluentd", "Only the <code>logs</code> and <code>kolla_toolbox</code> plays: <code>cron</code> and <code>fluentd</code> carry only their own tag"]
    answer: 1
    explain: "The <code>common</code> tag is on the <code>logs</code> and <code>kolla_toolbox</code> plays only; <code>cron</code> and <code>fluentd</code> need <code>-t cron</code> and <code>-t fluentd</code> <span class=\"ev ev-code\">CODE</span>."
    see: "51-the-common-role-and-the-common_run-guard"
---

# Repository architecture

This page explains *how the machine is built*: which entry points exist, how a CLI command becomes an
`ansible-playbook` run, how `site.yml` is laid out, what every service role has in common, and which custom modules
actually touch the hosts. The other pages build on the vocabulary defined here.

> [!NOTE]
> **Key answers**
>
> - **Since 2025.1: the CLI is a Python program.** `kolla-ansible` is a `cliff`
>   application whose sub-commands are classes in `kolla_ansible/cli/commands.py`, and `kolla_ansible/ansible.py`
>   builds the `ansible-playbook` command line. The action comes first: `kolla-ansible deploy -i <inventory>` [CODE]
>   ([§2](#2-from-cli-to-ansible-playbook)).
> - **`reconfigure` is `deploy`.** Of the 51 roles that have a `reconfigure.yml`, 49 only import `deploy.yml`, so
>   `reconfigure` re-runs Keystone registration, DB creation and the bootstrap (DB sync) container of most services
>   [CODE] ([§4.2](#42-reconfigure-is-deploy)).
> - **Since 2025.1: one shared step decides restarts.** The config step of almost every role no longer notifies a
>   handler. Every role's `check-containers.yml` imports `service-check-containers`, which compares each container
>   (image, parameters, `kolla_set_configs --check`, systemd unit) and notifies only the handlers of the containers
>   that differ. **Changed in 2026.1:** the comparison lists every difference in `comparison_failures`, and the
>   notify task prints the handlers it notifies [CODE] ([§4.3](#43-the-config--check--handler-pattern)).
> - **A config change is applied by a full stop/start, never a reload.** The handler recreates the container when the
>   image or parameters differ and otherwise restarts its systemd unit; the stop timeout is the 60 s of
>   `docker_graceful_timeout`, written into the unit [CODE]
>   ([§6](#6-custom-modules--container-lifecycle-via-kolla_container)).
> - **`deploy` and `reconfigure` pull an image only if it is absent locally.** A rebuilt image pushed under the same
>   tag takes an explicit `pull` [CODE] ([§6](#6-custom-modules--container-lifecycle-via-kolla_container)).
> - **Since 2025.1: `ANSIBLE_SERIAL` is gone.** `reconfigure` and `upgrade` add `-e kolla_serial=0` after the
>   user's `-e` options, and ansible-core keeps the last value, so these two commands always run each play on all its
>   hosts at once; `deploy` and the others pass no `kolla_serial`, so `-e kolla_serial=N` still batches them [CODE]
>   ([§2](#2-from-cli-to-ansible-playbook)).
> - **New in 2026.1: `common` is split into four plays.** `logs` and `kolla_toolbox` carry the tag `common`;
>   `cron` and `fluentd` carry only their own tag, so `-t common reconfigure` no longer touches them. The inventory
>   groups `kolla-logs` and `kolla-toolbox` are renamed `kolla_logs` and `kolla_toolbox`, and no precheck looks for
>   them [CODE] ([§5.1](#51-the-common-role-and-the-common_run-guard)).
> - **New in 2026.1: the `kolla_toolbox` module runs `ansible-runner` inside the toolbox container** and fails when
>   the container has no `ansible-runner`, which the 2025.1 image lacks. Every Keystone, MariaDB and RabbitMQ task
>   that goes through it needs the 2026.1 toolbox first [CODE]
>   ([§6](#6-custom-modules--container-lifecycle-via-kolla_container)).
> - **Host bootstrap lives outside the repository.** `bootstrap-servers` runs `openstack.kolla.baremetal` from
>   ansible-collection-kolla, which `kolla-ansible install-deps` installs from `requirements.yml`; the collection
>   installs Docker or Podman and, **since 2026.1**, writes `kolla.target` [CODE] ([§1](#1-top-level-layout)).

> Scope: the `22.2.0` tag of `openstack/kolla-ansible` (commit `a3badc9`), with ansible-collection-kolla at the
> `stable/2026.1` branch that `requirements.yml` pins (studied at commit `0662888`; the branch has no 2026.1 tag). Unprefixed
> paths are relative to the `ansible/` directory of the kolla-ansible checkout (`site.yml`, `roles/…`,
> `group_vars/…`, `library/…`, `module_utils/…`); paths that start with `kolla_ansible/`, `tools/`, `etc/` or `doc/`,
> and `setup.cfg`, `requirements.txt`, `requirements.yml` and `requirements-core.yml`, are at the root of the
> checkout. Paths prefixed `ansible-collection-kolla`, `kolla` or `ansible-core 2.20.12` point into the collection, the
> kolla image repository (`22.2.0`, commit `c4e2308`) or the Ansible source. The evidence labels **[CODE]** and
> **[NOT AVAILABLE]** are defined once, in [Evidence labels](../start/conventions.md#evidence-labels).

---

## 1. Top-level layout

| Path | What it is | Why it matters for Day 2 |
|---|---|---|
| `kolla_ansible/cmd/kolla_ansible.py`, `kolla_ansible/cli/commands.py`, `kolla_ansible/ansible.py` | **Since 2025.1.** The `kolla-ansible` console script (`setup.cfg:42-47`) is a `cliff` application (`kolla_ansible/cmd/kolla_ansible.py:15,21-29`). Each sub-command is a class in `commands.py`, registered under `kolla_ansible.cli` (`setup.cfg:49-75`); `ansible.py` builds and runs the `ansible-playbook` command (`kolla_ansible/ansible.py:232-304`). Unchanged in 2026.1 except `commands.py` ([§2](#2-from-cli-to-ansible-playbook)) | Decides which playbook runs and which extra vars are added ([§2](#2-from-cli-to-ansible-playbook)) |
| `requirements.txt` | Python requirements of the package, among them `ansible-core>=2.19,!=2.19.0,<2.21` (`requirements.txt:14`; 2025.1: `>=2.17,<2.19`) | The CLI does not check the installed version at run time (no version check in `kolla_ansible/`); `prechecks` does, and fails outside 2.19 to 2.20 (`roles/prechecks/vars/main.yml:4-5`, `roles/prechecks/tasks/package_checks.yml:22-32`). A 2025.1 control host on ansible-core 2.18 must change its Ansible before it runs 2026.1 |
| `requirements.yml` | Ansible Galaxy requirements: one collection, `https://opendev.org/openstack/ansible-collection-kolla`, `type: git`, `version: stable/2026.1` (`requirements.yml:2-5`) | Installed by `kolla-ansible install-deps` (`kolla_ansible/cli/commands.py:94-99`, `kolla_ansible/ansible.py:307-318`), which now retries `ansible-galaxy collection install --force` up to five times (`kolla_ansible/utils.py:96-127`). Without it `bootstrap-servers` cannot find its role. A branch, not a tag: what is installed is whatever the branch holds at install time |
| `requirements-core.yml` | Seven Galaxy collections with upper bounds: `ansible.netcommon`, `ansible.posix`, `ansible.utils`, `community.crypto`, `community.general`, `community.docker`, `containers.podman` (`requirements-core.yml:2-23`); **changed in 2026.1**, each upper bound is one major version higher (e.g. `community.docker` `<6` becomes `<7`) | `install-deps` always installs it, after `requirements.yml` (`kolla_ansible/ansible.py:315-318`) |
| ansible-collection-kolla (`openstack.kolla`, ansible-collection-kolla `galaxy.yml:2-3`) | Separate repository, roles only (no modules or plugins): `apparmor_libvirt`, `baremetal`, `docker`, `docker_sdk`, `etc_hosts`, `journal` (**new in 2026.1**), `kolla_user`, `packages`, `podman`, `podman_sdk` | Holds the host-bootstrap code. kolla-ansible references it in one place: `kolla-host.yml:13` (`role: openstack.kolla.baremetal`). `baremetal` imports `etc_hosts`, `journal`, `packages`, `openstack.kolla.{{ container_engine }}`, `kolla_user`, `openstack.kolla.{{ container_engine }}_sdk` and `apparmor_libvirt`, with `container_engine` defaulting to `kolla_container_engine` or `docker` (ansible-collection-kolla `roles/baremetal/tasks/main.yml:2-8`, `install.yml:30-36`, `post-install.yml:2-18`, `defaults/main.yml:37`). **New in 2026.1:** it also writes `/etc/systemd/system/kolla.target` (ansible-collection-kolla `roles/baremetal/tasks/post-install.yml:47-52`), which the 2025.1 `common` role did |
| `site.yml` | The main playbook (69 plays once `gather-facts.yml`, `mariadb.yml`, `rabbitmq.yml` and `nova.yml` are expanded: 49 + 2 + 5 + 3 + 10; 71 in 2025.1). **Changed in 2026.1:** every play and `import_playbook` has a `name` | Every `deploy`, `reconfigure`, `upgrade`, `pull`, `stop`, `prechecks`, `check`, `genconfig`, `validate-config`, `deploy-containers` run goes through it |
| `gather-facts.yml` | Imported first by `site.yml` (`site.yml:2-3`) and by `kolla-host.yml` (`kolla-host.yml:2-3`) | Fact gathering, including the special `--limit` path (see [Compute scaling](compute-scaling-and-performance.md)) |
| `mariadb.yml`, `rabbitmq.yml` | Imported by `site.yml:442-443` and `:521-522` | MariaDB in 5 plays, RabbitMQ in 3 plays; the restart plays use `serial: "33%"` (`mariadb.yml:25,44`; `rabbitmq.yml:37`) |
| `nova.yml` | Imported by `site.yml:682-683` | Nova is split into 10 plays (see [Nova deep dive](../components/nova-deep-dive.md)) |
| `kolla-host.yml` | `bootstrap-servers`: `gather-facts.yml`, then one play on `baremetal` with `serial: kolla_serial` applying `openstack.kolla.baremetal` (`kolla-host.yml:1-14`) | Installs the container engine and changes the host OS. Can restart or reload the Docker daemon (ansible-collection-kolla `roles/docker/handlers/main.yml:2-8`) |
| `destroy.yml`, `prune-images.yml`, `mariadb-backup.yml`, `mariadb-recovery.yml`, `post-deploy.yml`, `certificates.yml`, `octavia-certificates.yml`, `bifrost.yml`, `nova-libvirt-cleanup.yml`, `rabbitmq-reset-state.yml`, `rabbitmq-upgrade.yml`, `migrate-container-engine.yml` | Single-purpose playbooks. **Changed in 2026.1:** the two MariaDB playbooks are spelled with a hyphen, and `migrate-valkey.yml` is gone with its command. `rabbitmq-upgrade.yml` is still shipped, but no CLI command runs it (`setup.cfg:49-75`) | See [Operations](../operations/index.md) |
| `roles/` | 75 role directories, none with a `meta/` directory. 52 are applied by the plays of `site.yml`; 6 by their own playbooks (`bifrost`, `certificates`, `octavia-certificates`, `destroy`, `prune-images`, `container-engine-migration`); 16 are helper roles imported by the others. **Changed in 2026.1:** new `logs`, `kolla_toolbox`, `cron`, `fluentd` and `prometheus-node-exporters`; gone `influxdb`, `telegraf`, `redis`, `kuryr`, `zun` and `venus`. `roles/common/` is left with one template, `kolla-toolbox.json.j2`, that no task uses (no reference to it under `ansible/`) | [§4](#4-anatomy-of-a-service-role) and [§5](#5-shared-helper-roles) |
| `group_vars/all/*.yml` | **Changed in 2026.1:** the single `group_vars/all.yml` of 2025.1 is split into 52 files, 1,598 lines in all, one per topic (`common.yml`, `database.yml`, `nova.yml`, …; e.g. `kolla_container_engine: "docker"` at `group_vars/all/common.yml:221`), and most `"yes"`/`"no"` values are written `true`/`false`. A few `database_*` variables are defined both in `common.yml` and in `database.yml` with the same value (e.g. `group_vars/all/common.yml:369`, `group_vars/all/database.yml:11`) | Lowest-priority defaults. `globals.yml` overrides them |
| `inventory/{all-in-one,multinode}` | Example inventories that define 177 groups each | Group membership drives where every container runs ([§8](#8-inventory-model)) |
| `library/` | Custom modules: `kolla_container`, `kolla_toolbox`, `kolla_container_facts`. **Since 2025.1:** `kolla_container_volume_facts` is gone; its job and the old `get_container_env`/`get_container_state` actions moved to `kolla_container_facts`. **Changed in 2026.1:** `kolla_toolbox` is rewritten around `ansible-runner` | Main container interface: the service roles' container lifecycle goes through `kolla_container`. Many role tasks also run `{{ kolla_container_engine }} exec`/`inspect` directly ([§6](#6-custom-modules--container-lifecycle-via-kolla_container)) |
| `module_utils/` | `kolla_container_worker.py` (shared comparison logic), `kolla_docker_worker.py` (Docker SDK calls), `kolla_podman_worker.py` (Podman SDK calls), `kolla_systemd_worker.py` (one systemd unit per container) | Where `kolla_container` actually decides and acts ([§6](#6-custom-modules--container-lifecycle-via-kolla_container)) |
| `action_plugins/` | `merge_configs` (INI merge) and `merge_yaml` | How `/etc/kolla/config` overrides are merged ([§7](#7-configuration-generation-and-overrides)) |
| `filter_plugins/`, `kolla_ansible/*.py` | Jinja filters: `service_enabled_and_mapped_to_host`, `select_services_enabled_and_mapped_to_host`, `kolla_address`, `kolla_url`, `put_address_in_context`, `database_shards_info`, and, **new in 2026.1**, `bcrypt_hash` (`kolla_ansible/filters.py:130-149`) and the Nova cell filters of `kolla_ansible/nova_filters.py`; role-local filters in `roles/fluentd/filter_plugins/` (in `roles/common/` in 2025.1) and `roles/nova-cell/filter_plugins/` | Decide placement of a service on a host ([§4.4](#44-containers-and-placement)) |
| `etc/kolla/globals.yml`, `etc/kolla/passwords.yml` | Templates copied to `/etc/kolla/` by the operator | `globals.yml`, `passwords.yml` and every `.yml`, `.yaml` or `.json` file in `/etc/kolla/globals.d/` are passed as **extra-vars** ([§2.1](#21-variable-precedence-that-matters)) |
| `tools/cleanup-*`, `tools/kolla-libvirt-guests-{docker,podman}.service`, `tools/virt-guest-shutdown.target` | Host utilities | `cleanup-host` deletes network namespaces and links (`tools/cleanup-host:5-22`; see [Risk register](../risk/risk-register.md)) |
| `doc/source/` | Documentation (`user/ansible-tuning.rst`, `reference/deployment-and-bootstrapping/bootstrap-servers.rst`, …) | Used only to cross-check, never as the source of truth |

No `ansible.cfg` is shipped for operators [CODE: the only `ansible.cfg` mentions in the kolla-ansible tree are in
`doc/source/user/ansible-tuning.rst`, `tests/run.yml` and `contrib/dev/vagrant/bootstrap.sh`]. Forks, pipelining,
fact caching and SSH settings come from whatever `ansible.cfg` or environment the operator provides; since
2025.1 the CLI has no `--forks` option (`kolla_ansible/ansible.py:30-124`), so forks can only be set
that way.

---

## 2. From CLI to `ansible-playbook`

`run_playbooks` (`kolla_ansible/ansible.py:285-304`) validates the paths, then `build_args`
(`kolla_ansible/ansible.py:232-282`) builds one argument list, in this order:

```python
args += ["-" + "v" * verbose_level]            # if any
args += ["--list-tasks"]                       # with -lt / --list-tasks
args += ["--inventory", inventory]             # for each -i, or <configdir>/ansible/inventory/all-in-one
args += ["-e", "@<configdir>/globals.yml"]
args += ["-e", "@<configdir>/passwords.yml"]
args += ["--vault-id", ...], ["--vault-password-file", ...], ["--ask-vault-password"]
args += ["-e", "@<configdir>/globals.d/<file>"]    # .yml/.yaml/.json, sorted by name
args += ["-e", <each user -e>]
args += ["-e", "<name>=<value>"]               # the command's own extra vars (kolla_action, kolla_serial, ...)
args += ["-e", "CONFIG_DIR=<configdir>"]
args += ["--become"], ["--check"], ["--diff"], ["--limit", ...], ["--skip-tags", ...], ["--tags", ...]
args += [" ".join(playbooks)]
```

`<configdir>` is `--configdir`, or `$KOLLA_CONFIG_PATH`, or `/etc/kolla` (`kolla_ansible/ansible.py:23-25,
:127-136`). The command is run with `subprocess.run(..., check=True)`, and a failure exits with the playbook's return
code (`kolla_ansible/utils.py:174-191`, `kolla_ansible/ansible.py:297-304`).

| Command | Playbook | Extra vars added | `kolla_serial` passed? | Evidence |
|---|---|---|---|---|
| `prechecks` | `site.yml` | `kolla_action=precheck`; **new in 2026.1**, `kolla_test_images=yes` with `--use-test-images` | no | `kolla_ansible/cli/commands.py:102-125` |
| `check` | `site.yml` | `kolla_action=check` | no | `:526-537` |
| `bootstrap-servers` | `kolla-host.yml` | `kolla_action=bootstrap-servers`, `ansible_python_interpreter=auto_silent` (dropped when the user passes their own `-e ansible_python_interpreter=…`, `:67-77`) | no (the playbook has its own `serial: kolla_serial`) | `:173-185` |
| `deploy` | `site.yml` | `kolla_action=deploy` | **no** | `:250-261` |
| `deploy-containers` | `site.yml` | `kolla_action=deploy-containers` | no | `:264-275` |
| `pull` | `site.yml` | `kolla_action=pull` | no | `:188-199` |
| `upgrade` | `site.yml` | `kolla_action=upgrade`, `kolla_serial=0` | **yes, always 0** | `:292-304` |
| `reconfigure` | `site.yml` | `kolla_action=reconfigure`, `kolla_serial=0` | **yes, always 0** | `:143-155` |
| `genconfig` | `site.yml` | `kolla_action=config` | no | `:128-140` |
| `validate-config` | `site.yml` | `kolla_action=config_validate` | no | `:158-170` |
| `stop` | `site.yml` | `kolla_action=stop`, `kolla_action_stop_ignore_missing=yes\|no` (needs `--yes-i-really-really-mean-it`; `--ignore-missing` is new) | no | `:307-337` |
| `destroy` | `destroy.yml` | `kolla_action=destroy`, `destroy_include_dev`, `destroy_include_images` (needs `--yes-i-really-really-mean-it`) | no | `:340-381` |
| `mariadb-recovery` | `mariadb-recovery.yml` (**renamed in 2026.1**) | `kolla_action=deploy` | no | `kolla_ansible/cli/commands.py:498-509`; name at `setup.cfg:72` |
| `mariadb-backup` | `mariadb-backup.yml` (**renamed in 2026.1**) | `kolla_action=backup`, `mariadb_backup_type=full\|incremental` (`--full` is the default) | no | `kolla_ansible/cli/commands.py:465-495`; name at `setup.cfg:71` |
| `post-deploy` | `post-deploy.yml` | `kolla_action=post-deploy` (**new in 2026.1**) | no | `kolla_ansible/cli/commands.py:278-289` |
| `prune-images` | `prune-images.yml` | `kolla_action=prune-images` (**new in 2026.1**; needs `--yes-i-really-really-mean-it`) | no | `kolla_ansible/cli/commands.py:384-406` |
| `install-deps` | – | runs `ansible-galaxy collection install` for `requirements.yml` and `requirements-core.yml`, then exits | – | `kolla_ansible/cli/commands.py:94-99`; `kolla_ansible/ansible.py:307-318` |

The 2026.1 CLI also has `gather-facts`, `certificates`, `octavia-certificates` (`--check-expiry <days>` adds
`octavia_certs_check_expiry=yes` and `octavia_certs_expiry_limit`), `deploy-bifrost`, `deploy-servers`,
`upgrade-bifrost`, `rabbitmq-reset-state`, `nova-libvirt-cleanup` and `migrate-container-engine`
(`kolla_ansible/cli/commands.py:80-91, :202-247, :409-462, :512-523, :540-553`), none of which passes `kolla_serial`.
**Changed in 2026.1:** `migrate-valkey` is gone, and every command except `install-deps` now passes a `kolla_action`
of its own: `gather-facts`, `certificates`, `octavia-certificates`, `post-deploy`, `prune-images`,
`rabbitmq-reset-state`, `nova-libvirt-cleanup` and `migrate-container-engine` did not in 2025.1
(`kolla_ansible/cli/commands.py:87,209,232,285,402,458,519,549`). As the command's extra vars come after the user's
`-e`, an `-e kolla_action=…` no longer changes what these commands run [CODE]. `rabbitmq-upgrade` is not a command
(`setup.cfg:49-75`).

Consequences [CODE]:

- **The action comes first.** `kolla-ansible` is a `cliff` application, so the sub-command name is the first word and
  its options follow it (`kolla-ansible deploy -i multinode`); the options are declared per command
  (`kolla_ansible/cli/commands.py:39-54`, `kolla_ansible/ansible.py:30-141`).
- **`ANSIBLE_SERIAL` is gone; `upgrade` and `reconfigure` always pass `kolla_serial=0`.** `ANSIBLE_SERIAL` is now a
  constant of the module, not an environment variable (`kolla_ansible/cli/commands.py:20-22`), and `Reconfigure` and
  `Upgrade` add `kolla_serial` with that value (`:151,300`). The command's extra vars come after the user's `-e`
  options (`kolla_ansible/ansible.py:261-266`), and ansible-core merges the `-e` options in the order given, a later
  value replacing an earlier one (ansible-core 2.20.12 `lib/ansible/utils/vars.py:78-89,184-206`). So
  `kolla-ansible reconfigure -e kolla_serial=1` still runs with `kolla_serial=0`, which means *all hosts of a play in
  one batch*: ansible-core turns a serial value of 0 or less into a single batch of every host (ansible-core 2.20.12
  `lib/ansible/executor/playbook_executor.py:281-288`). How a real run behaves is checked in no lab [NOT AVAILABLE].
- **Other commands take a user `kolla_serial`.** `deploy` and the rest pass no `kolla_serial`, so a user
  `-e kolla_serial=N` reaches the plays; without it they fall back to `kolla_serial|default("0")`.
- **`--tags`, `--skip-tags`, `--limit`, `--check`, `--diff` and `--become` pass straight through**
  (`kolla_ansible/ansible.py:269-280`). There is no `--forks` option and no `EXTRA_OPTS` environment variable; the
  only other Ansible option is `-lt`/`--list-tasks` (`:88-94,240-241`). There is no way to pass `--list-tags` or
  `--list-hosts` through the CLI.
- **`-i` can be given several times; without it the CLI uses `<configdir>/ansible/inventory/all-in-one`**
  (`kolla_ansible/ansible.py:144-152,242-244`), and exits if that path is neither a readable directory nor a
  readable file (`:167-180`).
- **`-p`/`--playbook` replaces the playbook of any command** (`kolla_ansible/cli/commands.py:30-36`). Several `-p`
  are joined with spaces into a single argument (`kolla_ansible/ansible.py:281`), which `ansible-playbook` receives as
  one path; whether that can work is [NOT AVAILABLE].
- **`/etc/kolla/globals.d/*` are extra-vars too**, loaded *after* `passwords.yml` and the vault options and
  before the user's `-e` (`kolla_ansible/ansible.py:209-229,257-260`).
- **`--passwords` is checked but not used.** `_validate_args` looks for the file named by `--passwords` and only logs
  an error when it is missing (`kolla_ansible/ansible.py:191-199`); `build_args` always passes
  `<configdir>/passwords.yml` (`:248-250`). A missing `globals.yml` is also only logged (`:201-206`).
- **Output is shown by default.** Cliff's default verbosity maps to no `-v`; each extra `-v` given to `kolla-ansible`
  adds one to Ansible, and `-q` sends the playbook's output to `/dev/null`
  (`kolla_ansible/cli/commands.py:56-65`, `kolla_ansible/utils.py:186-189`).
- **Vault options pass through as such.** They are `--vault-id`, `--vault-password-file` and
  `-J`/`--ask-vault-password` (`kolla_ansible/ansible.py:102-124, :251-256`).

### 2.1 Variable precedence that matters

`globals.yml`, `passwords.yml` and the `globals.d/` files are passed with `-e @file`. That is **extra-vars, the
highest precedence in Ansible**: ansible-core merges role defaults first, group vars and host vars later, and
extra-vars last (ansible-core 2.20.12 `lib/ansible/vars/manager.py:203-223,269-287,408-409`). Consequences
[CODE]:

- A value in `globals.yml` cannot be overridden per host or per group in the inventory. Per-host variation
  must come from variables that are *not* set in `globals.yml`. Inventory `host_vars` override role defaults and
  `group_vars/all/*.yml`, but not extra-vars.
- Anything placed in `globals.yml` (or `globals.d/`) applies to **every play and every host**. This is why "global"
  switches such as `enable_barbican`, `openstack_tag`, `nova_compute_virt_type` or `kolla_container_engine` have
  fleet-wide effects (see [Operations](../operations/index.md)).
- Among extra-vars, the later file wins: a `globals.d/` file overrides `globals.yml` and `passwords.yml`, and a
  user `-e` overrides all three (order above; ansible-core 2.20.12 `lib/ansible/utils/vars.py:184-206`).
- The same holds for the collection: `openstack.kolla.baremetal` and the roles it imports read the variables of the
  run, so a Docker, Podman or host setting placed in `globals.yml` overrides the collection's role defaults.

---

## 3. Anatomy of `site.yml`

```mermaid
flowchart TB
  subgraph pre["Always-run plays (tag: always)"]
    GF1["gather-facts.yml play 1<br/>setup on all hosts<br/>(skipped if facts cached)"] --> GF2["gather-facts.yml play 2<br/>delegated setup when --limit is used"]
    GF2 --> GB["Group hosts based on configuration<br/>group_by: kolla_action_*,<br/>enable_&lt;svc&gt;_True/False"]
  end
  GB --> PRE["Apply role prechecks<br/>(hosts: kolla_action_precheck)"]
  PRE --> COM["logs → kolla_toolbox (tag: common) → cron → fluentd"]
  COM --> INFRA["loadbalancer (+35 loadbalancer includes, then one check-containers) → opensearch → letsencrypt<br/>→ collectd → valkey → mariadb.yml (5 plays) → memcached → prometheus → prometheus-node-exporters<br/>→ iscsi → multipathd → rabbitmq.yml (3 plays) → etcd"]
  INFRA --> CP1["keystone → ceph-rgw → glance → ironic → cinder → placement"]
  CP1 --> OVS["openvswitch | ovs-dpdk → ovn-controller → ovn-db"]
  OVS --> NOVA["nova.yml (10 plays)"]
  NOVA --> NET["neutron → hacluster"]
  NET --> CP2["heat → horizon → magnum → mistral → manila → gnocchi → ceilometer → aodh → barbican<br/>→ cyborg → designate → trove → watcher → grafana → cloudkitty → tacker → octavia<br/>→ blazar → masakari → skyline"]
```

Facts about the structure [CODE, `site.yml`]:

1. **One play per service, in a fixed order.** There is no dependency resolver. The deployment order *is* the order of
   plays in `site.yml` (see [Execution flow](deployment-execution-flow.md)). As since 2025.1, the
   `openvswitch`, `ovs-dpdk`, `ovn-controller` and `ovn-db` plays run *before* `nova.yml` (`site.yml:626-680`,
   import at `:682-683`), and `neutron` follows `nova.yml` (`site.yml:685-706`). **Changed in 2026.1:** four plays
   replace `common` (`site.yml:84-140`, [§5.1](#51-the-common-role-and-the-common_run-guard)); `opensearch` now runs
   right after the loadbalancer play (`site.yml:388-399`), where 2025.1 ran it after `keystone`; a
   `prometheus-node-exporters` play follows `prometheus` (`site.yml:480-492`); and the `influxdb`, `telegraf`, `redis`,
   `kuryr`, `zun` and `venus` plays are gone with their roles.

   The loadbalancer play (`site.yml:142-386`) runs *before* the services it fronts and configures all of their
   frontends in one place through 35 `include_role … tasks_from: loadbalancer` (38 in 2025.1), run only when
   `enable_haproxy` is true and for `deploy`, `reconfigure`, `upgrade` and `config` (`site.yml:159-168`). The block
   ends with one `include_role` of `loadbalancer`'s `check-containers` (skipped for `config`), whose comment says it
   "will notify handlers if any changes to the configuration have been made" (`site.yml:380-386`).
2. **The "group by configuration" optimisation.** The play at `site.yml:8-71` puts every host into groups such as
   `enable_nova_True`. Every service play then intersects its host list with `&enable_<svc>_True`, for example
   `hosts: [compute, …, '&enable_neutron_True']` (`site.yml:685-697`). If a service is disabled, the play matches no
   host and Ansible skips it entirely, which avoids evaluating hundreds of `when:` clauses per host. The NOTE at
   `site.yml:5-7` says this exists because "in large environments, even tasks that are skipped can take a significant
   amount of time".
3. **Serial, failure threshold and tags differ between plays.** Almost every play has
   `serial: '{{ kolla_serial|default("0") }}'`.
   - **Exceptions:** the setup plays `Group hosts based on configuration` and `Apply role prechecks`
     (`site.yml:8-82`) have no `serial` key, and neither has the `etcd` play (`site.yml:524-534`). Outside `upgrade`
     (and `config`), etcd's handlers restart the non-leaders in four index-modulo-4 waves, then the leader
     (`roles/etcd/handlers/main.yml:38-62`); on `upgrade` a handler loops over the `etcd` group for the non-leaders
     without using the loop item, so each non-leader includes the restart tasks once per etcd member (`:27-36`);
     whether the members really restart one after another depends on how ansible-core orders those includes across
     hosts, which is [NOT AVAILABLE]. MariaDB and RabbitMQ are not single plays: their *apply* and
     *post-configuration* plays have no `serial` key (all members in one batch), while their *restart* plays use a
     fixed `serial: "33%"` that `kolla_serial` does not change (`mariadb.yml:19-55`, `rabbitmq.yml:31-51`). The
     handlers only sort hosts into the `mariadb_restart`/`rabbitmq_restart` groups; the restart itself happens in
     those plays
     ([fact sheet B §1–2](../reference/factsheets/b-mariadb-rabbitmq-keystone.md#1-mariadb-ansiblerolesmariadb);
     [Tags](../risk/tags.md)).
   - **Bug: `cyborg` (`site.yml:865`)** uses `serial|default("0")`, not `kolla_serial`, so `-e kolla_serial=N` has no
     effect on cyborg. Still present in 22.2.0.
   - **`max_fail_percentage` on every play.** Every play of `site.yml` (and those of `mariadb.yml`, `rabbitmq.yml`,
     `nova.yml` and `kolla-host.yml`) sets `max_fail_percentage` to
     `<name>_max_fail_percentage | default(kolla_max_fail_percentage) | default(100)` (e.g. `site.yml:11-14,88-91`;
     `kolla-host.yml:9-12`). Neither variable is defined under `ansible/` (`kolla_max_fail_percentage` is only a
     commented example, `etc/kolla/globals.yml:32`), so the value is 100. ansible-core stops a batch only when the
     share of failed hosts is *greater than* the percentage (ansible-core 2.20.12
     `lib/ansible/plugins/strategy/linear.py:336-350`), so by default no play is cut short by failures of other
     hosts. This matters for the `check` command, which fails a host when one of its containers is missing or
     stopped ([§5](#5-shared-helper-roles)). The `kolla_toolbox` play keeps the name `common_max_fail_percentage`
     (`site.yml:103-106`).
   - **Tag placement varies:**
     - Most plays tag the *role*, e.g. `roles: - { role: valkey, tags: valkey }` (`site.yml:438`).
     - The `logs`, `kolla_toolbox`, `cron`, `fluentd` and loadbalancer plays, the `mariadb.yml` and `rabbitmq.yml`
       plays and all `nova.yml` plays put tags at *play* level (`site.yml:92-94,108-110,122-123,136-137,152-155`;
       `mariadb.yml:12-13`; `nova.yml:34-38`).
     - `memcached` has two tags, `[memcache, memcached]` (`site.yml:456`); `ovn-controller` and `ovn-db` share
       `ovn` (`site.yml:663, :678`).
     - The `prechecks` play has no tag at all (`site.yml:73-82`).
4. **The four roles that replace `common` are plays, not dependencies.** No role has a `meta/` directory, so nothing
   pulls them in. **Changed in 2026.1:** they run in four plays of their own, `logs` on `kolla_logs`, `kolla_toolbox`
   on `kolla_toolbox`, `cron` on `cron` and `fluentd` on `fluentd` (`site.yml:84-140`); the four groups are children of
   `common` = control, network, compute, storage, monitoring in the example inventories (`inventory/multinode:49-54,
   :187-197`) ([§5.1](#51-the-common-role-and-the-common_run-guard)).

The complete table of plays (hosts, tags, serial) is generated from the source in [Generated inventory
§1](../reference/generated-inventory.md#1-plays-executed-by-siteyml-in-order).

---

## 4. Anatomy of a service role

Every service role follows the same skeleton. `glance` is a typical example (`nova` keeps its bootstrap in separate
`nova.yml` plays, so its `deploy.yml` has no bootstrap step, `roles/nova/tasks/deploy.yml:1-12`):

```text
roles/<svc>/
  defaults/main.yml      <svc>_services dict (containers), images, volumes, healthchecks, ks users/endpoints, ports
  vars/main.yml          project_name (and, for nova-cell, kolla_role_name)
  handlers/main.yml      "Restart <service-key> container" handlers (kolla_container recreate_or_restart_container)
  tasks/main.yml         - include_tasks: "{{ kolla_action }}.yml"          <-- dynamic dispatch
  tasks/deploy.yml       register.yml → config.yml → check-containers.yml → bootstrap.yml → flush_handlers
  tasks/reconfigure.yml  - import_tasks: deploy.yml                          <-- reconfigure == deploy
  tasks/upgrade.yml      service-specific (stop/rolling, DB migrations, check-containers, flush)
  tasks/deploy-containers.yml  - import_tasks: check-containers.yml
  tasks/check-containers.yml   import_role: service-check-containers     <-- shared step (since 2025.1)
  tasks/check.yml        import_role: service-check (kolla_action=check, `kolla-ansible check`)
  tasks/pull.yml         import_role: service-images-pull
  tasks/stop.yml         import_role: service-stop
  tasks/precheck.yml     import_role: service-precheck + port and container checks
  tasks/config.yml       (also run alone for kolla_action=config, i.e. `genconfig`); notifies no handler
  tasks/config_validate.yml  import_role: service-config-validate (kolla_action=config_validate, `validate-config`)
  tasks/copy-certs.yml   import_role: service-cert-copy (from config.yml, when CA copy or backend TLS is enabled)
  tasks/loadbalancer.yml import_role: loadbalancer-config (tags: always)  <-- called from the loadbalancer play
  templates/             <service>.json.j2 (kolla_set_configs manifest), <svc>.conf.j2, …
```

There is no `meta/main.yml`: no role in `roles/` has a `meta/` directory [CODE]. Evidence for glance:
`roles/glance/tasks/main.yml:2-3`, `deploy.yml:2-20`, `reconfigure.yml:2-3`, `check-containers.yml:2-4`, `check.yml`,
`pull.yml:2-4`, `deploy-containers.yml:2-3`, `precheck.yml:2-16`, `config.yml:36-37`, `loadbalancer.yml:2-7`,
`handlers/main.yml:2-16`; for nova: `roles/nova/tasks/deploy.yml`, `config_validate.yml`, `vars/main.yml`.

### 4.1 `kolla_action` dispatch

`tasks/main.yml` is a **dynamic** `include_tasks: "{{ kolla_action }}.yml"`. Two consequences follow [CODE]:

- **`--list-tasks` is blind to role internals.** It shows only the `include_tasks` placeholder of every role: the
  listing walks the statically compiled play (`play.compile()`) and does not load dynamically included files
  (ansible-core 2.20.12 `lib/ansible/cli/playbook.py:189-215`); dynamic includes are loaded at run time
  (`lib/ansible/plugins/strategy/linear.py:249-252`). You cannot use `--list-tasks` (now `kolla-ansible <action>
  -lt`, whose own help says it "has no affect on kolla-ansible", `kolla_ansible/ansible.py:88-94`) to see what a tag
  will do in Kolla-Ansible.
- **Tags reach the role's tasks only through inheritance.** The included tasks inherit the *role and play* tags (e.g.
  `nova`), not tags written on the `include_tasks` statement itself (see [Tags
  §2](../risk/tags.md#2-ansible-29-semantics-that-kolla-relies-on)). An include is not statically loaded, so the block
  of included tasks skips the include's tags and inherits those of the role, its dependency chain and the play
  (ansible-core 2.20.12 `lib/ansible/playbook/task_include.py:48`, `lib/ansible/playbook/block.py:249-300`).

### 4.2 `reconfigure` is `deploy`

Of the 51 roles that have a `reconfigure.yml` (54 in 2025.1), 49 contain only an `import_tasks: deploy.yml`, now
under a task name (e.g. `roles/valkey/tasks/reconfigure.yml:2-3`). `skyline` uses `include_tasks` instead
(`roles/skyline/tasks/reconfigure.yml:2-3`). Only `bifrost` has its own reconfigure logic.

The bifrost copy still cannot work and no `kolla-ansible` command runs it: it uses a group and a container named
`bifrost-deploy` (`roles/bifrost/tasks/reconfigure.yml:2-25`), but the container is `bifrost_deploy`
(`roles/bifrost/tasks/start.yml:8`), the example inventory has a `bifrost` group but no `bifrost-deploy` group
(`inventory/multinode:160`), `roles/bifrost/templates/` holds no `config.json` template, and the CLI sends
`reconfigure` to `site.yml`, which has no bifrost play (`kolla_ansible/cli/commands.py:143-155`).

See the generated column "reconf→deploy" in [Generated inventory
§3](../reference/generated-inventory.md#3-role-task-structure-handlers-and-helper-role-usage). So `reconfigure` re-runs
Keystone registration, DB creation and the **bootstrap (DB sync) container** of most services, exactly like `deploy`
[CODE] (e.g. `roles/glance/tasks/reconfigure.yml:2-3`, `roles/glance/tasks/deploy.yml:2-20`). The only built-in
differences between `deploy` and `reconfigure` are:

- **`kolla_serial`** is forced to 0 for `reconfigure` ([§2](#2-from-cli-to-ansible-playbook)).
- **No `when: kolla_action == ...` condition separates them.** Every condition under `ansible/` that names `deploy`
  or `reconfigure` names both (`nova.yml:55,91,173`; `mariadb.yml:90`; `rabbitmq.yml:69`; `site.yml:162-163`).
  Neutron's DB-sync container (`bootstrap_neutron`) is imported without any condition
  (`roles/neutron/tasks/bootstrap.yml:40-41`), so it runs on every `deploy` and `reconfigure`;
  `neutron_enable_rolling_upgrade` (`roles/neutron/defaults/main.yml:808`) is read only by
  `roles/neutron/tasks/upgrade.yml:24,28`. Nova's bootstrap plays run on both `deploy` and `reconfigure`
  (`nova.yml:49-55,85-91`).

### 4.3 The config → check → handler pattern

This is the heart of Day-2 behaviour. Since 2025.1 the config step writes files, and one shared step decides which
containers to restart; 2026.1 keeps that design and makes the step say why.

```mermaid
sequenceDiagram
  autonumber
  participant DH as Deploy host (ansible-playbook)
  participant H as Target host
  participant C as Container
  DH->>DH: render template / merge_configs locally (Jinja + INI merge)
  DH->>H: copy module: compare checksum of /etc/kolla/<svc>/<file>, write it if it differs (no notify)
  DH->>H: service-check-containers: kolla_container compare_container, one item per enabled container
  H->>C: engine inspect (image id/tag, volumes, volumes_from, env, privileged, pid/ipc/cgroupns, caps, dimensions, labels, command, healthcheck, state)
  H->>C: exec kolla_set_configs --check (files, running command, defaults state)
  H->>H: compare /etc/systemd/system/kolla-<name>-container.service with the unit it would write
  H-->>DH: changed, with comparison_failures: one entry per difference (name, current, desired)
  DH-->>DH: "Notify handlers" task: print "Notifying handlers: ...", notify "Restart <service> container" for each changed item
  Note over DH,H: meta: flush_handlers (end of deploy.yml) or end of play
  DH->>H: handler: kolla_container recreate_or_restart_container
  alt image or container params differ
    H->>C: pull image if absent → systemd stop (stop -t 60) → rm → create volumes, container + unit → systemd start  (RECREATE)
  else only config changed (COPY_ALWAYS)
    H->>C: rewrite unit if needed → systemd RestartUnit (stop -t 60, start)  (RESTART)
  end
```

- **Files are rendered on the deploy host and copied.** The `template` and `merge_configs` steps render on the deploy
  host, then the `copy` logic compares checksums on the target (`action_plugins/merge_configs.py:182-237`). So
  *every* config task costs one SSH round trip per host per item, even when nothing changes (see [Compute
  scaling](compute-scaling-and-performance.md)).
- **Since 2025.1: the config step does not notify.** **Changed in 2026.1:** three config tasks still notify a restart
  handler: the Cinder Huawei XML files (`roles/cinder/tasks/external_huawei.yml:2-11`), as in 2025.1, and, new,
  `neutron_ovn_vpn_agent.ini` (`roles/neutron/tasks/config.yml:297-310`) and the `config.json` of the Prometheus node
  exporter and cAdvisor (`roles/prometheus-node-exporters/tasks/config.yml:20-31`); the Placement WSGI case of 2025.1
  is gone with the Apache provider. The class `writes-config` of
  [Conventions](../start/conventions.md#operation-impact-classes) lists what that means for `genconfig`. Outside the
  config step, a few tasks still notify (for example `roles/openvswitch/tasks/post-config.yml:2-23`, run by
  `deploy` and `upgrade`).
- **One shared step compares every container.** Every role's `check-containers.yml` (49 roles) imports
  `service-check-containers`, which runs `compare_container` once per enabled container mapped to the host, built
  from the `<role>_services` dict (`roles/service-check-containers/tasks/main.yml:4-29`). A separate debug task then
  notifies `Restart <key> container` for **only the items reported changed**
  (`roles/service-check-containers/tasks/main.yml:34-42`); **new in 2026.1**, that task prints "Notifying handlers:
  …" with the handler names, or "Nothing changed - not notifying handlers" (`:37-38`). Services marked `iterate` go
  through `iterated.yml` (`:44-52`): the `ovn-db` role, and, **new in 2026.1**, `nova-compute-ironic` when
  `nova_multi_compute_ironic_config` is set (`roles/nova-cell/defaults/main.yml:75`). `compare_container`
  (`module_utils/kolla_container_worker.py:61-85`) reports a change when any of the following holds; **changed in
  2026.1**, it runs every test instead of stopping at the first one, and returns the differences in
  `comparison_failures`, each with a `name` (`container_missing`, `image`, `config`, `systemd_unit`, …), the
  `current` value and the `desired` one (`module_utils/kolla_container_worker.py:61-85,103-129`); for `config`, the
  `current` value is the output of `kolla_set_configs --check` (`module_utils/kolla_docker_worker.py:173-175`). Whether
  the run output shows `comparison_failures` without `-v` is [NOT AVAILABLE]:
  - the container is missing; or
  - its definition differs (`check_container_differs`, `module_utils/kolla_container_worker.py:87-129`: capabilities, security
    options, image ID or tag, ipc/pid/cgroupns mode, labels, privileged, tmpfs, volumes, `volumes_from`,
    environment, state, dimensions, command, healthcheck); or
  - **`kolla_set_configs --check`** inside the running container reports a difference. With Docker
    (`module_utils/kolla_docker_worker.py:147-186`) a container that cannot be exec'd into counts as changed
    (`:156-165`) and so does exit code 137 (`:177-182`); with Podman (`module_utils/kolla_podman_worker.py:513-551`)
    a container that is not `running` counts as changed (`:519-521`). Since 2025.1, `--check` also
    fails when the command the container runs differs from `config.json` and when a file of the defaults state is no
    longer listed in `config.json` (kolla `docker/base/set_configs.py:602-608,611-664,677-679`). The defaults
    state is never pruned, so that second test keeps failing, and restarting the container, until the container is
    recreated ([Findings F21](../reference/findings.md#f21)); or
  - the container's systemd unit file is missing or differs from the one the module would write
    (`module_utils/kolla_systemd_worker.py:155-168`), for example after `docker_graceful_timeout`,
    `docker_restart_policy` or `docker_client_timeout` changed, since all three are written into the unit
    (`kolla_systemd_worker.py:20-40,57-80`); a policy change between `unless-stopped` and `always` renders the
    same `Restart=always` and changes nothing (`:57-59`).

  So a config file changed by an earlier `genconfig`, or by hand, still restarts the container on the next
  `deploy`/`reconfigure`/`deploy-containers`, through `--check` [CODE].
- **No restarts by loop-notify.** Since 2025.1 the notify list holds the changed items only, so a change that
  concerns one container does not restart the other containers of the role on that host [CODE: the list is built
  from `container_check.results | select('changed')`, `roles/service-check-containers/tasks/main.yml:36`]. Whether that holds on a real run is [NOT AVAILABLE].
- **Restart and recreate are both full stop/start cycles.** A config change is applied only by stopping and starting
  the container; `kolla_container` has no reload action (`library/kolla_container.py:272-285`). The only signal
  Kolla-Ansible sends to a running containerised service is SIGHUP to `nova_scheduler` (cell-cache refresh), through
  `kill -HUP` on the PID read with `{{ kolla_container_engine }} inspect`. It is sent only on a `deploy`/`reconfigure`
  that runs the `nova`, `nova-api` or `nova-refresh-scheduler-cell-cache` tag (or no tag) and whose `--limit`, if any,
  includes the `nova-scheduler` hosts (`roles/nova/tasks/refresh_scheduler_cell_cache.yml:11-13`,
  `nova.yml:152-173`). It loads no new config files. (Outside containers, the `Reload libvirtd` handler reloads a
  *host* libvirtd when the external-Ceph tasks change its secrets and `enable_nova_libvirt_container` is false,
  `roles/nova-cell/handlers/main.yml:136-142`, `roles/nova-cell/tasks/external_ceph.yml:185,210,146-150`.)
  The handler calls `recreate_or_restart_container` (`module_utils/kolla_docker_worker.py:357-379`; Podman
  `kolla_podman_worker.py:608-625`):
  - **recreate** when the image or parameters differ (or `COPY_ONCE`): pull the image if absent, stop, remove, start;
  - otherwise **restart**: rewrite the unit if needed and ask systemd to restart it (`restart_container`,
    `kolla_docker_worker.py:455-475`, `kolla_podman_worker.py:703-718`; `kolla_systemd_worker.py:107-114`).

  The stop timeout is **`docker_graceful_timeout`, 60 s by default**
  ([§6](#6-custom-modules--container-lifecycle-via-kolla_container)).
- **Handlers run in definition order, on every notified host of the batch at once.** Unless `kolla_serial` is set,
  "Restart nova-compute container" restarts nova_compute on all notified computes in the same step [CODE: ansible-core
  2.20.12 `lib/ansible/executor/play_iterator.py:215` copies the play's handlers in definition order and `:427-446`
  walks them per host; the linear strategy runs tasks, and the handlers inserted at `flush_handlers`, in lockstep
  across the hosts of the batch, `lib/ansible/plugins/strategy/linear.py:51-95`]. Since `reconfigure` and `upgrade`
  force `kolla_serial=0` ([§2](#2-from-cli-to-ansible-playbook)), only a `deploy` (or another command that passes no
  `kolla_serial`) can batch these restarts.

### 4.4 Containers and placement

Each role's `defaults/main.yml` defines a `<role>_services` dict with an entry per container. The fields are
`container_name`, `group` *or* `host_in_groups`, `enabled`, `image`, `volumes`, `dimensions`, `privileged`,
`pid_mode`/`ipc_mode`/`cgroupns_mode`, `healthcheck` and `haproxy`, plus `iterate`/`iterate_var` for the services
started once per item. The filter `service_enabled_and_mapped_to_host` (`kolla_ansible/filters.py:106-115`, with
`service_mapped_to_host` at `:78-103`) decides placement:

- `host_in_groups` (a per-host boolean expression) wins over `group` (`kolla_ansible/filters.py:91-93`).
- `group: all` means every host (`kolla_ansible/filters.py:95-97`).

`select_services_enabled_and_mapped_to_host` (`kolla_ansible/filters.py:117-127`) applies the same test to a whole dict; the helper
roles `service-check-containers`, `service-images-pull`, `service-stop`, `service-config-validate` and others loop
over its result (e.g. `roles/service-check-containers/tasks/main.yml:27`,
`roles/service-images-pull/tasks/main.yml:14`, `roles/service-stop/tasks/main.yml:14`).

The 2026.1 roles define 154 containers (161 in 2025.1: the containers of the removed services are gone, and
`neutron_rpc_server`, `neutron_periodic_worker`, `neutron_ovn_maintenance_worker` and `neutron_ovn_vpn_agent` are
among the new ones). They are listed in [Generated inventory
§2](../reference/generated-inventory.md#2-containers-defined-by-each-role-role_services-in-defaultsmainyml).

---

## 5. Shared helper roles

| Role | Used by | What it does | Scope |
|---|---|---|---|
| `logs`, `kolla_toolbox`, `cron`, `fluentd` | **New in 2026.1**, they replace the 2025.1 `common` role; each runs in its own play (`site.yml:84-140`); no role depends on them | `logs` creates the `kolla_logs` volume and the `/var/log/kolla` link, on `deploy` and `reconfigure` only (`roles/logs/tasks/main.yml:2-17`). The other three deploy the `kolla_toolbox`, `cron` and `fluentd` containers on the hosts of their groups (children of `common`: every host of the example inventory); `cron` renders `logrotate.conf` and `fluentd` renders `fluentd.conf`. `kolla.target`, which the 2025.1 `common` role installed, is now written by the collection ([§1](#1-top-level-layout)) | Once per host per run that executes the play ([§5.1](#51-the-common-role-and-the-common_run-guard)) |
| `service-check-containers` | The `check-containers.yml` of 49 roles (e.g. `roles/glance/tasks/check-containers.yml:2-4`) | `compare_container` for every enabled container mapped to the host, then notifies the restart handlers of the changed ones only and, **new in 2026.1**, prints their names (`roles/service-check-containers/tasks/main.yml:4-52`) | per host × per container ([§4.3](#43-the-config--check--handler-pattern)) |
| `service-check` | The `check.yml` of 48 roles (e.g. `roles/keystone/tasks/check.yml`); the `check.yml` of `prometheus-node-exporters` is empty, so `check` does not look at the node exporter and cAdvisor | `kolla-ansible check`: reads the containers with `kolla_container_facts` and fails the host when one is missing or not running (`roles/service-check/tasks/main.yml:2-25`). **Changed in 2026.1:** its unhealthy test reads `value.Status`, which the facts do not carry, so 22.2.0 never reports an unhealthy container (`roles/service-check/tasks/main.yml:26-40`; fixed after 22.2.0) | per host |
| `service-ks-register` | 27 roles | Creates the Keystone service, endpoints, project, user, role and grants through `kolla_toolbox` | `run_once`: once per play, or once per batch when `kolla_serial` is set (`roles/service-ks-register/tasks/main.yml:4-10`) |
| `service-rabbitmq` | nova-cell only (`roles/nova-cell/tasks/rabbitmq.yml:3-31`, imported from `bootstrap.yml:39-40`) | Creates RabbitMQ vhost and user through `kolla_toolbox`, for the cell's RPC and notify transports | once per cell, on the cell's first nova-conductor host |
| `service-images-pull` | the `pull.yml` of 49 roles | `kolla_container pull_image` for every enabled container mapped to the host, with retries (`roles/service-images-pull/tasks/main.yml:2-18`) | per host × per container |
| `service-stop` | the `stop.yml` of 49 roles | `kolla_container stop_container`, honouring `skip_stop_containers` and `--ignore-missing` (`roles/service-stop/tasks/main.yml:2-14`) | per host × per container |
| `service-precheck` | the `precheck.yml` of 45 roles | Validates that the inventory groups exist | per host |
| `service-cert-copy` | `copy-certs.yml` of 39 roles | Copies the CA (and backend certs) into each service config dir when `kolla_copy_ca_into_containers` or the service's backend TLS is set (e.g. `roles/glance/tasks/config.yml:36-37`, `roles/glance/defaults/main.yml:255`) | per host × per service |
| `service-config-validate` | `config_validate.yml` of 25 roles | `validate-config`: runs the oslo-config validator for each enabled service mapped to the host (`roles/service-config-validate/tasks/main.yml:2-13`) | per host × per service |
| `service-uwsgi-config` | **Changed in 2026.1:** 22 roles (3 in 2025.1: `nova`, `placement`, `cinder`), from `config.yml` (e.g. `roles/placement/tasks/config.yml:59-63`): aodh, barbican, blazar, cinder, cloudkitty, cyborg, designate, glance, gnocchi, heat, horizon, ironic, keystone, magnum, manila, masakari, mistral, neutron, nova, octavia, placement, trove | Renders the uWSGI configuration of the API services; the Apache WSGI provider and the `*_wsgi_provider` variables are gone | per host × per service |
| `service-image-info` | `nova-cell` only (`roles/nova-cell/tasks/version-check.yml`) | Reads image information for the `nova_libvirt` version check | per host |
| `loadbalancer-config` | every role's `loadbalancer.yml` (35 roles) | Imports `haproxy-config` (when `haproxy_config_install`) and `proxysql-config` (when `enable_proxysql`, **in 2026.1 equal to `enable_mariadb`**, `group_vars/all/proxysql.yml:2`) (`roles/loadbalancer-config/tasks/main.yml:2-10`) | per loadbalancer host |
| `haproxy-config` | `loadbalancer-config` only | Renders `/etc/kolla/haproxy/services.d/<svc>.cfg` (custom templates under `/etc/kolla/config/haproxy-config/` win), adds the service to `external-frontend-map` when `haproxy_single_external_frontend` is set, and opens external ports in firewalld when enabled (`roles/haproxy-config/tasks/main.yml:2-67`) | per loadbalancer host |
| `proxysql-config` | `loadbalancer-config` only | Renders the ProxySQL users and rules files for the service | per loadbalancer host |
| `module-load` | nova-cell, neutron, openvswitch, loadbalancer, ironic, iscsi, multipathd, from each role's `config-host.yml` | `modprobe` and persistence in `/etc/modules-load.d` | per host |
| `sysctl` | neutron and loadbalancer, from `config-host.yml` (`roles/neutron/tasks/config-host.yml:20-34`, `roles/loadbalancer/tasks/config-host.yml:8`) | Sets or removes kernel parameters in `kolla_sysctl_conf_path`; a value `KOLLA_UNSET` removes the key, `KOLLA_SKIP` leaves it alone (`roles/sysctl/tasks/main.yml:8-21`) | per host |

### 5.1 The `common` role and the `common_run` guard

The guard does not exist in 2026.1 either, and neither does the `common` role. **Changed in 2026.1:** the 2025.1
`common` play is replaced by four roles, each with its own play, and each role's `tasks/main.yml` is only the usual
dispatch (`roles/cron/tasks/main.yml:2-3`):

```yaml
- name: "Include tasks for action {{ kolla_action }}"
  ansible.builtin.include_tasks: "{{ kolla_action }}.yml"
```

No file under `ansible/` mentions `common_run` [CODE]. How the four plays run:

| Play | Hosts (example inventory: children of `common`) | Tags | What it does |
|---|---|---|---|
| `logs` (`site.yml:84-96`) | `kolla_logs` | `common`, `logs` | Creates the `kolla_logs` volume and the `/var/log/kolla` link, on `deploy` and `reconfigure` only (`roles/logs/tasks/main.yml:2-17`) |
| `kolla_toolbox` (`site.yml:98-111`) | `kolla_toolbox` | `common`, `kolla_toolbox` | Deploys the `kolla_toolbox` container, with a `clouds.yaml` for the OpenStack modules (`roles/kolla_toolbox/tasks/config.yml:76-83`) |
| `cron` (`site.yml:113-125`) | `cron` | `cron` | Deploys the `cron` container and renders `logrotate.conf` |
| `fluentd` (`site.yml:127-140`) | `fluentd` and `enable_fluentd_True` | `fluentd` | Deploys the `fluentd` container and renders `fluentd.conf` |

- **The four plays run before the loadbalancer play and any service play**, on every host of their groups, once per
  run.
- **`-t common` selects `logs` and `kolla_toolbox` only.** The included tasks inherit the play tags (ansible-core
  2.20.12 `lib/ansible/playbook/block.py:291-300`; included blocks are filtered by tag at
  `lib/ansible/plugins/strategy/linear.py:274`), and the `cron` and `fluentd` plays do not carry `common`. So
  `-t common reconfigure` no longer renders `logrotate.conf` or `fluentd.conf`: that takes `-t cron` and
  `-t fluentd` [CODE]. An operator procedure written for 2025.1 that relies on `-t common` for a fluentd or cron change
  does nothing for that change in 2026.1 ([R25](../risk/risk-register.md#r25)).
- **The inventory groups are renamed.** `kolla-logs` and `kolla-toolbox` become `kolla_logs` and `kolla_toolbox`
  (`inventory/multinode:193-197`; 2025.1 `inventory/multinode:208-212`). No precheck looks for them: the prechecks
  check only the `loadbalancer` group (`roles/prechecks/tasks/inventory_checks.yml:2-11`), and the group check of
  `service-precheck` runs inside each service's play, which has no host when its group is missing
  (`roles/service-precheck/tasks/main.yml:2-15`). Reading of the code: with a 2025.1 inventory, the `logs` and
  `kolla_toolbox` plays match no host and are skipped without error, which leaves the 2025.1 `kolla_toolbox` container
  in place and makes every task that uses the `kolla_toolbox` module fail ([§6](#6-custom-modules--container-lifecycle-via-kolla_container)).
  What an upgrade with an old inventory actually does is [NOT AVAILABLE], to be confirmed by the community.
- **Service tags do not drag these plays in.** No role has a `meta/` directory, so `-t nova` (or any service tag)
  skips them [CODE; [Tags §2.1](../risk/tags.md#21-dynamic-include_tasks-and-tag-inheritance-code)].
- **`fluentd` and `cron` configs are global.** `fluentd.conf` and `logrotate.conf` are rendered from the **global**
  `enable_*` flags (`roles/fluentd/tasks/config.yml:70-131`, `roles/cron/tasks/config.yml:28-88`). Enabling a service
  listed in `fluentd_input_openstack_services` (`roles/fluentd/defaults/main.yml:77-127`) and/or
  `cron_logrotate_services` (`roles/cron/tasks/config.yml:35-77`), such as nova, neutron or barbican, changes
  `fluentd.conf` and/or `logrotate.conf` on *every* host. Services only in the logrotate list (e.g. mariadb,
  rabbitmq, prometheus, `valkey` and `proxysql`) change only `logrotate.conf`. `enable_valkey` also adds an input file
  to `fluentd.conf` (`roles/fluentd/tasks/config.yml:102-103`), a uWSGI input file is always rendered
  (`roles/fluentd/tasks/config.yml:100-101`), and `logrotate.conf` can be replaced by
  `/etc/kolla/config/cron/cron-logrotate-global.conf` or a per-host copy (`roles/cron/tasks/config.yml:84-88`). A
  flag such as `enable_memcached` changes neither file (no mention in the `fluentd` or `cron` role).

  Since these plays do not run with a service tag, enabling a service with `-t <svc> deploy` does **not** update
  these files; they change on the next run that executes the `fluentd` and `cron` plays (a full run, or `-t fluentd`
  and `-t cron`). That run restarts the container whose file changed (`fluentd` and/or `cron`), through
  `kolla_set_configs --check`; each role has its own shared check step (e.g. `roles/cron/tasks/check-containers.yml:2-4`),
  so the other containers are not restarted with it [CODE; see [§4.3](#43-the-config--check--handler-pattern) and
  [Tags §2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code)].

---

<a id="6-custom-modules--container-lifecycle-via-kolla_docker"></a>

## 6. Custom modules — container lifecycle via `kolla_container`

| Module | Purpose | Key behaviour (evidence) |
|---|---|---|
| `kolla_container` (`library/kolla_container.py`, 429 lines, plus `module_utils/kolla_container_worker.py` 706, `kolla_docker_worker.py` 534, `kolla_podman_worker.py` 794, `kolla_systemd_worker.py` 217) | Every container lifecycle operation of the service roles (278 `kolla_container:` tasks under `roles/`; 275 in 2025.1) | Actions: `compare_container`, `compare_image`, `create_volume`, `ensure_image`, `pull_image`, `recreate_or_restart_container`, `remove_container`, `remove_image`, `remove_volume`, `restart_container`, `start_container`, `stop_container`, `stop_and_remove_container` (`kolla_container.py:272-285`); since 2025.1, `get_container_env` and `get_container_state` are in `kolla_container_facts`, and an `ignore_missing` parameter lets `stop_container` skip a missing container (`:334`; `kolla_docker_worker.py:437-441`). **Changed in 2026.1:** `compare_container` returns `comparison_failures` ([§4.3](#43-the-config--check--handler-pattern)), and the Podman worker no longer has its own copy of it. Picks `DockerWorker` when `container_engine` is `docker`, `PodmanWorker` otherwise (`kolla_container.py:411-416`); `container_engine` comes from `docker_common_options` (`group_vars/all/common.yml:69`) and defaults to `docker` in the module (`kolla_container.py:368`). Uses host networking with both engines (`kolla_docker_worker.py:292`; `kolla_podman_worker.py:77`). Every non-oneshot container gets a systemd unit `kolla-<name>-container.service` that starts, stops and restarts it ([below](#how-kolla_container-decides)) |
| `kolla_toolbox` (`library/kolla_toolbox.py`) | Runs an Ansible module *inside* the `kolla_toolbox` container. **Rewritten in 2026.1:** it writes a one-task playbook and an inventory into a private directory of the container, pushed as a tar archive, runs `/opt/ansible/bin/ansible-runner run <dir> --playbook main.json`, reads the result from the runner's events and removes the directory (`library/kolla_toolbox.py:164-182,355-419`). The module arguments no longer appear on a command line (2025.1 ran `ansible localhost -m <module> -a <args>`) | Used for MySQL, Keystone (`openstack.cloud.*`), RabbitMQ (`rabbitmq_user/vhost`) and Open vSwitch operations. Takes a required `container_engine` parameter, `docker` or `podman` (`library/kolla_toolbox.py:492-494`). Supports check mode, written into the playbook (`:179-180`). **New in 2026.1:** it first checks that `ansible-runner` exists in the container and fails with "The 'ansible-runner' binary was not found in the kolla_toolbox container" otherwise (`:369-376`); the 2026.1 toolbox image has it (kolla `docker/kolla-toolbox/Dockerfile.j2:86`), the 2025.1 image does not. So every task that uses the module fails until the `kolla_toolbox` container runs the 2026.1 image: a full `deploy` or `upgrade` updates it in its second play, a run limited by tag or `--limit`, or an inventory without the `kolla_toolbox` group ([§5.1](#51-the-common-role-and-the-common_run-guard)), does not [CODE]. What such a run shows on a real cloud is [NOT AVAILABLE]. The OpenStack modules authenticate with the `kolla-admin-internal` and `kolla-admin-system-internal` clouds of the toolbox's `clouds.yaml` (`group_vars/all/common.yml:301-305`; `roles/kolla_toolbox/templates/clouds.yaml.j2:1-57`), and `openstack_auth` is reduced to the admin password, so an operator override of the other `openstack_auth` keys in `globals.yml` no longer reaches them |
| `kolla_container_facts` | Actions `get_containers`, `get_containers_env`, `get_volumes`, `get_containers_names`, `get_containers_state`; takes a required `container_engine` (`library/kolla_container_facts.py:254-261`) | Used by prechecks, `check`, upgrade logic and bifrost (59 files under `roles/`; e.g. `roles/glance/tasks/precheck.yml:9-16`); `get_volumes` replaces the removed `kolla_container_volume_facts` (`roles/neutron/tasks/neutron_plugin_agent_check.yml:17`, `roles/ovn-db/tasks/lookup_cluster.yml:6`) |

The `bslurp` module of Ussuri is still absent from `library/`. Fernet keys are distributed by `fernet-push.sh`, run
with `{{ kolla_container_engine }} exec` in the keystone_fernet container
(`roles/keystone/tasks/distribute_fernet.yml:15`).

These modules are not the only container interface. Many role tasks call the container CLI directly through
`command`/`shell` as `{{ kolla_container_engine }} exec|inspect` (19 roles, among them keystone, mariadb, rabbitmq,
etcd, openvswitch, ovn-db, nova-cell, valkey and bifrost): `fernet-push.sh`, `ovs-vsctl`, `kolla_set_configs --check`
(bifrost), `rabbitmqctl` calls of the RabbitMQ role (e.g. `roles/rabbitmq/tasks/version-check.yml:24`), `etcdctl`
(`roles/etcd/tasks/restart_services.yml:33-35`), and `inspect` plus `kill -HUP` for `nova_scheduler`. The MariaDB
restart path now waits for WSREP sync through `kolla_toolbox`'s `mysql_query` module
(`roles/mariadb/tasks/restart_services.yml:31-45`). Outside the service roles, `destroy` stops and removes containers
with the `tools/cleanup-containers` script, passing the engine (`roles/destroy/tasks/cleanup_containers.yml:2-3`; the
script accepts `docker` or `podman`, `tools/cleanup-containers:4-10`); `prune-images` uses the `docker_prune` module
with Docker and `podman image prune` with Podman (`roles/prune-images/tasks/prune_images.yml:2-17`). `docker_prune`
is not part of ansible-core 2.20.12 (`lib/ansible/modules/` has no docker module); `requirements-core.yml:18-20`
lists `community.docker`, but which collection provides `docker_prune` is not read in this study [NOT AVAILABLE].
And `bootstrap-servers` runs `docker start` on the previously running containers after a Docker package upgrade
(ansible-collection-kolla `roles/docker/tasks/install.yml:47-79`) [CODE].

<a id="how-kolla_container-decides"></a><a id="how-kolla_docker-decides"></a>How `kolla_container` decides [CODE]:

- **`start_container`** pulls the image **only if it is absent locally** (Docker
  `module_utils/kolla_docker_worker.py:382-383`, where `check_image` looks for the exact `repository:tag` among the
  local images, `:71-80`; Podman `ensure_image`, `kolla_podman_worker.py:628,792-794`). A rebuilt image pushed
  under the same tag is therefore *not* fetched by `deploy` or `reconfigure`. It takes an explicit `pull`
  (`kolla-ansible pull`) to download it, after which `compare_image` sees a new image ID and recreates the container
  (`kolla_docker_worker.py:108-123,357-379`). It then creates the container and its unit if needed and starts it
  through systemd, failing with "Container timed out" if the unit is not `running` within `client_timeout` (120 s)
  (`kolla_docker_worker.py:385-405`; `kolla_systemd_worker.py:65,98-105,206-217`). One-shot containers
  (`restart_policy: oneshot`) get no unit and are started directly (`kolla_docker_worker.py:354-355,397-398`).
- **Since 2025.1: named volumes are created first, with a label.** With Docker, `create_container` creates every
  named volume of the container before the container itself (`kolla_docker_worker.py:347-355,484-495`).
- **`compare_image` compares image ID and tag**, using the local image for that reference
  (`kolla_docker_worker.py:108-123`).
- **`pull_image` reports changed only if the local image changed** (Docker: image ID, `kolla_docker_worker.py:202-236`;
  Podman: image attributes, `kolla_podman_worker.py:553-572`).
- **`docker_graceful_timeout` and `docker_client_timeout` take effect.**
  - `generate_module()` starts from `common_options` (= `docker_common_options`, which carries
    `graceful_timeout: "{{ docker_graceful_timeout }}"`, `client_timeout: "{{ docker_client_timeout }}"` and
    `container_engine: "{{ kolla_container_engine }}"`, `group_vars/all/common.yml:58-69`). It overwrites a key only when
    the task sets that parameter; a parameter the task leaves unset keeps the `common_options` value, and only when
    that is absent too does the module default (10 s, 120 s, `docker`) apply (`kolla_container.py:357-402`).
  - `graceful_timeout` and `client_timeout` have no default in the argument spec (`kolla_container.py:311,333`).
    Handlers pass `common_options` (e.g. `roles/placement/handlers/main.yml:2-14`), so the effective stop timeout is
    `docker_graceful_timeout`, **60 s** by default (`group_vars/all/common.yml:55`).
  - The value is written into the unit: `ExecStop=/usr/bin/<engine> stop <name> -t <graceful_timeout>`
    (`kolla_systemd_worker.py:33,75`). With Docker, `stop_container` uses systemd when the unit exists and
    `docker stop` with the same timeout otherwise (`kolla_docker_worker.py:431-447`); with Podman, it writes the unit
    if needed and stops through systemd for every non-oneshot container (`kolla_podman_worker.py:676-694`).
    `restart_container` asks systemd to restart the unit (`kolla_docker_worker.py:455-475`,
    `kolla_podman_worker.py:703-718`).
  - Practical effect: a container still running 60 s after SIGTERM is killed. This holds for handler restarts,
    recreates and `stop` [CODE; the SIGTERM-then-SIGKILL meaning of the timeout is kolla-ansible's own comment,
    `group_vars/all/common.yml:54`: "Timeout after Docker sends SIGTERM before sending SIGKILL."]. The unit sets no
    `TimeoutStopSec`, so systemd's own stop timeout also applies; its value is host configuration [NOT AVAILABLE].
- **The restart policy lives in the unit, not in the engine.** Docker's `build_host_config` passes no restart policy
  (`kolla_docker_worker.py:290-325`) and the Podman worker drops it (`kolla_podman_worker.py:143`);
  `docker_restart_policy: "unless-stopped"` (`group_vars/all/common.yml:49`) becomes `Restart=always` in the unit, with
  `StartLimitBurst` = `docker_restart_policy_retry` (`kolla_systemd_worker.py:29,34,57-59`). The FIXME
  "restart_policy is *not* checked in the container" is still in `kolla_container.py:19`, but a changed policy
  changes the unit, which `compare_container` does detect ([§4.3](#43-the-config--check--handler-pattern)).
- **Since 2025.1: the unit is part of `kolla.target`.** The template adds `PartOf=kolla.target`
  (`kolla_systemd_worker.py:20-40`, line `:27`); the unit template is unchanged in 2026.1, so a unit written by 2025.1
  is not reported as changed for that reason. **Changed in 2026.1:** the target itself is installed by
  `bootstrap-servers` (ansible-collection-kolla `roles/baremetal/tasks/post-install.yml:47-52`), no longer by a
  Kolla-Ansible role, so a host added after the upgrade gets `kolla.target` only if `bootstrap-servers` runs on it.
  `compare_container` compares the whole unit text (`kolla_systemd_worker.py:155-168`) [CODE].
- **Since 2025.1: default `ulimits` on every host.** `default_container_dimensions` now sets
  `nofile` 1048576 with Docker and `RLIMIT_NOFILE`/`RLIMIT_NPROC` with Podman on every host
  (`group_vars/all/common.yml:101-124`); in 2024.1 it did so only on Red Hat family hosts and was empty elsewhere. Most
  services use it as their `dimensions` (e.g. `roles/glance/defaults/main.yml:141`), and `compare_dimensions` compares
  ulimits (`module_utils/kolla_container_worker.py:426-454,478-489`). So, with Docker on a host that is not Red Hat
  family, each container created by 2024.1 differed and was **recreated** at the first 2025.1 check [CODE]. The
  Podman worker filters out `RLIMIT_NOFILE` and `RLIMIT_NPROC` on both sides of the comparison
  (`kolla_podman_worker.py:219-228,475-491`), so Podman containers are not affected by this default.
- **`kolla_container_engine` is an engine switch.** It defaults to `"docker"` (`group_vars/all/common.yml:221`). It selects
  the worker of `kolla_container`, the engine of `kolla_toolbox` and `kolla_container_facts`, the CLI of the
  `exec`/`inspect` tasks, the volume path (`container_engine_volumes_path`, `group_vars/all/common.yml:72-74`),
  engine-specific dimensions and `/run` mounts (`group_vars/all/common.yml:77-88,101-124`), and, in
  ansible-collection-kolla, which engine `bootstrap-servers` installs. **Since 2025.1:** `kolla-ansible
  migrate-container-engine` runs `migrate-container-engine.yml` with the `container-engine-migration` role
  (`kolla_ansible/cli/commands.py:540-553`). How the Podman path and the migration behave on a real host is
  [NOT AVAILABLE] (source only, nothing was run).

---

## 7. Configuration generation and overrides

1. **INI files go through `merge_configs`.** `merge_configs` (`action_plugins/merge_configs.py`) renders each listed
   source as a Jinja template *on the deploy host*, merges them as INI (later sources win), then calls the `copy`
   action (`merge_configs.py:182-237`). **Changed in 2026.1:** each source, the role template as well as the files of
   `/etc/kolla/config/`, is marked as a trusted template and rendered with `lstrip_blocks=True`, so a `{% if %}` or
   `{% for %}` line no longer leaves its leading whitespace in the output (`merge_configs.py:160-180`; the same for
   `merge_yaml`, `action_plugins/merge_yaml.py:104-117`). Where that changes the merged file, the next run sees a
   config difference and restarts the container; which files change on a real cloud is [NOT AVAILABLE], to be
   confirmed by the community. For nova-compute the sources are
   (`roles/nova-cell/tasks/config.yml:127-144`): `templates/nova.conf.j2` → `/etc/kolla/config/global.conf` →
   `/etc/kolla/config/nova.conf` → `/etc/kolla/config/nova/nova-compute.conf` →
   `/etc/kolla/config/nova/<inventory_hostname>/nova.conf` →
   `/etc/kolla/config/nova/<inventory_hostname>/nova-compute.conf`.
   The last, per-host per-service source exists only in `nova-cell`; the `nova` role stops at
   `nova/<inventory_hostname>/nova.conf` (`roles/nova/tasks/config.yml:61-70`).
2. **Overrides are scoped by file location.** Putting a value into `/etc/kolla/config/nova.conf` affects **every nova
   container that has a `nova.conf` on every host** (nova-api, the new nova-metadata, scheduler, super-conductor,
   conductor, novncproxy and every nova-compute). The content of `/etc/kolla/config/nova/nova-compute.conf` is merged
   only into nova-compute's `nova.conf`, so the control-plane nova services are untouched [CODE: the `nova` and
   `nova-cell` roles each merge `nova/<service>.conf` only into that service's own `nova.conf`,
   `roles/nova/tasks/config.yml:61-70`, `roles/nova-cell/tasks/config.yml:127-144`,
   `roles/nova-cell/defaults/main.yml:555-561`]. **Since 2025.1:** `-t nova reconfigure` after changing it
   restarts only `nova_compute` on the compute hosts, the container whose `kolla_set_configs --check` reports the
   changed file; `nova_libvirt` and `nova_ssh` are no longer restarted by loop-notify
   ([§4.3](#43-the-config--check--handler-pattern)) [CODE]. A real run is [NOT AVAILABLE].
3. **Some overrides do not reach other services.** Neutron's `ml2_conf.ini` (template plus `neutron/ml2_conf.ini` and
   `neutron/<host>/ml2_conf.ini` overrides) is rendered only for `neutron-server` and `neutron-infoblox-ipam-agent`
   (`roles/neutron/tasks/config.yml:130-149`), and `openvswitch_agent.ini` merges its own template,
   `neutron/openvswitch_agent.ini` and, **since 2025.1**, `neutron/<host>/openvswitch_agent.ini` (`:151-163`). A
   change meant for `neutron-server` therefore does not restart `neutron_openvswitch_agent` [CODE; [Reconfigure
   Neutron](../operations/reconfigure-neutron.md)]. The file-location scoping of point 2 is still the rule:
   `/etc/kolla/config/neutron.conf` or `global.conf` reach every container whose template merges them.
4. **The container receives its config through a manifest.** The `config.json` (rendered from `<service>.json.j2`)
   tells `kolla_set_configs`, inside the image, which files to copy from `/var/lib/kolla/config_files` (bind-mounted
   from `/etc/kolla/<service>/`) to their final location, and which command to start; the command is written to
   `/run_command` (kolla `docker/base/set_configs.py:322-342`). With `config_strategy: COPY_ALWAYS`
   (`group_vars/all/common.yml:177`) the copy happens at every container start (`set_configs.py:579-599`). That is why a
   restart is enough to apply a changed or added config file, and why Kolla-Ansible never applies config by
   reloading a service.

   A restart also applies most removals [CODE]. Before copying, `kolla_set_configs` (kolla 22.2.0) reads a state
   file kept inside the container, `/etc/kolla/defaults/state`, and for every destination it has ever written either
   restores the image's original file (saved under `/etc/kolla/defaults/`) or deletes it when the image had none; it
   then records any new destinations (kolla `docker/base/set_configs.py:37-38, :413-474, :476-499, :501-538,
   :540-556`). So a file whose entry was dropped from `config.json` (e.g. a removed Keystone policy file,
   `roles/keystone/templates/keystone.json.j2:33-38`), or whose optional source is gone (the copy then skips it,
   `set_configs.py:149-157`), returns to the image default or disappears at the next start. **Since 2025.1:**
   `kolla_set_configs --check` now reports a dropped entry by itself: it fails with `StateMismatch` when a destination
   of the state file is no longer in `config.json` (`set_configs.py:611-658`), and with `ConfigFileCommandDiffers`
   when `/run_command` differs from the manifest's command (`:602-608`), so either change restarts the container
   through [§4.3](#43-the-config--check--handler-pattern). Limits:
   - The state lives in the container's own filesystem, so a **recreate** starts with an empty state. A stale file on a
     **named volume** (e.g. nova-compute's SASL `auth.conf` under `/var/lib/nova`,
     `roles/nova-cell/templates/nova-compute.json.j2:64-70`, which is the `nova_compute` volume when libvirt runs in a
     container, `group_vars/all/nova.yml:15`) whose entry was dropped is then neither restored nor deleted.
   - Deleting a custom file such as `/etc/kolla/config/keystone/keystone-paste.ini` leaves its rendered copy in
     `/etc/kolla/keystone/` (`roles/keystone/tasks/config.yml:166-186`), and the optional manifest entry
     (`keystone.json.j2:16-22`) keeps copying it in, even after a recreate.

   The image-side start path and `--check` are described in [Kolla images
   §2-§3](kolla-images.md#2-start-path-common-to-every-image).

---

## 8. Inventory model

- **Groups are mostly aliases of a few physical groups.** The physical groups are `control`, `network`, `compute`,
  `storage`, `monitoring` and `deployment` (`inventory/multinode:3-33`). Service groups are defined as children.
  Examples:
  - `[nova-api:children] nova`, `[nova:children] control` (`multinode:211-212,89-90`).
  - `[loadbalancer:children] network` (`multinode:74-75`). In the 2026.1 example inventory, HAProxy, keepalived and
    ProxySQL sit on the **network** nodes; there is no `haproxy` group. `[letsencrypt:children]` is `loadbalancer`
    (`multinode:176-177`).
  - `[openvswitch:children] network, compute, manila-share` (`multinode:95-98`).
  - `[common:children]` = control, network, compute, storage, monitoring, and `cron`, `fluentd`, `kolla_logs`,
    `kolla_toolbox` are children of `common` (`multinode:49-54, :187-197`). **Changed in 2026.1:** `kolla_logs` and
    `kolla_toolbox` were `kolla-logs` and `kolla-toolbox`; an inventory copied from 2025.1 has the old names
    ([§5.1](#51-the-common-role-and-the-common_run-guard)).
  - **New in 2026.1:** `neutron-periodic-worker`, `neutron-rpc-server` and `neutron-ovn-maintenance-worker`, children
    of `control` (`multinode:260-264,273-274`), whose services fail the service precheck when the group is missing;
    and `cinder-volume`/`cinder-backup` are now children of `cinder` (= `control`) instead of `storage`, with new
    `cinder-volume-lvm`, `cinder-volume-multiple`, `cinder-backup-lvm` and `cinder-backup-multiple` groups
    (`multinode:287-308`). An operator keeps their own inventory, so nothing moves unless they copy the new groups
    ([Cinder](../components/cinder.md)).
- **Groups that include `compute` in the example inventory** (24 in total, 26 in 2025.1, counted by walking the
  `:children` sections of `inventory/multinode`):
  - `compute` itself and the groups that list it directly as a child: `baremetal`, `common`, `collectd`, `telegraf`,
    `hacluster-remote`, `openvswitch`, `neutron-ovn-metadata-agent`, `neutron-ovn-agent`, `iscsid`,
    `ceilometer-compute`, `ceilometer-ipmi`, `cyborg-agent`, `multipathd`, `prometheus-node-exporter`,
    `prometheus-cadvisor`, `prometheus-libvirt-exporter`, `prometheus-openstack-network-exporter` (**new in
    2026.1**), `masakari-instancemonitor`, `ovn-controller-compute`. **Changed in 2026.1:** `telegraf`, `zun-compute`
    and `zun-cni-daemon` are gone with their services.
  - Through nesting: `cron`, `fluentd`, `kolla_logs` and `kolla_toolbox` (via `common`), and `ovn-controller` (via
    `ovn-controller-compute`). Since 2025.1, `cyborg` is `control` only (`multinode:136-137`), so only `cyborg-agent`
    lands on compute hosts (`multinode:422-429`).
- **The neutron play also targets every compute host.** It lists `compute` and `manila-share` explicitly
  (`site.yml:685-697`); the agents' `host_in_groups` decides what lands there.
- **Inventory order is semantically significant** [CODE]. `groups['<grp>'][0]` is the target of almost every
  `run_once`/`delegate_to` bootstrap step. Examples: `groups[nova_cell_conductor_group][0]` for cell creation and
  compute discovery (`roles/nova-cell/tasks/bootstrap.yml:16,36`); the first `glance-api` host as the only glance
  host with the default file backend (`group_vars/all/glance.yml:17`; [fact sheet
  C](../reference/factsheets/c-glance-placement-cinder-horizon-heat.md)); the first host of the MariaDB shard as the
  backup host (`roles/mariadb/defaults/main.yml:88`). Other index-sensitive logic:
  - keepalived priority is the index in `groups['loadbalancer']` plus 1
    (`roles/loadbalancer/templates/keepalived/keepalived.conf.j2:15`; [fact sheet A
    §1.8](../reference/factsheets/a-infra-lb-ovn.md#18-operationally-notable-behaviour) C);
  - **ProxySQL is the only database load balancer in 2026.1** (`enable_proxysql: "{{ enable_mariadb }}"`,
    `group_vars/all/proxysql.yml:2`; `mariadb_loadbalancer: proxysql`, `group_vars/all/mariadb.yml:41`; in 2025.1 it
    was the default and HAProxy the alternative). ProxySQL gets every host of a shard as a writer, weight 100 for the
    first host and 10 for the others, with `max_writers: 1`
    (`roles/loadbalancer/templates/proxysql/proxysql.yaml.j2:80-114`); which host ProxySQL then sends writes to is
    ProxySQL behaviour, [NOT AVAILABLE] here. MariaDB restarts in the `serial: "33%"` batches of the
    `Restart mariadb services` play (`mariadb.yml:19-36`); in which batch the first host restarts is
    [NOT AVAILABLE] ([R9](../risk/risk-register.md#r9); [fact sheet B §1.5][sheet-b-15]);
  - outside `upgrade` and `config`, etcd's rolling restart waves of non-leaders are
    `groups.etcd.index(inventory_hostname) % 4`, and the leader restarts after them
    (`roles/etcd/handlers/main.yml:38-62`).

## Related

- [Tags](../risk/tags.md) (how tags select this work)
- [Execution flow](deployment-execution-flow.md) (execution order and the action matrix)
- [Generated inventory](../reference/generated-inventory.md) (every play, container, role and handler)
- [Tag index](../risk/tag-index.md), [Components](../components/index.md) and [Glossary](../reference/glossary.md) (tag
  index, service index, glossary)

[sheet-b-15]: ../reference/factsheets/b-mariadb-rabbitmq-keystone.md#15-handlers-ansiblerolesmariadbhandlersmainyml-in-definition-order
