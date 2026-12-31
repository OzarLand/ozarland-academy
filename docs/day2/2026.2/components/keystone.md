---
title: Keystone
description: "Operate Keystone with Kolla-Ansible 2026.2: containers, files, impact of a restart, Fernet keys, checks and usual faults."
tags: [keystone, fernet, tokens, endpoints]
---
<!-- Written by tools/site/day2_render.py: change src/day2/components/keystone.md, not this file. -->

# Keystone

Keystone gives the tokens. When it stops, **all the APIs refuse requests**.

| | |
|---|---|
| Tag | `keystone` |
| Hosts | Controllers |
| Containers | `keystone_api` (the API), `keystone_fernet` (changes the keys), `keystone_ssh` (copies them between controllers), `keystone_httpd` with federation |
| Overrides | `/etc/kolla/config/keystone.conf`, `/etc/kolla/config/keystone/domains/` for LDAP |
| Logs | `/var/log/kolla/keystone/` |

## Change it with care

`reconfigure -t keystone` restarts the API on all the controllers at about the same time. Do it one by one:

```bash
kolla-ansible genconfig -i multinode -t keystone
kolla-ansible deploy-containers -i multinode -t keystone --limit control01
openstack token issue
# then control02, then control03
```

> [!WARNING]
> Coming from 2026.1, the container changes its name: `keystone` becomes `keystone_api`. Only `kolla-ansible upgrade`
> makes this change.

## Check

```bash
openstack token issue
openstack endpoint list --service keystone
docker exec keystone_fernet ls -l /etc/keystone/fernet-keys
```

## Fernet keys

The tokens are signed with keys, which must be **the same on all the controllers**. `keystone_fernet` changes them
regularly and copies them to the others through SSH.

- Never delete `/etc/keystone/fernet-keys`: all the users would have to log in again.
- Save the Docker volume `keystone_fernet_tokens` with your backups.

## Tokens refused only sometimes

A `401` one time out of two or three means that one controller has other keys, or another time.

1. Compare the keys on each controller:

   ```bash
   docker exec keystone_fernet sh -c 'md5sum /etc/keystone/fernet-keys/*'
   ```

2. If one differs, copy again from a **good** controller:

   ```bash
   docker exec -u keystone keystone_fernet /usr/bin/fernet-push.sh
   ```

3. Check the time of the hosts with `timedatectl`.

The copy stops at the first controller that does not answer. Repair or remove a dead controller before you copy.

## Other faults

| What you see | Look at |
|---|---|
| `401` for one service only | Its password in `passwords.yml` and in Keystone: run `reconfigure -t <service>` with `-e update_keystone_service_user_passwords=true` |
| `401` for users of LDAP only | The LDAP server, then the file of the domain |
| `500` | MariaDB |
| A tool uses port 35357 | This port no longer exists: use 5000 |

The administrator's password is in `passwords.yml` (`keystone_admin_password`). `kolla-ansible post-deploy` writes it in
`/etc/kolla/admin-openrc.sh` and `clouds.yaml`.
