---
title: "OKD in brief"
description: "The minimum to know about OKD to operate OpenStack on it: cluster health, appliance nodes, OLM, Routes, SCCs, and what the single-node lab implies."
tags: [okd, olm, routes, scc, nodes]
remember:
  - "Check the cluster before OpenStack: <code>oc get nodes</code> and <code>oc get clusteroperators</code>."
  - "Nodes are appliances: a <code>MachineConfig</code> change rewrites the node and reboots it."
  - "The lab Subscription is <code>Manual</code>: an operator upgrade waits for an approved InstallPlan; the script approves only the first one. <span class=\"ev ev-code\">CODE</span>"
  - "The lab is a single node: a node reboot stops the whole OpenStack control plane; instances on the compute node keep running. <span class=\"ev ev-lab\">LAB</span>"
quiz:
  - q: "A newer OpenStack operator bundle appears in the catalog. What happens on the lab?"
    options: ["OLM upgrades the operators at once", "OLM creates an InstallPlan that waits for your approval"]
    answer: 1
    explain: "The lab Subscription sets <code>installPlanApproval: Manual</code> <span class=\"ev ev-code\">CODE</span>; the deployment script approves only the initial plan."
    see: "operator-lifecycle-manager"
  - q: "You approve an operator upgrade. Do the OpenStack service images change?"
    options: ["Yes, with the operators", "No: they change when you set <code>targetVersion</code> on <code>OpenStackVersion</code>"]
    answer: 1
    explain: "Operator upgrade and service update are two steps; the second one is driven by <code>OpenStackVersion</code> <span class=\"ev ev-code\">CODE</span>."
    see: "operator-lifecycle-manager"
  - q: "Public OpenStack endpoints fail while every pod is Ready. What do you check first?"
    options: ["The Galera pods", "The <code>*.apps</code> DNS name and the <code>ingress</code> cluster operator"]
    answer: 1
    explain: "Every Route depends on the wildcard name and the ingress router; on the lab that DNS is served by the bastion <span class=\"ev ev-lab\">LAB</span>."
    see: "routes-and-dns"
---

# OKD in brief

This page holds the minimum you need to know about OKD to operate OpenStack on it. It is intentionally short.
Cluster networking, storage, scheduling, monitoring and OKD upgrades in depth are left to the sources listed in
[Where to go next](#where-to-go-next).

OKD itself was not read in source for this study: its facts are lab observations [LAB] or general platform behaviour.
The OpenStack side of each topic carries its own citations. Every command block is read-only unless its text says
otherwise.

> [!NOTE]
> **Key answers**
>
> - **Cluster first:** nodes and cluster operators take ten seconds to check ([Is the cluster itself healthy?](#is-the-cluster-itself-healthy)).
> - **Nodes are appliances:** a node configuration change reboots the node ([Nodes are appliances](#nodes-are-appliances)).
> - **Single node:** a reboot was a full control plane outage of about six minutes on the lab [LAB: 2026-11-11]
>   ([What OKD is](#what-okd-is)).
> - **Two upgrade steps:** OLM upgrades the operators after a manual approval; `OpenStackVersion` updates the services
>   [CODE] ([Operator Lifecycle Manager](#operator-lifecycle-manager)).

## What OKD is

OKD is the community distribution of Kubernetes that Red Hat OpenShift is built
from. Compared with plain Kubernetes it adds, already integrated:

| Addition | Why it matters for this lab |
|---|---|
| An immutable node operating system (CentOS Stream CoreOS, "SCOS") managed by the cluster | You do not `dnf install` or edit files on nodes |
| Cluster operators that manage the platform itself | The cluster's own health is read the same way as OpenStack's |
| Operator Lifecycle Manager (OLM) | It installs and upgrades the OpenStack operators |
| Routes and an ingress router | Public OpenStack endpoints |
| Multus and OVN-Kubernetes networking | Secondary networks for pods |
| Security Context Constraints (SCC) | Why some pods are refused |
| The `oc` CLI and a web console | Daily tools |

The lab is a **single-node** cluster: one machine is at the same time the
Kubernetes control plane and the only worker. There is no redundancy; a node
reboot is a full outage of the OpenStack control plane (about six minutes on the lab [LAB: 2026-11-11], see [OKD maintenance impact](../docs/lifecycle/06-okd-maintenance-impact.md)).

## `oc` and `kubectl`

`oc` is a superset of `kubectl`. Every `kubectl` command works identically with
`oc`; `oc` adds OKD-specific commands. Documentation written for `kubectl`
applies unchanged.

| `oc` addition | Purpose |
|---|---|
| `oc project <ns>` | Set the default namespace |
| `oc rsh <pod>` | Shell into a pod (shorthand for `exec -it ... sh`) |
| `oc debug node/<node>` | Root shell on a node through a temporary privileged pod |
| `oc adm ...` | Administrative commands (`must-gather`, `upgrade`, `top`, `certificate approve`) |
| `oc get routes`, `oc get clusteroperators` | OKD resource types |

Authentication uses a `kubeconfig` file produced by the installer; the lab
installs it as `~/.kube/config` on the bastion. It grants full administrative
access: treat it like a root password and keep it out of Git.

```bash
oc whoami
oc get nodes -o wide
oc version
```

## Is the cluster itself healthy?

Before investigating OpenStack, spend ten seconds on the layer underneath.

```bash
oc get nodes                      # STATUS Ready
oc get clusterversion             # installed OKD version, upgrade in progress?
oc get clusteroperators           # AVAILABLE=True, PROGRESSING=False, DEGRADED=False
oc adm top node                   # CPU and memory actually used
oc get pods -A | grep -Ev 'Running|Completed'   # anything unhealthy, cluster-wide
```

**Cluster operators** are to OKD what the service operators are to OpenStack:
one per platform function (`kube-apiserver`, `etcd`, `network`, `ingress`,
`dns`, `machine-config`, `storage`...; 34 on the lab [LAB: 2026-11-12]), each reporting conditions. A degraded `ingress` operator explains unreachable public
OpenStack endpoints; a degraded `network` or `dns` operator explains almost
anything.

```bash
oc describe clusteroperator ingress
```

## Namespaces you will meet

| Namespace | Content |
|---|---|
| `openstack`, `openstack-operators` | The subject of this lab |
| `cert-manager` | Certificate issuance (installed from the upstream release manifest) |
| `metallb-system` | MetalLB (`controller` and `speaker`) |
| `openshift-ingress` | The router pods serving Routes |
| `openshift-ovn-kubernetes`, `openshift-multus` | Cluster networking (not the OpenStack OVN) |
| `openshift-etcd`, `openshift-kube-apiserver` | Kubernetes control plane |
| `openshift-machine-config-operator` | Node configuration |
| `openshift-operator-lifecycle-manager`, `openshift-marketplace` | OLM and operator catalogs |
| `openshift-monitoring` | Built-in Prometheus and Alertmanager |

Everything named `openshift-*` is managed by a cluster operator: the "write at
the top, read everywhere" rule applies there too.

## Nodes are appliances

SCOS nodes are immutable and managed by the **Machine Config Operator**.
Node-level settings (kernel arguments, files under `/etc`, systemd units) are
declared in `MachineConfig` objects. Applying one makes the operator rewrite
the node configuration and **reboot the node**.

```bash
oc get machineconfigpool          # UPDATED / UPDATING / DEGRADED per pool
oc get machineconfig
```

For this lab it means:

- Do not hand-edit files on the node; changes are overwritten or flag the node as degraded (documented behaviour of
  the Machine Config Operator; not exercised on the lab).
- Anything that produces a new MachineConfig (some operators, some network
  configuration, an OKD upgrade) reboots the single node, hence a temporary
  outage of the OpenStack control plane. Running instances on the compute node
  keep running, but no API is available meanwhile. On the lab a MachineConfig was applied and removed: two full rolls,
  each a reboot and a control plane outage of about six minutes [LAB: 2026-11-12]
  ([OKD node maintenance](../docs/knowledge-base/okd-node-maintenance.md)).

Access to a node for diagnosis. The command starts a temporary privileged pod
on the node; what you do inside decides whether it stays read-only:

```bash
oc debug node/okd-0
# inside the debug pod:
chroot /host
crictl ps | head            # containers as seen by the node's container runtime
journalctl -u kubelet --since '10 min ago' --no-pager | tail
```

`crictl` on an OKD node is the counterpart of `docker ps` on a Kolla
controller, but you rarely need it: `oc` shows the same information.

## Operator Lifecycle Manager

OLM installs operators from **catalogs** and keeps them upgraded. Four object
types are involved:

| Object | Role | Analogy |
|---|---|---|
| `CatalogSource` | A container image that indexes available operators and versions | A package repository |
| `Subscription` | "Keep operator X installed from that catalog, on this channel" | An installed package with auto-update settings |
| `InstallPlan` | A concrete set of changes OLM wants to apply; needs approval when the Subscription is `Manual` | A pending transaction |
| `ClusterServiceVersion` (CSV) | One installed version of an operator, with its status | The installed package version |

```bash
oc get catalogsource -A
oc get subscription,installplan,csv -n openstack-operators
```

The chain for the OpenStack operators, from the catalog to the operator pods
(the objects observed on the lab are listed in
[OLM and operators](../docs/knowledge-base/okd-olm-and-operators.md)):

```mermaid
flowchart TD
    cat["CatalogSource<br/>(index of available operator versions)"] --> sub["Subscription<br/>(operator, channel, approval mode)"]
    sub -->|"OLM resolves it into"| ip["InstallPlan<br/>(waits for approval when Manual)"]
    ip -->|"once approved, creates"| csv["ClusterServiceVersion<br/>(one installed operator version)"]
    csv -->|"carries"| init["Deployment<br/>openstack-operator-controller-init"]
    init -->|"reads"| oscr["OpenStack CR<br/>(namespace openstack-operators)"]
    init -->|"creates"| ops["Deployments of openstack-operator<br/>and of the service operators"]
```

The `OpenStack` resource is what the init Deployment reconciles: it applies the CRDs and RBAC once per operator image,
then the Deployments of the operators
(`openstack-operator/internal/controller/operator/openstack_controller.go:574-596`) [CODE].

The lab sets `installPlanApproval: Manual` on the OpenStack operator's Subscription
(`lab/deployment/openstack/operators/operators.yaml.tmpl:36-41`), so that an operator upgrade happens only when you
approve the InstallPlan. The deployment script approves the first one only, and only while no CSV is installed
(`lab/scripts/bastion/05-openstack-operators.sh:26-35`) [CODE].

Remember the two-step model: approving an InstallPlan upgrades the
**operators**; the OpenStack **service** images change only when you set
`targetVersion` on the `OpenStackVersion` CR, which runs the update in a fixed order
(`openstack-operator/internal/controller/core/openstackversion_controller.go:262-471`) [CODE].

What the lab observed (no newer bundle was offered, so no real operator upgrade took place [LAB: 2026-11-12]) is in
[Operator upgrade](../docs/lifecycle/02-operator-upgrade.md) and
[Minor update](../docs/lifecycle/01-openstack-version-and-minor-update.md).

## Routes and DNS

A Route publishes a Service through the ingress router under
`<name>-<namespace>.apps.<cluster-domain>`. Three DNS names make a cluster
usable:

| Name | Used by |
|---|---|
| `api.<cluster-domain>` | `oc`, and anything calling the Kubernetes API |
| `api-int.<cluster-domain>` | The node itself |
| `*.apps.<cluster-domain>` | Every Route, therefore every public OpenStack endpoint |

In the lab the three names are served by dnsmasq on the bastion and are only resolvable from the lab networks
[LAB: 2026-11-12]. If that DNS stops, `oc` and the public
endpoints fail while everything is healthy inside the cluster
([DNS and routing](../docs/troubleshooting/dns-and-routing.md)).

Inside the cluster, services talk to each other through Service names
(`<svc>.<namespace>.svc`), served by the cluster's own DNS.

## Security Context Constraints

OKD refuses by default to run containers as root or with host access. An SCC is
the policy that says what a pod's service account may request (`restricted`,
`anyuid`, `privileged`...). The OpenStack operators create the service accounts
and bindings their workloads need, so you normally do nothing.

You meet SCCs only in failure cases: a pod that is never created, with an event
such as `unable to validate against any security context constraint`. Look at
the events of the owning ReplicaSet or StatefulSet:

```bash
oc get events -n <namespace> --sort-by=.lastTimestamp | grep -i 'security context'
oc get pod <pod> -n <namespace> -o jsonpath='{.metadata.annotations.openshift\.io/scc}{"\n"}'
```

This matters mostly when installing third-party components from upstream
manifests written for plain Kubernetes: the lab grants `privileged` to the MetalLB speaker and `nonroot-v2` to its controller for this reason
(`lab/scripts/bastion/04-platform-services.sh:106-108`) [CODE]
([platform services](../docs/installation/03-platform-services.md)).

## OKD versus Red Hat OpenShift: what affects this lab

| Topic | OKD | Consequence here |
|---|---|---|
| Node OS | CentOS Stream CoreOS | None for operations |
| Pull secret | No Red Hat subscription; a placeholder pull secret is enough to install | Images hosted on `registry.redhat.io` cannot be pulled |
| Operator catalogs | Community catalog only; Red Hat's certified operator catalog is not usable | cert-manager and MetalLB are installed from their upstream release manifests; node interfaces are configured at installation time, without the NMState operator |
| Storage operator | No packaged LVM Storage operator | The lab uses pre-created local volumes and the StorageClass `local-storage` |
| OpenStack operator | Upstream `openstack-k8s-operators` builds | Upstream is developed and tested against OpenShift, not OKD. What worked and what had to be adapted is in [versions and validation status](../docs/versions.md) |
| Support and documentation | Community | OpenShift documentation is largely applicable, and so is the downstream documentation of the same OpenStack operators, with the caveats above |

One concrete example of the registry difference: Telemetry needs an image hosted on a registry that requires a vendor
account, so the lab disables it (`lab/deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl:254-257`)
[CODE].
The alternative is to override that image in the `OpenStackVersion` CR
(`spec.customContainerImages`, `openstack-operator/api/core/v1beta1/openstackversion_types.go:47`) [CODE]; that
alternative was not tried.

## Starting and stopping the lab cluster

A cluster is not a set of containers you can freeze at will:

- Internal certificates are rotated on a schedule, and the first ones issued
  at installation are valid 24 hours only: keep a new cluster running for its
  first day. After a long shutdown a node may come back with pending
  certificate signing requests to approve (`oc get csr`); after the short clean stop done on the lab there was none [LAB: 2026-11-11].
- Always shut the node down cleanly rather than powering off the virtual
  machine. An unclean stop was not tried on the lab.
- When the node returns, Kubernetes restarts everything, and the OpenStack
  operators reconcile: Galera bootstraps itself, then the services follow. On the lab the control plane was `True` again about three minutes after the virtual machine was started
  [LAB: 2026-11-11]. Watching `oc get pods -n openstack -w` and the
  control plane conditions during a cold start is one of the most instructive
  exercises of the lab.

The procedure and its measurements are in
[OKD maintenance impact](../docs/lifecycle/06-okd-maintenance-impact.md).

## Collecting diagnostics

This command is not read-only, though it changes nothing in OpenStack: it starts a temporary namespace and
collection pod, pulls an image, and writes a local directory.

```bash
# OpenStack-specific bundle: CRs, logs and service state
oc adm must-gather --image=quay.io/openstack-k8s-operators/openstack-must-gather
```

On the lab the collection took about two and a half minutes and produced about 70 MB [LAB: 2026-11-12]. The archive contains configuration and may contain sensitive
data: review before sharing. See [Logs](../docs/operations/02-logs.md).

## Where to go next

| Topic | Starting points |
|---|---|
| Cluster networking | OVN-Kubernetes, Services and kube-proxy replacement, NetworkPolicy, Multus, the ingress router |
| Storage | CSI drivers, StorageClasses, volume binding modes, reclaim policies |
| Scheduling and resources | Requests and limits, QoS classes, eviction, taints and tolerations, `nodeSelector` |
| Monitoring | The built-in Prometheus stack, alerts, `oc adm top`, events |
| Lifecycle | `oc adm upgrade`, cluster operator upgrade order, MachineConfig rollouts, etcd backup and restore, certificate rotation; start with [OKD upgrade](../docs/lifecycle/07-okd-upgrade.md) |

## Related

- [Control plane and data plane](control-plane-and-data-plane.md) — what runs on OKD and what does not
- [OKD node maintenance](../docs/lifecycle/06-okd-maintenance-impact.md) — the reboot and the cold start, measured
- [Operator upgrade](../docs/lifecycle/02-operator-upgrade.md) — the InstallPlan approval
- [Node and OKD runbook](../docs/troubleshooting/node-and-okd.md) — when the layer underneath fails
