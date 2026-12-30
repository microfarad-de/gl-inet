# gl-inet

Shell scripts for the GL.iNet GL-X750 "Spitz" LTE router in the caravan (GL firmware
4.x, OpenWrt, Quectel EP06-E modem). They are deployed to `/usr/bin` on the router
(`ssh caravan`). Device facts (network layout, modem, AT commands, cron, what is
deployed and scheduled) are in the `gl-inet` skill; load it for router work.

## Layout

- One script per file in the repo root, no extension: `system_watchdog_khr`,
  `wireguard_watchdog_khr`, `geolocate_khr`, `clients`, `speedtest`,
  `modem_reset`.
- `README.md`: one bullet per script with a short description and GitHub link.
- `doc/`: reference material (Quectel EP06 AT command manual).
- `test/`: regression tests for `system_watchdog_khr` and `geolocate_khr` with a
  simulated router, see `test/README.md`. Only invented cells, networks and positions.

## Conventions

- **Names of scripts running in the background (cron) end in `_khr`**, so they are
  recognizable as non-stock and can't collide with files of the firmware, which e.g.
  contains its own `/usr/bin/wireguard_watchdog`. Tools which are typed by hand have no
  suffix: `clients`, `speedtest`, `modem_reset`. Check that a new name isn't taken yet.
- **Plain BusyBox ash** (`#!/bin/sh`): `local` for function variables, `[ ]` not
  `[[ ]]`, `=` not `==`, `$(...)` not backticks. BusyBox awk has no `IGNORECASE`.
  `wireguard_watchdog_khr` still has bash-isms; fix them when touching it.
- **Header comment block**, as in the existing scripts: `# KHr`, what the script does,
  "implemented for the GL.iNet GL-X750 series router", `BusyBox /bin/sh (ash)
  compatible.`, `This script is located under /usr/bin/<name>`, usage and options,
  config file format, and the `echo '<schedule> /usr/bin/<name> > /dev/null' >>
  /etc/crontabs/root` line if it runs from cron.
- **Logging** (see `system_watchdog_khr`): `info_log` / `error_log` write to stdout,
  `/var/log/<name>.log` and `logger -t <name>`; `trim_log` caps the file at `LOG_MAX`
  (500) lines. `/var/log` is RAM. Write to flash (`/root`, `/etc`) only for rare events:
  the router's flash overlay is 1.3 MB.
- **Secrets and per-device settings** go in `/etc/<name>_khr.conf` on the router
  (chmod 600, sourced by the script), never in the repo, which is public
  (github.com/microfarad-de/gl-inet). Document the keys in the script header.
- **External HTTP calls** use `curl -s -m 20` with a generic User-Agent
  (`gl-inet-<name>/1.0`), no personal data. Parse JSON with `jsonfilter`.
- Prefer a dry-run option (`-n`) for scripts that change remote state.

## Test and deploy

1. `sh -n <script>` locally, then `python3 -m unittest discover -s test` (about 20 s, on Linux
   with `busybox` and `bwrap`). Extend the tests when changing a tested script.
2. Copy to the router's `/tmp` and run it there first:
   `ssh caravan 'cat > /tmp/<script> && chmod +x /tmp/<script>' < <script>`.
3. Install: `ssh caravan 'cat > /usr/bin/<script> && chmod +x /usr/bin/<script>' < <script>`,
   then check `ssh caravan md5sum /usr/bin/<script>` equals `md5 -r <script>`.
   Redeploy after every change so the router and repo stay identical.
4. New script or config file: append its path to `/etc/sysupgrade.conf` on the router
   (block "KHr custom scripts") and check `sysupgrade -l`, otherwise a firmware upgrade
   deletes it.
5. Cron: add the line to `/etc/crontabs/root`, then `/etc/init.d/cron restart`. Keep
   jobs on different minutes (watchdog :05/:35, location :15/:45).

## When changing a script

- Update its `README.md` bullet and the `gl-inet` skill in the same change.
- Commit messages: `<script>[, <script>]: <Capitalized past-tense summary>`, e.g.
  `geolocate_khr: Added -a option to print the street address of the position`.
