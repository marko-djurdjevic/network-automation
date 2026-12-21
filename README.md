# Network Automation


[![lint](https://github.com/marko-djurdjevic/network-automation/actions/workflows/lint.yml/badge.svg)](https://github.com/marko-djurdjevic/network-automation/actions/workflows/lint.yml)

Scripts and playbooks I use to automate a large multivendor service-provider
network (Cisco, Juniper, Nokia, Huawei).

| Project | Description | Stack |
|---|---|---|
| [ise-ndg-bulk-update](ise-ndg-bulk-update/) | Bulk-set a Network Device Group on thousands of Cisco ISE devices, with dry-run, backup and restore | Python, Cisco ISE ERS API |
| [ansible-huawei-bgp-check](ansible-huawei-bgp-check/) | Find BGP peers that are not up on Huawei VRP routers and write a report | Ansible, network_cli |
| [radius-sbr](radius-sbr/) | Report accept/reject counts and distinct users per realm from Juniper Steel-Belted RADIUS (SBR) daily logs | Bash, awk |


All examples use placeholder hostnames and addresses. No production data,
credentials or device inventories are stored in this repository.

