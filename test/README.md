# Regression tests

Tests for `system_watchdog_khr` and `geolocate_khr`. They run on a Linux computer, no router is required. Never run them on the router.

```bash
python3 -m unittest discover -s test
```

This takes about 20 seconds and requires `python3`, `busybox` and `bwrap` (Debian package `bubblewrap`). The tests are skipped if one of the latter two is missing.

## How it works

The unmodified scripts are executed by BusyBox `ash`, the same shell as on the router, within a sandbox without network access. They use their usual absolute paths, e.g. `/etc/config/dhcp`, which are located in a temporary directory. Hence, a test can neither reset a modem nor reboot anything.

| **File** | **Purpose** |
|---|---|
| `test_system_watchdog.py` | Reaction to failures of the internet connection: modem reset, reboot, behavior after starting the router |
| `test_geolocate.py` | Request sent to the geolocation service, response, output file, address |
| `router.py` | Simulated router: sandbox, files and the default scenario |
| `fake` | Simulated commands, e.g. `ping`, `gl_modem`, `iwinfo`, `curl` or `reboot`. They behave according to the scenario and record each call |

In order to test a different version of the scripts, specify its directory:

```bash
SCRIPTS=/path/to/scripts python3 -m unittest discover -s test
```

The format of the modem and Wi-Fi data has been taken from the router. All cell IDs, network names, addresses and positions are invented: don't add real ones, as this repository is public.

Not covered: whether the modem actually recovers after a reset, and whether the firmware restarts a failed WireGuard tunnel. A dry run on the router checks the real connection without changing anything:

```bash
system_watchdog_khr -n
```
