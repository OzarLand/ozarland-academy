---
title: Fact sheet E
description: "Fact sheet for host bootstrap and operational playbooks: bootstrap-servers, prechecks, destroy, prune-images, fact gathering, CLI, tuning docs."
tags: [bootstrap-servers, prechecks, destroy, mariadb-backup, mariadb-recovery, facts, docker, serial, limit]
---

# Fact sheet E

Source: `kolla-ansible` at tag `xena-eol` (commit `1eb757f`) and `ansible-collection-kolla` at tag `xena-eol`,
which provides the roles that `bootstrap-servers` runs (`ansible/kolla-host.yml:9-10`; `requirements.yml:2-5` pins
the collection to the git branch `unmaintained/xena`). Kolla-Ansible paths starting with `tools/`, `doc/`, `tests/`,
`etc/`, `kolla_ansible/` or `ansible/` are relative to the repo root; `roles/...`, `group_vars/...` and `*.yml`
playbooks are relative to `ansible/`. In §1–§3, `baremetal/…`, `kolla_user/…` and `docker_sdk/…` are
ansible-collection-kolla `roles/<role>/…`; in Xena the collection has only these three roles.
Ansible behaviour claims cite **ansible-core 2.11.12** (as ansible-core 2.11.12 `lib/ansible/...`). Xena accepts
Ansible 2.10 to 2.11 (`tools/kolla-ansible:58-59,64-69`, `roles/prechecks/vars/main.yml:4-5`).

Labels: **FACT** = [CODE], read directly from the sources (cited): kolla-ansible, ansible-collection-kolla, the kolla
image repository (cited as kolla `docker/...`) or ansible-core. **NOT AVAILABLE** = [NOT AVAILABLE], these sources do
not establish it, often because it depends on Docker, systemd, Galera or libvirt behaviour, or on a module that lives in
an Ansible collection outside the sources (`ufw`, `selinux`, `sysctl`, `authorized_key`, `git_config`, `docker_prune`
are redirected out of ansible-core: ansible-core 2.11.12 `lib/ansible/config/ansible_builtin_runtime.yml`, e.g.
`:745-746` for `docker_prune`).

---

## 0. Most important findings

1. **When Docker restarts.** In Xena the restart is a plain **task**, "Restart docker"
   (`baremetal/tasks/post-install.yml:235-241`: `state: restarted`, `masked: no`), with
   `when: docker_configured.changed or docker_reloaded.changed`. `docker_configured` is the `/etc/docker/daemon.json`
   write (`:139-145`); `docker_reloaded` is a `daemon_reload`-only systemd call (`:184-189`) that **never reports
   changed** (ansible-core 2.11.12 `lib/ansible/modules/systemd.py:377-387`; `changed` is set only at `:468,510,542`).
   **So Docker restarts if and only if the daemon.json write reports changed: the rendered content differs, or the
   file mode is not `0644`** (ansible-core 2.11.12 `lib/ansible/plugins/action/copy.py:285,342-380`,
   `lib/ansible/module_utils/basic.py:908-910,959`). There is no registry CA task in Xena. The restart runs on each host
   of the batch as it reaches the task, and the batch is all hosts by default: `kolla_serial` defaults to `0`
   (`kolla-host.yml:6`) and the CLI never passes it for `bootstrap-servers` (`tools/kolla-ansible:425-429`). Default
   content: `iptables: false`, `bridge: none`, `ip-forward: false` (`docker_disable_default_iptables_rules: "yes"`,
   `group_vars/all.yml:113-115`) and, on EL9 hosts, `default-ulimits` nofile (`baremetal/defaults/main.yml:107-110`).
   A host whose daemon.json differs from that (for example one bootstrapped by an older release) restarts Docker on its
   next `bootstrap-servers`. A host that fails after the daemon.json write and before the restart task (the drop-in,
   daemon-reload, AppArmor or "Start docker" tasks, `post-install.yml:112-186`) never restarts: the register is lost
   with the failed run, and the next run finds daemon.json unchanged, so **no Kolla task restarts Docker for that
   change** ([§2.2](#22-why-docker_reloaded-never-triggers-a-restart)).
2. **The systemd drop-in is never applied.** The drop-in `/etc/systemd/system/docker.service.d/kolla.conf` carries
   `docker_http_proxy`/`docker_https_proxy`/`docker_no_proxy`, the deprecated `docker_custom_option` (a warning says so,
   `baremetal/tasks/post-install.yml:71-75`) and, on Zun compute hosts, `docker_zun_options`
   (`baremetal/templates/docker_systemd_service.j2:1-13`; tasks `post-install.yml:147-182`). Adding, changing or removing
   it does **not** restart Docker: only `docker_reloaded` would, and it never reports changed
   ([§2.2](#22-why-docker_reloaded-never-triggers-a-restart)). When dockerd picks the new settings up is NOT AVAILABLE
   (systemd behaviour).
3. **Docker is masked on Debian/Ubuntu during a run.** `baremetal/tasks/install.yml:54-69` symlinks
   `/etc/systemd/system/docker.service -> /dev/null` whenever that path does not exist at that point. The unit is
   unmasked by "Start docker" (`post-install.yml:228-233`, which always runs), "Restart docker" (`:235-241`) and "Enable
   docker" (`:243-248`), and earlier only by the recovery block `install.yml:118-146` (after a package change with
   containers running). Whether that unmask removes the path again, so that every later run masks again, is NOT
   AVAILABLE (systemd behaviour). If the run fails or is interrupted in between (Docker package install, package
   removals, `kolla_user`, `docker_sdk`, daemon.json, drop-in, AppArmor), **the unmask does not run**
   ([§2.3](#23-the-debianubuntu-mask-window)). NOT AVAILABLE: whether docker then starts at the next reboot.
4. **`/etc/hosts` lists every host.** The block loops over **all `groups['baremetal']` hosts**
   (`baremetal/tasks/pre-install.yml:27-45`),
   and it is among the first things the role does (`baremetal/tasks/main.yml:2`). So:
   (a) adding one host changes `/etc/hosts` on every host that bootstrap-servers runs on;
   (b) every baremetal host's facts are required: a baremetal host outside `bifrost` without gathered facts (for
   example unreachable during fact gathering, with no fact cache) makes `kolla_address` raise on **every** host
   (`kolla_ansible/kolla_address.py:84-91`), which fails the task on every host and ends the play for them before any
   other bootstrap task ([§3](#3-etchosts-generation)); (c) the per-run template work is O(N) per host, O(N²) in total.
5. **Fact gathering with `--limit` is serial per limited host.** With `--limit` covering L of N hosts, the second play
   of
   `gather-facts.yml` makes each limited host loop over about N/L other hosts **in sequence** (`gather-facts.yml:29-50`;
   loop items run one after another, ansible-core 2.11.12 `lib/ansible/executor/task_executor.py:304,354`). With
   `--limit one-compute` on a 1000-host inventory, one worker runs about 999 `setup` calls one after another.
   Fact caching avoids this; the tuning guide documents filling the cache in parallel with `kolla-ansible
   gather-facts` (no limit) before a limited run (`doc/source/user/ansible-tuning.rst:36-85`).
6. **Re-running `bootstrap-servers` changes the host.** It disables ufw/firewalld (`baremetal/tasks/install.yml:9-38`,
   default
   `disable_firewall: True`, `baremetal/defaults/main.yml:53`), sets SELinux permissive
   (`baremetal/tasks/post-install.yml:250-257`,
   `baremetal/defaults/main.yml:48-50`), disables the libvirtd AppArmor profile on Ubuntu
   (`baremetal/tasks/post-install.yml:167-176`),
   **removes host packages** (`baremetal/tasks/install.yml:173-185`, `baremetal/defaults/main.yml:85-94`): on
   Debian/Ubuntu `lxd`, `lxc`, `open-iscsi` and, with the libvirt container (default for kvm/qemu,
   `group_vars/all.yml:724`), `libvirt-bin`; on RedHat, with the libvirt container, `libvirt`, `libvirt-daemon`,
   `iscsi-initiator-utils`. `chrony` is not removed (the Xena lists do not name it). On Debian/Ubuntu it refreshes the
   apt cache on every run (`install.yml:2-6`) and again in the repository block (`pre-install.yml:90-93`). None of this
   restarts containers, but it is not a no-op on a hardened production host.
7. **`kolla_serial` reaches only some commands.** The CLI injects `-e kolla_serial=${ANSIBLE_SERIAL}` **only for
   `upgrade` and
   `reconfigure`** (`tools/kolla-ansible:462,471`). It does this *after* user `-e` options, so a user
   `-e kolla_serial=30%` is
   **silently overridden to `0`** for those two commands. You must set the environment variable `ANSIBLE_SERIAL`. For
   `bootstrap-servers`, `deploy`, `prune-images` and the others, `-e kolla_serial=...` does work (as the docs suggest:
   `bootstrap-servers.rst:83`).
8. **CLI bugs.** `--ask-vault-pass` overwrites `VERBOSITY` with `$EXTRA_OPTS --ask-vault-pass`
   (`tools/kolla-ansible:343-346`).
   This drops earlier `-v` flags and duplicates the extra options given so far. `--include-dev` is declared as taking an
   argument
   (`include-dev:` at `:228`) but is handled as a flag (`:307-310`). `$CMD` is run unquoted (`:116`), so it is
   word-split and
   glob-expanded. New since Ussuri: without `-i`, **no inventory is passed at all** (`INVENTORY` set at `:237` is never
   used; only `-i` values are appended, `:528-530`), so ansible-core's default inventory source applies
   (`/etc/ansible/hosts` unless configured, ansible-core 2.11.12 `lib/ansible/config/base.yml:754-756`).
9. **No `ansible.cfg` is shipped for users.** The only ones are the CI template `tests/templates/ansible.cfg.j2` and a
   vagrant
   heredoc. The docs (`doc/source/user/ansible-tuning.rst`, plus a short `ansible.cfg` example with `pipelining=True` and
   `forks=100` in `quickstart.rst:248-264`) recommend pipelining, `forks` (20 as an example), `gathering = smart` with jsonfile fact caching,
   `inject_facts_as_vars = False`, `kolla_ansible_setup_filter: "ansible_[!qt]*"` and
   `kolla_ansible_setup_gather_subset`.
   **They say nothing about ControlPersist, mitogen, strategy or `serial` for scale** (grep of `doc/source` is empty);
   the CI template does not set ControlPersist either (`tests/templates/ansible.cfg.j2:1-9`).
10. **`destroy` acts on `hosts: all`, including the deploy host** (`localhost` is in `[deployment]`,
    `ansible/inventory/multinode:32-33`).
    `tools/cleanup-host` deletes **every** network namespace and every link whose line matches `tap`, `brq` or `vxlan`,
    and
    `rm -rf`s `/etc/kolla/*` except six names (`tools/cleanup-host:5-23,83-94`). `prune-images` prunes kolla-labelled
    images with `docker_prune` (`roles/prune-images/tasks/prune_images.yml:2-8`), a module that now comes from the
    `community.docker` collection, which is outside the sources; whether it removes only dangling images, so that old
    release tags are not reclaimed, is NOT AVAILABLE ([§7](#7-prune-images-ansibleprune-imagesyml-role-prune-images)).
11. **A `kolla` user with passwordless sudo by default.** `create_kolla_user` defaults to `True` in
    ansible-collection-kolla (`baremetal/defaults/main.yml:42`, `roles/baremetal/defaults/main.yml:42`) and kolla-ansible
    does not override it (grep of `ansible/` is empty). So by default bootstrap-servers creates the `kolla` user and
    group, adds `kolla_ssh_key.public_key` to its authorized keys and writes `kolla ALL=(ALL) NOPASSWD: ALL` to
    `/etc/sudoers.d/kolla-ansible-users` (`baremetal/tasks/post-install.yml:2-4`; `kolla_user/tasks/main.yml:2-38`;
    `create_kolla_user_sudoers: true`, `kolla_user/defaults/main.yml:2`), and `/etc/kolla` is owned by `kolla:kolla`
    (`post-install.yml:9-16`). The kolla-ansible doc agrees ("which is ``true`` by default",
    `doc/source/reference/deployment-and-bootstrapping/bootstrap-servers.rst:107-108`).

---

## 1. `ansible/kolla-host.yml` (the `bootstrap-servers` command)

```yaml
# ansible/kolla-host.yml:1-10
- import_playbook: gather-facts.yml
- name: Apply role baremetal
  hosts: baremetal
  serial: '{{ kolla_serial|default("0") }}'
  gather_facts: false
  roles:
    - { role: openstack.kolla.baremetal, tags: baremetal }
```

- FACT: the CLI maps `bootstrap-servers` to `kolla-host.yml` with `-e kolla_action=bootstrap-servers`
  (`tools/kolla-ansible:425-429`).
  The role is `openstack.kolla.baremetal` from ansible-collection-kolla, installed by `kolla-ansible install-deps`
  (`ansible-galaxy collection install -r requirements.yml --force`, `tools/kolla-ansible:127-134,431-434`) from the git
  branch named in `requirements.yml:2-5`. This sheet reads the `xena-eol` tag; what a later install of that branch
  contains is NOT AVAILABLE.
- FACT: the role does not dispatch on `kolla_action`. `baremetal/tasks/main.yml:2-16` runs, in order:
  `pre-install.yml` (the `/etc/hosts` tasks and the Docker repository), `install.yml` (firewall, Docker and other
  packages, package removals), `post-install.yml` (which imports `kolla_user` and `docker_sdk`, then writes the Docker
  configuration and restarts Docker if needed), then optionally `configure-containerd-for-zun.yml` and
  `configure-ceph-for-zun.yml`.
- FACT: the target is `hosts: baremetal`, which in the sample inventories is control, network, compute, storage and
  monitoring
  (`ansible/inventory/multinode:35-40`). The deploy host (`[deployment]`) is **not** bootstrapped.
- FACT: there are no task-level tags inside the collection roles (grep of `tags:` in ansible-collection-kolla `roles/`
  is
  empty). `--tags` can only select `baremetal` plus the `always`-tagged gather-facts plays (`gather-facts.yml:21,50`).
  A subset of bootstrap tasks cannot be chosen with tags.
- FACT: the default `serial` is `"0"`, meaning one batch of all hosts. Parallelism is limited only by `--forks`.
- FACT: `kolla-host.yml` holds only the gather-facts import and this play. The Ussuri "Check CentOS variant" play no
  longer exists anywhere (grep for `kolla_centos_release` in `ansible/` is empty).
- CI coverage: `bootstrap-servers` runs **once, on fresh hosts** (`tests/setup_gate.sh:137`). Re-running it against a
  live
  deployment is **not exercised in CI**. The re-run hazards below are read from the code; runtime effects that the
  code does not show are marked NOT AVAILABLE.

### 1.1 Task-by-task: `pre-install.yml`

In Xena, `baremetal/tasks/pre-install.yml` holds the `/etc/hosts` tasks, the ping sysctl, the cloud-init guard and the
Docker repository tasks; there are no separate `etc_hosts`, `packages` or `docker` roles.

| Lines | Task | Change made | Scale | Safe to re-run on a prod host with VMs? |
|---|---|---|---|---|
| `baremetal/tasks/pre-install.yml:2-11` | Ensure `127.0.0.1 localhost` (lineinfile, regexp `^127.0.0.1.*`, `create: true`, mode `0644`) | Replaces the **last** `127.0.0.1` line with exactly `127.0.0.1 localhost` | per host, O(1) | Yes. It may strip extra aliases from a hand-edited 127.0.0.1 line. |
| `pre-install.yml:19-25` | Remove `127.0.1.1 ... <hostname>` line | Deletes the Ubuntu-style hostname→127.0.1.1 mapping (RabbitMQ bug refs in comment, lines 13-18) | per host | Yes |
| `pre-install.yml:27-44` | **Generate /etc/hosts for all of the nodes** (blockinfile `# {mark} ANSIBLE GENERATED HOSTS`) | One line per **every host in `groups['baremetal']`**: `<api addr> <nodename> <hostname>` | **O(N) lines per host, O(N²) Jinja/hostvars work in total**. Needs facts of all N hosts. | Yes (no restart is attached). But see [§3](#3-etchosts-generation). |
| `pre-install.yml:46-53` | `net.ipv4.ping_group_range=0 2147483647` (RedHat only) into `kolla_sysctl_conf_path` | `sysctl` is `ansible.posix.sysctl`: whether it reloads sysctl, and when, is NOT AVAILABLE | per host | Yes |
| `pre-install.yml:59-73` | If `/etc/cloud/cloud.cfg` exists, write `/etc/cloud/cloud.cfg.d/99-kolla.cfg` = `manage_etc_hosts: false` (mode `0660`) | Stops cloud-init from rewriting /etc/hosts at boot | per host | Yes |
| `pre-install.yml:88-123` | When `enable_docker_repo` (true except openEuler, `baremetal/defaults/main.yml:3`), Debian family: apt cache update, `ca-certificates` and `gnupg` with **`state: latest`**, `/etc/apt/sources.list.d`, Docker apt key through `apt_key` with key id `0EBFCD88`, apt repo `deb https://download.docker.com/linux/<distro> <release> stable` (`baremetal/defaults/main.yml:6-9`) | `state: latest` can upgrade `ca-certificates` and `gnupg` on any run. `apt_key` with an `id` downloads the key only when that id is not yet installed (the module is not in these sources: NOT AVAILABLE) | per host | Changes packages |
| `pre-install.yml:125-160` | RedHat family: yum repo `docker`, `module_hotfixes = True` in `docker.repo`, `rpm_key` | Repo config | per host | Yes |

The `/etc/hosts` and cloud-init tasks run only when `customize_etc_hosts` (default `True`,
`baremetal/defaults/main.yml:40`).

### 1.2 Task-by-task: `install.yml`

| Lines | Task | Notes, scale, re-run safety |
|---|---|---|
| `baremetal/tasks/install.yml:2-6` | `apt update_cache` (Debian family) | Every run, no `cache_valid_time` |
| `install.yml:9-38` | **Firewall** (`when: disable_firewall`, default `True`, `baremetal/defaults/main.yml:53`): `ufw state=disabled policy=allow` (Debian, `ignore_errors`), `rpm -q firewalld`, then **stop and disable firewalld** (RedHat) | **Silently removes any host firewall an operator added since the last run.** Per host. Containers are not restarted. (`ufw` is `community.general.ufw`; its exact effect is NOT AVAILABLE.) |
| `install.yml:43-49` | `docker ps -f status=running -q` → `running_containers` | Snapshot taken before package changes |
| `install.yml:54-57` | stat `/etc/systemd/system/docker.service` | `stat` does not follow symlinks by default (`follow` defaults to False, ansible-core 2.11.12 `lib/ansible/modules/stat.py`) |
| **`install.yml:59-69`** | **Mask docker (symlink to /dev/null) on Debian/Ubuntu when that file does not exist** | Intended to stop apt from auto-starting docker before daemon.json exists (comment 51-52). It also fires on any re-run where the path is absent. Whether the unmask removes the symlink, so that **every re-run** masks again, is NOT AVAILABLE. See [§2.3](#23-the-debianubuntu-mask-window). |
| `install.yml:71-88` | Optional apt pin from `docker_apt_package_pin` (default empty, `baremetal/defaults/main.yml:11`) | Debian family only |
| `install.yml:90-124` | Install `debian_pkg_install` (`apparmor`, `docker-ce`, `git`, `iputils-ping`, `sg3-utils-udev` if `enable_multipathd`, `iptables` only if `not docker_disable_default_iptables_rules`, `tzdata`), `redhat_pkg_install` (`docker-ce[-<pin>]`, `git`, `iputils`, `sudo`, `iptables` likewise) or `openeuler_pkg_install` (`baremetal/defaults/main.yml:65-83`), all **`state: present`** | **An already-installed `docker-ce` is NOT upgraded** (`present`, not `latest`). Whether a changed pin up- or downgrades an installed engine is NOT AVAILABLE (package manager behaviour). Doc: `bootstrap-servers.rst:62-65,90-93`. |
| `install.yml:118-146` | If the install result changed **and** containers were running: `systemd docker started/enabled/unmasked`, wait for `docker info` (6×10 s), then `docker start <previously running IDs>` | Recovery path after a package change (comment at 40-41: an engine upgrade "may cause containers to stop"). What `docker start` does to containers that are still running is NOT AVAILABLE. |
| `install.yml:173-185` | **Remove packages** (`state: absent`): Debian family `lxd`, `lxc`, `open-iscsi`, plus `libvirt-bin` if `enable_nova_libvirt_container`; RedHat `libvirt`, `libvirt-daemon`, `iscsi-initiator-utils`, only if `enable_nova_libvirt_container` (`baremetal/defaults/main.yml:85-94`) | `enable_nova_libvirt_container` is true for `nova_compute_virt_type` kvm or qemu (`group_vars/all.yml:724`; default `kvm`, `:1029`). **A host that uses host-level iSCSI (for example boot-from-SAN, or a storage agent) loses `open-iscsi` (always on Debian/Ubuntu) or `iscsi-initiator-utils` (RedHat, with the libvirt container).** chrony is not in the lists. Re-running is a no-op only if the packages are already gone. |

### 1.3 Task-by-task: `post-install.yml`

| Lines | Task | Notes |
|---|---|---|
| `baremetal/tasks/post-install.yml:2-4` → `kolla_user/tasks/main.yml:2-10` | groups `docker`, `sudo`, `kolla_group` | Only when `create_kolla_user`, **default `True`** (`baremetal/defaults/main.yml:42`; not overridden in kolla-ansible) |
| `kolla_user/tasks/main.yml:12-21` | user `kolla` (group `kolla`, `groups: [docker, sudo]`, append) | Same condition |
| `roles/baremetal/tasks/post-install.yml:12-16` | `authorized_key` from `kolla_ssh_key.public_key` (passwords.yml) | Same condition. `authorized_key` is `ansible.posix.authorized_key`; whether an old key is removed when the key in passwords.yml is rotated is NOT AVAILABLE (no `exclusive` or `state` is passed) |
| `roles/baremetal/tasks/post-install.yml:19-28` | `/etc/sudoers.d/kolla-ansible-users`: `kolla ALL=(ALL) NOPASSWD: ALL`, mode `0640` | Same condition plus `create_kolla_user_sudoers` (default true, `kolla_user/defaults/main.yml:2`) |
| `post-install.yml:6-7` → `docker_sdk/tasks/main.yml:2-28` | Packages `python3-setuptools`, `python3-pip`; `pip>19.3` into `virtualenv` if set; **Docker SDK** `docker>=2.4.2,<5.0.0`, `requests<2.29.0` and `urllib3<2` via `pip3` or into the venv (`docker_sdk/defaults/main.yml:3-14`) | `state` defaults to present, so no change if matching versions are installed. Needs PyPI if not. Per host. |
| `post-install.yml:9-16` | `node_config_directory` (`/etc/kolla`), mode `0755`, owned by `kolla:kolla` when `create_kolla_user` | |
| `post-install.yml:58-145` | `/etc/docker`, then the `docker_config` dict (Zun, insecure registry, storage driver, runtime directory, iptables, bridge, ip-forward, ulimits, custom config) and **Write docker config** (`register: docker_configured`) | See [§2.1](#21-what-goes-into-etcdockerdaemonjson). |
| `post-install.yml:147-189` | Remove or write the drop-in `docker.service.d/kolla.conf`, then **Reload docker service file** (`daemon_reload`, `register: docker_reloaded`) | See [§2.2](#22-why-docker_reloaded-never-triggers-a-restart). |
| `post-install.yml:156-179` | Ubuntu only, when `apparmor_remove_libvirt_profile` (= `enable_nova_libvirt_container`, `baremetal/defaults/main.yml:118`; kolla-ansible sets it true by default through `group_vars/all.yml:724`): if `/etc/apparmor.d/usr.sbin.libvirtd` exists and `/etc/apparmor.d/disable/usr.sbin.libvirtd` does not, `apparmor_parser -v -R` the profile **and** link it into `disable/` | The disable link makes the task skip on later runs, so it runs once per host. |
| `post-install.yml:228-248` | **Start docker** (`masked: no`), **Restart docker** (only when `docker_configured.changed or docker_reloaded.changed`), **Enable docker** (`masked: no`) | See [§2](#2-docker-daemon-configuration-and-restart-the-exact-trigger). |
| `post-install.yml:250-257` | `selinux: policy=targeted state={{ selinux_state }}` (default `permissive`, `change_selinux: True`, `baremetal/defaults/main.yml:48-50`) on RedHat | `selinux` is `ansible.posix.selinux`: whether it also changes the running mode is NOT AVAILABLE. No reboot is done by the role. |
| `post-install.yml:212-224` | global git `https.proxy` / `http.proxy` from `git_https_proxy` / `git_http_proxy` (default empty) | `community.general.git_config` |
| `baremetal/tasks/main.yml:13-16` → `configure-ceph-for-zun.yml:2-55` | Ceph apt/yum repo, EPEL on RedHat, `ceph-common` (only `zun_configure_for_cinder_ceph` and host in `zun-compute`) | Needs network access to `download.ceph.com` |

The Ussuri `enable_host_ntp` tasks (`ntpd -gq` on every run) do not exist: no collection role names `ntp` (grep). Time
sync is only checked, by `prechecks` ([§5](#5-ansiblerolesprechecks-kolla-ansible-prechecks)).

`configure-containerd-for-zun.yml` (only `containerd_configure_for_zun` **and** host in `zun-cni-daemon`,
`baremetal/tasks/main.yml:8-11`): it writes the CNI config and script and **overwrites `/etc/containerd/config.toml`**
with only `[grpc] gid = ...` (`baremetal/templates/containerd_config.toml.j2:1-2`). When the CNI config or
`config.toml` changed, a task **restarts containerd** right away (`configure-containerd-for-zun.yml:45-50`).
NOT AVAILABLE: whether container shims survive a containerd restart.

Kernel modules: the bootstrap roles load **none** (grep for `modprobe`/`module-load` in ansible-collection-kolla
`roles/` is empty). Modules and sysctls are applied during `deploy`/`reconfigure` by `config-host.yml` in service roles.

---

## 2. Docker daemon configuration and restart: the exact trigger

### 2.1 What goes into `/etc/docker/daemon.json`

Base dict (`baremetal/vars/main.yml:2-5`): `log-opts: {max-file: docker_log_max_file, max-size: docker_log_max_size}`
(defaults `"5"` / `"50m"`, `group_vars/all.yml:118-119`). Keys merged in by `set_fact` tasks in
`baremetal/tasks/post-install.yml:64-137`:

| Key | Source / condition | Default | Lines (`post-install.yml`) |
|---|---|---|---|
| `cluster-store: etcd://<every etcd host>:<port>,...` (Zun) | `docker_configure_for_zun` **and** host in `zun-compute` | off (`all.yml:128`) | 24-29; value `group_vars/all.yml:130-131` loops over `groups['etcd']` |
| `insecure-registries: [docker_registry]` | `docker_registry_insecure` true | `"no"` (`all.yml:107`); `docker_registry: "quay.io"` (`all.yml:103`) | 37-42 |
| `storage-driver` | `docker_storage_driver` non-empty | `""` (`baremetal/defaults/main.yml:55`) | 44-47 |
| `data-root` | `docker_runtime_directory` non-empty | `""` (`all.yml:108`) | 49-52 |
| `iptables: false` | `docker_disable_default_iptables_rules` | **`"yes"`** (`all.yml:113`) | 62-65 |
| `bridge: none` | `docker_disable_default_network` | follows the previous (`all.yml:114`) | 76-79 |
| `ip-forward: false` | `docker_disable_ip_forward` | follows the previous (`all.yml:115`) | 90-93 |
| `default-ulimits: {nofile: 1048576/1048576}` | `docker_ulimit_nofile` | true on RedHat-family major version 9 (`baremetal/defaults/main.yml:108-110`) | 95-98 |
| anything | `docker_custom_config` (dict) | `{}`; `{"exec-opts": ["native.umask=normal"]}` on openEuler (`baremetal/defaults/main.yml:56`) | 100-102 |

FACT: the file is rendered with Ansible's `to_nice_json`, which uses `sort_keys=True`
(ansible-core 2.11.12 `lib/ansible/plugins/filter/core.py:78-80`), so key order is stable and does not cause spurious
changes.
FACT: `copy content:` **overwrites the whole file** (`post-install.yml:139-145`). Any key added by hand (for example
`"live-restore": true` added outside `docker_custom_config`) is **removed**, and that removal itself triggers a restart.
FACT: Xena has no `docker_registry_ca` task (grep of the collection `roles/` is empty).

### 2.2 Why `docker_reloaded` never triggers a restart

```python
# ansible-core 2.11.12 lib/ansible/modules/systemd.py:385-395
result = dict(name=unit, changed=False, status=dict())
# Run daemon-reload first, if requested
if module.params['daemon_reload'] and not module.check_mode:
    (rc, out, err) = module.run_command("%s daemon-reload" % (systemctl))
    if rc != 0: module.fail_json(...)
```
`changed` is set to True only by the `masked`, `enabled` and `state` branches (lines 476/518/550). "Reload docker
service file" (`baremetal/tasks/post-install.yml:184-189`) passes only `name` and `daemon_reload`, so
`docker_reloaded.changed` is always false, and the `or docker_reloaded.changed` half of the restart condition
(`:241`) never holds.

**Conclusion (FACT for ansible-core 2.11.12):** during `bootstrap-servers`, the Docker daemon restarts **only** when the
daemon.json write reports changed (rendered content differs from the file on disk, or its mode differs;
`lib/ansible/plugins/action/copy.py:285,342-380`, `lib/ansible/module_utils/basic.py:908-910,959`), and only if the
host reaches the "Restart docker" task (`post-install.yml:235-241`). Triggers:
- first bootstrap of a host (the file does not exist yet), or any hand-edited daemon.json;
- the first Xena run on a host whose daemon.json was rendered with other defaults (for example `default-ulimits` on
  EL9);
- changing `docker_registry_insecure` (and `docker_registry` while it is true), `docker_log_max_file`,
  `docker_log_max_size`, `docker_storage_driver`, `docker_runtime_directory`, `docker_disable_default_iptables_rules`,
  `docker_disable_default_network`, `docker_disable_ip_forward`, `docker_ulimit_nofile*` or `docker_custom_config`;
- on **Zun compute hosts** with `docker_configure_for_zun`: **adding or removing an etcd host** (changes
  `cluster-store`);
- a **package change** does not set `docker_configured` by itself. What a docker-ce package upgrade does to the
  daemon is NOT AVAILABLE; the role's comment says it "may cause containers to stop" (`baremetal/tasks/install.yml:40-41`).
  Kolla then runs `docker start` on previously running containers (`install.yml:118-146`).

**Not** triggers (latent changes): adding, changing or removing `docker_http_proxy`, `docker_https_proxy`,
`docker_no_proxy`, `docker_custom_option` or the Zun `docker_zun_options` drop-in (`post-install.yml:147-182`). These
are written to disk and daemon-reloaded, and no Kolla task restarts Docker for them. When dockerd picks them up is NOT
AVAILABLE (systemd behaviour). Also latent: a daemon.json change on a host that failed before the restart task
([§0 item 1](#0-most-important-findings)).
NOT AVAILABLE: whether dockerd refuses to start if the same option ends up both as a dockerd flag in the drop-in and in
daemon.json.

### 2.3 The Debian/Ubuntu mask window

Sequence per run on Debian/Ubuntu (FACT): `baremetal/tasks/install.yml:59-69` mask (the symlink is created when the
path is absent), then the package install (`:90-96`), the optional recovery block (`:118-146`, which sets `masked: no`
at `:126`, only when the package install changed and containers were running), the package removals (`:173-178`), then
in `post-install.yml` the `kolla_user` and `docker_sdk` roles (`:2-7`), the daemon.json and drop-in tasks (`:18-154`),
the AppArmor block (`:156-179`), and only then "Start docker" with `masked: no` (`:181-186`), which runs
`systemctl unmask docker` when systemd reports the unit as masked (ansible-core 2.11.12
`lib/ansible/modules/systemd.py:461-475`).
FACT: a failure or interruption between the mask and "Start docker", unless it comes after the recovery block, leaves
the symlink in place. The roles have no `rescue` or `always` (grep of ansible-collection-kolla `roles/` is empty), and
a failed host runs no further task of the play (ansible-core 2.11.12 `lib/ansible/executor/play_iterator.py:435-445`).
NOT AVAILABLE: whether the running daemon is affected, and whether **Docker, and therefore every Kolla container and VM
on that host, starts after the next reboot**. One related statement in the sources is the Ansible systemd
module's note that "a masked unit is impossible to start" (ansible-core 2.11.12 `lib/ansible/modules/systemd.py:44`).
Also NOT AVAILABLE: whether `systemctl unmask` removes the symlink, which decides whether the next run masks again.
Check after any failed run: `ls -l /etc/systemd/system/docker.service` should **not** point to `/dev/null`.

### 2.4 Blast radius of a restart

- FACT: the restart is the "Restart docker" task (`baremetal/tasks/post-install.yml:235-241`), which runs on every host
  of the current batch whose daemon.json changed. With default `serial: 0`, **all baremetal hosts whose daemon.json
  changed restart Docker in the same task** (subject to forks). That includes all controllers at once.
- FACT: in Xena `kolla_docker` gives every long-running container Docker's restart policy `docker_restart_policy`,
  `unless-stopped` by default (`group_vars/all.yml:122,155`; `ansible/library/kolla_docker.py:826-836`); there are
  no systemd units per container. NOT AVAILABLE: whether Docker brings the containers back after the daemon restarts
  (Docker behaviour). FACT: `kolla_docker` sets no container `StopTimeout` (grep for
  `stop_timeout|StopTimeout` in `library/kolla_docker.py` and `module_utils/` is empty). `docker_graceful_timeout: 60`
  (`all.yml:145`) is used by `kolla_docker` stops
  (`ansible/library/kolla_docker.py:1046-1057`),
  not by the daemon. NOT AVAILABLE: the stop timeout Docker applies to containers on a daemon restart.
- NOT AVAILABLE: whether restarting Docker on all MariaDB hosts at once stops the whole Galera cluster. FACT: the kolla
  image has no recovery logic for it. On a normal start the container runs `mysqld_safe` (plus `BOOTSTRAP_ARGS` only if
  set) with every MariaDB host of the shard in `gcomm://`, and the image's start path has no `grastate.dat` or
  `safe_to_bootstrap` handling and no new-cluster decision (kolla `docker/mariadb/mariadb-server/extend_start.sh:28-58`;
  `roles/mariadb/templates/galera.cnf.j2:29`;
  [Kolla images §5.4](../../concepts/kolla-images.md#54-mariadb-what-the-image-does-not-do)). NOT AVAILABLE: whether
  Galera re-forms the cluster by itself or `kolla-ansible mariadb_recovery` is needed. With a single MariaDB host in the
  shard, `gcomm://` is empty (`galera.cnf.j2:29`); whether that host comes back without recovery is NOT AVAILABLE.
- Compute nodes: `nova_libvirt` runs with `pid_mode: host`, `cgroupns_mode: host` and bind-mounts `/sys/fs/cgroup`
  (`roles/nova-cell/defaults/main.yml:8-9,346-353`). NOT AVAILABLE: whether running QEMU processes survive the container
  restart; the sources do not show whether the guests sit in machined slices or in the container cgroup. Note
  `tools/cleanup-containers:20-26`: "Container engine ($engine) will not be able to stop the nova_libvirt container
  with those [qemu processes] running".
- **Optional unit hazard:** `tools/setup-compute-libvirt.yml` (not run by any kolla-ansible command) installs
  `kolla-libvirt-guests.service` (`:10,14-17`). It has `Requires=docker.service`, and its `ExecStop` stops nova_compute
  and runs `libvirt-guests.sh shutdown` (`tools/kolla-libvirt-guests.service:6,18-19`).
  NOT AVAILABLE: whether systemd propagates a restart of `docker.service` to units that `Requires=` it, and so whether,
  on hosts where an operator installed this unit, **a Docker restart shuts down or managed-saves every guest**.
- Documented mitigations (`doc/source/reference/deployment-and-bootstrapping/bootstrap-servers.rst:55-89`): `--limit`
  batches
  keeping quorum, `-e kolla_serial=30%`, or Docker `live-restore` ("issues reported ... use it at your own risk"). The
  way to
  set live-restore in a supported way is `docker_custom_config: {"live-restore": true}`. FACT: adding it changes the
  rendered daemon.json, so that run restarts Docker ([§2.2](#22-why-docker_reloaded-never-triggers-a-restart)); if the
  file on disk already matches the rendered content, the restart task is skipped. NOT AVAILABLE: whether containers
  survive that first restart, and whether pre-seeding daemon.json by hand and running `systemctl reload docker` before
  bootstrap-servers activates live-restore.
- Interaction with `config_strategy: COPY_ALWAYS` (`all.yml:43`, passed as `KOLLA_CONFIG_STRATEGY` in
  `docker_common_options`, `all.yml:153-154`). FACT (kolla image): every Kolla service container except `bifrost_deploy`
  (which runs `/sbin/init`, kolla `docker/bifrost/bifrost-deploy/Dockerfile.j2:29-30`) runs `kolla_set_configs` when it
  starts, and under `COPY_ALWAYS` that re-copies the files listed in its `config.json` from `/etc/kolla/<svc>/` and
  rewrites `/run_command` (kolla `docker/base/start.sh:11`, `docker/base/set_configs.py:295-314,384-389`; [Kolla images
  §2](../../concepts/kolla-images.md#2-start-path-common-to-every-image)). A container that starts again after a Docker
  restart therefore **activates any config that was rendered but not yet applied**, for example by
  `kolla-ansible genconfig` (`tools/kolla-ansible:494-497`) or a failed reconfigure. Removals are not applied:
  destinations of entries dropped from `config.json`, or of optional sources that are gone, stay in the container
  ([Kolla images §3.5](../../concepts/kolla-images.md#35-what-a-restart-applies)).

---

## 3. `/etc/hosts` generation

```jinja
# ansible-collection-kolla roles/baremetal/tasks/pre-install.yml:32-38
{% for host in groups['baremetal'] %}
{% set api_interface = hostvars[host]['api_interface'] %}
{% if host not in groups['bifrost'] or api_interface in hostvars[host].ansible_facts %}
{% set hostnames = [hostvars[host].ansible_facts.nodename, hostvars[host].ansible_facts.hostname] %}
{{ 'api' | kolla_address(host) }} {{ hostnames | unique | join(' ') }}
```
- FACT: **it loops over all baremetal hosts**. Adding a host changes the managed block on **every** host
  bootstrap-servers runs
  against. No handler or restart is attached, so a change restarts nothing by itself.
- FACT: it needs facts for **all** baremetal hosts. `kolla_address` raises
  `FilterError("Interface ... not present on host ...")`
  when `hostvars[host]['ansible_facts']` lacks the interface (`kolla_ansible/kolla_address.py:84-91`). A host whose
  facts were never gathered (for example unreachable during fact gathering, with no fact cache) has an empty
  `ansible_facts` (ansible-core 2.11.12 `lib/ansible/vars/manager.py:311-312`, `lib/ansible/vars/clean.py:161-170`). So
  **one fact-less baremetal host outside `bifrost` fails this task on every host**: `FilterError` is an
  `AnsibleFilterError` (`kolla_ansible/exception.py:23`), and an `AnsibleError` fails the task (ansible-core 2.11.12
  `lib/ansible/executor/task_executor.py:190-191`). Those hosts then run no further task of the play
  (`lib/ansible/executor/play_iterator.py:435-445`), and since the `/etc/hosts` tasks run in `pre-install.yml`, before the
  firewall, package and Docker tasks (`baremetal/tasks/main.yml:2-6`), none of those runs. In practice every baremetal host must be reachable, or have cached facts, for
  bootstrap-servers.
- The Ussuri minor bug is still there in Xena: the `when:` clause replaces `-` with `_` in the interface name, the
  template does not (`baremetal/tasks/pre-install.yml:34,44`). A bifrost host whose `api_interface` contains `-` is
  therefore left out of the block on every host even when its facts have the interface.
- With `--limit new-hosts`, only the limited hosts get the full list. **Existing hosts never learn the new names.** The
  docs
  require including all controllers in the limit for RabbitMQ (`doc/source/user/adding-and-removing-hosts.rst:22-29`).
  For
  computes, without `libvirt_tls` the libvirt connection and migration addresses are IPs
  (`nova.conf.d/libvirt.conf.j2:7-8`). **Exception:** with
  `libvirt_tls`, `live_migration_inbound_addr = migration_hostname = ansible_facts.nodename`
  (`roles/nova-cell/templates/nova.conf.d/libvirt.conf.j2:2-5`, `roles/nova-cell/defaults/main.yml:533`). NOT AVAILABLE:
  whether
  live migration from old computes to a new compute then fails without name resolution. To make the new name resolvable
  on the old computes, re-run bootstrap-servers on all computes (or use DNS).
- NOT AVAILABLE: whether running host-network containers see new `/etc/hosts` entries before they are recreated (the
  task edits the host's `/etc/hosts` only).
- Disable the whole mechanism with `customize_etc_hosts: false` (`baremetal/defaults/main.yml:40`,
  `baremetal/tasks/pre-install.yml:11,26,40,73`)
  when DNS is authoritative. At large N, this also removes the O(N²) templating.

---

## 4. `ansible/gather-facts.yml` (confirmed) and its cost model

```yaml
# gather-facts.yml:5-22 (play 1, hosts: all, serial: kolla_serial)
- group_by: key: "all_using_limit_{{ (ansible_play_batch | length) != (groups['all'] | length) }}"
- setup: {filter: kolla_ansible_setup_filter, gather_subset: kolla_ansible_setup_gather_subset}
  when: not ansible_facts
# gather-facts.yml:30-54 (play 2, hosts: all_using_limit_True)
vars:
  batch_index: "{{ ansible_play_batch.index(inventory_hostname) }}"
  batch_size: "{{ ansible_play_batch | length }}"
  delegate_hosts: "{{ groups['all'][batch_index | int::batch_size | int] }}"
setup: ... delegate_facts: True, delegate_to: "{{ item }}", with_items: "{{ delegate_hosts }}"
when: [item not in groups["all_using_limit_True"], not hostvars[item].ansible_facts]
```
Cost model, with N = |groups['all']| (this **includes `localhost`** from `[deployment]`) and L = hosts selected by
`--limit`:
- **No limit, serial 0:** play 1 runs N `setup` calls in parallel (forks). Play 2 is empty.
- **`--limit` with L hosts:** play 1 runs L parallel `setup` calls. Play 2 runs on the same L hosts. Limited host *i*
  loops
  **sequentially** over `groups['all'][i::L]`, about N/L items, each a delegated `setup` (SSH from the deploy host to
  the
  *item* host, facts stored on the item); items that are themselves limited hosts are skipped (`gather-facts.yml:49`).
  The items of one host's loop run one after another (ansible-core 2.11.12
  `lib/ansible/executor/task_executor.py:304,354`). Total is N−L delegated setups, but only **L run at the same time**.
  The resulting wall time is NOT AVAILABLE. **L=1 means fully serial fact gathering of the whole inventory.**
- **With `kolla_serial` (no limit):** each batch is smaller than N, so every host joins `all_using_limit_True`, and
  every item of play 2 is then skipped by `item not in groups["all_using_limit_True"]` (loop evaluation only, no SSH).
- **With fact caching** (`gathering = smart` + `fact_caching`, `ansible-tuning.rst:36-66`): `when: not ansible_facts` is
  false
  for cached hosts, so both plays skip `setup`. The guide also documents populating the cache with
  `kolla-ansible gather-facts` without a limit before a limited command (`ansible-tuning.rst:68-85`;
  `tools/kolla-ansible:448-451`). This is the only documented way to make `--limit` runs cheap at scale. Stale-cache
  risk: IP or interface changes will not be seen until the cache expires (`fact_caching_timeout`).
- FACT: an unreachable *other* host without cached facts makes its delegated item in play 2 return `unreachable`
  (ansible-core 2.11.12 `lib/ansible/executor/task_executor.py:598-599`). One unreachable item makes the whole task
  result
  unreachable (`lib/ansible/executor/task_result.py:72-73,96-106`), so the **limited** host is marked unreachable and
  removed from the play (`lib/ansible/plugins/strategy/__init__.py:586-592`) and from every later play
  (`strategy/__init__.py:313-316`, `lib/ansible/executor/playbook_executor.py:174,213`). So `--limit newnode` can fail
  because an unrelated node is down.
- FACT: `kolla_ansible_setup_filter` and `kolla_ansible_setup_gather_subset` apply **only** in `gather-facts.yml`.
  Playbooks that do
  not import it (`destroy.yml`, `mariadb_backup.yml`, `mariadb_recovery.yml`, `post-deploy.yml`, and `certificates.yml`
  when
  none of `kolla_enable_tls_backend`, `rabbitmq_enable_tls`, `certificates_generate_libvirt` is true,
  `certificates.yml:2-5`)
  use implicit full play-level fact gathering.
- FACT: the documented filter `"ansible_[!qt]*"` (`ansible-tuning.rst:119`, aimed at "virtual interfaces beginning with
  q
  or t", :114-115) also hides real interfaces whose names start with `q` or `t` (for example `team0`, `trunk0`, `tun0`).
  `setup` keeps only the `ansible_`-prefixed fact names that match the filter, and each interface's facts sit under its
  name
  (ansible-core 2.11.12 `lib/ansible/modules/setup.py:177,191-197`,
  `lib/ansible/module_utils/facts/ansible_collector.py:56-74`,
  `lib/ansible/module_utils/facts/network/linux.py:56-57`). `kolla_address` then fails for `api_interface`,
  `tunnel_interface` and so on if they are named that way (`kolla_ansible/kolla_address.py:84-91`).

---

## 5. `ansible/roles/prechecks` (`kolla-ansible prechecks`)

- FACT: `prechecks` runs `site.yml` with `-e kolla_action=precheck` (`tools/kolla-ansible:383-386`). The common
  `prechecks` role
  runs on `hosts: kolla_action_precheck`, which is **all** hosts (`site.yml:84-89`). Each service play then runs its own
  `<role>/tasks/precheck.yml` (65 files, about 3.3k lines in total).
- The common role (`roles/prechecks/tasks/main.yml:1-23`) checks:
  - inventory: the `loadbalancer` group exists and is non-empty when `enable_loadbalancer` (`inventory_checks.yml`).
  - host OS (`host_os_checks.yml`): CentOS 8 or 9, Debian bullseye, openEuler 20.03, RHEL 8 or 9, Rocky 8 or 9, Ubuntu
    focal or jammy (`vars/main.yml:11-27`); CentOS Linux (non-Stream) fails (`host_os_checks.yml:21-35`). Can be skipped with
    `prechecks_enable_host_os_checks: false`.
  - **time sync** (skipped for `deployment` hosts): one of chrony, chronyd, ntp, ntpd or systemd-timesyncd must be
    active, and `timedatectl status` must say `synchronized: yes` (`timesync_checks.yml:23-68`). Can be skipped with
    `prechecks_enable_host_ntp_checks: false` (`defaults/main.yml:6`).
  - `/etc/localtime` exists, plus `/etc/timezone` on Debian (`datetime_checks.yml`).
  - `api_interface` present, active, with an address (`port_checks.yml`; skipped for `deployment` group hosts,
    `main.yml:13-15`).
  - `docker --version` ≥ 18.09 (`service_checks.yml:2-10`, `vars/main.yml:2`); Docker SDK ≥ 3.4.1 (baremetal only)
    and Ansible 2.10–2.11 (`package_checks.yml:2-21`, `vars/main.yml:3-5`). Xena has no systemd or `dbus` check.
  - empty values in passwords.yml (`grep`, `delegate_to: localhost`, `run_once`) (`service_checks.yml:12-23`; passes
    vacuously
    if the vault is encrypted, per the note at 19-21).
  - fails if `nscd` is running (`service_checks.yml:25-39`).
  - TLS VIP consistency and `enable_ceph` removed (`service_checks.yml:41-56`).
  - `config_owner_user` and group exist; passwordless sudo works (`user_checks.yml`).
  - external DB reachable when `enable_mariadb` is false (`database_checks.yml`).
- Service prechecks use `kolla_container_facts`, `wait_for ... state: stopped timeout: 1` port checks (skipped when the
  owning
  container already exists, for example `roles/nova-cell/tasks/precheck.yml:8-18,30-44`), `stat`, `getent`, `vgs`,
  `ping` of the VIP,
  `ip addr`, a read-only HAProxy `show stat` via `docker exec` (`roles/loadbalancer/tasks/precheck.yml:166-172`), and
  read-only `rabbitmqctl list_policies`/`list_queues` via `docker exec` (`roles/rabbitmq/tasks/precheck.yml:196-225`).
- **Does it change anything?** FACT: no module that modifies state was found. Every `command`/`shell` read is
  `changed_when: false` or read-only, and there are no `template`/`copy`/`file`/`kolla_docker`/`lineinfile`/`sysctl`/
  `service`/`systemd` tasks in the precheck files (grep). It is **safe on a running production cloud**.
- **Cost:** O(1) tasks per host per enabled service, plus full `gather-facts.yml`. Loops over other hosts exist only for
  `rabbitmq`/`outward-rabbitmq` hostname resolution (`roles/rabbitmq/tasks/precheck.yml:61-77,151-171`, for the rabbitmq
  hosts only) and the external-database check (`database_checks.yml:7`). There is no N² behaviour. The dominant cost
  at scale is Ansible's per-task overhead across about 77 plays (65 in `site.yml` plus 12 imported from
  `gather-facts.yml` and `nova.yml`). Prechecks plays inherit `serial: kolla_serial` from
  site.yml where it is set.

---

## 6. `destroy` (`ansible/destroy.yml`, role `destroy`, `tools/cleanup-*`)

```yaml
# ansible/destroy.yml:1-5
- name: Apply role destroy
  hosts: all          # includes localhost/[deployment] in the sample multinode inventory
  roles: [destroy]    # no serial, implicit gather_facts, no gather-facts.yml import
```
- CLI: needs `--yes-i-really-really-mean-it` spelled in full (`tools/kolla-ansible:406-424`; `RAW_ARGS` check at
  336-342).
  `--include-images` sets `destroy_include_images=yes`. `--include-dev` sets `destroy_include_dev=yes`, **but see the
  bug in [§11](#11-toolskolla-ansible-cli)**.
- Role flow (`roles/destroy/tasks/main.yml:1-8`): `validate-docker-execute.sh` (`sudo $CONTAINER_ENGINE ps`), then
  `cleanup-containers`, then `cleanup-images --all` (only if `destroy_include_images`, default
  `enable_destroy_images: "no"`, `all.yml:742`), then `cleanup-host` (`become: true`, env vars passed in
  `cleanup_host.yml:5-17`) and, for Octavia health-manager hosts with auto-configured tenant networking, removal of the
  `octavia-interface` service and dhclient config (`cleanup_host.yml:19-40`). The role ignores `kolla_action` and has no
  tags.
- `tools/cleanup-containers`:
  - Safety guard (3-11): **aborts if `nova_libvirt` is running and non-Xen-dom0 qemu processes exist**.
  - If `openvswitch_vswitchd` is among the containers and `neutron_openvswitch_agent` is running: `neutron-ovs-cleanup
    --ovs_all_ports`, then **delete every OVS bridge** (24-30). NOT AVAILABLE: whether the `exec -it` at line 29 fails
    without a TTY under Ansible's `script`, and so whether bridges survive.
  - Stops every **kolla-labelled container** with `docker stop -t 2` (32-33; there are no systemd units in Xena),
    `rm -v -f`s them (36), disconnects them from the host network (38-41), then `volume rm` **every volume mounted by
    them** (14-21, 44). That includes `mariadb`, `rabbitmq`, `nova_compute` (instance disks when the default volume is
    used), `libvirtd`, `kolla_logs` and so on. It also removes the `/var/log/kolla` link (47).
- `tools/cleanup-host`:
  - **Deletes ALL network namespaces** (`ip netns list`, 5-8). This is not limited to kolla's. NOT AVAILABLE: whether
    `ip netns list` prints lines of the form `name (id: N)`; the unquoted `$line` (line 7) would pass those extra
    words to `ip netns delete`.
  - Deletes every link whose `ip -o link` line matches `/tap/`, `/brq/` or `/vxlan/` (10-23).
  - Removes the VIPs from interfaces when `enable_haproxy == yes` (27-35).
  - Copies `/etc/fstab` to `/etc/fstab_backup` (37-38), then for Swift:
    `cat /etc/fstab | grep "/srv/node/d*" | xargs umount`
    (42). This **feeds whole fstab lines to umount** (bug), then deletes those fstab lines (43).
  - `rm -rfv` of custom datadirs when they differ from the default volume names (46-69): glance, nova_compute, gnocchi,
    influxdb, opensearch. For example `nova_instance_datadir_volume` set to a host path means **instance storage is
    wiped**.
  - Runs the OVS-DPDK uninstall script if present (71-76).
  - **`rm -rfv /etc/kolla/*` except `passwords.yml`, `globals.yml`, `globals.d`, `kolla-build.conf`, `config`,
    `certificates`**
    (78-90). The path is hard-coded (`FOLDER_PATH="/etc/kolla"`, 71) and ignores `node_config_directory`. Because
    `localhost` is in `hosts: all`, this also runs on the **deploy host** unless `--limit` excludes it, which deletes
    `admin-openrc.sh` and anything else stored under `/etc/kolla`.
- `tools/cleanup-images`: the Ussuri Python 2 line is fixed (`python3`, line 6). `--all` runs `rmi -f` on every
  kolla-labelled image (60-63, 94).
- Scale and safety: per host, all hosts in parallel (forks), **no serial and no batch protection**. Never run it on
  production
  without `--limit`. For decommissioning, the docs use `stop` plus inventory removal, **not** `destroy`
  (`doc/source/user/adding-and-removing-hosts.rst:140-172,200-224`).
- CI: no Xena CI job runs `destroy` (grep of `tests/*.sh` and `tests/*.yml`).

## 7. `prune-images` (`ansible/prune-images.yml`, role `prune-images`)

```yaml
# ansible/prune-images.yml:1-9
- import_playbook: gather-facts.yml
- name: Apply role prune-images
  hosts: baremetal
  serial: '{{ kolla_serial|default("0") }}'
  gather_facts: false
  roles: [prune-images]
# roles/prune-images/tasks/main.yml:2-4: validate_docker_execute.yml, then prune_images.yml
# roles/prune-images/tasks/prune_images.yml:2-8
docker_prune: {images: yes, images_filters: {label: kolla_version}, timeout: "{{ docker_image_prune_timeout }}"}  # default 300
```
- CLI needs `--yes-i-really-really-mean-it` (`tools/kolla-ansible:498-509`); the docs call it pruning "orphaned Docker
  images" (`doc/source/user/operating-kolla.rst:212-213`).
- FACT: `docker_prune` is no longer an ansible-core module; ansible-core redirects it to `community.docker.docker_prune`
  (ansible-core 2.11.12 `lib/ansible/config/ansible_builtin_runtime.yml:745-746`). That collection is not in the
  sources, and neither kolla-ansible (`requirements.yml`) nor ansible-collection-kolla (`galaxy.yml`,
  `dependencies: {}`)
  declares it. NOT AVAILABLE: whether `images: yes` removes only dangling images (as the Ussuri module did), and so
  whether **old-release images (for example `wallaby` after an upgrade to `xena`) are kept**. To remove images of an old
  release explicitly, `tools/cleanup-images --image-version <value>` removes images whose `kolla_version` label equals
  that value (`tools/cleanup-images:57-58`); what value the images carry is NOT AVAILABLE here. Manual `docker rmi`
  also works.
- NOT AVAILABLE: whether Docker would prune an image that a container uses (Docker behaviour). Cost is one Docker API
  call per host, plus the full `gather-facts.yml` (which is not needed by the role, but is imported and pays the --limit
  fact cost from [§4](#4-ansiblegather-factsyml-confirmed-and-its-cost-model)).
- CI: not covered (grep of `tests/`).

## 8. `post-deploy` (`ansible/post-deploy.yml`)

- One play on `hosts: localhost`, implicit fact gathering (`post-deploy.yml:1-17`):
  - templates `roles/common/templates/admin-openrc.sh.j2` to `{{ node_config }}/admin-openrc.sh` with `become: true`,
    owned by the invoking user's uid/gid, mode `0600` (`:5-12`), and, with `enable_octavia`, the Octavia openrc
    (`:14-17`). `node_config` = `CONFIG_DIR`, default `/etc/kolla` (`all.yml:10`).
  - Xena writes no `clouds.yaml` and creates no `/etc/openstack` (the playbook has no such task; the `common` role
    templates hold no `clouds.yaml.j2`).
- Contents: `OS_PASSWORD={{ keystone_admin_password }}` in plaintext, `OS_AUTH_URL={{ keystone_admin_url }}/v3` (the
  Keystone **admin** endpoint on port 35357, `all.yml:368-369,870`), `OS_INTERFACE=internal`, and optional `OS_CACERT`
  from `kolla_admin_openrc_cacert` (`admin-openrc.sh.j2:1-25`).
- No `kolla_action` is passed (`tools/kolla-ansible:452-455`). Cost is O(1) and it is safe to re-run. **`destroy`
  deletes the file on the deploy host** ([§6](#6-destroy-ansibledestroyyml-role-destroy-toolscleanup-)).

## 9. `mariadb_backup.yml` and `mariadb_recovery.yml` (playbook level only)

```yaml
# ansible/mariadb_backup.yml:1-7
- name: Backup MariaDB
  hosts: mariadb
  roles: [{ role: mariadb, tags: mariadb, when: enable_mariabackup | bool }]
# ansible/mariadb_recovery.yml:1-9
- name: Recover mariadb
  hosts: mariadb
  roles: [{ role: mariadb, tags: mariadb, when: enable_mariadb | bool }]
  vars: { mariadb_recover: true }
```
- CLI: `mariadb_backup` passes `-e kolla_action=backup -e mariadb_backup_type={full|incremental}`. `mariadb_recovery`
  passes `-e kolla_action=deploy` (`tools/kolla-ansible:391-400`). The Ussuri `-e common_run=true` is gone (grep for
  `common_run` in kolla-ansible is empty): `common` is its own play in `site.yml` (`site.yml:91-102`), and these two
  playbooks hold only the mariadb play, so `common` does not run.
- Neither playbook imports `gather-facts.yml`, and neither has `serial`. Implicit full fact gathering covers the
  **mariadb hosts only**.
- Backup runs only on `mariadb_backup_host` = `groups[mariadb_shard_group][0]` (`roles/mariadb/defaults/main.yml:110`,
  `group_vars/all.yml:390`), and only where `mariadb_backup_possible` (`roles/mariadb/defaults/main.yml:114`;
  `roles/mariadb/tasks/backup.yml:21-23`). It requires `enable_mariabackup: yes` (default `no`, `all.yml:674`).
  Otherwise every task is skipped silently.
- **Image-tag pitfall:** does not apply in Xena. The backup container uses `mariabackup_image_full`
  (`roles/mariadb/tasks/backup.yml:9`), and `openstack_tag` is `openstack_release` plus an empty suffix, with no
  dependency on facts registered only in `site.yml` (`group_vars/all.yml:545-548`; grep for `kolla_centos_release` is
  empty).
- CI: `mariadb_recovery` is tested with `--tags mariadb --skip-tags common` (`tests/test-mariadb.sh:21-25`).
  `mariadb_backup` is
  not tested in CI (grep of `tests/`).

## 10. `certificates.yml` (playbook level)

```yaml
# ansible/certificates.yml:1-11
- import_playbook: gather-facts.yml
  when: kolla_enable_tls_backend | default(false) | bool or rabbitmq_enable_tls | default(false) | bool
        or certificates_generate_libvirt | default(libvirt_tls) | default(false) | bool
- name: Apply role certificates
  hosts: localhost
  roles: [certificates]
```
- It runs on the deploy host only. Facts of all hosts are needed for the backend certificate's SAN list, which loops
  over
  `groups['tls-backend']` with `kolla_address` (`roles/certificates/templates/openssl-kolla-backend.cnf.j2:16-17`).
- FACT: every openssl step is guarded with `creates:` (for example `generate-backend.yml:21,32,48`;
  `generate.yml:28,39,55,98,109,125`),
  so re-runs never regenerate. **FACT:** after adding a `tls-backend` (controller) host, the backend cert keeps its old
  SANs until `backend.csr`/`backend.crt` are deleted by hand. The SAN config is re-templated
  (`generate-backend.yml:8-14`), but the CSR and certificate steps are skipped while those files exist (`:23-32,34-48`;
  the `command` module exits without running when the `creates` path exists, ansible-core 2.11.12
  `lib/ansible/modules/command.py:338-353`). The CLI marks this command "For Development Only"
  (`tools/kolla-ansible:171`).

---

## 11. `tools/kolla-ansible` CLI

- **`--tags`, `--skip-tags`, `--limit`, `--forks`, `-e`, `--vault-*`, `--check`/`-C` and `--diff`/`-D`** are
  global
  options appended to `EXTRA_OPTS` (`tools/kolla-ansible:264-282,312-351`), so **every subcommand accepts `--tags`**.
  Whether they mean anything depends on the playbook: `kolla-host.yml` only has the `baremetal` tag, and
  `destroy`/`prune-images`/`post-deploy` have no role tags. The extra environment variable `EXTRA_OPTS` is honoured
  (`:240`).
- **Inventory:** `-i` may be given several times (`:254-257`); each value is appended as `--inventory` (`:528-530`).
  Without `-i`, no inventory is passed: the default `INVENTORY` set at `:237` is never used, and ansible-core falls back
  to
  its configured default (`/etc/ansible/hosts` unless configured, ansible-core 2.11.12
  `lib/ansible/config/base.yml:754-756`).
- **`kolla_serial`:** `ANSIBLE_SERIAL=${ANSIBLE_SERIAL:-0}` (`:272-274`, comment: "Serial is not recommended and
  disabled by
  default"). It is passed **only** by `upgrade` (`:506`) and `reconfigure` (`:515`) as
  `-e kolla_serial=${ANSIBLE_SERIAL}`.
  Because that `-e` is appended **after** the user's `--extra` options, Ansible's last-wins rule for extra-vars
  (ansible-core 2.11.12 `lib/ansible/utils/vars.py:185-206`) means
  **`kolla-ansible reconfigure -e kolla_serial=1` silently runs with `0`**. Use
  `ANSIBLE_SERIAL=1 kolla-ansible reconfigure`.
  `kolla-ansible upgrade -e kolla_serial=1` is overridden the same way (`:514`); use `ANSIBLE_SERIAL=1` there too.
  For every other command, `-e kolla_serial=...` works. Plays that **ignore** `kolla_serial` are listed below.
  - `site.yml`: "Group hosts based on configuration", prechecks, and cyborg, whose play reads
    `serial: '{{ serial|default("0") }}'` (`site.yml:940`). The mariadb and rabbitmq plays have no `serial`
    (`site.yml:409-417,474-513`); their restarts come from the handlers in waves. The two imported gather-facts plays do use `kolla_serial` (`gather-facts.yml:7,31`), as do all `nova.yml`
    plays.
  - `destroy.yml`, `mariadb_backup.yml`, `mariadb_recovery.yml`, `post-deploy.yml`, `certificates.yml`, `bifrost.yml`
    (grep `serial:` count 0).
- **Bug: `--ask-vault-pass`** (`:382-385`):
  ```bash
  (--ask-vault-pass)
          VERBOSITY="$EXTRA_OPTS --ask-vault-pass"
  ```
  It should append to `EXTRA_OPTS`. Effects: any `-v` given **before** it is lost, and all `EXTRA_OPTS` collected so far
  (including the `EXTRA_OPTS` environment variable) are **repeated** after the playbook path (`:588`). Usually harmless,
  because
  the duplicated `-e`, `--tags` and `--limit` values are identical, but verbosity silently disappears.
- **Bug: `--include-dev`** is declared `include-dev:` (requires an argument) in `LONG_OPTS` (`:267`) but handled as a
  flag with
  `shift 1` (`:346-349`). getopt swallows the next word as its argument.
  `destroy --include-dev --yes-i-really-really-mean-it`
  only works by accident (the swallowed word is then re-parsed). `destroy --include-dev -i inv` mis-parses, and a
  trailing
  `--include-dev` errors out.
- **Bug/limitation:** `CMD="ansible-playbook $CONFIG_OPTS $EXTRA_OPTS $PLAYBOOK $VERBOSITY"` runs unquoted (`:138,588`).
  It is word-split (no spaces are possible inside `-e` JSON values) and pathname-expanded (for example
  `--limit compute[0-1]`
  could glob-match a file in the current directory).
- Environment check: refuses Ansible outside 2.10–2.11 (`:71-72,74-77`) and requires `kolla_ansible` importable by
  Ansible's Python (`:46-51`).
- Confirmation guard: `destroy`, `stop` and `prune-images` require `--yes-i-really-really-mean-it` (`:467,528,553`).
  `bootstrap-servers` (which can restart Docker everywhere) has **no** confirmation.

---

## 12. Ansible configuration and documented tuning

- FACT: **no `ansible.cfg` ships for users.** Repo-wide search found the CI and dev files below, plus a documentation example:
  - `tests/templates/ansible.cfg.j2:1-9` (CI): `callback_plugins`, `host_key_checking = False`,
    `inject_facts_as_vars = False`;
    `[ssh_connection] pipelining = True`, `retries = 3`. No `ssh_args` or ControlPersist.
  - `contrib/dev/vagrant/bootstrap.sh:250-257` (dev): `forks=100`, `remote_user = root`, `scp_if_ssh=True`.
- Documentation recommendations:
  - `doc/source/user/quickstart.rst` points to `kolla-ansible install-deps` for the collection (`quickstart.rst:264-271`)
    and suggests an `/etc/ansible/ansible.cfg` with `[defaults]` `host_key_checking=False`, `pipelining=True`,
    `forks=100` (`quickstart.rst:248-264`).
  - `doc/source/user/ansible-tuning.rst`:
    - SSH pipelining `[ssh_connection] pipelining = True` (8-18).
    - `forks = 20` as an example; "experiment to find out the CPU, memory and IO limits" (20-34).
    - Fact caching: `gathering = smart`, `fact_caching = jsonfile`, `fact_caching_connection = /tmp/ansible-facts`, and
      an
      optional `fact_caching_timeout` (36-66); populating the cache with `kolla-ansible gather-facts` before a `--limit`
      run (68-85).
    - `inject_facts_as_vars = False` (87-104). FACT: the Xena playbooks, the collection roles and the filters
      reference
      facts only through `ansible_facts` (grep for `ansible_[a-z_]+` other than `ansible_facts` returns only magic
      variables and kolla's own `ansible_version_min/max/host`), so this is safe for this tree.
    - Fact filtering `kolla_ansible_setup_filter: "ansible_[!qt]*"`, "reported to be as large as 18x" (106-129).
    - `kolla_ansible_setup_gather_subset: "all,!facter"` (131-141).
  - **Not documented anywhere in `doc/source`:** ControlPersist/`ssh_args`, mitogen, `strategy` (free/linear),
    `ANSIBLE_SERIAL`
    or `serial` for scale. The only `kolla_serial` mention is `bootstrap-servers.rst:83`. Large-scale guidance amounts
    to
    `--limit` per cell (`doc/source/reference/compute/nova-cells-guide.rst:376-394,426-449`) and the tuning page above.

---

## 13. Day-2 and scale knobs: `etc/kolla/globals.yml` and `ansible/group_vars/all.yml`

Defaults live in `all.yml` and, for bootstrap knobs, in the ansible-collection-kolla role defaults. `globals.yml` shows
commented examples. **Several Docker knobs are not listed in globals.yml at all** (`docker_log_max_*`,
`docker_disable_*`,
`docker_custom_config`, `docker_custom_option`, `docker_graceful_timeout`, `docker_restart_policy`, `docker_*_proxy`;
grep), but they can still be overridden there.

| Knob | Default (file:line) | Day-2 / scale relevance |
|---|---|---|
| `kolla_ansible_setup_filter` / `kolla_ansible_setup_gather_subset` | `omit` (`all.yml:31,37`; `globals.yml:16,22`) | Fact size and time per host. Biggest win on computes with many tap/qvo interfaces. |
| `config_strategy` | `COPY_ALWAYS` (`all.yml:43`; `globals.yml:28`) | Containers re-copy config at every start, so a container that starts again after a Docker restart or reboot applies pending rendered config ([§2.4](#24-blast-radius-of-a-restart)) |
| `openstack_release` / `openstack_tag` / `openstack_tag_suffix` | `xena` / `<release><suffix>` / `""` (`all.yml:545-548`; `globals.yml:37-43`) | Image tag. Does not depend on `site.yml`-only facts ([§9](#9-mariadb_backupyml-and-mariadb_recoveryyml-playbook-level-only)). |
| `docker_registry`, `docker_registry_insecure`, `docker_namespace` | `quay.io` / `no` / `openstack.kolla` (`all.yml:103-107`; `globals.yml:79-86`, whose commented `docker_namespace` example is `kolla`) | `insecure-registries` follows the registry only when `docker_registry_insecure` is true (`baremetal/tasks/post-install.yml:77-82`): then changing `docker_registry` rewrites daemon.json and restarts Docker on every host at the next bootstrap-servers |
| `docker_log_max_file` / `docker_log_max_size` | `"5"` / `"50m"` (`all.yml:118-119`) | daemon.json, so a change means a restart |
| `docker_disable_default_iptables_rules` / `_network` / `ip_forward` | **`"yes"`** x3 (the last two follow the first, `all.yml:113-115`) | daemon.json, so a change means a restart. The first also drops `iptables` from the host package lists (`baremetal/defaults/main.yml:75,84`). |
| `docker_storage_driver` / `docker_runtime_directory` / `docker_custom_config` | `""` / `""` / `{}` (on openEuler `{"exec-opts": ["native.umask=normal"]}`) (`baremetal/defaults/main.yml:54,56`, `all.yml:108`) | In daemon.json (restart). `docker_custom_option` (`baremetal/defaults/main.yml:56`) is deprecated but still written to the systemd drop-in, which Kolla does not apply ([§2.2](#22-why-docker_reloaded-never-triggers-a-restart)). |
| `docker_http_proxy` / `docker_https_proxy` / `docker_no_proxy` | `""` (`baremetal/defaults/main.yml:59-61`) | systemd drop-in, **never applied by Kolla** ([§2.2](#22-why-docker_reloaded-never-triggers-a-restart)) |
| `docker_apt_package_pin` / `docker_yum_package_pin` | `""` (`baremetal/defaults/main.yml:11,19`) | Pins the Docker engine version; the package task stays `state: present` |
| `docker_restart_policy` / `docker_restart_policy_retry` | `unless-stopped` / `10` (`all.yml:122,125`) | Passed to Docker as each container's restart policy (`ansible/library/kolla_docker.py:826-836`; not compared, so a change reaches only recreated containers, `:21`); whether containers return after a daemon restart or reboot is NOT AVAILABLE ([§2.4](#24-blast-radius-of-a-restart)) |
| `docker_graceful_timeout` | `60` (`all.yml:145`) | **Applied**: `kolla_docker` stops use it ([Repository architecture §6](../../concepts/repository-architecture.md#6-custom-modules--container-lifecycle-via-kolla_docker)). The stop timeout of a daemon restart is NOT AVAILABLE ([§2.4](#24-blast-radius-of-a-restart)). |
| `docker_client_timeout` | `120` (`all.yml:110`; `globals.yml:89`) | **Applied**: passed in `docker_common_options` (`all.yml:158`) and used as the Docker client timeout ([Repository architecture §6](../../concepts/repository-architecture.md#6-custom-modules--container-lifecycle-via-kolla_docker); `ansible/library/kolla_docker.py:288`) |
| `docker_configure_for_zun` / `containerd_configure_for_zun` | `no` (`all.yml:128,134`) | Zun hosts: daemon.json includes **all etcd hosts**, and the containerd config is overwritten and restarted |
| `customize_etc_hosts`, `create_kolla_user`, `disable_firewall`, `change_selinux`/`selinux_state`, `enable_docker_repo`, `virtualenv` | True, **True**, True, True/permissive, true (not openEuler), none (`baremetal/defaults/main.yml:40,42,48-53`, `baremetal/defaults/main.yml:3`, `docker_sdk/defaults/main.yml:21`) | Host mutations made by bootstrap-servers ([§1](#1-ansiblekolla-hostyml-the-bootstrap-servers-command)) |
| `enable_nova_libvirt_container` | `true` for kvm/qemu (`all.yml:724`) | Removes host libvirt packages (and `iscsi-initiator-utils` on RedHat) and disables the libvirtd AppArmor profile during bootstrap. `enable_chrony` does not exist in Xena (grep). |
| `neutron_plugin_agent` | `openvswitch` (`all.yml:268`; `globals.yml:158`) | Drives OVS and agent containers on every compute |
| `enable_neutron_dvr` / `neutron_compute_dvr_mode` / `computes_need_external_bridge` | `no` / `dvr` / derived (`all.yml:685,1001-1002`; `globals.yml:371`) | DVR puts L3 and metadata agents on **every compute**, and an external bridge per compute |
| `enable_neutron_agent_ha` | `no` (`all.yml:687`; `globals.yml:373`) | L3/DHCP agent HA on network nodes |
| `enable_neutron_provider_networks` | `no` (`all.yml:689`; `globals.yml:375`) | External bridge on computes |
| `nova_compute_virt_type` | `kvm` (`all.yml:1029`; `globals.yml:564`) | `nova_libvirt` is enabled for kvm and qemu |
| `enable_nova_ssh` | `yes` (`all.yml:698`) | nova_ssh container per compute (cold migration and resize) |
| `enable_cells` | `no` (`all.yml:612`; `globals.yml:297`) | Cell sharding for scale, together with `--limit cellNN` (nova-cells guide) |
| `openstack_service_workers` / `openstack_service_rpc_workers` | `min(vcpus,5)` / `min(vcpus,3)` (`all.yml:565-566`) | Caps API and RPC workers on large controllers (62 references in role templates and defaults, grep) |
| `database_max_pool_size` / `database_connection_recycle_time` | `1` / `10` (`all.yml:95-96`) | oslo.db pool per worker (used in the templates of 30 roles, grep) |
| `openstack_logging_debug` | `False` (`all.yml:549`; `globals.yml:271`) | Log volume. Combine with docker log rotation. |
| `enable_fluentd` / `enable_central_logging` | `yes` / `no` (`all.yml:628,613`) | Per-host fluentd container |
| `set_sysctl` / `kolla_sysctl_conf_path` | `yes` / `/etc/sysctl.conf` (`all.yml:569,572`) | Host sysctl writes from service `config-host.yml` (and the one bootstrap sysctl on RedHat) |
| `skip_stop_containers` | `[]` (`all.yml:778`) | Protects containers from `kolla-ansible stop` |
| `enable_destroy_images` | `no` (`all.yml:742`; `globals.yml:312`) | Whether destroy also removes images |
| `enable_mariabackup` | `no` (`all.yml:674`; `globals.yml:363`) | Must be `yes` or `mariadb_backup` silently does nothing |
| `kolla_enable_tls_backend` | `no` (`all.yml:848`) | Pulls `gather-facts.yml` into `certificates` |
| `keepalived_virtual_router_id` | `51` (`all.yml:187`; `globals.yml:181`) | Must be unique per L2 segment in multi-region setups |
| `<container>_dimensions` | `default_container_dimensions` (`all.yml:166-171`: nofile 1048576 on RedHat-family major version 9, else `{}`), combined per role (e.g. `roles/nova-cell/defaults/main.yml:246`); `globals.yml:184-193` | CPU, memory and ulimit limits per container |

---

## 14. Register of open questions (NOT AVAILABLE, or answered from code)

| # | Question | Status | What the code shows |
|---|---|---|---|
| H1 | Does daemon-reload report changed in Ansible 2.8? | **Answered from code** (FACT) for the Ansible that Xena runs: no. Ansible 2.8 is not supported by Xena, which accepts 2.11–2.12 (`tools/kolla-ansible:58-59`) | ansible-core 2.11.12 `lib/ansible/modules/systemd.py:377-387` runs `daemon-reload` with `changed=False`; `changed` is set only at `:468,510,542`, so `docker_reloaded.changed` never makes the "Restart docker" task run ([§2.2](#22-why-docker_reloaded-never-triggers-a-restart)) |
| H2 | Does an interrupted bootstrap leave docker masked on Debian/Ubuntu, so that docker does not start after reboot? | Symlink left in place unless the recovery block `baremetal/tasks/install.yml:118-146` or the "Start docker" task `baremetal/tasks/post-install.yml:228-233` (both `masked: no`) already ran: FACT. Effect at reboot: NOT AVAILABLE | No `rescue`/`always` in the roles; a failed host runs no further task (ansible-core 2.11.12 `lib/ansible/executor/play_iterator.py:435-445`); systemd boot behaviour is not in the sources ([§2.3](#23-the-debianubuntu-mask-window)) |
| H3 | Does one fact-less baremetal host abort bootstrap-servers on all hosts (`/etc/hosts` task)? | **Answered from code** (FACT): yes, for a host outside `bifrost` with no gathered or cached facts | Empty `ansible_facts`, `kolla_address` raises on that host's line, and every host renders every line ([§3](#3-etchosts-generation)) |
| H4 | Does an unreachable non-limited host break `--limit` runs through delegated facts? | **Answered from code** (FACT): yes, unless its facts are cached | Its delegated item returns `unreachable`, which removes the limited host from the run ([§4](#4-ansiblegather-factsyml-confirmed-and-its-cost-model)) |
| H5 | What is the wall time of `--limit` fact gathering? | NOT AVAILABLE | Each limited host runs about N/L delegated `setup` calls one after another, L hosts in parallel ([§4](#4-ansiblegather-factsyml-confirmed-and-its-cost-model)) |
| H6 | What stop timeout does a Docker daemon restart apply to Kolla containers? | NOT AVAILABLE | `kolla_docker` sets no `StopTimeout`; `docker_graceful_timeout` reaches `kolla_docker` stops only ([§2.4](#24-blast-radius-of-a-restart)) |
| H7 | Does a simultaneous Docker restart on all controllers need `mariadb_recovery`? | NOT AVAILABLE | All hosts whose daemon.json changed restart Docker in the same "Restart docker" task (`baremetal/tasks/post-install.yml:235-241`) unless `kolla_serial` is set; the image has no Galera recovery logic ([§2.4](#24-blast-radius-of-a-restart)) |
| H8 | Do QEMU guests survive a nova_libvirt container restart? | NOT AVAILABLE | `pid_mode: host`, `cgroupns_mode: host` and a `/sys/fs/cgroup` bind mount ([§2.4](#24-blast-radius-of-a-restart)) |
| H9 | Does `kolla-libvirt-guests.service` (optional) shut guests down on a Docker restart? | NOT AVAILABLE | `kolla-libvirt-guests-docker.service` has `Requires=docker.service`; `ExecStop` runs `libvirt-guests.sh shutdown` ([§2.4](#24-blast-radius-of-a-restart)) |
| H10 | Does an option set both in the drop-in and in daemon.json make dockerd fail at the next restart? | NOT AVAILABLE | The role writes both files and restarts Docker only for daemon.json changes ([§2.2](#22-why-docker_reloaded-never-triggers-a-restart)) |
| H11 | Does `apparmor_parser -R` fail on an already-unloaded profile (second run)? | **Does not arise** (FACT): the task links the profile into `/etc/apparmor.d/disable/` and is skipped once that link exists | `baremetal/tasks/post-install.yml:156-179`. Whether `apparmor_parser -R` fails on an unloaded profile remains NOT AVAILABLE, but the role does not run it twice ([§1.3](#13-task-by-task-post-installyml)) |
| H12 | Do mariadb_backup and mariadb_recovery use the un-suffixed tag on CentOS Stream? | **Does not apply** (FACT) | Xena has no `-centos8s` suffix logic or `kolla_centos_release`; the backup container uses `mariabackup_image_full` (`roles/mariadb/tasks/backup.yml:9`) and `openstack_tag` is `openstack_release` plus an empty suffix (`group_vars/all.yml:545-548`) ([§9](#9-mariadb_backupyml-and-mariadb_recoveryyml-playbook-level-only)) |
| H13 | Is the backend TLS cert regenerated for new hosts? | **Answered from code** (FACT): no | `creates:` guards on the CSR and certificate steps ([§10](#10-certificatesyml-playbook-level)) |
| H14 | Does `kolla-ansible bootstrap-servers --check --diff --limit X` (or `EXTRA_OPTS="--check --diff"`) preview daemon.json changes safely? | NOT AVAILABLE | The CLI has `--check`/`--diff` (`tools/kolla-ansible:274-282`). In check mode `copy` reports changed (with a diff) without writing (ansible-core 2.11.12 `lib/ansible/plugins/action/copy.py:285-294`), the systemd module runs no action (`lib/ansible/modules/systemd.py:384,474,511,543`), and `command` tasks without `creates`/`removes` are skipped (`lib/ansible/modules/command.py:356-368`); the collection modules used by the role (`ufw`, `selinux`, `sysctl`, `authorized_key`, `git_config`) are outside the sources |
| H15 | Do running containers see `/etc/hosts` updates? | NOT AVAILABLE | The task edits the host's `/etc/hosts` only ([§3](#3-etchosts-generation)) |
| H16 | Does the `ansible_[!qt]*` filter break hosts whose api/tunnel interface starts with q or t? | **Answered from code** (FACT): yes | The filter is matched against fact names, and `kolla_address` raises for a missing interface ([§4](#4-ansiblegather-factsyml-confirmed-and-its-cost-model)) |

## 15. Operational recommendations from this code

1. Before any `bootstrap-servers` re-run on production, render the target daemon.json and compare it with the hosts
   (`kolla-ansible bootstrap-servers --check --diff --limit <one host>`; whether check mode makes this safe is NOT
   AVAILABLE, H14). Expect a difference on the first Xena run of a host bootstrapped by another release. If it
   differs, run with `-e kolla_serial=1`, or with `--limit` per controller and in compute batches, keeping Galera
   and RabbitMQ quorum.
2. Do not rely on the systemd drop-in (`docker_*_proxy`, Zun options) being applied by Kolla. Put options in
   `docker_custom_config` (daemon.json) so changes are applied, and are applied visibly; schedule a controlled Docker
   restart after changing proxy settings.
3. After any failed or interrupted run on Debian/Ubuntu, check for a masked `docker.service`, and compare daemon.json
   with
   the running daemon: a host that failed after "Write docker config" and before "Restart docker" has a new daemon.json
   that no later run will apply.
4. Set `disable_firewall: false`, `change_selinux: false` and the package-removal lists (`ubuntu_pkg_removals`,
   `redhat_pkg_removals`) explicitly if the hosts are managed by other tooling. Check `open-iscsi` and
   `iscsi-initiator-utils` before the first run on hosts that use host iSCSI. Set `create_kolla_user: false` if the
   `kolla` user and its passwordless sudo are not wanted (both default to true).
5. At scale, enable jsonfile fact caching with `gathering = smart`, `inject_facts_as_vars = False` and a setup filter,
   and
   fill the cache with `kolla-ansible gather-facts` before `--limit` runs. Without them, `--limit` runs gather facts for
   the whole inventory, one host at a time per limited host.
6. Use `ANSIBLE_SERIAL` (not `-e kolla_serial`) for `reconfigure` and `upgrade`. Always pass `-i`.
7. Never run `destroy` without `--limit`. Exclude the deploy host (`--limit '!localhost'`) unless you want its
   `/etc/kolla` wiped.

## Related

- [verification and errata for all sheets](index.md#verification-and-errata)
- [service index](../../components/index.md)
- [everything marked NOT AVAILABLE](../../troubleshooting/what-is-not-known.md)
