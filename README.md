# GL.iNet GL-X750 "Spitz" Toolbox

Scripts for enhancing the GL.iNet GL-X750 "Spitz" (and similar GL.iNet routers) wireless router functionality.

The following scripts are available:

* [`clients`](https://github.com/microfarad-de/gl-inet/blob/main/clients): Prints a list of connected Wi-Fi clients.

* [`speedtest`](https://github.com/microfarad-de/gl-inet/blob/main/speedtest): Performs an internet connection speed test. Depends on the `speedtest-netperf` package.

* [`modem_reset`](https://github.com/microfarad-de/gl-inet/blob/main/modem_reset): Performs modem hard reset by turning off and on the PCI power.

* [`wireguard_watchdog_khr`](https://github.com/microfarad-de/gl-inet/blob/main/wireguard_watchdog_khr): Enables stable operation with a Wireguard server behind dynamic DNS. Monitors the internet connection and automatically restarts the Wireguard service upon server IP address update. This script is not required for firmware version 4.0 which seems to automatically resolve the updated IP address.

* [`geolocate_khr`](https://github.com/microfarad-de/gl-inet/blob/main/geolocate_khr): Prints the current latitude, longitude and accuracy (m), estimated from the modem's serving cell and the visible Wi-Fi access points using the [BeaconDB](https://beacondb.net) geolocation service. With `-a` it also prints the street address (OpenStreetMap Nominatim). With `-o <file>` it also saves the position to a file, where other devices can read it via SSH, e.g. `tuya-daemon` of [nastia-server](https://github.com/microfarad-de/nastia-server/tree/venus-os). Works with the Quectel EP06, which has no GNSS receiver.

* [`tuya_location_khr`](https://github.com/microfarad-de/gl-inet/blob/main/tuya_location_khr): Updates the location of a Tuya smart home (weather in the Tuya / Smart Life app) with the position from `geolocate_khr`, when it moved by more than 1 km. Credentials go in `/etc/tuya_khr.conf`. Not required if `tuya-daemon` of [nastia-server](https://github.com/microfarad-de/nastia-server/tree/venus-os) is used, which does the same based on `geolocate_khr -o`.

* [`system_watchdog_khr`](https://github.com/microfarad-de/gl-inet/blob/main/system_watchdog_khr): Monitors the internet connection by periodically pinging the DNS server. A modem hard reset is performed upon repeated connectivity loss. If the connectivity loss persists following a modem reset, the script reboots the router.

