---
title: "Data plane (EDPM)"
description: "The study of the data plane: NodeSets, deployments, the edpm-ansible roles on the nodes, certificates, health checks, scale-in and the limits found."
tags: [dataplane, edpm, nodeset, ansible, certificates, healthchecks, bugs]
---

# Data plane (EDPM)

This page is the starting point for the compute nodes. They stay outside the cluster and are configured by Ansible:
`openstack-operator` runs the playbooks of the `edpm-ansible` collection in Jobs, one per service and NodeSet, when an
`OpenStackDataPlaneDeployment` is created. The resources and the run are described in
[Control plane and data plane](../concepts/control-plane-and-data-plane.md) and
[Reconciliation flow §5](../concepts/reconciliation-flow.md#5-the-data-plane-run); this page gathers what the
sources say about operating them. The runner image uses a moving tag, so `edpm-ansible` is read at `d38e6bb`, the
last `18-stable` commit before the build ([Conventions](../start/conventions.md)).

On the node [CODE]:

- **Every container is a systemd unit** `edpm_<container>` with `Restart=always`, started with `podman start`
  (`edpm-ansible/roles/edpm_container_manage/templates/systemd-service.j2:1-25`). A unit restarts when its process
  exits, not when its health check fails.
- **The services of the lab NodeSet**, in order: `repo-setup` (defined by the lab), `bootstrap`, `download-cache`,
  `configure-network`, `validate-network`, `install-os`, `configure-os`, `run-os`, `ssh-known-hosts`, `reboot-os`,
  `install-certs`, `ovn`, `neutron-metadata`, `libvirt`, `nova` (`lab/deployment/openstack/dataplane/nodeset.yaml.tmpl`).
- **Certificates per node:** services with `tlsCerts`, such as `ovn`, get a certificate per node from cert-manager,
  issued by the control plane's CAs
  (`openstack-operator/config/services/dataplane_v1beta1_openstackdataplaneservice_ovn.yaml:9-23`,
  `openstack-operator/internal/dataplane/cert.go:83-95`).

## Where to look

### Operate

- **Run a change:** a new `OpenStackDataPlaneDeployment`, optionally with `servicesOverride`
  ([Data plane changes](../docs/operations/08-dataplane-changes.md)).
- **Add or remove a node:**
  [How do I add a second compute node?](../docs/knowledge-base/dataplane-scale-out-and-migration.md#how-do-i-add-a-second-compute-node)
  [LAB: 2026-11-12], and the scale-in steps below.
- **Delete a running deployment:** the webhook refuses it unless the deployment carries the annotation
  `dataplane.openstack.org/confirm-delete=true`, and warns that the nodes may be left inconsistent
  (`openstack-operator/api/dataplane/v1beta1/openstackdataplanedeployment_webhook.go:118-136`,
  `openstack-operator/api/dataplane/v1beta1/const.go:23-25`) [CODE].
- **A failed run:** [Data plane runbook, scenario A](../docs/troubleshooting/dataplane.md#scenario-a-a-data-plane-deployment-failed).

### Impact and risk

- **A failed deployment is final** past its `backoffLimit`, even when the NodeSet changes; create a new one
  ([Reconciliation flow §5](../concepts/reconciliation-flow.md#5-the-data-plane-run)) [CODE].
- **The NodeSet hash is a weak signal:** it covers the NodeSet spec only, and is satisfied by a limited run
  ([Control plane and data plane](../concepts/control-plane-and-data-plane.md#detecting-undeployed-changes)) [CODE].
- **Durations on the lab:** about 21 minutes for the first full run, 14 for a later full run, two and a half for a run
  limited to `nova` [LAB: 2026-11-12].

### Removing a node (scale-in)

The operator does nothing on a node that leaves the NodeSet. After removing it from the spec [CODE: no step in the
deploy loop targets it, `openstack-operator/internal/dataplane/deployment.go:62-140`]:

1. Disable and empty the node in Nova first
   ([How do I empty a node for maintenance?](../docs/knowledge-base/dataplane-scale-out-and-migration.md#how-do-i-empty-a-node-for-maintenance)).
2. Delete its compute service **and both** of its network agents, the OVN controller agent and the OVN metadata agent;
   the second one otherwise stays dead in the list [LAB: 2026-11-12].
3. Run a deployment of the remaining nodes: the others keep the removed host in `/etc/ssh/ssh_known_hosts` until
   `ssh-known-hosts` runs again [LAB: 2026-11-12].
4. Check the `Certificate` objects and Secrets of the removed node, and delete them if they are still there (below).
5. Clean the node itself if it is reused: its containers, Open vSwitch bridges, configuration, SSH key and certificates
   stay on it.

### Known limits and open points

- **Certificates of a removed node can stay.** The operator deletes the certificates of nodes that left the NodeSet
  only while the NodeSet has a configuration not yet deployed
  (`openstack-operator/internal/dataplane/cert.go:90-91,305-360`). The NodeSet takes the hash of **any** `Ready`
  deployment whose recorded hash equals its current one, old deployments included
  (`openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:579-586`) [CODE]. When a
  scale-in brings the spec back to one deployed before, an old deployment matches at once, the two hashes are equal
  before the new deployment starts, and the cleanup is skipped. The certificates and their keys stay, and cert-manager
  keeps renewing them. This was seen after both scale-ins of the lab [LAB: 2026-11-13].
- **A failed package installation passes on CentOS Stream.** The task that installs the bootstrap packages fails only
  when the distribution is `redhat`, and the `rpm -V` check that follows fails only when its standard error contains
  `%verify` (`edpm-ansible/roles/edpm_bootstrap/tasks/packages.yml:44-64`) [CODE]. On the lab a `dnf` failure was
  reported as success and the play stopped much later, on an LVM task, because `lvm2` was never installed
  [LAB: 2026-11-14]. When a run fails on a strange task, check the bootstrap packages first.
- **The metadata agent's health check always passes.** At the studied commit its script is `true`
  (`edpm-ansible/roles/edpm_neutron_metadata/files/healthchecks/ovn_metadata_agent/healthcheck:1-3`); the
  `ovn_controller` check asks the daemon for its connection status
  (`edpm-ansible/roles/edpm_ovn/files/healthchecks/ovn_controller/healthcheck:3-8`) [CODE]. Nothing acts on an
  `unhealthy` container: the units restart on exit only (above). On the lab `ovn_controller` stayed `unhealthy` for as
  long as it was disconnected, 8 to 15 minutes, and nothing reacted [LAB: 2026-11-14]. Monitor the agents in
  `openstack network agent list`, not only the container status.
- The image of the runner, `openstack-ansibleee-runner:18-stable-latest`, moves; the `edpm-ansible` a future run uses
  may differ from `d38e6bb` [NOT AVAILABLE].

## Service card

| Item | Value |
|---|---|
| Operator | `openstack-operator` (data plane controllers) |
| Resources | `OpenStackDataPlaneNodeSet`, `OpenStackDataPlaneDeployment`, `OpenStackDataPlaneService` |
| Runs | One Job per service and NodeSet, `ansible-runner` in `openstack-ansibleee-runner:18-stable-latest` |
| On the nodes | podman containers as systemd units `edpm_<container>`, `Restart=always`; libvirt and Open vSwitch as host services |
| Lab NodeSet | `openstack-edpm`, pre-provisioned CentOS Stream 9 |
| Studied collection | `edpm-ansible` `d38e6bb` (`18-stable`, 2026-10-30) |

## Related

- [Control plane and data plane](../concepts/control-plane-and-data-plane.md) — the resources and the networks
- [Nova](nova.md), [Neutron](neutron.md), [OVN](ovn.md) — the services whose configuration the nodes receive
- [Data plane runbook](../docs/troubleshooting/dataplane.md) — failed runs, SSH and keys
