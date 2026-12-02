---
title: "OVN in the OpenStack operators"
description: "How the OpenStack operators run OVN for Neutron: ovn-operator, ML2/OVN only, the data plane nodes, and two OVNs on one OKD cluster."
tags: [ovn, operators, okd, neutron, dataplane, networking]
level: master
remember:
  - "The operators deploy Neutron with ML2/OVN only: <code>ml2MechanismDrivers</code> defaults to <code>ovn</code>, and RHOSO 18 supports nothing else."
  - "<code>ovn-operator</code> runs the NB and SB databases and <code>ovn-northd</code> as pods, from <code>OVNDBCluster</code> and <code>OVNNorthd</code> resources."
  - "<code>ovn-controller</code> runs on the data plane nodes as a podman container; on OKD nodes only if <code>nicMappings</code> is set."
  - "Compute nodes find the Southbound database by a DNS name, <code>ovsdbserver-sb.openstack.svc</code>, served by the control plane's dnsmasq."
  - "An OKD cluster with these operators has two OVNs that never talk: OVN-Kubernetes for pods, the operators' OVN for instances."
quiz:
  - q: "No <code>nicMappings</code> is declared in the OVN template. Where does <code>ovn-controller</code> run?"
    options: ["On every OKD node", "Only on the data plane nodes", "Nowhere"]
    answer: 1
    explain: "Without <code>nicMappings</code> the control plane deletes the <code>OVNController</code> resource; <code>ovn-controller</code> runs only as the <code>ovn_controller</code> container on EDPM nodes <span class=\"ev ev-code\">CODE</span> <span class=\"ev ev-lab\">LAB</span>."
    see: "where-each-piece-runs"
  - q: "<code>ovn-nbctl show</code> lists <code>GR_okd-0</code> and <code>transit_switch</code>. Which OVN are you looking at?"
    options: ["The operators' OVN, for OpenStack", "OVN-Kubernetes, for pods"]
    answer: 1
    explain: "Those names belong to OVN-Kubernetes. Neutron's objects are named <code>neutron-&lt;uuid&gt;</code>."
    see: "two-ovns-on-one-cluster"
---

# OVN in the OpenStack operators

The OpenStack operators (`openstack-k8s-operators`, upstream of Red Hat OpenStack Services on OpenShift 18) deploy
Neutron on OKD or OpenShift. Their only network back end is ML2/OVN. This page reads the operators at the same `18-stable`
commits as the [OKD lab](../../../okd/start/conventions/#sources), and reuses what that lab recorded.

> [!NOTE]
> **Key answers**
>
> - **ML2/OVN only:** default of the operator, and the only back end RHOSO 18 supports ([ML2/OVN only](#ml2ovn-only)).
> - **Who runs what:** databases and northd as pods, `ovn-controller` on data plane nodes, OVS as a host service there
>   ([Where each piece runs](#where-each-piece-runs)).
> - **How computes reach OVN:** a DNS name, published by the operator ([Reaching the Southbound database](#reaching-the-southbound-database)).
> - **Two OVNs on one cluster:** how to tell them apart ([Two OVNs on one cluster](#two-ovns-on-one-cluster)).
> - **Compared with Kolla-Ansible:** distributed floating IPs on, one database member by default
>   ([Compared with Kolla-Ansible](#compared-with-kolla-ansible)).

## ML2/OVN only

- `neutron-operator` sets `ml2MechanismDrivers` to `{"ovn"}` when the field is not given
  (`neutron-operator/api/v1beta1/neutronapi_types.go:127-129`) [CODE].
- Its configuration template adds the `ovn-router` service plugin when OVN is on, uses Geneve for tenant networks with
  `max_header_size = 38`, and turns on distributed floating IPs
  (`neutron-operator/templates/neutronapi/config/01-neutron.conf:6-7`, `:25-26`, `:31`, `:41`) [CODE].
- Red Hat documents ML2/OVN as the networking back end of RHOSO 18
  ([Configuring networking services](https://docs.redhat.com/en/documentation/red_hat_openstack_services_on_openshift/18.0/html-single/configuring_networking_services/index)).

## Where each piece runs

```mermaid
flowchart TB
  subgraph OKD["OKD cluster, namespace openstack"]
    NAPI[neutron-api pod] -->|ssl 6641| NB[(ovsdbserver-nb-0)]
    NAPI -->|ssl 6642| SB[(ovsdbserver-sb-0)]
    NB --> NORTHD[ovn-northd pod] --> SB
    DNS[dnsmasq-dns<br/>serves ovsdbserver-sb.openstack.svc]
  end
  subgraph EDPM["Data plane node (compute)"]
    OC[ovn_controller<br/>podman] --> OVS[openvswitch.service<br/>on the host]
    MD[ovn_metadata_agent<br/>podman]
  end
  OC -->|ssl 6642 over internalapi| SB
  OC -.->|name lookup| DNS
```

| Piece | Resource and owner | Runs as |
|---|---|---|
| NB and SB databases | `OVNDBCluster` (`ovndbcluster-nb`, `ovndbcluster-sb`), `ovn-operator` | StatefulSet pods `ovsdbserver-nb-0`, `ovsdbserver-sb-0`, with a persistent volume |
| `ovn-northd` | `OVNNorthd`, `ovn-operator` | Pod |
| `ovn-controller` on OKD nodes | `OVNController`, `ovn-operator`: a DaemonSet with `ovn-controller`, `ovsdb-server` and `ovs-vswitchd` containers (`ovn-operator/internal/ovncontroller/daemonset.go:42`, `:262`, `:290`) | Only when `nicMappings` is set: otherwise the control plane deletes the resource (`openstack-operator/internal/openstack/ovn.go:421-425`) [CODE] |
| `ovn-controller` on data plane nodes | Data plane service `ovn` (playbook `osp.edpm.ovn`, ConfigMap `ovncontroller-config`) (`openstack-operator/config/services/dataplane_v1beta1_openstackdataplaneservice_ovn.yaml:1-9`) | Podman container `ovn_controller`, systemd unit `edpm_ovn_controller` [LAB: 2026-11-12] |
| Open vSwitch on data plane nodes | `edpm_ovs` role | The host package and its `openvswitch` service, not a container (`edpm-ansible/roles/edpm_ovs/defaults/main.yml:27-37`, `edpm-ansible/roles/edpm_ovs/tasks/install.yml:25-35`) [CODE] |
| Metadata agent | Data plane service `neutron-metadata` | Podman container on the data plane node |

Defaults of `OVNDBCluster`: one replica, election timer 10 000 ms, inactivity probe 60 000 ms
(`ovn-operator/api/v1beta1/ovndbcluster_types.go:76`, `:93`, `:98`, `:103`) [CODE]. A single replica is a RAFT cluster
of one: no quorum loss, but no redundancy either. The OKD lab ran with one, and `cluster/status` showed `Role: leader`
[LAB: 2026-11-12] ([knowledge base](../../../okd/reference/knowledge-base/openstack-networking-ovn/)).

The data plane `ovn-controller` is configured by `edpm-ansible` through the same `external_ids` as with Kolla:
`ovn-bridge` (`br-int`), `ovn-encap-type` (`geneve`), `ovn-remote`, `ovn-bridge-mappings`
(`edpm-ansible/roles/edpm_ovn/defaults/main.yml:14`, `:44`, `:91-113`) [CODE].

## Reaching the Southbound database

The address given to the data plane is a DNS name built from the Service:
`ssl:ovsdbserver-sb.openstack.svc:6642` (`ovn-operator/internal/ovndbcluster/dnsdata.go:64-70`) [CODE]. `ovn-operator`
publishes that name with the pod's internalapi address in a `DNSData` record
(`ovn-operator/internal/ovndbcluster/dnsdata.go:16-47`), which `dnsmasq-dns` serves to the nodes [CODE]
([OKD lab, OVN component](../../../okd/components/ovn/)). The address reaches the nodes through the ConfigMap
`ovncontroller-config`, and only with a new data plane deployment that runs the `ovn` service.

So a compute that cannot resolve that name loses OVN, even when the database pod is healthy. The OKD lab recorded a case
where the metadata agent did not reconnect after a reboot [LAB] (same page, "Evidence").

## Two OVNs on one cluster

On an OKD cluster with the OpenStack operators there are two independent OVN deployments
[LAB: 2026-11-12] ([knowledge base](../../../okd/reference/knowledge-base/okd-networking/)):

| | OVN-Kubernetes (pods, Services) | Operators' OVN (instances, routers, FIPs) |
|---|---|---|
| Namespace | `openshift-ovn-kubernetes` | `openstack` |
| Databases | containers `nbdb`, `sbdb` of each `ovnkube-node` pod | pods `ovsdbserver-nb-0`, `ovsdbserver-sb-0` |
| CMS | `ovnkube-controller` | `neutron-api` (ML2/OVN) |
| Chassis | the OKD nodes | the data plane nodes (and OKD nodes only with `nicMappings`) |
| Object names | `ovn_cluster_router`, `join`, `GR_<node>`, `transit_switch` | `neutron-<uuid>` |
| Geneve | between OKD nodes, on the machine network | between chassis, on the tenant network |

They share the technology, port 6081 and bridge names (`br-int`, `br-ex`), on different machines and networks. Before
running any `ovn-nbctl`, check which one you are talking to: the object names answer at once.

## Compared with Kolla-Ansible

| Topic | Kolla-Ansible 2026.1 with OVN | Operators, `18-stable` |
|---|---|---|
| Back end choice | `openvswitch` by default, `ovn` optional | `ovn` |
| Database members | one per `control` host, usually 3 | 1 by default |
| Southbound relays | on by default with OVN | none: a search of the `ovn-operator` Go sources finds no relay |
| Distributed floating IPs | off (`neutron_ovn_distributed_fip: false`) | on |
| `ovn-controller` | container on every compute and network node | podman container on data plane nodes; OKD nodes only with `nicMappings` |
| Open vSwitch | containers `openvswitch_db`, `openvswitch_vswitchd` | host service on data plane nodes |

Sources: [Neutron with ML2/OVN](../ovn/ml2-ovn.md#in-kolla-ansible-20261) and the citations above [CODE].

## See also

- [OVN on the OKD lab](../../../okd/components/ovn/) and [Neutron on the OKD lab](../../../okd/components/neutron/).
- [OVN-Kubernetes in OKD](ovn-kubernetes-in-okd.md).
- [Debug on OKD and the operators](../debug/debug-on-okd.md).
