# radius-sbr

Small helper scripts for Juniper Steel-Belted RADIUS (SBR) servers.

## sbr_realm_usage.sh

Reports realm usage from the SBR daily log files. For each realm it counts:

- accepted responses
- rejected responses
- distinct users with at least one successful (accept) login

Realms are matched case-insensitively. Users without a realm are grouped under `(bez_realma)`.

### Usage

```bash
./sbr_realm_usage.sh        # last DEFAULT_DAYS daily logs (30 by default)
./sbr_realm_usage.sh 60     # last 60 daily logs
```

The report is printed to the terminal and saved to
`$OUTDIR/sbr_realm_usage_<server>_<N>d_<date>.txt`.

### Configuration

Copy the example file and adjust it for the server:

```bash
cp sbr_realm_usage.cfg.example sbr_realm_usage.cfg
```

| Variable        | Default               | Description                                 |
|-----------------|-----------------------|---------------------------------------------|
| `LOGDIR`        | `/opt/JNPRsbr/radius` | Directory with daily logs (`YYYYMMDD.log`)  |
| `OUTDIR`        | `/root`               | Where the report is written                 |
| `DEFAULT_DAYS`  | `30`                  | Number of daily logs when no argument given |

The config file is looked up in this order: `$SBR_CFG`, the script directory,
`/etc/sbr/`. If none is found, the defaults above are used.
The file is sourced by the shell, so it must be owned by root and not writable by others.
Local `*.cfg` files are git-ignored; only `*.cfg.example` is tracked.

### Limitations

A realm whose partner does not respond is not visible in this report, because SBR
does not write the user name to the log in that case. Use a packet capture
(tcpdump) based script for that.
