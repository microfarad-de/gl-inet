# Regression tests

Tests for `system_watchdog_khr` and `geolocate_khr`. They run on a Linux computer, no router is required. Never run them on the router.

```bash
test/run                  # All tests
test/run -v               # Print the name of each test
test/run -k geolocate     # Only one script: geolocate or watchdog
```

The first call installs the Python packages listed in `requirements.txt` in a virtual environment, located in `~/.cache/gl-inet-test`. This requires an internet connection. The Debian packages `python3-venv`, `busybox` and `bubblewrap` have to be installed separately. All options are passed to `pytest`.

## How it works

The unmodified scripts are executed by BusyBox `ash`, the same shell as on the router, within a sandbox without network access. They use their usual absolute paths, e.g. `/etc/config/dhcp`, which are located in a temporary directory. Hence, a test can neither reset a modem nor reboot anything.

| **File** | **Purpose** |
|---|---|
| `run` | Runs all tests |
| `test_system_watchdog.py` | Reaction to failures of the internet connection: modem reset, reboot, behavior after starting the router |
| `test_geolocate.py` | Request sent to the geolocation service, response, output file, address |
| `router.py` | Simulated router: sandbox, files and the default scenario |
| `fake` | Simulated commands, e.g. `ping`, `gl_modem`, `iwinfo`, `curl` or `reboot`. They behave according to the scenario and record each call |

In order to test a different version of the scripts, specify its directory:

```bash
SCRIPTS=/path/to/scripts test/run
```

The format of the modem and Wi-Fi data has been taken from the router. All cell IDs, network names, addresses and positions are invented: don't add real ones, as this repository is public.

Not covered: whether the modem actually recovers after a reset, and whether the firmware restarts a failed WireGuard tunnel. A dry run on the router checks the real connection without changing anything:

```bash
system_watchdog_khr -n
```
