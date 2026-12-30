"""geolocate_khr: request, response and output

The format of the modem and scan output has been taken from the router, but all
cells, access points and positions are invented."""
import json
import os
import unittest

from router import Router, calls, missing_tools

LTE = '\n\r\n+QENG: "servingcell","NOCONN","LTE","FDD",262,03,1A2B3C4,123,1300,3,5,5,C0DE,-98,-11,-67,12,-\r\n\r\nOK\r\n'
GSM = '\r\n+QENG: "servingcell","NOCONN","GSM",262,03,4E2A,B1C2,35,72,0,-81,255,255\r\n\r\nOK\r\n'
SEARCHING = '\r\n+QENG: "servingcell","SEARCH"\r\n\r\nOK\r\n'
POSITION = json.dumps({'location': {'lat': 52.516275, 'lng': 13.377704}, 'accuracy': 107})
LTE_CELL = {'radioType': 'lte', 'mobileCountryCode': 262, 'mobileNetworkCode': 3, 'locationAreaCode': 0xC0DE,
            'cellId': 0x1A2B3C4, 'signalStrength': -98}


def scan(*networks):
    """Output of iwinfo: (address, SSID or None if hidden, channel, signal)"""
    text = ''
    for i, (address, ssid, channel, signal) in enumerate(networks, 1):
        name = 'unknown' if ssid is None else f'"{ssid}"'
        text += (f'Cell {i:02} - Address: {address}\n          ESSID: {name}\n'
                 f'          Mode: Master  Channel: {channel}\n          Signal: {signal} dBm  Quality: 41/70\n'
                 '          Encryption: mixed WPA2/WPA3 PSK/SAE (CCMP)\n          HT Operation:\n'
                 f'                    Primary Channel: {channel}\n\n')
    return text


@unittest.skipIf(missing_tools(), f'missing: {missing_tools()}')
class Geolocate(unittest.TestCase):
    def setUp(self):
        self.router = Router()
        self.addCleanup(self.router.close)
        self.router.scenario.update(modem=LTE, position=POSITION, scan={
            'wlan0': scan(('02:00:00:00:00:0A', 'Bakery', 1, -69), ('02:00:00:00:00:0B', 'Town Hall', 11, -51)),
            'wlan1': scan(('02:00:00:00:00:0C', 'Library', 36, -80))})

    def locate(self, *args, status=0):
        """Run the script, return the request sent to the service"""
        self.result = self.router.run('geolocate_khr', *args)
        self.assertEqual(self.result.returncode, status, self.result.stderr)
        requests = [c['args'] for c in self.result.calls if c['name'] == 'curl' and '-d' in c['args']]
        self.assertLessEqual(len(requests), 1)
        return json.loads(requests[0][requests[0].index('-d') + 1]) if requests else None

    def networks(self, **scans):
        """Addresses contained in the request"""
        self.router.scenario['scan'] = scans
        return [n['macAddress'][-2:] for n in self.locate().get('wifiAccessPoints', [])]

    # ---- Request

    def test_position(self):
        request = self.locate()
        self.assertEqual(self.result.stdout, '52.516275 13.377704 107\n')
        self.assertEqual(self.result.stderr, '')
        self.assertEqual(request, {'considerIp': False, 'cellTowers': [LTE_CELL], 'wifiAccessPoints': [
            {'macAddress': '02:00:00:00:00:0a', 'signalStrength': -69, 'channel': 1},
            {'macAddress': '02:00:00:00:00:0b', 'signalStrength': -51, 'channel': 11},
            {'macAddress': '02:00:00:00:00:0c', 'signalStrength': -80, 'channel': 36}]})
        self.assertEqual(calls(self.result, 'gl_modem'), ['gl_modem -B 1-1.2 AT AT+QENG="servingcell"'])

    def test_request_is_anonymous(self):
        self.locate()
        arguments = next(c['args'] for c in self.result.calls if c['name'] == 'curl')
        self.assertEqual(arguments[arguments.index('-A') + 1], 'gl-inet-geolocate/1.0')
        self.assertEqual(arguments[-1], 'https://api.beacondb.net/v1/geolocate')
        self.assertIn('-m', arguments, 'time limit')
        for name in ('Bakery', 'Town Hall', 'Library'):
            self.assertNotIn(name, ' '.join(arguments), 'network names are not required')

    def test_gsm_cell(self):
        self.router.scenario['modem'] = GSM
        self.assertEqual(self.locate('-c')['cellTowers'], [
            {'radioType': 'gsm', 'mobileCountryCode': 262, 'mobileNetworkCode': 3, 'locationAreaCode': 0x4E2A,
             'cellId': 0xB1C2}])

    def test_no_cell(self):
        """The access points are sufficient"""
        for modem in ('', SEARCHING, 'ERROR\r\n', LTE.replace('1A2B3C4', '-')):
            with self.subTest(modem):
                self.router.scenario['modem'] = modem
                request = self.locate()
                self.assertNotIn('cellTowers', request)
                self.assertEqual(len(request['wifiAccessPoints']), 3)

    def test_unknown_modem_bus(self):
        os.remove(self.router.path('proc/gl-hw-info/build-in-modem'))
        self.assertEqual(self.locate()['cellTowers'], [LTE_CELL])
        self.assertEqual(calls(self.result, 'gl_modem'), ['gl_modem AT AT+QENG="servingcell"'])

    def test_cell_only(self):
        self.assertEqual(self.locate('-c'), {'considerIp': False, 'cellTowers': [LTE_CELL]})
        self.assertEqual(calls(self.result, 'iwinfo'), [])

    def test_ignored_networks(self):
        """Networks moving along with the caravan, hidden ones and those which have opted out"""
        self.assertEqual(self.networks(wlan0=scan(
            ('02:00:00:00:00:01', 'caravan', 1, -20), ('02:00:00:00:00:02', 'caravan-guest', 1, -20),
            ('02:00:00:00:00:03', 'venus-b827eb', 1, -20), ('02:00:00:00:00:04', None, 1, -50),
            ('02:00:00:00:00:05', 'Private_nomap', 1, -50), ('02:00:00:00:00:06', '', 1, -50),
            ('02:00:00:00:00:07', 'My caravan', 1, -50), ('02:00:00:00:00:08', 'nomap', 1, -50))), ['07', '08'])

    def test_same_network_seen_twice(self):
        network = ('02:00:00:00:00:01', 'Bakery', 1, -60)
        self.assertEqual(self.networks(wlan0=scan(network, network), wlan1=scan(network)), ['01'])

    def test_special_characters(self):
        """Must not damage the request"""
        names = ['Quote " inside', "It's", 'Back\\slash', '$(reboot)', '`reboot`', 'Channel: 99', 'Café ☕', '{"a":1}']
        self.assertEqual(self.networks(wlan0=scan(*((f'02:00:00:00:00:{i:02}', n, 6, -60) for i, n in enumerate(names)))),
                         [f'{i:02}' for i in range(len(names))])
        self.assertEqual({n['channel'] for n in self.locate()['wifiAccessPoints']}, {6})
        self.assertEqual(calls(self.result, 'reboot'), [])

    # ---- Failures

    def test_nothing_found(self):
        self.router.scenario.update(modem=SEARCHING, scan={})
        self.assertIsNone(self.locate(status=1))
        self.assertIn('no serving cell and no Wi-Fi access points found', self.result.stderr)

    def test_service_fails(self):
        error = json.dumps({'error': {'code': 404, 'message': 'Not found'}})
        for response, text in ((28, 'curl exit code 28'), ('', 'curl exit code 0'), (error, 'no position: Not found'),
                               ('<html>', 'no position: <html>'), ('{"location":{"lat":1}}', 'no position')):
            with self.subTest(response):
                self.router.scenario['position'] = response
                self.locate(status=1)
                self.assertEqual(self.result.stdout, '')
                self.assertIn(text, self.result.stderr)
                self.assertEqual(calls(self.result, 'logger'), [], 'only required if started by cron')

    # ---- Options

    def test_output_file(self):
        """Read by tuya-daemon via SSH"""
        self.locate('-o', '/tmp/location')
        self.assertEqual(self.router.read('tmp/location'), '52.516275 13.377704 107\n')
        self.assertEqual(self.result.stdout, '52.516275 13.377704 107\n')
        self.assertIsNone(self.router.read('tmp/location.tmp'))

    def test_output_file_is_kept_upon_failure(self):
        self.router.write('tmp/location', '1 2 3\n')
        self.router.scenario['position'] = 28
        self.locate('-o', '/tmp/location', status=1)
        self.assertEqual(self.router.read('tmp/location'), '1 2 3\n')
        self.assertEqual(len(calls(self.result, 'logger')), 1)
        self.assertIn('logger -t geolocate_khr [ERROR]', calls(self.result, 'logger')[0])

    def test_output_file_not_writable(self):
        self.locate('-o', '/missing/location', status=1)
        self.assertIn('failed to write /missing/location', self.result.stderr)

    def test_address(self):
        self.router.scenario['address'] = json.dumps({'display_name': 'Pariser Platz, 10117 Berlin, Deutschland'})
        self.locate('-a', '-o', '/tmp/location')
        self.assertEqual(self.result.stdout, '52.516275 13.377704 107\nPariser Platz, 10117 Berlin, Deutschland\n')
        self.assertEqual(self.router.read('tmp/location'), '52.516275 13.377704 107\n', 'without the address')
        self.assertIn('lat=52.516275&lon=13.377704', calls(self.result, 'curl')[1])

    def test_address_not_found(self):
        self.router.scenario['address'] = json.dumps({'error': 'Unable to geocode'})
        self.locate('-a', status=1)
        self.assertEqual(self.result.stdout, '52.516275 13.377704 107\n')
        self.assertIn('no address found', self.result.stderr)

    def test_raw_output(self):
        self.locate('-j')
        self.assertEqual(json.loads(self.result.stdout), json.loads(POSITION))

    def test_verbose(self):
        request = self.locate('-v')
        self.assertEqual(json.loads(self.result.stderr), request)
        self.assertEqual(self.result.stdout, '52.516275 13.377704 107\n')

    def test_unknown_option(self):
        self.assertIsNone(self.locate('-x', status=2))
        self.assertIn('Usage:', self.result.stderr)


if __name__ == '__main__':
    unittest.main()
