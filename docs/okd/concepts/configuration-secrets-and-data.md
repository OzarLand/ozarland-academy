---
title: "Configuration, secrets and persistent data"
description: "Where the configuration of a service comes from, where the passwords live, which inputs roll which pods, and which data survives, read in the operator sources."
tags: [configuration, secrets, tls, storage, dataplane]
remember:
  - "Two inputs: <code>osp-secret</code> and <code>OpenStackControlPlane</code>. Everything rendered from them is rewritten by the operators."
  - "Three layers: the operator's templates, <code>customServiceConfig</code> written as <code>custom.conf</code> in <code>conf.d</code>, and <code>defaultConfigOverwrite</code> for whole files. <span class=\"ev ev-code\">CODE</span>"
  - "TLS is on by default for the public routes and between pods; certificates last 5 years and their CAs 10 years by default. <span class=\"ev ev-code\">CODE</span>"
  - "The configuration hash of a NodeSet is a hash of its spec only: a changed ConfigMap such as <code>nova-extra-config</code> does not show as a pending change. <span class=\"ev ev-code\">CODE</span>"
  - "Galera, RabbitMQ, the OVN databases and Glance keep data on volumes; never delete the Galera volume claims."
quiz:
  - q: "A key named by <code>passwordSelectors</code> is missing from <code>osp-secret</code>. What does the service do?"
    options: ["It starts with an empty password", "Its <code>InputReady</code> condition is False and nothing is deployed for it"]
    answer: 1
    explain: "The operator checks the Secret and its keys before rendering anything, and sets <code>InputReady</code> to False when one is missing <span class=\"ev ev-code\">CODE</span>."
    see: "passwords-the-osp-secret-secret"
  - q: "You change <code>nova-extra-config</code>. Does the NodeSet show that a deployment is needed?"
    options: ["Yes, its configuration hash changes", "No: the hash covers the NodeSet spec only"]
    answer: 1
    explain: "<code>GetSpecConfigHash</code> hashes <code>instance.Spec</code> only <span class=\"ev ev-code\">CODE</span>; you must remember to run a new deployment."
    see: "compute-nodes"
  - q: "What is the default lifetime of a service certificate?"
    options: ["90 days", "43800 hours (5 years), with CAs of 87600 hours (10 years)"]
    answer: 1
    explain: "The default of <code>spec.tls</code> in <code>OpenStackControlPlane</code> sets these durations <span class=\"ev ev-code\">CODE</span>; a renewal was never observed on the lab."
    see: "tls-certificates-from-cert-manager"
---

# Configuration, secrets and persistent data

Where does `keystone.conf` come from? Where are the passwords? Which change rolls which pods, and what survives a pod
restart? This page answers those questions for the operator model.

Every command block on this page is read-only. Some print credentials: run them on the lab, and do not paste their
output into tickets or chats.

> [!NOTE]
> **Key answers**
>
> - **Two inputs:** the Secret `osp-secret` and the `OpenStackControlPlane` resource; everything else is generated
>   ([Overview](#overview)).
> - **Three layers of configuration:** templates, `customServiceConfig`, `defaultConfigOverwrite`, rendered into the
>   Secret `<service>-config-data` [CODE] ([Service configuration](#service-configuration)).
> - **Compute nodes do not follow:** a change reaches them only with a new `OpenStackDataPlaneDeployment`, and a changed
>   ConfigMap does not even move the NodeSet hash [CODE] ([Compute nodes](#compute-nodes)).
> - **TLS on by default,** certificates of 5 years and CAs of 10 years [CODE]
>   ([TLS](#tls-certificates-from-cert-manager)).

## Overview

```text
 inputs                       operators generate                 pods consume
┌──────────────────────┐     ┌───────────────────────────┐     ┌──────────────────────┐
│ Secret osp-secret    │────▶│ Secret <svc>-config-data  │────▶│ /etc/<svc>/<svc>.conf│
│ (passwords)          │     │ (rendered config files)   │     │ /etc/<svc>/*.conf.d/ │
│                      │     │                           │     │                      │
│ OpenStackControlPlane│────▶│ Secrets cert-*  (TLS)     │────▶│ /etc/pki/tls/...     │
│ (structure, options, │     │ Secret rabbitmq-transport-│     │                      │
│  customServiceConfig)│     │   url-*                   │     │                      │
│                      │     │ PVCs (database, images)   │────▶│ /var/lib/mysql, ...  │
└──────────────────────┘     └───────────────────────────┘     └──────────────────────┘
```

There are two inputs. Everything in the middle column is generated and must
not be edited by hand (see
[why manual edits do not stick](operators-crds-and-reconciliation.md#why-manual-edits-of-managed-objects-do-not-stick)).

## Passwords: the `osp-secret` Secret

`osp-secret` is the equivalent of Kolla's `passwords.yml`: one Kubernetes
Secret in the `openstack` namespace, which must exist **before** the control
plane and is referenced by `spec.secret` of the `OpenStackControlPlane` CR.
In the lab, `scripts/bastion/06-openstack-controlplane.sh` generates it with random values directly in the cluster
(`lab/scripts/bastion/06-openstack-controlplane.sh:36-53`) [CODE]; the passwords exist nowhere else.

| Key | Used for |
|---|---|
| `AdminPassword` | Keystone `admin` user |
| `DbRootPassword` | Galera root password |
| `DatabasePassword` | Service database accounts (legacy default) |
| `MetadataSecret` | Shared secret between Nova metadata and the OVN metadata agent |
| `<Service>Password` | One per Keystone-registered service user: `PlacementPassword`, `GlancePassword`, `NeutronPassword`, `NovaPassword`... The lab creates one for every service the operators know, enabled or not (23 keys in total) |
| Service-specific keys | For example `HeatAuthEncryptionKey`, `BarbicanSimpleCryptoKEK`: only needed if the service is enabled |

```bash
# Key names only (safe)
oc get secret osp-secret -n openstack -o json | jq -r '.data | keys[]'

# Which key a service expects: its passwordSelectors
oc get keystoneapi keystone -n openstack -o jsonpath='{.spec.secret}{"  "}{.spec.passwordSelectors}{"\n"}'
```

Each service CR has a `passwordSelectors` field mapping "the password I need"
to "a key name in the Secret" (for Keystone: `admin: AdminPassword`). If the key is missing, the service CR reports `InputReady` as `False` and nothing is deployed for that service
(`keystone-operator/internal/controller/keystoneapi_controller.go:887-940`) [CODE].

Changing a password in `osp-secret` after deployment is **not** a simple
rollout. Observed on the lab with `PlacementPassword` [LAB: 2026-11-11]: the operator re-renders the configuration and
restarts the pod, but does not change the Keystone user's password, so Placement answers 503 while every condition is
`True`. The code says why: the service user is created once and then reused as it is
(`lib-common/modules/openstack/user.go:58-61`) [CODE].
Rotation is a two-step change, described in
[Passwords and secrets](../docs/operations/07-passwords-and-secrets.md); database
password rotation was not exercised on the lab.

## Service configuration

The configuration of a service is built from three layers. The diagram shows
them for Keystone, from the fields of the CR to the files in the pod:

```mermaid
flowchart LR
    tpl["Layer 1: operator templates,<br/>filled from the CR and other objects<br/>(database, transport URL, TLS paths)"]
    csc["Layer 2: customServiceConfig<br/>(INI snippet in the CR)"]
    dco["Layer 3: defaultConfigOverwrite<br/>(file name and full content, in the CR)"]
    secret["Secret keystone-config-data<br/>(rendered by keystone-operator)"]
    main["/etc/keystone/keystone.conf"]
    custom["/etc/keystone/keystone.conf.d/custom.conf<br/>(loaded after the main file)"]
    whole["whole non-INI files,<br/>for example policy.yaml"]
    tpl -->|"keystone.conf"| secret
    csc -->|"custom.conf"| secret
    dco -->|"replaces a generated file"| secret
    secret --> main
    secret --> custom
    secret --> whole
```

### Layer 1: generated defaults

Each service operator embeds templates for its configuration files and fills
them from the CR and from other objects: database host and credentials,
transport URL, Keystone endpoints, memcached servers, TLS paths. The result is stored in a Secret named after the service, typically `<service>-config-data`
(`keystone-operator/internal/controller/keystoneapi_controller.go:1623-1645`) [CODE].

```bash
oc get secrets -n openstack | grep config-data
oc get secret keystone-config-data -n openstack -o json | jq -r '.data | keys[]'
# Prints credentials:
oc get secret keystone-config-data -n openstack -o jsonpath='{.data.keystone\.conf}' | base64 -d
```

For Keystone the Secret holds `keystone.conf`, `custom.conf`, `httpd.conf`, `ssl.conf`, `my.cnf`,
`keystone-api-config.json` and `TemplateParameters` [LAB: 2026-11-11].

### Layer 2: `customServiceConfig`

`customServiceConfig` is a free-text oslo.config (INI) snippet in the CR. The
operator writes it to a separate file in the service's `*.conf.d` directory,
which the service loads **after** the main file, so your values win
(`keystone-operator/templates/keystoneapi/config/keystone-api-config.json:10-15`) [CODE].

```yaml
spec:
  keystone:
    template:
      customServiceConfig: |
        [DEFAULT]
        debug = true
        [token]
        expiration = 7200
```

```bash
# Where it lands in the Keystone pod
oc exec -n openstack deployment/keystone -- ls /etc/keystone/keystone.conf.d/
oc exec -n openstack deployment/keystone -- cat /etc/keystone/keystone.conf.d/custom.conf
```

The file name differs per service: `custom.conf` for Keystone (`lib-common/modules/common/const.go:28-29`),
`02-nova-override.conf` for Nova (`nova-operator/templates/nova/metadata/config/nova-metadata-config.json:17-18`)
[CODE].

This is the direct equivalent of dropping a file into
`/etc/kolla/config/keystone/`. Points to remember:

- The operator does **not** validate the content, and the CR is accepted
  whatever the snippet contains. A typo in an option name is silently ignored
  by oslo.config; an invalid value makes the service fail. On the lab a bad value put `nova-scheduler` in `CrashLoopBackOff`, while API pods failed without crash-looping
[LAB: 2026-11-11]
  ([runbook](../docs/troubleshooting/pod-pending-or-crashloop.md)).
- Do not put secrets in `customServiceConfig`: the CR is readable by anyone who
  can read the namespace's custom resources.
- Services with several components expose the field at several levels. For
  Nova, a snippet under `spec.nova.template.apiServiceTemplate` affects only
  the API pods; under a cell's `conductorServiceTemplate`, only that conductor.
  Use `oc explain` to find the available levels.
- The lab manifest uses the field twice: for the Glance file store and for
  the Neutron MTU
  (`deployment/openstack/controlplane/openstackcontrolplane.yaml.tmpl`).

### Layer 3: `defaultConfigOverwrite`

`defaultConfigOverwrite` is a map of *file name → full content* used to replace whole non-INI files that the operator
would otherwise generate, typically `policy.yaml` or an `api-paste.ini`. Keystone copies the map into the files it
renders (`keystone-operator/internal/controller/keystoneapi_controller.go:1541`) [CODE].

```yaml
spec:
  keystone:
    template:
      defaultConfigOverwrite:
        policy.yaml: |
          "identity:list_users": "role:admin or role:auditor"
```

Use it sparingly: you take ownership of the whole file, and you lose the
operator's future changes to it.

### How a change is applied

Editing either field changes the rendered Secret, which changes the
configuration hash, which rolls the pods of that service. The sequence and the
commands to follow it are in
[How a change propagates](operators-crds-and-reconciliation.md#how-a-change-propagates);
the validated procedure is
[Change service configuration](../docs/operations/04-change-service-configuration.md).

Always verify at three levels:

```bash
# 1. The operator accepted and processed the change
oc get keystoneapi keystone -n openstack \
  -o jsonpath='{range .status.conditions[*]}{.type}={.status}{"\n"}{end}'
# 2. New pods are running (AGE is recent)
oc get pods -n openstack -l service=keystone
# 3. The option is present in the running container
oc exec -n openstack deployment/keystone -- grep -r expiration /etc/keystone/keystone.conf.d/
```

### Compute nodes

On data plane nodes, configuration is rendered by the same service operators
into Secrets, then **copied onto the node by Ansible**.

An extra snippet for `nova-compute` can be provided through the ConfigMap
`nova-extra-config`, which the stock `nova` data plane service picks up. On a
lab with KVM this ConfigMap does not exist; its content and the case where
the deployment script creates it are in
[Configuring `nova-compute`](control-plane-and-data-plane.md#configuring-nova-compute).

Unlike the control plane, a change there is **not** applied automatically:

- It needs a new `OpenStackDataPlaneDeployment`.
- Changing the ConfigMap does not even move the NodeSet configuration hash, so nothing signals that a run is needed:
  the hash is a hash of the NodeSet spec only
  (`openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:966-972`) [CODE]. Only the
  ConfigMaps and Secrets named in `ansibleVarsFrom` are compared with their deployed content
  (`openstack-operator/internal/controller/dataplane/openstackdataplanenodeset_controller.go:974-990`) [CODE]
  ([Detecting undeployed changes](control-plane-and-data-plane.md#detecting-undeployed-changes)).

The validated procedure is
[Data plane changes](../docs/operations/08-dataplane-changes.md).

## Databases and database accounts

A service operator never talks to MariaDB as root itself. It creates two small
CRs and lets `mariadb-operator` do the work:

| CR | Meaning | Kolla equivalent |
|---|---|---|
| `MariaDBDatabase` | "Create schema `keystone` on Galera instance `openstack`" | The `mysql_db` task in the service role |
| `MariaDBAccount` | "Create a database user with a generated password, granted on that schema" | The `mysql_user` task, with the password from `passwords.yml` |

```bash
oc get mariadbdatabase,mariadbaccount -n openstack
oc get mariadbaccount placement -n openstack -o jsonpath='{.spec}{"\n"}'
```

The lab has seven databases (`glance`, `keystone`, `neutron`, `nova-api`, `nova-cell0`, `nova-cell1`, `placement`),
each with an account of the same name [LAB: 2026-11-12]. An account names a generated user (`placement_<random>`) and a
Secret `<name>-db-secret` (`mariadb-operator/api/v1beta1/mariadbdatabase_funcs.go:901,911`) with a single key,
`DatabasePassword` [CODE].

The service CR's `databaseInstance` field (for example `openstack` or
`openstack-cell1`) selects which Galera cluster hosts the schema. The lab has
two: `openstack` for the API-level databases and `openstack-cell1` for the Nova
cell database, mirroring the cells v2 layout.

```bash
# The client in the galera container already has the root credentials.
# The same client can modify data: do not run write statements here.
oc exec -n openstack openstack-galera-0 -c galera -- mysql -uroot -e 'SHOW DATABASES;'
```

## Message bus: `TransportURL`

Similarly, a service that needs RabbitMQ creates a `TransportURL` CR.
`infra-operator` resolves it against a `RabbitMq` instance and writes the complete
`rabbit://user:password@host:port/vhost` URL into the Secret `rabbitmq-transport-url-<name>`
(`infra-operator/internal/controller/rabbitmq/transporturl_controller.go:624`) [CODE], which the service operator
then injects into the `transport_url` option (`keystone-operator/internal/controller/keystoneapi_controller.go:1555`)
[CODE].

```bash
oc get transporturl -n openstack
oc get secrets -n openstack | grep rabbitmq-transport-url
```

The lab has four `TransportURL` objects [LAB: 2026-11-12] (`keystone-keystone-transport`,
`neutron-neutron-transport`, `nova-api-transport`, `nova-cell1-transport`),
each with a Secret `rabbitmq-transport-url-<name>`.

They point to one of two RabbitMQ clusters: `rabbitmq` (API level) and
`rabbitmq-cell1` (Nova cell1, also used by `nova-compute` on the compute
nodes).

If RabbitMQ is not ready, the `TransportURL` is not ready, and every service
depending on it waits with an explicit condition. Dependency ordering is not
scripted anywhere: it *emerges* from each operator waiting for its inputs.

## TLS: certificates from cert-manager

TLS is enabled by default for both public endpoints (`spec.tls.ingress`) and pod-to-pod traffic (`spec.tls.podLevel`),
with CAs valid 87600 hours (10 years) and certificates valid 43800 hours (5 years)
(`openstack-operator/api/core/v1beta1/openstackcontrolplane_types.go:96`) [CODE].

Certificates are not generated by a playbook; they are requested as objects
from **cert-manager**, a separate operator that must be installed before the
OpenStack operators.

| Object (cert-manager) | Role |
|---|---|
| `Issuer` | A certificate authority able to sign requests. The lab has five [LAB: 2026-11-12]: `selfsigned-issuer` and the root CAs `rootca-public`, `rootca-internal`, `rootca-ovn` and `rootca-libvirt` |
| `Certificate` | A request: "a certificate for these DNS names, signed by that issuer, renewed before expiry" |
| Secret | Where cert-manager stores the resulting key and certificate; mounted by the service pod |

```bash
oc get issuers -n openstack
oc get certificates -n openstack             # READY column, expiry with -o wide
oc get secrets -n openstack | grep '^cert-'
# The CA bundle distributed to pods and to the openstackclient pod
oc get secret combined-ca-bundle -n openstack -o json | jq -r '.data | keys[]'
```

- `combined-ca-bundle` holds `tls-ca-bundle.pem` and `internal-ca-bundle.pem`.
- Renewal is handled by cert-manager; the lab has not been running long enough to observe one, so what a renewal
  restarts is [NOT AVAILABLE]. A renewed certificate is an input of the services that mount it: its hash is part of
  their input hash (`keystone-operator/internal/controller/keystoneapi_controller.go:1194-1225`) [CODE].
- If cert-manager is absent or an issuer is not ready, the control plane
  reports its CA condition or the service's `TLSInputReady` condition as
  `False`.

## Persistent data

Only a few services keep state on disk. They request it through PVCs using the
StorageClass named in `spec.storageClass` of the control plane CR.

| Service | What is stored | PVC on the lab | If the PVC is lost |
|---|---|---|---|
| Galera (`openstack`, `openstack-cell1`) | All OpenStack databases | `mysql-db-openstack-galera-0`, `mysql-db-openstack-cell1-galera-0` | Total loss of the cloud's state unless a backup exists |
| RabbitMQ (`rabbitmq`, `rabbitmq-cell1`) | Queues, users, definitions | `persistence-rabbitmq-server-0`, `persistence-rabbitmq-cell1-server-0` | Recreated empty; done once on the lab for `rabbitmq-cell1`, see the [runbook](../docs/troubleshooting/galera-and-rabbitmq.md) |
| OVN NB and SB databases | Logical network state | `ovndbcluster-nb-etc-ovn-ovsdbserver-nb-0`, `ovndbcluster-sb-etc-ovn-ovsdbserver-sb-0` | Not tested on the lab |
| Glance (file store) | Image data | `glance-glance-default-single-0` | Images are lost (records remain in the database) |

All of these run as StatefulSets. Everything else (Keystone, Nova, Neutron
API, Placement, Memcached) keeps nothing on disk: its pods can be deleted
freely.

```bash
oc get pvc -n openstack
oc get pv
oc get storageclass
```

Practical consequences:

- **The StorageClass decides where your cloud's data really is.** On the lab
  the volumes are directories on the OKD node root volume
  (`/var/lib/openstack-lab-pv/`): they survive pod and node restarts, but not
  the loss of that volume.
- A PVC stuck in `Pending` blocks the StatefulSet, hence the service CR, hence
  the control plane. Check `oc describe pvc <name>` and its events.
- With pre-created volumes a claim is bound to a whole PV: `storageRequest`
  only has to fit within the PV size (`STORAGE_PV_SIZE`).
- Deleting the `OpenStackControlPlane` CR is an uninstall: everything it owns
  is garbage-collected. Assume data may be lost and take backups first.

## What to back up

| What | Why | How |
|---|---|---|
| The `OpenStackControlPlane` and the other CRs | They *are* the deployment | Templates in Git, plus an export of the live objects |
| `osp-secret` | Passwords must match the databases; in the lab they exist only in the cluster | Export, stored securely outside Git |
| Galera databases | The state of the cloud | `GaleraBackup` CR (scheduled dump to a PVC) |
| Image data | The Glance volume | Volume-level backup |
| Certificates and CA Secrets | So that data plane nodes keep trusting the control plane after a rebuild | Export of the Secrets, stored securely |

The procedures are in
[Backup and restore](../docs/lifecycle/05-backup-and-restore.md). Every backup was run on the lab, and so were a
`GaleraRestore` of both database instances and one etcd restore [LAB: 2026-11-12]; the other restores were not.

## Related

- [Operators, CRDs and reconciliation](operators-crds-and-reconciliation.md#how-a-change-propagates) — how a change of
  an input becomes a rolling restart
- [Change service configuration](../docs/operations/04-change-service-configuration.md) — the procedure, with its
  verification
- [Passwords and secrets](../docs/operations/07-passwords-and-secrets.md) — why a password change is a two-step change
- [Backup and restore](../docs/lifecycle/05-backup-and-restore.md) — what to keep, and the restores run on the lab
