---
title: "From Kolla-Ansible to operators"
description: "What an operator who knows Kolla-Ansible keeps, and what changes, when the OpenStack operators run OpenStack on OKD."
tags: [operators, reconciliation, kolla-images, controlplane]
remember:
  - "The images are Kolla images: a pod runs <code>kolla_start</code>, and <code>kolla_set_configs</code> copies the files listed in a <code>config.json</code>, with <code>COPY_ALWAYS</code>. <span class=\"ev ev-code\">CODE</span>"
  - "<code>OpenStackControlPlane</code> plays the part of <code>globals.yml</code>: each section is copied into the resource of its service at every reconcile. <span class=\"ev ev-code\">CODE</span>"
  - "A manual edit of a managed object does not last: the operator writes back the whole pod template of its Deployment. <span class=\"ev ev-code\">CODE</span>"
  - "Compute nodes are still configured by Ansible over SSH, on demand, by an <code>OpenStackDataPlaneDeployment</code>. <span class=\"ev ev-code\">CODE</span>"
quiz:
  - q: "What replaces <code>/etc/kolla/config/keystone/keystone.conf</code> overrides?"
    options: ["A file edited in the Keystone pod", "<code>customServiceConfig</code> in the Keystone section of <code>OpenStackControlPlane</code>, written as <code>custom.conf</code> in <code>keystone.conf.d</code>"]
    answer: 1
    explain: "The operator writes <code>customServiceConfig</code> as <code>custom.conf</code>, which the image copies to <code>/etc/keystone/keystone.conf.d/custom.conf</code> <span class=\"ev ev-code\">CODE</span>."
    see: "translation-table"
  - q: "You edit the Keystone Deployment by hand. What happens?"
    options: ["The change stays until the next upgrade", "The operator writes the whole pod template back at its next reconcile"]
    answer: 1
    explain: "The operator owns the Deployment and its <code>CreateOrPatch</code> sets the whole pod template again <span class=\"ev ev-code\">CODE</span>; on the lab the edit was gone within a second <span class=\"ev ev-lab\">LAB</span>."
    see: "the-platform-repairs-itself-including-against-you"
  - q: "Does the admission webhook of <code>OpenStackVersion</code> forbid going back to an earlier <code>targetVersion</code>?"
    options: ["Yes, always", "No: it accepts a version the resource has already recorded, and what the services do then is not established"]
    answer: 1
    explain: "The update check only refuses a version that is neither the available one nor one recorded in the status <span class=\"ev ev-code\">CODE</span>; what a downgrade does to the databases is <span class=\"ev ev-na\">NOT AVAILABLE</span>."
    see: "upgrades-are-split-in-two"
---

# From Kolla-Ansible to operators

You already know what an OpenStack control plane is made of. This page maps what you do with Kolla-Ansible onto the
operator model of the OpenStack operators, and says what stays the same.

> [!NOTE]
> **Key answers**
>
> - **Same OpenStack, same images:** the pods run Kolla images, started by `kolla_start` with a `config.json`
>   [CODE] ([What stays exactly the same](#what-stays-exactly-the-same)).
> - **`globals.yml` becomes one resource:** `OpenStackControlPlane`, whose sections are copied into the resources of
>   the services at every reconcile [CODE] ([Translation table](#translation-table)).
> - **Manual fixes do not last:** the operators write back what they own [CODE] [LAB]
>   ([The platform repairs itself](#the-platform-repairs-itself-including-against-you)).
> - **Compute nodes are still Ansible:** one run per `OpenStackDataPlaneDeployment` [CODE]
>   ([Hosts matter less](#hosts-matter-less-for-the-control-plane-and-as-much-as-before-for-compute)).

## The one-paragraph summary

With Kolla-Ansible, *you* run a tool from a deployment host. The tool reads
`globals.yml`, `passwords.yml` and the inventory, renders configuration files,
and starts containers on hosts over SSH. Between two runs nothing watches the
platform: if a container is removed by hand it stays removed until someone runs
`kolla-ansible deploy` again.

With operators, you **declare** the platform as objects stored in the
Kubernetes API. Programs called operators run permanently inside the cluster,
watch those objects, and continuously make reality match them. There is no
deployment host and no "run": saving the object *is* the deployment, and the
correction loop never stops. The control plane operator creates or patches the
resource of each enabled service at every reconcile
(`openstack-operator/internal/openstack/keystone.go:130-138`) [CODE].

## Translation table

The right-hand column uses Kubernetes object types (Pod, Deployment,
StatefulSet, Secret, Service, Route, Job). Each one is explained, with its
Kolla equivalent, in
[Kubernetes building blocks](kubernetes-building-blocks.md). A *custom
resource* (CR) is an object of a type that an operator adds to the Kubernetes
API; see
[Operators, CRDs and reconciliation](operators-crds-and-reconciliation.md).

| Kolla-Ansible | Operator model in this lab | Notes |
|---|---|---|
| Deployment host with `kolla-ansible` installed | The OKD cluster itself, plus `oc` on the bastion | The logic lives in the operators, not on a deployment host |
| `globals.yml` | The `OpenStackControlPlane` custom resource (CR) | One YAML object describing which services are enabled and how |
| `/etc/kolla/config/<service>/*.conf` overrides | `customServiceConfig` (and `defaultConfigOverwrite`) fields inside the CR | Written as `custom.conf` and copied to `/etc/<service>/<service>.conf.d/` (`lib-common/modules/common/const.go:28-29`, `keystone-operator/templates/keystoneapi/config/keystone-api-config.json:10-15`) [CODE] |
| `passwords.yml` | The `osp-secret` Kubernetes Secret | Referenced from the CR by `spec.secret`, and passed to each service that has none of its own (`openstack-operator/internal/openstack/keystone.go:138-140`) [CODE] |
| Inventory groups (`control`, `network`, `compute`) | For the control plane: the Kubernetes scheduler and `nodeSelector`. For compute nodes: `OpenStackDataPlaneNodeSet` | Control plane pods are scheduled; they are not pinned to a host by an inventory |
| A Kolla container (`nova_api`) | A container inside a Pod (`nova-api-0`) | Several closely related containers can share one pod |
| `docker ps` / `podman ps` | `oc get pods -n openstack` | |
| `docker logs nova_api` | `oc logs -n openstack nova-api-0 -c nova-api-api` | `nova-api-0` has two containers, `nova-api-api` and `nova-api-log`; list them with `oc get pod <pod> -o jsonpath='{.spec.containers[*].name}'` |
| `docker exec -it nova_api bash` | `oc rsh -n openstack nova-api-0` | |
| `docker restart nova_api` | `oc delete pod` (the Deployment or StatefulSet recreates it) | Not `oc rollout restart`: the annotation it adds is in the pod template, which the operator writes back (`lib-common/modules/common/deployment/deployment.go:59-68`) [CODE]. See [Restart a service](../docs/operations/03-restart-a-service.md) |
| `kolla-ansible genconfig` | The service operator renders configuration into the Secret `<service>-config-data` | Automatic, on every reconcile (`keystone-operator/internal/controller/keystoneapi_controller.go:1623-1645`, `keystone-operator/internal/keystone/volumes.go:59-63`) [CODE] |
| `kolla-ansible reconfigure` | Reconciliation | Automatic and continuous; the pods roll only when the hash of the inputs changes ([`restarts-on-drift`](../start/conventions.md#operation-impact-classes)) [CODE] |
| `kolla-ansible deploy --tags nova` | Not needed; each service operator reconciles its own CR | |
| `kolla-ansible bootstrap-servers` / `prechecks` | For compute nodes: the first data plane services (`bootstrap`, `configure-network`, `validate-network`...) run as Ansible jobs | |
| HAProxy + keepalived VIP | Kubernetes `Service` (load balancing to pods), OKD `Route` (public HTTPS entry), MetalLB (the internal VIP on the internalapi network) | No HAProxy container to manage |
| MariaDB container + `mariadb_recovery` | `Galera` CR managed by `mariadb-operator` | After a full stop the operator picks the node to bootstrap from the reported sequence numbers (`mariadb-operator/internal/controller/galera_controller.go:130-200`) [CODE] |
| `kolla_toolbox`, admin `openrc` | The `openstackclient` pod | `oc rsh -n openstack openstackclient` |
| `kolla-ansible upgrade` | `OpenStackVersion` CR (`spec.targetVersion`) | Operator upgrade and service image update are two separate steps; the update runs in a fixed order (`openstack-operator/internal/controller/core/openstackversion_controller.go:262-471`) [CODE]; see [lifecycle](../docs/lifecycle/index.md) |
| `kolla-ansible pull` / `openstack_release` + registry | Image references held by the `OpenStackVersion` CR | Individual images can be overridden with `customContainerImages` |
| `kolla-ansible deploy --limit compute01` | `OpenStackDataPlaneDeployment` CR (optionally with `ansibleLimit` or `servicesOverride`) | This part of the model is still Ansible over SSH; see [data plane changes](../docs/operations/08-dataplane-changes.md) |
| `/var/log/kolla/<service>/` | Container standard output, read with `oc logs` | On compute nodes: journald and podman; see [Logs](../docs/operations/02-logs.md) |
| `kolla-ansible mariadb-backup` | `GaleraBackup` CR | Defined by mariadb-operator (`mariadb-operator/api/v1beta1/galerabackup_types.go:1-30`) [CODE] |

## What stays exactly the same

- **OpenStack itself.** Keystone, Nova, Neutron and Glance are the same
  code, with the same configuration options, the same APIs, the same database
  schemas and the same RabbitMQ usage. `openstack server list` behaves the same.
- **Configuration semantics.** A `[DEFAULT] debug = true` snippet means what it
  has always meant. Only the delivery mechanism changes.
- **Containers.** Services still run in Kolla images built from RDO packages. The
  pod starts `/usr/local/bin/kolla_start` with `KOLLA_CONFIG_STRATEGY=COPY_ALWAYS`,
  and `kolla_set_configs` copies the files listed in a `config.json` from
  `/var/lib/config-data/` to their place, as in a Kolla-Ansible container
  (`keystone-operator/internal/keystone/deployment.go:36,83`,
  `keystone-operator/templates/keystoneapi/config/keystone-api-config.json:1-15`)
  [CODE]. The one-shot jobs use the same image with `KOLLA_BOOTSTRAP`
  (`keystone-operator/internal/keystone/dbsync.go:38-39`) [CODE]. On compute
  nodes the services still run under podman and systemd, without Kubernetes.
- **Architecture knowledge.** Cells, placement, OVN northbound/southbound,
  Galera quorum, RabbitMQ queues: your troubleshooting instincts remain valid.
  The OpenStack-level diagnosis is unchanged; the Kubernetes layer is an extra
  place to look *before* you reach it.

## What changes in daily work

### You edit objects, not files on hosts

There is no `/etc/kolla` to edit. The source of truth is the
`OpenStackControlPlane` CR named `openstack` in the cluster, rendered from
`deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl`.

**[READ-ONLY]**

```bash
oc get openstackcontrolplane -n openstack
oc get openstackcontrolplane openstack -n openstack -o yaml | less
```

A change is made by modifying that object. The control plane operator copies
the section into the service resource; the service operator renders new
configuration, and rolls the pods when the hash of its inputs changes
(`keystone-operator/internal/controller/keystoneapi_controller.go:1232`,
`keystone-operator/internal/keystone/deployment.go:84`) [CODE]:

**[CHANGE]** Restarts the Keystone pod (a short API outage with one replica).

```bash
oc patch openstackcontrolplane openstack -n openstack --type=merge -p '
spec:
  keystone:
    template:
      customServiceConfig: |
        [DEFAULT]
        debug = true
'
```

The complete, validated procedure (including how to revert) is
[Change service configuration](../docs/operations/04-change-service-configuration.md).

### The platform repairs itself, including against you

If you delete a Keystone pod, a new one is created at once and was ready after
about half a minute on the lab [LAB: 2026-11-11]. If you edit the generated
configuration Secret or the Keystone `Deployment` by hand, the operator puts it
back: it owns both (`keystone-operator/internal/controller/keystoneapi_controller.go:406,408`),
so a change wakes it, and it writes the whole pod template again
(`lib-common/modules/common/deployment/deployment.go:59-68`) [CODE]. On the lab it
took less than a second [LAB: 2026-11-11].

This is the biggest behavioural difference with Kolla:
**manual fixes on managed objects do not last**. The durable fix is always a
change to the CR. The mechanics are explained in
[Why manual edits of managed objects do not stick](operators-crds-and-reconciliation.md#why-manual-edits-of-managed-objects-do-not-stick).

### Health is read from status conditions

Instead of checking that containers are `Up`, you read the conditions that each
operator writes into the `status` of its CR:

**[READ-ONLY]**

```bash
oc get openstackcontrolplane openstack -n openstack \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.message}{"\n"}{end}'
```

A condition that is `False` names the layer that is blocked (input Secret missing, database not ready, deployment not ready...). The `Ready`
condition of the control plane mirrors the highest-priority condition that is not
true (`openstack-operator/internal/controller/core/openstackcontrolplane_controller.go:190-214`)
[CODE]. This is usually a faster entry point than logs.

### Two kinds of "is it running?"

There are now two inventories of the same service, and you will use both:

| Question | Where to ask | Example |
|---|---|---|
| Is the process running, on which node, how many restarts? | Kubernetes | `oc get pods -n openstack -l service=nova-api -o wide` |
| Is the service registered and reporting in OpenStack? | OpenStack | `openstack compute service list` |

The two views can disagree:

- A pod can be `Running` while the OpenStack service is `down` (for example,
  RabbitMQ unreachable).
- Conditions can all be `True` while an API answers 503 (seen on the lab after a password change [LAB: 2026-11-11], see
  [Passwords and secrets](../docs/operations/07-passwords-and-secrets.md)).

Check Kubernetes first, then OpenStack.

### Hosts matter less for the control plane, and as much as before for compute

Control plane pods are placed by the Kubernetes scheduler. On the single-node
lab they all land on the same node, but nothing in the CR says so.

Compute nodes are different: they are outside the cluster, they are listed
explicitly in an `OpenStackDataPlaneNodeSet`, and they are configured by
Ansible playbooks (the `edpm-ansible` collection) launched as Kubernetes Jobs (pods that run once, to completion), one per service
and NodeSet, only when an `OpenStackDataPlaneDeployment` is created
(`openstack-operator/internal/dataplane/deployment.go:62-140`,
`openstack-operator/internal/controller/dataplane/openstackdataplanedeployment_controller.go:301-317`)
[CODE]. That half of the platform will feel familiar. See
[Control plane and data plane](control-plane-and-data-plane.md).

### Upgrades are split in two

Kolla ties tool version and OpenStack release together. Here:

1. Upgrading the **operators** changes the controllers and makes new service
   images *available*. It goes through the Operator Lifecycle Manager (OLM),
   the OKD component that installs operators from a catalog, much like a
   package manager; see
   [OKD in brief](okd-in-brief.md#operator-lifecycle-manager).
2. Updating the **services** happens only when you set
   `spec.targetVersion` on the `OpenStackVersion` CR.

Neither step has a documented downgrade. The admission webhook of
`OpenStackVersion` does accept a `targetVersion` that the resource has already
recorded, so going back is not refused
(`openstack-operator/api/core/v1beta1/openstackversion_webhook.go:114-127`)
[CODE]; what the services and their databases do then is [NOT AVAILABLE]. Treat
both as one-way operations and take backups first; what the lab could and
could not verify is in [Rollback limitations](../docs/lifecycle/04-rollback-limitations.md).

## A first tour of the lab

**[READ-ONLY]**

```bash
# The operators: one controller-manager pod per service operator
oc get pods -n openstack-operators

# The declared control plane and its overall readiness
oc get openstackcontrolplane -n openstack

# The service-level CRs created from it
oc get keystoneapi,galera,rabbitmq,memcached,glance,neutronapi,nova,ovndbcluster -n openstack

# The resulting workloads and pods
oc get deployments,statefulsets -n openstack
oc get pods -n openstack

# OpenStack's own view
oc rsh -n openstack openstackclient openstack endpoint list
oc rsh -n openstack openstackclient openstack compute service list
```

## Related

- [Kubernetes building blocks](kubernetes-building-blocks.md) — each object of the right-hand column, on a real
  OpenStack service
- [Operators, CRDs and reconciliation](operators-crds-and-reconciliation.md) — how a change of a resource reaches a pod
- [Kolla-Ansible Academy](../../day2/) — the same operations with Kolla-Ansible, read in its code
