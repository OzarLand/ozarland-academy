---
title: "Debug on OKD and the operators"
description: "Where the OVN and OVS tools are on OKD with the OpenStack operators, for OVN-Kubernetes and for the operators' OVN."
tags: [debugging, ovn, ovn-kubernetes, okd, operators, networking]
level: master
impact: [read-only]
remember:
  - "Decide first which OVN you need: <code>openshift-ovn-kubernetes</code> for pods, <code>openstack</code> for instances."
  - "OVN-Kubernetes: <code>oc exec</code> into the node's <code>ovnkube-node</code> pod, container <code>nbdb</code>, <code>sbdb</code> or <code>ovn-controller</code>, with <code>--no-leader-only</code>."
  - "Operators' OVN: <code>oc exec ovsdbserver-nb-0 -c ovsdbserver-nb</code>; always pass <code>-c</code>, each pod has an exporter container."
  - "On a data plane node, <code>ovn_controller</code> is a podman container and OVS a host service."
  - "<code>ovnkube-trace</code> traces between two pods in both directions."
---

# Debug on OKD and the operators

The layers of the [method](method.md) are the same on OKD; what changes is where each tool lives. Every command here
was recorded on the OKD lab of this academy [LAB: 2026-11-12], in its knowledge base, unless marked otherwise. Commands
reading OVN-Kubernetes help when pods are affected; commands reading the operators' OVN help when instances are.

> [!NOTE]
> **Key answers**
>
> - **OVN-Kubernetes:** containers of `ovnkube-node`, on the node that hosts the pod ([OVN-Kubernetes](#ovn-kubernetes)).
> - **Operators' OVN:** database pods in `openstack`, `ovn_controller` on data plane nodes ([The operators' OVN](#the-operators-ovn)).
> - **DNS first** when a compute loses OVN ([A compute lost the Southbound database](#a-compute-lost-the-southbound-database)).

## OVN-Kubernetes

```bash
NODE=<node name>
POD=$(oc get pods -n openshift-ovn-kubernetes -l app=ovnkube-node \
      --field-selector spec.nodeName=$NODE -o name)
oc exec -n openshift-ovn-kubernetes $POD -c nbdb -- ovn-nbctl --no-leader-only show
oc exec -n openshift-ovn-kubernetes $POD -c sbdb -- ovn-sbctl --no-leader-only show
oc exec -n openshift-ovn-kubernetes $POD -c ovn-controller -- ovn-appctl -t ovn-controller connection-status
oc logs -n openshift-ovn-kubernetes $POD -c ovnkube-controller --tail=100
```

- The containers are those of the DaemonSet rendered by the Cluster Network Operator
  (`cluster-network-operator/bindata/network/ovn-kubernetes/self-hosted/ovnkube-node.yaml:149-427`) [CODE]. Each pod
  holds the OVN of its own node only ([One OVN per node](../kubernetes/ovn-kubernetes-in-okd.md#one-ovn-per-node)): pick
  the pod on the node of the affected pod.
- Without `--no-leader-only` the client waits for a clustered leader that does not exist [LAB: 2026-11-12]
  ([knowledge base](../../../okd/reference/knowledge-base/okd-networking/)).
- To trace between two pods, `ovnkube-trace -src <pod> -src-namespace <ns> -dst <pod> -dst-namespace <ns> -tcp -dst-port <port>`
  runs `ovn-trace`, `ofproto/trace` and `ovn-detrace` in both directions
  (`ovn-kubernetes/docs/troubleshooting/ovnkube-trace.md:8-45`) [CODE]. Whether the OKD release ships the binary in a
  ready-to-use image is [NOT AVAILABLE].
- OVS on the node: `oc debug node/$NODE -- chroot /host ovs-vsctl show`, then [Debug Open vSwitch](debug-ovs.md).
- Never write into this OVN: `ovnkube-controller` owns every row [LAB: 2026-11-12] (same entry).

## The operators' OVN

```bash
oc -n openstack get ovndbcluster,ovnnorthd,ovncontroller
oc -n openstack exec ovsdbserver-nb-0 -c ovsdbserver-nb -- ovn-nbctl show
oc -n openstack exec ovsdbserver-sb-0 -c ovsdbserver-sb -- ovn-sbctl show
oc -n openstack exec ovsdbserver-nb-0 -c ovsdbserver-nb -- ovn-nbctl get NB_Global . nb_cfg sb_cfg hv_cfg
oc -n openstack exec ovsdbserver-nb-0 -c ovsdbserver-nb -- \
  ovs-appctl -t /etc/ovn/ovnnb_db.ctl cluster/status OVN_Northbound
oc -n openstack exec ovsdbserver-sb-0 -c ovsdbserver-sb -- \
  ovs-appctl -t /etc/ovn/ovnsb_db.ctl cluster/status OVN_Southbound
```

Recorded on the lab [LAB: 2026-11-12]
([knowledge base](../../../okd/reference/knowledge-base/openstack-networking-ovn/)):

- each OVN pod has a second container, `openstack-network-exporter`: pass `-c`;
- inside the database pods the tools use the local socket under `/etc/ovn`, so no connection option is needed;
- `ovn-appctl -t ovn-northd status` fails in the northd pod; its control socket is `/tmp/ovn-northd.1.ctl`;
- the `neutron-api` pod has the certificates but not `ovn-nbctl`: do not look for the tools there.

The objects are named as with Kolla ([the mapping](../ovn/ml2-ovn.md#from-neutron-objects-to-ovn-objects)), so the
checks of [Debug OVN](debug-ovn.md) apply unchanged once the prefix is replaced.

### On a data plane node

```bash
sudo podman ps --filter name=ovn                     # ovn_controller, ovn_metadata_agent
sudo podman logs --tail 50 ovn_controller
sudo systemctl status edpm_ovn_controller
sudo ovs-vsctl get Open_vSwitch . external_ids:ovn-remote external_ids:ovn-encap-ip external_ids:ovn-bridge-mappings
sudo ovs-vsctl show
```

`ovn-remote` is the name `ssl:ovsdbserver-sb.openstack.svc:6642`, written by `edpm-ansible`
(`edpm-ansible/roles/edpm_ovn/defaults/main.yml:109-112`) [CODE]; the lab showed it with the tunnel address of the
compute as `ovn-encap-ip` [LAB: 2026-11-12] ([knowledge base](../../../okd/reference/knowledge-base/okd-networking/)).

## A compute lost the Southbound database

1. On the compute: `sudo podman logs --tail 50 ovn_controller` shows connection errors to the Southbound address.
2. Resolve the name on the compute: `getent hosts ovsdbserver-sb.openstack.svc`. No answer means the control plane DNS
   (`dnsmasq-dns`) is not reachable or has no record: the address is published by `ovn-operator` as a `DNSData` record
   (`ovn-operator/internal/ovndbcluster/dnsdata.go:16-47`) [CODE].
3. If the name resolves, test the port from the compute (`nc -vz <address> 6642`) and look at the database pod.
4. After DNS is back, the OVN metadata agent may not reconnect by itself: the lab recorded that case after a reboot
   ([OKD lab, OVN component](../../../okd/components/ovn/)) [LAB].

## See also

- [Network connectivity problems on the OKD lab](../../../okd/troubleshooting/network/).
- [OVN in the OpenStack operators](../kubernetes/ovn-in-openstack-operators.md) and
  [OVN-Kubernetes in OKD](../kubernetes/ovn-kubernetes-in-okd.md).
