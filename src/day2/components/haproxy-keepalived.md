---
title: HAProxy and keepalived
description: "Operate the entry point of a Kolla-Ansible @release@ cloud: the VIP, HAProxy<!-- if: 2024.2+ -->, ProxySQL<!-- end -->, restarts, certificates and faults."
tags: [haproxy, keepalived, vip, tls]
---

# HAProxy and keepalived

keepalived gives the VIP to one host. HAProxy, on this host, sends each request to a healthy controller. **All the APIs
go through them.**

| | |
|---|---|
| Tag | `haproxy` |
| Hosts | The group `@lbgroup@`: the network nodes in the example inventory |
| Containers | `haproxy`, `keepalived`<!-- if: zed..2024.1 -->, `proxysql` if you turn it on<!-- elif: 2024.2+ -->, `proxysql` (the way to MariaDB)<!-- end --> |
| Files | `/etc/kolla/haproxy/services.d/<service>.cfg` on these hosts |
| Overrides | `/etc/kolla/config/haproxy/services.d/*.cfg`, `/etc/kolla/config/haproxy/haproxy_main.cfg` |
| Logs | `/var/log/kolla/haproxy/` |

## Check

```bash
ip address show | grep <VIP>                       # on ONE host only
curl -k https://<VIP>:5000/v3                      # http without TLS
docker exec haproxy sh -c 'echo "show stat" | socat stdio /var/lib/kolla/haproxy/haproxy.sock' \
  | cut -d, -f1,2,18 | grep DOWN                   # nothing should be DOWN
```

The page of statistics is on port 1984 of the internal address. The user and the password are `haproxy_user` and
`haproxy_password`.

## A restart cuts the connections

<!-- if: ussuri -->
In Ussuri, **all** the HAProxy hosts restart together: all the APIs are cut for some seconds. Take them one at a time with
`--limit`.
<!-- else -->
The hosts restart one after the other: those that wait first, then the one that has the VIP. The connections in progress
are cut once.
<!-- end -->

<!-- if: ..2024.2 -->
> [!WARNING]
> A change of **any** service that has an API can restart HAProxy: `-t glance` writes the HAProxy file of Glance too. Add
> `--skip-tags haproxy` when no port, address or backend changes.
<!-- else -->
Only `-t haproxy`, or a run without a tag, restarts HAProxy. After a change of port or of backend with
`reconfigure -t <service>`, run:

```bash
kolla-ansible reconfigure -i multinode -t haproxy
```

It applies **all** the files that were waiting, not only yours.
<!-- end -->

## TLS certificates

- The external certificate is `kolla_external_fqdn_cert`, by default `/etc/kolla/certificates/haproxy.pem` on the deploy host:
  the certificate, its chain and its key in one file.
- To renew it: replace the file, then `reconfigure -t haproxy`.
- Check the date: `openssl s_client -connect <external name>:443 </dev/null 2>/dev/null | openssl x509 -noout -enddate`
<!-- if: 2024.2+ -->
- Only TLS 1.3 is accepted by default. An old client that fails with `handshake failure` needs
  `kolla_haproxy_ssl_settings: intermediate`.
<!-- end -->

## Faults

| What you see | What to do |
|---|---|
| The VIP is on no host | `docker logs keepalived` on each host. Often HAProxy is down, and keepalived gives the VIP to nobody |
| The VIP is on **two** hosts | They no longer see each other: network, or a firewall that stops VRRP. Another cloud on the same network with the same `keepalived_virtual_router_id` gives strange effects: change it |
| `503` on one API | All its backends are down: look at the containers of the service |
| `503` on all the APIs | HAProxy does not reach the controllers |
| `504` after about a minute | The service answers too slowly: look at the service, not at HAProxy |
<!-- if: 2024.2+ -->
| The services lose the database but Galera is healthy | `docker logs proxysql` on the host that has the VIP |
<!-- end -->
| HAProxy does not start | A wrong file: `docker logs haproxy` gives the line. Often your own file in `services.d` |

The VIP can move when you change the **order** of the hosts in the inventory: the first one has the highest priority.
