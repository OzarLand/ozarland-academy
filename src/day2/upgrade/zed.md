## What changes in Zed

- **Keystone** no longer has its admin port 35357 nor its admin endpoint. After the upgrade, run `deploy` then
  `post-deploy`, and replace `35357` in your own scripts.
- **Passwords:** a password changed in `passwords.yml` is now applied to the service users by `reconfigure`. Check that
  the file holds the real values before you start.
- **Prometheus** works as active and passive: one server answers, the other waits.
- **Linux Bridge** is experimental. Prepare a move to Open vSwitch or OVN.
- **Glance** no longer shows several locations of an image by default. Check it if you use Ceph with fast clones.
- **RabbitMQ stops completely** during the upgrade, for the last time.
- **Removed:** Monasca, Kafka, Storm and Zookeeper.
