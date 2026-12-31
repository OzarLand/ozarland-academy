## What changes in Wallaby

- **Time:** the `chrony` container is off by default. Install `chrony` on the hosts, then run
  `kolla-ansible chrony-cleanup`.
- **Docker** 18.09 or later is needed. Kolla-Ansible now disables the iptables rules and the default bridge of Docker:
  look at it if other containers run on these hosts.
- **CentOS** 8 becomes CentOS Stream 8.
- **Cinder v2** endpoints are removed. Tools that still use them must move to v3.
- **Prometheus** 2 does not read the data of version 1: the history is lost unless you keep it.
- **RabbitMQ stops completely** during the upgrade.
- **Removed:** Karbor, Qinling and Searchlight.
