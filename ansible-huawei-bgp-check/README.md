# Huawei BGP peer check (Ansible)

Finds BGP peers that are not up on Huawei VRP routers and writes them to a
report file.

On a network with hundreds of PE routers, this replaces logging in to every
router and reading `display bgp peer` by hand.

## What it does

1. Runs `display bgp peer` on every router in the `huawei` group.
2. Keeps only the peer lines, the ones that start with an IP address.
3. Ignores peers that are:
   - `Established` (up),
   - `Idle(Admin)` (shut down on purpose),
   - `No neg`.
4. Prints the problem peers for each router.
5. Writes one report for all routers to `bgp_down.txt`:

```
BGP down peer-ovi - 2026-10-28 12:00

=== PE-01 (2) ===
192.0.2.101  4  65001  0  0  0  00:05:12  Active   0
192.0.2.102  4  65002  0  0  0  01:22:40  Connect  0
```

## Requirements

- Ansible with the collections from `requirements.yml`:
  ```bash
  ansible-galaxy collection install -r requirements.yml
  ```
- SSH access to the routers

## Setup

```bash
cp inventory.example.ini inventory.ini        # add your routers
cp group_vars/huawei/vault.yml.example group_vars/huawei/vault.yml
ansible-vault encrypt group_vars/huawei/vault.yml
```

`inventory.ini`, `vault.yml` and the report files are git-ignored, so no
router addresses, credentials or BGP state are stored in the repository.

## Run

```bash
ansible-playbook bgp_check.yml --ask-vault-pass
```

## Files

| File | Purpose |
|---|---|
| `bgp_check.yml` | Playbook |
| `ansible.cfg` | Inventory path, forks, CLI timeout |
| `group_vars/huawei/vars.yml` | Connection type (`network_cli`, Huawei CE/VRP) |
| `group_vars/huawei/vault.yml.example` | Credentials template |
| `inventory.example.ini` | Inventory template |
| `requirements.yml` | Required Ansible collections |
