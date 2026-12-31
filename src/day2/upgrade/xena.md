## What changes in Xena

- **Inventory:** the group `haproxy` is renamed `loadbalancer`. Without this group the run fails.
- **Images** come from `quay.io/openstack.kolla` by default and are built from source. If you use your own registry
  without TLS, set `docker_registry_insecure: yes`.
- **Containers have 60 seconds to stop**, and no longer 10.
- **rp_filter** is no longer changed by Kolla-Ansible: check your `sysctl` settings on the network nodes.
- **Prometheus** names of the targets change: adapt the alerts and the dashboards.
- **RabbitMQ stops completely** during the upgrade.
- **Removed:** Panko, Rally, Tempest and the `chrony` role.
