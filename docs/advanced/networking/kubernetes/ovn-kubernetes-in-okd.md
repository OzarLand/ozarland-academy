---
title: "OVN-Kubernetes in OKD"
description: "How OKD uses OVN for pods and Services: OVN-Kubernetes in interconnect mode, one OVN per node, gateway modes, Geneve and the topology."
tags: [ovn, ovn-kubernetes, okd, kubernetes, networking]
level: master
remember:
  - "OVN-Kubernetes is the network plugin of OKD: the default for new clusters since 4.12, the only one since OpenShift SDN was removed in 4.17."
  - "In interconnect mode every node runs its own OVN: its own NB and SB databases, <code>ovn-northd</code> and <code>ovn-controller</code>, inside the <code>ovnkube-node</code> pod."
  - "The CMS is <code>ovnkube-controller</code>, which writes the node's OVN from Kubernetes objects. Never write into that OVN by hand."
  - "Nodes are joined by a transit switch over Geneve, UDP 6081 by default."
  - "By default the gateway is shared: egress traffic leaves through OVS <code>br-ex</code>, not through the host routing table."
quiz:
  - q: "Where are the OVN databases of an OKD node?"
    options: ["In three central pods of <code>openshift-ovn-kubernetes</code>", "In the containers <code>nbdb</code> and <code>sbdb</code> of the node's own <code>ovnkube-node</code> pod", "In etcd"]
    answer: 1
    explain: "The <code>ovnkube-node</code> DaemonSet carries <code>nbdb</code>, <code>sbdb</code>, <code>northd</code>, <code>ovn-controller</code> and <code>ovnkube-controller</code> on every node <span class=\"ev ev-code\">CODE</span>."
    see: "one-ovn-per-node"
  - q: "Which setting makes egress traffic leave through the host routing table instead of <code>br-ex</code>?"
    options: ["<code>routingViaHost: true</code> in <code>gatewayConfig</code>", "<code>genevePort</code>", "<code>mtu</code>"]
    answer: 0
    explain: "The Cluster Network Operator renders <code>OVN_GATEWAY_MODE=local</code> when <code>routingViaHost</code> is set, <code>shared</code> otherwise <span class=\"ev ev-code\">CODE</span>."
    see: "gateway-modes"
---

# OVN-Kubernetes in OKD

OKD, like OpenShift, networks its pods and Services with OVN-Kubernetes: the same OVN as on the previous pages, with
Kubernetes as the CMS instead of Neutron. This page explains what that OVN looks like, so that it is not confused with the
OVN of OpenStack on the [next page](ovn-in-openstack-operators.md).

> [!NOTE]
> **Key answers**
>
> - **History:** default for new installations since 4.12; OpenShift SDN removed in 4.17 ([History](#history)).
> - **One OVN per node:** interconnect mode, every node has its own databases ([One OVN per node](#one-ovn-per-node)).
> - **Topology:** `ovn_cluster_router`, a switch per node, `join`, `GR_<node>`, `ext_<node>`, `transit_switch`
>   ([Logical topology](#logical-topology)).
> - **Gateway:** shared by default, local with `routingViaHost` ([Gateway modes](#gateway-modes)).
> - **Sources:** the `release-4.22` branches of the Cluster Network Operator and of OpenShift's OVN-Kubernetes. Which
>   commits the OKD build `4.22.0-okd-scos.10` holds is [NOT AVAILABLE] ([Sources and versions](../../reference/sources-and-versions.md)).

## History

- OVN-Kubernetes became the default network plugin for new installations in OpenShift 4.12
  ([Red Hat Bugzilla 2233731](https://bugzilla.redhat.com/show_bug.cgi?id=2233731)).
- OpenShift SDN was removed in 4.17 ([Red Hat, "OpenShiftSDN CNI removal in OCP 4.17"](https://access.redhat.com/node/7108647));
  clusters had to migrate before upgrading ([OKD 4.16, migrating from OpenShift SDN](https://docs.okd.io/4.16/networking/ovn_kubernetes_network_provider/migrate-from-openshift-sdn.html)).

The OKD lab of this academy runs OKD `4.22.0-okd-scos.10`: OVN-Kubernetes is its only network plugin
([OKD lab, versions](../../../okd/reference/versions-and-validation/)).

## One OVN per node

The Cluster Network Operator (CNO) renders OVN-Kubernetes into the namespace `openshift-ovn-kubernetes` as two
workloads (`cluster-network-operator/pkg/network/ovn_kubernetes.go:83-90`) [CODE]:

| Workload | Containers | Role |
|---|---|---|
| DaemonSet `ovnkube-node` (`cluster-network-operator/bindata/network/ovn-kubernetes/self-hosted/ovnkube-node.yaml:1-11`) | `ovn-controller` (`:149`), `ovn-acl-logging` (`:191`), `northd` (`:265`), `nbdb` (`:302`), `sbdb` (`:366`), `ovnkube-controller` (`:427`), and two `kube-rbac-proxy` | A complete OVN on each node, with `ovnkube-controller` as its CMS |
| Deployment `ovnkube-control-plane` (`cluster-network-operator/bindata/network/ovn-kubernetes/self-hosted/ovnkube-control-plane.yaml:2-12`) | `ovnkube-cluster-manager` (`:93`), started with `--init-cluster-manager` (`:170-174`) | Allocates subnets and IDs for the nodes; at most two replicas (`cluster-network-operator/pkg/network/ovn_kubernetes.go:445-450`) |

[CODE] for the whole table.

This is the **interconnect** architecture: instead of one central RAFT cluster, each node is its own OVN zone, and the
zones are stitched together by a transit switch. Consequences:

- The OVN databases of a node hold that node's view only, and are rebuilt by `ovnkube-controller` from the Kubernetes
  API. The OKD lab recorded them under `/var/lib/ovn-ic/etc` on the node [LAB: 2026-11-12]
  ([knowledge base](../../../okd/reference/knowledge-base/okd-networking/)).
- The clients inside the pod need `--no-leader-only`: the databases are not a multi-member cluster
  [LAB: 2026-11-12] (same entry).
- `ovnkube-controller` owns every row. A row written by hand is overwritten or removed.

## Logical topology

The names come from `ovn-kubernetes/go-controller/pkg/types/const.go:43-68` [CODE]:

| Object | Name | What it is |
|---|---|---|
| Cluster router | `ovn_cluster_router` | Distributed router for pod-to-pod traffic |
| Node switch | the node name | The pod subnet of the node |
| Join switch | `join` | Links the cluster router to the gateway router; default subnet `100.64.0.0/16` (`ovn-kubernetes/go-controller/pkg/config/config.go:202`) [CODE] |
| Gateway router | `GR_<node>` | North-south: SNAT of pods, Services with external IPs |
| External switch | `ext_<node>` | Attaches the gateway router to `br-ex` |
| Transit switch | `transit_switch` | Joins the zones of all nodes; default subnet `100.88.0.0/16` (`ovn-kubernetes/go-controller/pkg/config/config.go:256`) [CODE] |

Services are OVN load balancers, NetworkPolicies are ACLs. On the one-node lab, the platform alone created 240 load
balancers and 421 ACLs before any workload [LAB: 2026-11-12]
([knowledge base](../../../okd/reference/knowledge-base/okd-networking/)).

## Gateway modes

The CNO renders `OVN_GATEWAY_MODE=local` when `gatewayConfig.routingViaHost` is true, and `shared` otherwise
(`cluster-network-operator/pkg/network/ovn_kubernetes.go:318-322`) [CODE].

- **Shared** (default): egress traffic is sent by OVN through `br-ex`, the OVS bridge that holds the node's main
  interface. The host's own traffic uses the same bridge.
- **Local**: egress traffic goes to the host and follows the host routing table and its firewall rules.

`br-ex` here is the OKD node's bridge, owned by OVN-Kubernetes; it is unrelated to a `br-ex` of OpenStack on a compute.
The masquerade subnet used between host and OVN is `169.254.0.0/17` by default
(`cluster-network-operator/pkg/network/ovn_kubernetes.go:80`) [CODE].

## Geneve between nodes

Pod traffic between nodes is encapsulated in Geneve, on UDP port 6081 unless `genevePort` is set
(`cluster-network-operator/pkg/network/ovn_kubernetes.go:1293-1296`) [CODE]. The same port is used by the OVN of
OpenStack between chassis: what keeps them apart is the network they run on, not the protocol
([next page](ovn-in-openstack-operators.md#two-ovns-on-one-cluster)).

## See also

- [OKD in brief](../../../okd/concepts/okd-in-brief/) and the
  [OKD networking knowledge base](../../../okd/reference/knowledge-base/okd-networking/).
- [Debug on OKD and the operators](../debug/debug-on-okd.md).
- The project's own design notes: [OVN-Kubernetes architecture](https://github.com/ovn-org/ovn-kubernetes/blob/master/docs/design/architecture.md).
