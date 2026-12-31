## What changes in Victoria

- **Hosts:** the Ubuntu images move to 20.04. Upgrade the containers first, then the system of the hosts.
- **Ansible 2.9** only.
- **Logs, cron and toolbox** have their own step. Every host must be in the groups `cron`, `fluentd`, `kolla-logs` and
  `kolla-toolbox` of the inventory.
- **HAProxy** hosts restart one after the other, the holder of the VIP last. In Ussuri they restarted together.
- **Octavia** creates its own network, flavor and keys. On a cloud that already has them, set
  `octavia_auto_configure: no`.
- **Overrides of the agents:** options of the Open vSwitch agent written in `ml2_conf.ini` must move to
  `openvswitch_agent.ini`.
- **RabbitMQ stops completely** during the upgrade: all the services lose their messages for that time.
- **Removed:** Hyper-V, XenAPI and MongoDB.
