## What changes in Yoga

- **Admin endpoints** are no longer created, except for Keystone. The old ones stay: delete them after the upgrade.
- **Rocky Linux 9** replaces CentOS Stream 8.
- **OVN** is split in two steps, `ovn-controller` and `ovn-db`: compare the groups of the inventory.
- **Nova metadata** is no longer exposed outside by default.
- **Elasticsearch** can be replaced by OpenSearch with `kolla-ansible opensearch-migration`.
- **Ironic:** the iPXE containers have new names.
- **RabbitMQ stops completely** during the upgrade.
