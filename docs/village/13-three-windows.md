---
title: "13. Three ways to ask"
description: "Horizon, the command line and the libraries are clients of the same APIs."
remember:
- "Every OpenStack service exposes a REST API; it is the only way to talk to it."
- "Horizon, the <code>openstack</code> CLI, SDKs and tools such as Terraform are all clients of those APIs."
- "Changing the client does not change what you are allowed to do: roles and policies decide."
quiz:
- q: "An action is refused in Horizon. Will the CLI allow it?"
  options:
  - "Yes, the CLI has more rights"
  - "No, both call the same API with the same token and policy"
  answer: 1
  explain: "All clients send the same API calls; the answer depends on roles and policies, not on the client."
  see: "what-it-is-in-openstack"
- q: "Which option shows the API requests the CLI sends?"
  options:
  - "<code>--debug</code>"
  - "<code>--verbose-api</code>"
  - "<code>--trace-http</code>"
  answer: 0
  explain: "<code>openstack … --debug</code> prints the requests, the endpoints and the answers."
  see: "see-it-for-real"
---

# 13. Three ways to ask

One member of the team likes the web dashboard. Another types commands. A third writes scripts. All three see the same list
of machines.

This is not a coincidence: each tool is only a client. Behind them, the services answer through their APIs, and every
request goes there, whatever tool sent it.

> [!IMPORTANT]
> **Keep in mind.** Changing the client does not change the service being asked. The rights and the answers depend on
> the cloud: if your role does not allow an action, no client will let you do it.

## What it is in OpenStack

- Every OpenStack service exposes a **REST API** over HTTP. That is the only way to talk to it.
- **Horizon** is the web dashboard: a client that calls those APIs for you.
- The **`openstack` command-line client** (OSC) is another client, convenient for scripts and repeatable work.
- SDKs (such as `openstacksdk` in Python) and tools such as Terraform or Ansible are clients too.

All of them authenticate with Keystone, read the catalog and send the same API calls.

## The diagram

```mermaid
flowchart LR
    H["Horizon<br/>(web dashboard)"] -->|"HTTPS + token"| NAPI["Nova API"]
    CLI["openstack CLI"] -->|"HTTPS + token"| NAPI
    SDK["SDK, Terraform, Ansible"] -->|"HTTPS + token"| NAPI
    NAPI -->|"answer: the same list of servers"| H
```

## See it for real

In Horizon: **Project → Compute → Instances**. On the command line:

```bash
openstack server list
openstack server list --debug
```

`--debug` shows the actual API requests the client sends, and the endpoint from the catalog it sends them to.

**Next:** [14. Behind the APIs →](14-behind-the-town-hall.md)
