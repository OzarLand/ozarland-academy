---
title: "Control plane and data plane"
description: "The two halves of the platform: pods reconciled continuously on OKD, and compute nodes configured by Ansible only when a deployment is created."
tags: [dataplane, edpm, nodeset, networks, metallb]
remember:
  - "A NodeSet declares nodes and runs nothing; an <code>OpenStackDataPlaneDeployment</code> runs once and never again. <span class=\"ev ev-code\">CODE</span>"
  - "One Job per service and NodeSet, named <code>&lt;service&gt;-&lt;deployment&gt;-&lt;nodeset&gt;</code>, retried up to <code>backoffLimit</code> (6 by default). <span class=\"ev ev-code\">CODE</span>"
  - "<code>deployedConfigHash</code> is copied from any finished deployment, including one limited with <code>servicesOverride</code>. <span class=\"ev ev-code\">CODE</span>"
  - "Compute nodes reach the control plane through MetalLB addresses and pod secondary interfaces, never through pod IPs."
quiz:
  - q: "You edit the NodeSet. What runs on the compute nodes?"
    options: ["The services whose variables changed", "Nothing, until you create a new <code>OpenStackDataPlaneDeployment</code>"]
    answer: 1
    explain: "Ansible Jobs are created only by the deployment controller <span class=\"ev ev-code\">CODE</span>; the NodeSet only records a new <code>configHash</code>."
    see: "nodeset"
  - q: "A deployment limited to <code>servicesOverride: [nova]</code> finished. Is every service of the NodeSet up to date?"
    options: ["Yes, the NodeSet is Ready", "Not necessarily: the deployed hash is copied from any finished deployment"]
    answer: 1
    explain: "The NodeSet copies the hash of the deployment into <code>deployedConfigHash</code> whatever its service list <span class=\"ev ev-code\">CODE</span>."
    see: "detecting-undeployed-changes"
  - q: "How does <code>nova_compute</code> reach RabbitMQ?"
    options: ["Through the pod IP of <code>rabbitmq-cell1-server-0</code>", "Through the MetalLB address of the <code>rabbitmq-cell1</code> Service on internalapi"]
    answer: 1
    explain: "External hosts cannot reach the pod network; the lab gives RabbitMQ a MetalLB address on internalapi <span class=\"ev ev-lab\">LAB</span>."
    see: "metallb-a-virtual-ip-on-an-isolated-network"
---

# Control plane and data plane

Knowing which half a component belongs to tells you which tools apply to it. Every command block on this page is
read-only.

> [!NOTE]
> **Key answers**
>
> - **Two halves:** pods on OKD, reconciled continuously; compute nodes outside the cluster, configured by Ansible over
>   SSH ([Two halves](#two-halves)).
> - **Nothing runs until a Deployment:** a NodeSet declares, an `OpenStackDataPlaneDeployment` runs once [CODE]
>   ([Deployment](#deployment)).
> - **The hash is a weak signal:** it ignores ConfigMaps and is set by limited runs too [CODE]
>   ([Detecting undeployed changes](#detecting-undeployed-changes)).
> - **Pod IPs are out of reach:** compute nodes use MetalLB addresses and secondary pod interfaces
>   ([Networks](#networks)).

## Two halves

```text
┌─────────────────────────── OKD cluster ───────────────────────────┐      ┌──── data plane node(s) ─────┐
│ namespace openstack-operators      namespace openstack            │      │ CentOS Stream 9, no kubelet │
│ ┌──────────────────────┐   ┌────────────────────────────────────┐ │      │                             │
│ │ openstack-operator   │   │ Galera  RabbitMQ  Memcached  DNS   │ │      │ podman + systemd:           │
│ │ service operators    │──▶│ Keystone Glance Placement Neutron  │ │      │  nova_compute               │
│ └──────────────────────┘   │ Nova API/scheduler/conductor       │ │      │  ovn_controller             │
│                            │ OVN NB/SB/northd                   │ │      │  ovn_metadata_agent         │
│                            │                                    │ │      │ host services:              │
│                            │ Ansible runner Jobs ───────────────┼─┼─SSH─▶│  libvirt (virtqemud...)     │
│                            └────────────────────────────────────┘ │      │  Open vSwitch               │
└───────────────────────────────────────────────────────────────────┘      └─────────────────────────────┘
        pods, reconciled continuously                                       containers configured by Ansible,
                                                                            on demand
```

| | Control plane | Data plane |
|---|---|---|
| Runs on | OKD nodes, as pods | External hosts (compute nodes), outside the cluster |
| Declared by | `OpenStackControlPlane` | `OpenStackDataPlaneNodeSet` |
| Applied by | Service operators, **continuously** | Ansible Jobs, **only when you create** an `OpenStackDataPlaneDeployment` [CODE] |
| Process manager | Kubernetes (the kubelet, its agent on each node) | systemd + podman |
| Logs | `oc logs` | `journalctl` / `podman logs` on the node |
| Restart a service | `oc delete pod` (the workload recreates it) | `systemctl restart edpm_<service>` on the node |
| Self-healing | Yes (reconciliation) | Process restarts by systemd only; configuration drift is **not** corrected until the next deployment |
| Familiarity for a Kolla operator | New | Very close to what you know |

The data plane tooling is called **EDPM** (External Data Plane Management): the `edpm-ansible` collection, run from
the cluster by `openstack-operator` in the `openstack-ansibleee-runner` image (`openstack-operator/config/operator/default_images.yaml:16-17`)
[CODE]. That image tag, `18-stable-latest`, moves; this study reads `edpm-ansible` at the last commit before the build
(see [Method and limits](../reference/method-and-limits.md)).

Why this split? A hypervisor must keep running instances regardless of what
happens to the Kubernetes cluster, and it needs host-level control (kernel,
libvirt, networking) that does not fit a pod well. So compute nodes stay
ordinary Linux hosts, and Kubernetes is only used as the place Ansible is
launched *from*.

## The three data plane custom resources

| CR | Short name | What it is | Kolla analogy |
|---|---|---|---|
| `OpenStackDataPlaneService` | `osdps` (`openstack-operator/api/dataplane/v1beta1/openstackdataplaneservice_types.go:131`) | A named unit of work: one playbook plus the Secrets and ConfigMaps it needs | A role / a `--tags` value |
| `OpenStackDataPlaneNodeSet` | `osdpns` (`openstack-operator/api/dataplane/v1beta1/openstackdataplanenodeset_types.go:94`) | A group of similar nodes: their addresses, SSH user and key, the ordered list of services to apply, and Ansible variables | An inventory group with its `group_vars` |
| `OpenStackDataPlaneDeployment` | `osdpd` (`openstack-operator/api/dataplane/v1beta1/openstackdataplanedeployment_types.go:144`) | An order to execute: "apply the services of these NodeSets now" | One `kolla-ansible deploy` invocation |

```bash
oc get osdps -n openstack           # the catalogue of services (playbooks)
oc get osdpns -n openstack          # node sets and their readiness
oc get osdpd -n openstack           # past and current deployments
oc get osdpns openstack-edpm -n openstack -o yaml | less
```

### NodeSet

The NodeSet is declarative: it describes the nodes but **creating or editing it runs nothing on them**: the only
caller of the deploy loop is the controller of `OpenStackDataPlaneDeployment`
(`openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:301-317`) [CODE]. Its main fields:

| Field | Purpose |
|---|---|
| `preProvisioned: true` | The nodes already exist with an OS installed (the lab case). Otherwise the operator would provision bare metal |
| `nodes.<name>.ansible.ansibleHost` | Address used for SSH |
| `nodes.<name>.networks` | Networks the node is attached to, for address allocation |
| `nodeTemplate.ansibleSSHPrivateKeySecret` | Secret holding the SSH private key used by the Jobs |
| `nodeTemplate.ansible.ansibleUser` | SSH user (needs passwordless sudo) |
| `nodeTemplate.ansible.ansibleVars` | Ansible variables (`edpm_*`): NIC configuration template, NTP servers, allowed SSH ranges... |
| `services` | Ordered list of `OpenStackDataPlaneService` names to run; a default list applies when it is empty (`openstack-operator/api/dataplane/v1beta1/openstackdataplanenodeset_types.go:64-66`) [CODE] |

The service list of the lab NodeSet (`lab/deployment/openstack/dataplane/nodeset.yaml.tmpl`), in execution order
[CODE]:

| Service | What its playbook does |
|---|---|
| `repo-setup` | A custom service defined by the lab: configures the package repositories on a CentOS Stream node |
| `bootstrap` | Base packages and prerequisites |
| `download-cache` | Pre-pulls container images |
| `configure-network`, `validate-network` | Applies the NIC configuration (os-net-config), checks connectivity |
| `install-os`, `configure-os`, `run-os` | OS packages, tuning, base host services |
| `ssh-known-hosts` | Distributes host keys between nodes (needed for migration) |
| `reboot-os` | Reboots if required |
| `install-certs` | Installs TLS certificates issued by the control plane's CA |
| `ovn` | Open vSwitch and the `ovn_controller` container |
| `neutron-metadata` | The OVN metadata agent container |
| `libvirt` | libvirt daemons |
| `nova` | The `nova_compute` container |

### Deployment

A Deployment is **imperative and one-shot**. Creating it starts the run; once it has completed it never runs again:
its controller returns at once when `status.deployed` is true
(`openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:108-110`) [CODE]. To apply a change you create a *new*
Deployment object with a new name.

```yaml
apiVersion: dataplane.openstack.org/v1beta1
kind: OpenStackDataPlaneDeployment
metadata:
  name: edpm-deployment
  namespace: openstack
spec:
  nodeSets:
    - openstack-edpm
```

Useful optional fields:

| Field | Effect | Kolla analogy |
|---|---|---|
| `servicesOverride` | Run only these services | `--tags` |
| `ansibleLimit` | Restrict the run to some nodes | `--limit` |
| `ansibleTags`, `ansibleSkipTags`, `ansibleExtraVars` | Passed to `ansible-runner` | `--tags`, `--skip-tags`, `-e` |
| `backoffLimit` | Retries of each Job, 6 by default | (none) |

The fields are defined in `openstack-operator/api/dataplane/v1beta1/openstackdataplanedeployment_types.go:31-69`
[CODE].

Durations observed on the lab [LAB: 2026-11-12]:

| Run | Duration |
|---|---|
| First full run | About 21 minutes |
| A later full run | About 14 minutes |
| A run limited to `nova` | About two and a half minutes |

### What a run looks like

For each service of each NodeSet, the operator creates a Kubernetes **Job** whose pod runs `ansible-runner` with the
service's playbook, a generated inventory, and the SSH key mounted from the Secret
(`openstack-operator/internal/dataplane/deployment.go:62-140`) [CODE]. The Job is named
`<service>-<deployment>-<nodeset>`, without the NodeSet for a service that sets `deployOnAllNodeSets`
(`openstack-operator/internal/dataplane/util/ansible_execution.go:247-254`) [CODE].

```bash
oc get osdpd -n openstack
oc get jobs -n openstack                       # <service>-<deployment>-<nodeset>
oc get pods -n openstack -l app=openstackansibleee
oc logs -n openstack job/nova-edpm-deployment-openstack-edpm | tail -20   # the familiar Ansible output
```

The whole chain, from the declaration to the node:

```mermaid
sequenceDiagram
    actor you as You
    participant api as Kubernetes API
    participant oso as openstack-operator
    participant job as Job pod (ansible-runner)
    participant node as compute node
    you->>api: edit the NodeSet (declares, changes nothing on the node)
    you->>api: create an OpenStackDataPlaneDeployment
    api-->>oso: new deployment
    loop for each service of the NodeSet, in order
        oso->>api: create a Job with inventory and SSH key
        api->>job: start the pod
        job->>node: run the playbook over SSH
        node-->>job: PLAY RECAP
        job-->>oso: Job complete or failed
    end
    oso->>api: deployment and NodeSet conditions Ready
```

When a task fails:

- The Job fails; Kubernetes retries it up to its backoff limit and the Deployment's conditions report the failure
  (`openstack-operator/internal/dataplane/deployment.go:186-272`) [CODE].
- After fixing the cause, create a new Deployment, optionally limited with
  `servicesOverride`.
- Searching the log for `fatal:` gives false positives on ignored errors: read the `PLAY RECAP` [LAB: 2026-11-12].

See the [data plane runbook](../docs/troubleshooting/dataplane.md).

### Detecting undeployed changes

Because the data plane is not continuously reconciled, a change to the NodeSet,
or to a control plane setting that feeds compute configuration, leaves the
nodes outdated until you deploy. The NodeSet status exposes this by comparing
hashes of what is declared and what was last deployed:

```bash
oc get osdpns openstack-edpm -n openstack \
  -o jsonpath='configHash={.status.configHash}{"\n"}deployedConfigHash={.status.deployedConfigHash}{"\n"}'
```

Different values mean "declared but not yet deployed", and the NodeSet is `False` until a deployment runs
(`openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:237-245`) [CODE]. Two
limits, observed on the lab [LAB: 2026-11-12] and explained by the code
([Data plane changes](../docs/operations/08-dataplane-changes.md)):

- A run limited with `servicesOverride` also sets `deployedConfigHash` and turns the NodeSet `True`: the hash is copied
  from any finished deployment, whatever its service list
  (`openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:609-628`) [CODE]. It says
  that *a* deployment finished, not that every service was applied.
- A change to a ConfigMap consumed by a service (`nova-extra-config`) does not move the hash at all: the hash covers
  the NodeSet spec only
  (`openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:966-972`) [CODE].

## Configuring `nova-compute`

`nova-compute` configuration is assembled from Secrets rendered by
`nova-operator` (transport URL, cell settings) plus an optional ConfigMap named `nova-extra-config`, whose files are placed in the compute service's configuration
directory by the `nova` data plane service. The service lists them as its data sources, the ConfigMap with
`optional: true` (`openstack-operator/config/services/dataplane_v1beta1_openstackdataplaneservice_nova.yaml:1-18`)
[CODE].

The lab runs its compute node as a virtual machine. Whether hardware
virtualisation is exposed to that VM decides the libvirt virtualisation type:

- With it (the lab as deployed), nova keeps its default, KVM, and the ConfigMap does not exist [LAB: 2026-11-12].
- Without it, the deployment script creates:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: nova-extra-config
  namespace: openstack
data:
  25-nova-extra.conf: |
    [libvirt]
    virt_type = qemu
    cpu_mode = none
```

With `virt_type = qemu` instances are fully emulated; this path was not executed on the lab, so its result is
[NOT AVAILABLE]. The file lands on the node as
`/etc/nova/nova.conf.d/25-nova-extra.conf` inside the `nova_compute`
container. The ConfigMap must exist before the Deployment runs; changing it
later requires a new Deployment (for example with `servicesOverride: [nova]`).

## What runs on a compute node

SSH to the node and you are back on familiar ground:

```bash
# On the compute node: ssh -i .work/dataplane-ssh-key cloud-admin@192.168.122.100
sudo podman ps --format '{{.Names}}\t{{.Status}}'
systemctl list-units 'edpm_*' 'virt*' --no-pager
sudo journalctl -u edpm_nova_compute --since '10 min ago' --no-pager
sudo podman logs --tail 50 ovn_controller
sudo ovs-vsctl show
sudo virsh list --all
```

- Three podman containers, each wrapped in a systemd unit named `edpm_<container>`: `nova_compute`, `ovn_controller`,
  `ovn_metadata_agent` [LAB: 2026-11-12]. They log to the journal.
- Generated configuration and certificates are under `/var/lib/openstack/` on
  the host, much like `/etc/kolla/<service>/`.
- libvirt (`virtqemud` and its companions) and Open vSwitch run as host
  services.
- The hypervisor name shown by OpenStack is the name the machine reported at registration, not necessarily the NodeSet
  node name `edpm-compute-0` [LAB: 2026-11-12].
- A manual edit of these files survives until the next data plane deployment
  that covers the service, which overwrites it. As on the control plane, the
  durable change is made in the CRs.

## Networks

The lab uses three of the usual OpenStack networks, each on its own interface
(the upstream `storage` network is omitted; see the
[architecture](../docs/architecture.md#networks)):

| Network | Carries | Who must reach it |
|---|---|---|
| `ctlplane` (192.168.122.0/24) | SSH from the Ansible Jobs to the nodes; DNS; also the lab's provider network | Ansible runner pods, compute nodes |
| `internalapi` (172.17.0.0/24) | Internal API endpoints, RabbitMQ, OVN southbound connections | Control plane pods, compute nodes |
| `tenant` (172.19.0.0/24) | Geneve tunnels between OVN chassis | Compute nodes |

The difficulty is specific to Kubernetes: **pods live on the cluster's internal
pod network, which external hosts cannot reach.** A compute node cannot open a
connection to the pod IP of RabbitMQ. Three mechanisms bridge the gap.

### NetworkAttachmentDefinition: a second NIC for a pod

By default a pod has one interface, on the pod network. Multus, the meta
network plugin included in OKD, can add more. A
`NetworkAttachmentDefinition` (NAD) describes one such secondary network:
which host interface to attach to (macvlan or bridge), and how to assign
addresses.

```bash
oc get network-attachment-definitions -n openstack
# Which secondary networks a pod is attached to, and with which IPs
oc get pod <pod> -n openstack \
  -o jsonpath='{.metadata.annotations.k8s\.v1\.cni\.cncf\.io/network-status}' | jq .
```

A service is attached through the `networkAttachments` list in its section of
the control plane CR, for example `[internalapi]`. On the lab, Neutron and the two OVN databases are attached to `internalapi`, and the Ansible runner pods to `ctlplane`
[LAB: 2026-11-12].

Deleting a NAD does nothing to running pods; the next pod that starts fails, and the service CR reports
`NetworkAttachmentsReady` as `False` [LAB: 2026-11-11]
([runbook](../docs/troubleshooting/reconciliation-not-progressing.md)).

For a Kolla operator: a NAD plays the role of `api_interface`,
`tunnel_interface` or `storage_interface`, but per pod instead of per host.

### MetalLB: a virtual IP on an isolated network

A NAD gives each pod its own address, which can change when the pod is
replaced. Compute nodes need **stable** addresses. MetalLB provides them: it
assigns an IP from a declared pool (`IPAddressPool`) to a Kubernetes Service
of type `LoadBalancer` and announces it on the node's interface in layer 2
mode (`L2Advertisement`).

```bash
oc get ipaddresspools,l2advertisements -n metallb-system
oc get svc -n openstack | grep LoadBalancer        # EXTERNAL-IP is the VIP
```

| Address [LAB: 2026-11-12] | Services |
|---|---|
| 172.17.0.80 (internalapi) | The six internal API endpoints, sharing the address on different ports (their names are in [Kubernetes building blocks](kubernetes-building-blocks.md#service)) |
| 172.17.0.85, 172.17.0.86 (internalapi) | `rabbitmq`, `rabbitmq-cell1` |
| 192.168.122.80 (ctlplane) | `dnsmasq-dns` |

The shared address is the functional equivalent of the keepalived internal
VIP in Kolla.

The OVN southbound database has no MetalLB address: compute nodes resolve
`ovsdbserver-sb.openstack.svc` through `dnsmasq-dns` to the internalapi
address of the database pod [LAB: 2026-11-12].

A Service whose `EXTERNAL-IP` stays `<pending>` has not obtained an address;
the causes and the real event texts are in the
[network runbook](../docs/troubleshooting/network.md).

### Routes: public HTTP endpoints

Public API endpoints use OKD Routes on the cluster's ingress, as
described in [Kubernetes building blocks](kubernetes-building-blocks.md#route).

### Why the lab uses network isolation

Upstream also has a mode without NADs or MetalLB, where every Service is
`ClusterIP`. It is enough for a control plane alone, but a compute node cannot
join: nothing it needs would be reachable from outside the cluster. The lab
therefore uses network isolation from the start.

One constraint comes from running on virtual machines of a cloud: the
underlying virtual network normally only delivers traffic for the addresses
it assigned to each port. MetalLB VIPs and the addresses of pods on secondary
networks are *additional* addresses (and, with macvlan, additional MAC
addresses), so the lab disables port security on the three OpenStack
networks. VLAN tagging between VMs is not available either, so each network
is a separate virtual network and interface rather than a VLAN on a trunk.
Details and the address plan: [architecture](../docs/architecture.md#networks).

### Connections to keep in mind when troubleshooting

| From | To | Purpose | Symptom when broken |
|---|---|---|---|
| Ansible Job pod | Compute node, SSH (22/tcp) | Deployment | Job fails with `UNREACHABLE` |
| Compute node | `dnsmasq-dns` at 192.168.122.80 (53) | Resolve control plane names | Name resolution errors in every agent |
| `nova_compute` | `rabbitmq-cell1` at 172.17.0.86 (5671/tcp, TLS) | RPC | Compute service `down` |
| `ovn_controller`, `ovn_metadata_agent` | Southbound DB pod on internalapi (6642/tcp, TLS) | Logical flows | Agent shown as not alive; ports stay `DOWN` |
| `nova_compute` | Internal API endpoints at 172.17.0.80 (HTTPS) | API calls | Errors in `nova_compute` logs at start-up or on boot |
| Compute node ↔ other chassis | Geneve (6081/udp) on `tenant` | Instance traffic | Instances up but no connectivity; check MTU first |

One real case from the lab: after a reboot of the OKD node alone, the OVN
metadata agent on the compute node did not reconnect to the southbound
database although its unit was active; restarting `edpm_ovn_metadata_agent`
fixed it [LAB: 2026-11-11] ([node and OKD runbook](../docs/troubleshooting/node-and-okd.md)).

MTU deserves special attention in a nested setup: Geneve adds overhead, and the
underlying virtual network already has a reduced MTU. The lab passes the real
MTU to Neutron through `customServiceConfig`; the chain is explained in the
[architecture](../docs/architecture.md#mtu).

## Host discovery

After the first successful deployment of a compute node, `nova-compute`
registers itself over RabbitMQ, but it must still be mapped to its cell before the scheduler uses it. nova-operator does not do it for data plane computes: its host-discover Job runs only
for compute templates of the control plane
(`nova-operator/internal/controller/nova/nova_controller.go:1411-1425`) [CODE]. The lab script runs the step you know
(`lab/scripts/bastion/07-openstack-dataplane.sh:180-181`) [CODE]:

```bash
oc rsh -n openstack nova-cell0-conductor-0 nova-manage cell_v2 discover_hosts --verbose
oc rsh -n openstack openstackclient openstack compute service list
oc rsh -n openstack openstackclient openstack hypervisor list
oc rsh -n openstack openstackclient openstack network agent list
```

## Related

- [Configuration, secrets and data](configuration-secrets-and-data.md#compute-nodes) — what a compute change needs
- [Data plane changes](../docs/operations/08-dataplane-changes.md) — the procedure, with its limits
- [Data plane runbook](../docs/troubleshooting/dataplane.md) — failed Jobs and unreachable nodes
- [Architecture](../docs/architecture.md#networks) — the address plan of the lab
