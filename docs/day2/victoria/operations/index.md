---
title: Operations
description: "The Day-2 operations of Kolla-Ansible victoria: which page to open, how risky each operation is, and what the impact words mean."
tags: [reconfigure, deploy, upgrade, impact]
---
<!-- Written by tools/site/day2_render.py: change src/day2/operations/index.md, not this file. -->

# Operations

Every page has the same shape: the command, what restarts, the precautions, the checks afterwards.

## Before you run anything

1. [Pre-execution checklist](pre-execution-checklist.md): is the cloud healthy, is there a way back?
2. [Predict a run](predict-a-run.md): what will change, what will restart?
3. [Apply in batches](controlled-batches.md): how to keep the impact small.

## Operations catalogue

| I want to | Page | Impact |
|---|---|---|
| Change the options of a service | [Reconfigure a service](reconfigure-a-service.md) | Restarts the service |
| Change Nova | [Reconfigure Nova](reconfigure-nova.md) | Can reach every compute |
| Change Neutron | [Reconfigure Neutron](reconfigure-neutron.md) | Can cut the network of instances |
| Change logs, log rotation or the toolbox | [Logs, cron and toolbox](apply-common-changes.md) | Every host, no effect on instances |
| Take new builds of the images | [Update the images](update-container-images.md) | Recreates the containers |
| Move to the next release | [Upgrade](upgrade.md) | The whole cloud, in a maintenance window |
| Add a compute | [Add a compute node](add-a-compute-node.md) | Low for the existing hosts |
| Add, remove or replace a controller | [Controllers](change-control-plane-membership.md) | Restarts almost everything |
| Back up or recover the database | [Database operations](database-operations.md) | None for a backup, full outage for a recovery |
| Stop services or remove a host | [Stop and destroy](stop-and-destroy.md) | Stops what you target |
| Find the right command quickly | [Command quick lookup](command-quick-lookup.md) | |

## Operation impact classes

The coloured words under the title of an operation page mean:

| Word | Meaning |
|---|---|
| Read only | The commands only look. |
| Writes config | Files are written on the hosts, containers keep running. |
| Pulls images | Images are downloaded, containers keep running. |
| Restarts on drift | Containers whose configuration changed are restarted. |
| Recreates containers | Containers are removed and created again. |
| Critical | A mistake can cut the cloud. Read the page before the command. |
| Maintenance window | Announce it and do it at a quiet time. |
| Recovery | To use after an incident, not in normal operation. |
