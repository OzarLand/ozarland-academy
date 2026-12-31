---
template: journey.html
title: Your learning journey
description: "A guided path to operate Kolla-Ansible victoria: five short parts, from the essentials to incidents, with your progress kept in your browser."
tags: [learning, beginner]
challenges:
  discover:
    - q: "What does Kolla-Ansible do when the file of a container changes?"
      options: ["It asks the service to reload the file", "It stops and starts the container", "It waits for the next upgrade"]
      answer: 1
      explain: "A change is always applied by a full restart of the container."
      see: "start/ten-things-to-know/#1-a-change-is-a-restart"
    - q: "Which command writes the configuration without applying it?"
      options: ["<code>genconfig</code>", "<code>reconfigure</code>", "<code>deploy-containers</code>"]
      answer: 0
      explain: "<code>genconfig</code> writes the files. <code>deploy-containers</code> applies them, <code>reconfigure</code> does both."
      see: "reference/glossary/"
    - q: "All computes are shown as down at the same moment. Where do you look first?"
      options: ["On each compute, one after the other", "At RabbitMQ, which they all share", "At Horizon"]
      answer: 1
      explain: "When everything falls at once, look at what is shared: here the messages between the services."
      see: "start/find-it-fast/#start-from-a-situation"
  understand:
    - q: "What decides that a container restarts during a run?"
      options: ["The use of the word <code>reconfigure</code>", "A difference between the running container and what is expected", "The time since the last restart"]
      answer: 1
      explain: "Kolla-Ansible compares the image, the options and the files. Without a difference there is no restart."
      see: "concepts/deployment-execution-flow/#how-a-restart-is-decided"
    - q: "You want one option of Nova on <code>compute01</code> only. Where do you write it?"
      options: ["In <code>/etc/kolla/nova-compute/nova.conf</code> on the compute", "In <code>/etc/kolla/config/nova/compute01/nova.conf</code> on the deploy host", "In <code>passwords.yml</code>"]
      answer: 1
      explain: "A file named after the host is merged last. A file edited on the compute is lost at the next run."
      see: "concepts/configuration-files/#where-to-write-an-override"
    - q: "Why does adding a RabbitMQ node restart Nova on the computes?"
      options: ["Each service holds the list of all the RabbitMQ nodes in its configuration", "RabbitMQ restarts the computes", "It does not: only the controllers restart"]
      answer: 0
      explain: "The list is written in the files of every service that uses messages, computes included."
      see: "components/dependencies/#what-is-shared-by-everyone"
  practise:
    - q: "How do you change <code>nova.conf</code> on 100 computes, ten at a time?"
      options: ["<code>reconfigure -t nova</code>, it does it by itself", "<code>genconfig -t nova-cell</code>, then <code>deploy-containers -t nova-cell --limit</code> for each group of ten", "Restart the containers by hand"]
      answer: 1
      explain: "The configuration is written once and applied group by group, with a check between two groups."
      see: "operations/controlled-batches/"
    - q: "In a container, <code>kolla_set_configs --check</code> returns 1. What does it mean?"
      options: ["The container is broken", "The configuration changed: the next run will restart it", "Everything is up to date"]
      answer: 1
      explain: "0 means no difference, 1 means that the next run will restart the container."
      see: "operations/predict-a-run/#will-this-container-restart"
    - q: "Which check comes before any production run?"
      options: ["Galera, RabbitMQ, agents and computes are all healthy", "The size of the log files", "The number of images in the registry"]
      answer: 0
      explain: "A run on a cloud that is already sick makes the diagnosis harder and can turn a small fault into an outage."
      see: "operations/pre-execution-checklist/"
  judge:
    - q: "One Galera node out of three is down. Do you run <code>mariadb_recovery</code>?"
      options: ["Yes, it repairs the node", "No: it stops the two healthy nodes. Start the failed node alone", "Yes, with <code>--limit</code> on any node"]
      answer: 1
      explain: "The recovery is only for a cluster that is completely down."
      see: "risk/#critical-operations"
    - q: "Which tag is the most dangerous for the network of the instances?"
      options: ["<code>horizon</code>", "<code>openvswitch</code>", "<code>nova-api</code>"]
      answer: 1
      explain: "<code>openvswitch_vswitchd</code> carries the traffic of the instances of the host."
      see: "risk/tags/"
    - q: "Before an upgrade, what do you do first?"
      options: ["<code>destroy</code>", "Read the notes of the release, back up the database, run the prechecks", "Delete the old images"]
      answer: 1
      explain: "The notes give the changes you must prepare, and the old images are your way back."
      see: "operations/upgrade/"
  master:
    - q: "You replace a controller. What must you expect on the computes?"
      options: ["Nothing", "The restart of Nova and Neutron containers, because the lists of RabbitMQ and memcached hosts change", "A reboot"]
      answer: 1
      explain: "Plan it as a change on the whole cloud, and apply it to the computes in batches."
      see: "operations/change-control-plane-membership/"
    - q: "You ran <code>mariadb_backup</code> and find no file. What is the usual cause?"
      options: ["<code>enable_mariabackup</code> was never applied", "The disk is too fast", "Galera is synchronised"]
      answer: 0
      explain: "Without this option the command ends without an error and does nothing."
      see: "operations/database-operations/#back-up"
    - q: "Instances of one compute lose the network after a run. Which container do you check first?"
      options: ["<code>horizon</code>", "The network agent of that compute, then Open vSwitch", "<code>keystone_fernet</code>"]
      answer: 1
      explain: "Start with the host that has the problem: its agent, then its virtual switch."
      see: "operations/reconfigure-neutron/#check-afterwards"
---
<!-- Written by tools/site/day2_render.py: change src/day2/start/learning-journey.md, not this file. -->

# Your learning journey

Five short parts to go from "I can launch the command" to "I know what it will do, and what to do when it goes wrong".
Allow a few minutes per page. You can stop and come back: the pages you have read are kept in your browser.
