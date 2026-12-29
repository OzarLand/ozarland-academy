---
title: "3. Who may ask for what"
description: "What Keystone does: identity, roles and tokens, and the catalog that lists where each service answers."
remember:
- "Keystone authenticates users and issues <strong>tokens</strong>; every request to a service carries one."
- "A <strong>role</strong> says what a user may do, always in a <strong>scope</strong>: a project or a domain."
- "The <strong>service catalog</strong> lists the endpoints where each service answers. Keystone neither builds resources nor routes requests."
quiz:
- q: "What does the service catalog give a client?"
  options:
  - "The URLs (endpoints) where each service's API answers"
  - "A copy of every resource of the project"
  - "A route through which Keystone forwards the requests"
  answer: 0
  explain: "Clients read the catalog to know where to send each request; they then call the service directly with their token."
  see: "what-it-is-in-openstack"
- q: "A user has a valid token. Can they do anything they want in the cloud?"
  options:
  - "Yes, a token opens every door"
  - "No: what is allowed depends on their roles in the token's scope and on each service's policy"
  answer: 1
  explain: "The token proves identity and scope; the role in that scope and the policy of each service decide what is allowed."
  see: "what-it-is-in-openstack"
---

# 3. Who may ask for what

The services are running. The first question any of them must answer is: who is asking, and is this person allowed to?

If each service kept its own list of users, there would be as many passwords as services. OpenStack has one identity
service instead. You prove who you are once, and you get a token. You then show this token to the other services. The
same answer also tells you where these services are: it is the catalog.

> [!IMPORTANT]
> **Keep in mind.** The catalog says where to reach a service; Keystone does not build the machine and does not route
> the requests itself. A token does not allow everything: what it allows depends on the roles given in a scope, and on
> each service's own policy.

## What it is in OpenStack

**Keystone** is the identity service. Every request to any OpenStack service carries a **token** that Keystone
issued and that the service checks.

- **Users** (and groups) prove who they are, usually with a password or an application credential.
- **Roles** say what a user may do (`member`, `reader`, `admin`…), always in a **scope**: a project or a domain.
- A **token** is a short-lived proof of identity and scope. Clients get one and send it with every request.
- The **service catalog** lists each service and its **endpoints**: the URLs where its API answers. Clients read it
  to know where to send each request.

## The diagram

```mermaid
sequenceDiagram
    participant N as You (client)
    participant K as Keystone
    participant S as Another service (e.g. Nova)
    N->>K: name + password, for a project
    K-->>N: token + service catalog
    N->>S: request + token (to the endpoint from the catalog)
    S->>K: is this token valid? (cached)
    K-->>S: yes: user, project, roles
    S-->>N: answer, if the policy allows it
```

## See it for real

```bash
openstack token issue
openstack catalog list
```

The first shows the token you got and the project it is scoped to; the second lists the services and their endpoints.

**Next:** [4. Projects and quotas →](04-neris-file.md)
