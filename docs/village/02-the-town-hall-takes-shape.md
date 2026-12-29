---
title: "2. The services are deployed"
description: "How Kolla-Ansible deploys and configures the OpenStack services, in containers, on the hosts of an inventory."
remember:
- "Kolla-Ansible deploys the OpenStack services as containers on the hosts listed in an inventory, with the settings of <code>globals.yml</code>."
- "<code>bootstrap-servers</code> prepares the hosts, <code>prechecks</code> verifies them, <code>deploy</code> starts the services."
- "Kolla-Ansible builds the cloud; it does not create the users' machines. Users ask the deployed services."
quiz:
- q: "A user wants a new virtual machine. Who handles that request?"
  options:
  - "Kolla-Ansible"
  - "The deployed OpenStack services (Nova, Neutron, Glance…)"
  answer: 1
  explain: "Kolla-Ansible deploys and changes the platform; once the services run, users talk to them through their APIs."
  see: "what-it-is-in-openstack"
- q: "Which command checks the hosts before anything is deployed?"
  options:
  - "<code>kolla-ansible prechecks</code>"
  - "<code>kolla-ansible deploy</code>"
  - "<code>openstack server create</code>"
  answer: 0
  explain: "<code>prechecks</code> verifies the hosts and the configuration; <code>deploy</code> then starts the services."
  see: "see-it-for-real"
---

# 2. The services are deployed

Before anyone can ask for a virtual machine, the services that take requests must be installed: identity, compute,
network, images and more. Each has its own programs, its own settings and its own dependencies. Installing them by hand,
server after server, would give a different result each time.

A deployment tool does it from a written description: which service goes on which host, and with which settings. The
tool first checks that the hosts are reachable and ready. Then it deploys, the same way every time.

> [!IMPORTANT]
> **Keep in mind.** Kolla-Ansible deploys the services of the cloud. It does not create the virtual machines of the
> users: once the services are running, users ask the services themselves, and Kolla-Ansible is out of the way until
> the operators change or upgrade the platform.

## What it is in OpenStack

Each OpenStack service is a set of programs (an API, workers, agents) that must be installed, configured and kept
running on the right hosts. **Kolla** packages each of them as a **container image**. **Kolla-Ansible**
uses Ansible to put those containers on the hosts listed in an **inventory**, with the settings of `globals.yml`.

- The inventory says which host plays which role (controller, compute, network, storage).
- `bootstrap-servers` prepares the hosts, `prechecks` verifies them, `deploy` starts the services.
- The same files describe the platform every time, so it can be rebuilt, changed or upgraded the same way.

Kolla-Ansible is one deployment tool among several. The [OKD OpenStack lab](../okd/) shows another one, where
Kubernetes operators do this job.

## The diagram

```mermaid
flowchart LR
    OP["Operator"] -->|"runs"| KA["Kolla-Ansible<br/>+ inventory + globals.yml"]
    KA -->|"deploys containers"| C1["Controller hosts<br/>Keystone, Nova API,<br/>Neutron server, Glance…"]
    KA -->|"deploys containers"| C2["Compute hosts<br/>nova-compute, libvirt,<br/>network agents"]
    U["User"] -.->|"later, asks the services,<br/>not Kolla-Ansible"| C1
```

A dotted arrow is a later, separate interaction: users talk to the deployed services.

## See it for real

On the deployment host, with an inventory called `multinode` (operator work, not something a user runs):

```bash
kolla-ansible bootstrap-servers -i ./multinode
kolla-ansible prechecks -i ./multinode
kolla-ansible deploy -i ./multinode
```

In the [Quick lab](../lab/) a script, `deploy.sh`, runs these commands for you on the lab VM, and keeps their output in
log files you can read: the lab guide says where. The [day-2 module](../day2/) explains what each of them really does.

**Next:** [3. Who may ask for what →](03-the-register-and-the-passes.md)
