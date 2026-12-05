---
title: "Sources and versions"
description: "The source trees the advanced topics read, at which tag or commit, why that one, and the limits of the study."
tags: [evidence, sources, versions]
level: master
---

# Sources and versions

Every [CODE] citation of this module points into one of these trees. The short name is the first part of the citation.

> [!NOTE]
> **Key answers**
>
> - **OpenStack side:** Kolla-Ansible `22.2.0` and Neutron `28.0.2`, both 2026.1, the default release of the
>   Kolla-Ansible Academy.
> - **Switch side:** Open vSwitch `v3.5.4` and OVN `v26.03.3`, the series Kolla 2026.1 installs on RPM images.
> - **Operators:** the `18-stable` commits of the OKD lab. **OKD:** the `release-4.22` branches, not the exact build.

## Trees

| Short name | Repository | Tag or commit | Why this one |
|---|---|---|---|
| `kolla-ansible` | openstack/kolla-ansible | `22.2.0` (`a3badc9`) | Tag studied by the Kolla-Ansible Academy 2026.1 |
| `kolla` | openstack/kolla | `22.2.0` (`c4e2308`) | Same series; its base image sets `KOLLA_RPM_OVS_VERSION=3.5` and `KOLLA_RPM_OVN_VERSION=26.03` (`kolla/docker/base/Dockerfile.j2:42-43`) [CODE] |
| `nova` | openstack/nova | `33.0.2` (`32bd847`) | 2026.1 tag read for the compute virtualization chapter and the live migration topic |
| `os-vif` | openstack/os-vif | `4.3.1` (`7f23fa1`) | Pinned by the 2026.1 upper constraints (`requirements/upper-constraints.txt:272`) [CODE] |
| `requirements` | openstack/requirements | `stable/2026.1` (`ecafdea`) | Upper constraints of 2026.1; they pin `libvirt-python===12.0.0` (`requirements/upper-constraints.txt:189`) [CODE] |
| `neutron` | openstack/neutron | `28.0.2` (`d87ec8e`) | Latest 2026.1 tag on 2026-12-02 |
| `ovs` | openvswitch/ovs | `v3.5.4` | Latest tag of the 3.5 series on 2026-12-02 |
| `ovn` | ovn-org/ovn | `v26.03.3` | Latest tag of the 26.03 series on 2026-12-02 |
| `openstack-operator` | openstack-k8s-operators/openstack-operator | `fdd663b` | Pinned by the [OKD lab](../../okd/start/conventions/#sources) |
| `ovn-operator` | openstack-k8s-operators/ovn-operator | `1048c01` | Same |
| `neutron-operator` | openstack-k8s-operators/neutron-operator | `456520c` | Same |
| `edpm-ansible` | openstack-k8s-operators/edpm-ansible | `d38e6bb` | Same |
| `cluster-network-operator` | openshift/cluster-network-operator | `20cceab` (head of `release-4.22`, 2026-11-27) | The operator that renders OVN-Kubernetes in OKD 4.22 |
| `ovn-kubernetes` | openshift/ovn-kubernetes | `a684fee` (head of `release-4.22`) | OpenShift's OVN-Kubernetes for 4.22 |

## Limits

- **Package versions.** Kolla pins the OVS and OVN *series* for RPM images; the exact package build depends on the day
  the image is built. Debian and Ubuntu images use the distribution's packages, whose versions are [NOT AVAILABLE].
- **OKD build.** The OKD lab runs `4.22.0-okd-scos.10`. Which commits of `cluster-network-operator` and `ovn-kubernetes`
  that build holds is [NOT AVAILABLE]: the pages read the branch heads above.
- **Operators' images.** The OpenStack services of the operators run moving `current-podified` images: the OVN and OVS
  versions inside them are [NOT AVAILABLE] ([OKD lab, sources](../../okd/start/conventions/#sources)).
- **No new run.** Every [LAB] statement comes from the OKD lab records of November 2026. Nothing on the Kolla-Ansible
  side was run for this module.
- **libvirt, QEMU and KVM.** The pages read how Nova calls libvirt, not libvirt, QEMU or the kernel themselves; what
  they say of those is background ([Conventions](../start/conventions.md#background)). The libvirt and QEMU versions
  inside the Kolla and operators images are [NOT AVAILABLE].
- **QEMU and libvirt for live migration.** How QEMU copies memory (pre-copy, auto-converge, post-copy, multifd, XBZRLE)
  is background, linked to the [QEMU migration documentation](https://www.qemu.org/docs/master/devel/migration/main.html),
  QEMU's `qapi/migration.json` at `v10.1.0` and the [libvirt migration page](https://libvirt.org/migration.html). The
  pages read what Nova asks of them, not their code.
- **No timing.** Nothing here measures speed, convergence time or scale, live migrations included.
