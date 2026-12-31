---
title: Memcached
description: "Operate memcached with Kolla-Ansible @release@: what the cache holds, what its restart changes, how to check it."
tags: [memcached, cache, tokens]
---

# Memcached

Memcached keeps in memory the tokens already checked and the sessions of Horizon. It holds nothing that must be saved.

| | |
|---|---|
| Tag | `memcached` |
| Hosts | Controllers |
| Container | `memcached`, port 11211 |
<!-- if: ..2024.1 -->
| Options | `memcached_max_memory`, `memcached_connection_limit` in `globals.yml`. See [known bugs](../troubleshooting/known-bugs-and-limitations.md#a-change-of-memcached-options-is-not-seen): a change is not seen by the run |
<!-- else -->
| Options | `memcached_max_memory`, `memcached_connection_limit` in `globals.yml` |
<!-- end -->

## A restart

The users of Horizon log in again, and Keystone works more for some minutes, because the tokens are checked again.
Restart one controller at a time.

> [!WARNING]
> The **list** of the memcached hosts is written in almost all the services, and in the Neutron agents of the computes.
> Adding or removing a host restarts them all. See
> [the change of a controller](../operations/change-control-plane-membership.md).

## Check

```bash
docker ps --filter name=memcached
echo stats | nc -w 2 <address of the controller> 11211 | grep -E "curr_connections|evictions|limit_maxbytes"
```

`evictions` that grow quickly: give it more memory.

## Faults

| What you see | Cause |
|---|---|
| All the APIs are slow for some seconds | A host of the list does not answer: each service waits for it. Start its container again |
| Users are logged out of Horizon again and again | A controller with a memcached that restarts |

Do not open the port 11211 outside the internal network: memcached asks for no password.
