---
title: Reconfigure Neutron
description: "What -t neutron reconfigure runs in 2026.2 on controllers, network nodes and every compute, which overrides restart which agents, and network impact."
tags: [neutron, openvswitch, ovn, reconfigure, genconfig, limit, one-shot]
impact: [restarts-on-drift, critical]
---

# Reconfigure Neutron

What `kolla-ansible -t neutron reconfigure` does in 2026.1: it runs the loadbalancer play (neutron-server frontend) and
the neutron play on `neutron-server`, every agent group, every compute and `manila-share`. The page gives the restart
set per change and what is known of the impact on networking.

The scenario sections are written for the [assumed deployment](index.md#assumed-deployment); the page uses the
definition of [drift](index.md#drift) and the notion of [code guarantees and environment
dependence](index.md#code-guarantees-and-environment-dependence).

> [!NOTE]
> **Key answers**
>
> - **`-t neutron reconfigure` ([§2 to §5](#2-execution-and-targets))** targets every compute, all hosts in one batch,
>   and still runs the `bootstrap_neutron` DB-sync container on every reconfigure [CODE]
>   ([§2](#2-execution-and-targets)).
> - **Since 2025.1** [CODE] ([§3](#3-what-restarts-code)): a change restarts only the containers whose own files
>   or definition changed (an `ml2_conf.ini` override restarts `neutron_server` alone); `reconfigure` cannot be batched,
>   so use `deploy -t neutron -e kolla_serial=N` or `--limit` ([F19](../reference/findings.md#f19)); Linux Bridge is
>   gone, and since 2026.2 so are the legacy upgrade path, Infoblox and the OVN DHCP agent; the first 2026.2 run recreates every neutron container (no `/etc/localtime` mount, new `TZ`, [F35](../reference/findings.md#f35)). What an agent restart does to existing connectivity
>   is [NOT AVAILABLE] ([§4](#4-impact-on-networking)).

> [!WARNING]
> [R6](../risk/risk-register.md#r6): with `enable_neutron_agent_ha` and `neutron_agents_wrappers: "no"` (**changed in
> 2026.1:** the wrappers are on by default), the L3
> agent wrapper runs `neutron-netns-cleanup` before the agent starts, at every `neutron_l3_agent` restart; what that
> command deletes is [NOT AVAILABLE] — see [§4](#4-impact-on-networking).

## 1. Commands

### 1.1 Neutron

```bash
kolla-ansible reconfigure -i multinode -t neutron                        # server + all agents (+ computes), one batch
kolla-ansible deploy -i multinode -t neutron --limit network01            # one network node at a time
kolla-ansible deploy -i multinode -t neutron -e kolla_serial=10           # batches of 10 hosts
kolla-ansible deploy -i multinode -t openvswitch --limit compute042       # OVS on one host
```

- `-t neutron` targets every compute (the neutron play includes `compute`, `site.yml:685-705`).
- **Since 2025.1:** `reconfigure` passes `kolla_serial=0` after your own `-e`, so it always takes every host of
  the play at once (`kolla_ansible/cli/commands.py:143-155`; [F19](../reference/findings.md#f19)). `deploy` runs the
  same neutron tasks (`roles/neutron/tasks/reconfigure.yml:2-3`) and accepts `kolla_serial` ([Write config first, apply
  in controlled batches §1.2](controlled-batches.md#12-rolling-runs-with-kolla_serial-not-with-reconfigure)).
- Network nodes should be done one at a time. With `enable_neutron_agent_ha`, the L3 agent wrapper runs
  `neutron-netns-cleanup` before the agent starts, at every `neutron_l3_agent` restart; what that command deletes is
  [NOT AVAILABLE] ([R6](../risk/risk-register.md#r6)).

## 2. Execution and targets

`kolla-ansible -t neutron reconfigure` runs:

1. the loadbalancer play (neutron-server frontend; `site.yml:147-162`, neutron include `site.yml:307-312`). **Since
   2025.1:** both frontends add `option httpchk`, **since 2026.1** to `GET /healthcheck`
   (`roles/neutron/defaults/main.yml:20-22`, `:31-33`), and the
   frontend file is written without restarting HAProxy under `-t neutron`
   ([F18](../reference/findings.md#f18));
2. the neutron play on `neutron-server`, every agent group, **every compute** and `manila-share`, with
   `serial: kolla_serial` (forced to `0` by `reconfigure`) and `max_fail_percentage` (default `100`)
   (`site.yml:685-705`).

Per host the steps are (`roles/neutron/tasks/deploy.yml:2-31`; `roles/neutron/tasks/reconfigure.yml:2-3` imports that
file):

- **the ML2 plugin check:** container facts for `neutron_openvswitch_agent`/`ovn_controller` and the OVN DB volumes;
  it fails the host if the running agent type does not match `neutron_plugin_agent`
  (`roles/neutron/tasks/neutron_plugin_agent_check.yml:2-39`). **Since 2025.1:** the OVN condition reads the volume
  facts at a key the module no longer returns ([Neutron](../components/neutron.md#known-limits-and-open-points));
- **register** (run_once): it grants the neutron user the `service` role in the `service` project
  (`roles/neutron/tasks/register.yml:2-9`, `roles/neutron/defaults/main.yml:905-908`);
- **config-host:** the kernel modules on L3 and Open vSwitch agent hosts (`roles/neutron/tasks/config-host.yml:2-13`);
  an IPv6 check on every host, whose result no task reads (`roles/neutron/tasks/config-host.yml:15-18`); the
  `gc_thresh` sysctl values on L3 agent hosts when `set_sysctl` (default `yes`, `group_vars/all/common.yml:370`), through the
  `sysctl` role (`roles/neutron/tasks/config-host.yml:20-34`, `roles/sysctl/tasks/main.yml:1-21`,
  `group_vars/all/common.yml:373`) [CODE];
- **config, check-containers**, the fake-driver config when `enable_nova_fake`, **bootstrap**, then a flush of the
  handlers (`roles/neutron/tasks/deploy.yml:15-31`).

`common` does not run under `-t neutron`: **since 2026.1**, the former role is now four plays, `logs` and `kolla_toolbox` tagged `common`, `cron` and
`fluentd` not (`site.yml:84-140`, `site.yml:93`, `site.yml:108`). The bootstrap
step always runs the Neutron DB and user/grant tasks (`mysql_db`/`mysql_user` via kolla_toolbox, run_once, delegated to
neutron-server[0], skipped only with `use_preconfigured_databases`, `roles/neutron/tasks/bootstrap.yml:2-38`) [CODE],
so MariaDB must be reachable.

**Still holds in 2026.2:** the `bootstrap_neutron` DB-sync container has no `when`, so it runs on every `reconfigure`
(and `deploy`), run_once on neutron-server[0] (`roles/neutron/tasks/bootstrap.yml:40-41`,
`roles/neutron/tasks/bootstrap_service.yml:2-21`). The expand/contract path runs only on `upgrade` (`roles/neutron/tasks/upgrade.yml:1-6`; since 2026.2 there is no
`neutron_enable_rolling_upgrade` switch). The container runs
`neutron-db-manage --subproject neutron upgrade head`, then the same for each enabled subproject in
`NEUTRON_BOOTSTRAP_SERVICES` (kolla `kolla/docker/neutron/neutron-server/extend_start.sh:5-13`;
`roles/neutron/defaults/main.yml:728-738`, `:777`). What a no-op `upgrade head` does to a running neutron-server is
[NOT AVAILABLE].

## 3. What restarts [CODE]

**Since 2025.1:** no config task notifies; `service-check-containers` notifies `Restart <service> container` for
each container whose `compare_container` reported a change (`roles/neutron/tasks/check-containers.yml:2-4`; [Tags
§2.4](../risk/tags.md#24-loop-notify-is-gone-since-20251-code)). A file change restarts a container only if that file is
copied into it by its `config.json`, which `kolla_set_configs --check` compares.

| Change | Restarted | Source |
|---|---|---|
| `/etc/kolla/config/neutron/ml2_conf.ini` (meant for the server) | neutron_server and its RPC, periodic and OVN maintenance workers (controllers). **Since 2025.1:** no longer the other neutron containers of a host that runs neutron-server. `openvswitch_agent.ini` does not merge `ml2_conf.ini`, so the agents on computes and network nodes do not restart | `roles/neutron/tasks/config.yml:129-161`; `roles/neutron/tasks/check-containers.yml:2-4` |
| `/etc/kolla/config/neutron/openvswitch_agent.ini` | neutron_openvswitch_agent on all computes and network nodes | `roles/neutron/tasks/config.yml:149-161` |
| `/etc/kolla/config/neutron.conf` (also `global.conf`, `neutron/<host>/neutron.conf`) | every neutron container on every host (all but neutron_tls_proxy render `neutron.conf`) | `roles/neutron/tasks/config.yml:59-95` |
| `/etc/kolla/config/neutron/<service>.conf`, e.g. `neutron/neutron-openvswitch-agent.conf` | that container only, on every host that runs it | `roles/neutron/tasks/config.yml:89` |
| Files in `/etc/kolla/config/neutron/plugins/` | neutron_server, and neutron_openvswitch_agent on every host that runs one, computes included | `roles/neutron/tasks/config.yml:12-23`, `roles/neutron/tasks/config.yml:376-395` |
| `/etc/kolla/config/neutron/fwaas_driver.ini`, with `enable_neutron_fwaas` | neutron_server and neutron_l3_agent (no per-host override file) | `roles/neutron/tasks/config.yml:251-270` |
| `/etc/kolla/config/neutron/neutron_taas.conf` (or `neutron/<host>/neutron_taas.conf`), with `enable_neutron_taas` | neutron_server and neutron_openvswitch_agent, so every compute | `roles/neutron/tasks/config.yml:396-413` |
| turning `enable_neutron_fwaas` or `enable_neutron_taas` on or off | every container that renders `neutron.conf` (its `service_plugins` gains `firewall_v2` or `taas`); TaaS also adds `taas` to the Open vSwitch agent `extensions`, FWaaS adds `fwaas_v2` to the L3 agent `extensions`; the next `bootstrap_neutron` migrates the subproject ([§2](#2-execution-and-targets)) | `roles/neutron/defaults/main.yml:793-825,841-863`; `roles/neutron/templates/neutron.conf.j2:36`, `roles/neutron/templates/openvswitch_agent.ini.j2:9-10`, `roles/neutron/templates/l3_agent.ini.j2:14-15` |
| `/etc/kolla/config/neutron/neutron_vpnaas.conf` | neutron_server, neutron_l3_agent and, **since 2026.1**, neutron_rpc_server, neutron_periodic_worker and neutron_ovn_maintenance_worker, only with `enable_neutron_vpnaas` | `roles/neutron/tasks/config.yml:97-117`; `roles/neutron/templates/neutron-server.json.j2:24-27`, `roles/neutron/templates/neutron-l3-agent-wrapper.sh.j2:18-22` |
| **Since 2025.1:** `neutron_physical_networks`, or the number of bridges in `neutron_bridge_name` | neutron_server (`ml2_conf.ini`: `network_vlan_ranges`, `flat_networks`) and neutron_openvswitch_agent on every host (`bridge_mappings`); the `ovn-controller` chassis mappings follow the same variable under `-t ovn` | `group_vars/all/neutron.yml:33-34`; `roles/neutron/templates/ml2_conf.ini.j2:18`, `:27`; `roles/neutron/templates/openvswitch_agent.ini.j2:18-19`; [OVN](../components/ovn.md) |
| **Since 2025.1:** `neutron_agents_wrappers` on or off | neutron_dhcp_agent and neutron_l3_agent are recreated (environment, `pid_mode`, `cgroupns_mode`, engine socket volumes), and the L3 wrapper script changes | `roles/neutron/defaults/main.yml:67-117`, `:574-594`, `:723`; `roles/neutron/templates/neutron-l3-agent-wrapper.sh.j2:5-16` |
| RabbitMQ/memcached membership change | every neutron container that renders `neutron.conf` (transport URLs, memcached list) | `group_vars/all/common.yml:274-277,287-290`; `roles/neutron/templates/neutron.conf.j2:44,98,101`; [Change control-plane membership](change-control-plane-membership.md) |

**First run of the 2026.1 code on a cloud deployed by 2025.1** [CODE]: expect most neutron containers to be recreated
or restarted, computes included, even with no operator change:

- `neutron_agents_wrappers` now defaults to `"yes"` (`roles/neutron/defaults/main.yml:723`): `neutron_dhcp_agent`,
  `neutron_l3_agent` and `neutron_ovn_metadata_agent` get `pid_mode: host`, `cgroupns_mode: host`,
  `KOLLA_NEUTRON_WRAPPERS=true` and the container engine socket (`roles/neutron/defaults/main.yml:84-118`, `:156-170`,
  `:574-594`, `:617-627`), and the volume list is part of the container comparison
  (`module_utils/kolla_container_worker.py:63-87`). Set `neutron_agents_wrappers: "no"` to keep the 2025.1 agents;
- `neutron_server` runs under uWSGI (`roles/neutron/templates/neutron-server.json.j2:2`,
  `roles/neutron/tasks/config.yml:415-429`), and its HAProxy check becomes `GET /healthcheck`
  (`roles/neutron/defaults/main.yml:20-22`);
- `neutron.conf` gains `rabbit_qos_prefetch_count = 50` in the stream fanout block, on by default
  (`roles/neutron/templates/neutron.conf.j2:117-119`; `group_vars/all/common.yml:296`, `:298`);
- on Debian and Ubuntu hosts every neutron container except `neutron_ovn_vpn_agent` loses its `/etc/timezone` mount
  (`roles/neutron/defaults/main.yml:574-671`);
- and the new images of an `upgrade` recreate every container anyway.

**Since 2025.1:** the 2024.1 → 2025.1 drift (`/dev/shm` always mounted, the agents' new environment variables, the
metadata agent's healthcheck off, the unconditional queue options of [F17](../reference/findings.md#f17), the systemd
units of [F16](../reference/findings.md#f16)) is already applied on a 2025.1 cloud.

[NOT AVAILABLE] Whether the first 2026.1 `deploy` of a
cloud whose images did not change recreates every agent on every compute at once; to be confirmed by the community.

**Handlers** [CODE]: one `recreate_or_restart_container` handler per container; **since 2025.1**, they are no
longer skipped when `kolla_action` is `config` (no config task notifies any more), and the Linux Bridge handler is gone
(`roles/neutron/handlers/main.yml:1-300`). The L3 agent handler is a chain: container facts, a `group_by` on whether
`neutron_l3_agent` runs, start of the stopped ones, a wait of `neutron_l3_agent_failover_delay` when both kinds exist,
then the running ones (`roles/neutron/handlers/main.yml:112-179`). For the running ones, each host loops over the list
of hosts with a running L3 agent and restarts only on its own item, with a pause of `neutron_l3_agent_failover_delay`
seconds (default `0`, `roles/neutron/defaults/main.yml:703`) before every item but the first
(`roles/neutron/handlers/main.yml:157-179`; ansible-core 2.21.7 `lib/ansible/executor/task_executor.py:214-216`).
With the default `0` nothing spaces the restarts.

## 4. Impact on networking

| Component | On restart (code-guaranteed when drift) | Effect on existing connectivity (environment-dependent) |
|---|---|---|
| neutron-server | API unavailable during the stop/start, on all controllers at once under `reconfigure` (`kolla_serial` forced to 0, [F19](../reference/findings.md#f19)) | [NOT AVAILABLE] Whether existing traffic is unaffected, and whether port bindings and new instances fail during the window |
| neutron-openvswitch-agent | container stop/start, or recreate at the first 2026.1 run | [NOT AVAILABLE] Whether flows in OVS persist while the agent is down, whether and how the agent resyncs and re-installs flows on start with the 2025.1 defaults, and whether a VM loses packets during the agent restart |
| neutron-l3-agent | stop/start; with `enable_neutron_agent_ha: yes` and the wrappers off, the wrapper runs `neutron-netns-cleanup --force --agent-type l3` **before** the agent starts (the wrapper's comment: "Remove all l3 related netns"), with `fwaas_driver.ini` added when FWaaS is enabled (`roles/neutron/templates/neutron-l3-agent-wrapper.sh.j2:5-16`) | [CODE] Without the HA cleanup nothing in the wrapper deletes namespaces, and `/run/netns` is shared with the host (`roles/neutron/defaults/main.yml:577`). **Since 2025.1:** with `neutron_agents_wrappers`, keepalived, haproxy and radvd run in child containers (kolla `kolla/docker/neutron/neutron-l3-agent/extend_start.sh:31-37`). [NOT AVAILABLE] Whether the namespaces then persist, whether the keepalived/haproxy processes (or child containers) survive the agent's container, whether with the cleanup all routers on that node lose N-S/FIP connectivity until rebuilt, and whether HA routers fail over. [NOT AVAILABLE] What the cleanup command deletes: it is neutron code, which is not in these sources ([F12](../reference/findings.md#f12)) |
| neutron-dhcp-agent | stop/start | [NOT AVAILABLE] Whether dnsmasq processes (or, with the wrappers, child containers) die with the container, whether VMs renewing leases in the window fail to renew, and whether new ports wait for the agent to come back |
| neutron-metadata-agent | stop/start; no healthcheck by default in 2026.2 | [NOT AVAILABLE] Whether metadata requests (cloud-init) fail during the window. The requests now end at the `nova_metadata` container ([Nova](../components/nova.md)) |
| Open vSwitch | **not touched** by `-t neutron` (separate play/tag, `site.yml:626-637`) | – |
| OVN (if `neutron_plugin_agent: ovn`) | `-t neutron` touches neutron-server and `neutron-ovn-metadata-agent` (plus `neutron_ovn_agent` with `neutron_enable_ovn_agent`, default `no`, `group_vars/all/neutron.yml:20`). `-t ovn` runs both the `ovn-controller` and the `ovn-db` plays (`site.yml:652-663`, `site.yml:665-678`). The `ovn-controller` role re-applies `br-int` and the `external_ids` keys on every ovn-controller host, and in 2026.1 points `ovn-remote` at an SB relay (`roles/ovn-controller/tasks/setup-ovs.yml:2-61`; [OVN](../components/ovn.md)) | ovn-controller restart is not triggered by `-t neutron` |

## 5. Risks and verification

- **Risks:** [R5](../risk/risk-register.md#r5), [R6](../risk/risk-register.md#r6), [R7](../risk/risk-register.md#r7).
- **Before:**
  - `openstack network agent list` (all alive);
  - identify the network nodes that host HA router masters;
  - render with `kolla-ansible genconfig -t neutron` and diff `openvswitch_agent.ini` and `neutron.conf` on a compute
    (and `neutron_taas.conf` with TaaS). If one changed, **every compute will restart its agent**;
  - `kolla_set_configs --check` in `neutron_openvswitch_agent` on a few computes: exit 1 means that container will
    restart ([Kolla images
    §3](../concepts/kolla-images.md#3-kolla_set_configs---check-what-it-compares-and-its-exit-codes)); the check does
    not see a changed volume list or unit file, which the module compares on the host;
  - on the first run of the 2025.1 code, expect most neutron containers to be recreated ([§3](#3-what-restarts-code));
  - expect the `bootstrap_neutron` DB-sync container on neutron-server[0] even with no change
    ([§2](#2-execution-and-targets)).
- **Apply:** network nodes one by one (`deploy -t neutron --limit network01`, then `network02`). Computes in batches
  (`deploy -t neutron -e kolla_serial=N`, or `--limit`), not with `reconfigure`.
- **After:**
  - agent list;
  - `ip netns` count on network nodes matches the number of routers/networks;
  - ping a VM's floating IP continuously during each batch;
  - a metadata request from an instance.
- [NOT AVAILABLE] Confirmation that an `ml2_conf.ini` change restarts `neutron_server` alone, and the data-plane effect
  of the first-run recreates on computes; to be confirmed by the community.

## Related

- [Risk register](../risk/risk-register.md) — the risks this page names: [R5](../risk/risk-register.md#r5)
  (`ml2_conf.ini` override meant for neutron-server; in 2026.1 it restarts `neutron_server` alone,
  [§3](#3-what-restarts-code)), [R6](../risk/risk-register.md#r6) (restart of `neutron_l3_agent` with
  `enable_neutron_agent_ha: yes`) and [R7](../risk/risk-register.md#r7) (`openvswitch_vswitchd` restart or recreate)
- [Neutron](../components/neutron.md) — service card, what changed in 2026.1 and where to look
- [Open vSwitch](../components/openvswitch.md) — service card and where to look; Open vSwitch has a separate play and
  tag and is not touched by `-t neutron`
- [Pre-execution checklist](pre-execution-checklist.md) — the checks before every production run
- [Write config first, apply in controlled batches](controlled-batches.md) — how to apply in batches (`genconfig`,
  then `deploy-containers --limit`; `deploy -e kolla_serial=N`); its examples use the nova tags
- [Kolla images §5.3](../concepts/kolla-images.md#53-neutron-l3-agent-the-wrapper) — neutron-l3-agent: the wrapper
  that runs the namespace cleanup with `enable_neutron_agent_ha`
- [What is not known](../troubleshooting/what-is-not-known.md#network-data-plane) — what the sources do not establish
  about the network data plane
