"""system_watchdog_khr: reaction to failures of the internet connection"""
import unittest

from router import Router, calls, missing_tools

STATUS, LOG, ERRORS = 'tmp/system_watchdog.status', 'var/log/system_watchdog.log', 'root/system_watchdog.errors'
MODEM_RESET = ['modem-init restart']
REBOOT = ['reboot']


@unittest.skipIf(missing_tools(), f'missing: {missing_tools()}')
class SystemWatchdog(unittest.TestCase):
    def setUp(self):
        self.router = Router()
        self.addCleanup(self.router.close)

    def connect(self, *servers):
        """Set the reachable DNS servers"""
        self.router.scenario['reachable'] = list(servers)

    def disconnect(self):
        self.connect()

    def check(self, *args):
        """Run the watchdog, return the repair actions"""
        self.result = self.router.run('system_watchdog_khr', *args)
        self.assertEqual(self.result.stderr, '')
        return calls(self.result, 'modem-init', 'reboot')

    def status(self):
        return (self.router.read(STATUS) or '').strip()

    def errors(self):
        """Messages saved to the flash memory, without the time"""
        return [line.split('[ERROR] ', 1)[1] for line in (self.router.read(ERRORS) or '').splitlines()]

    # ---- Connected

    def test_connected(self):
        for _ in range(3):
            self.assertEqual(self.check(), [])
            self.assertEqual((self.result.returncode, self.status()), (0, 'SUCCESS'))
        self.assertEqual(calls(self.result, 'ping'), ['ping -c 4 192.168.2.1'], 'the first server is sufficient')
        self.assertEqual(self.errors(), [])

    def test_tunnel_down(self):
        """Only the public server is reachable: the modem works, regardless of how long it takes"""
        self.connect('1.1.1.1')
        for _ in range(10):
            self.assertEqual(self.check(), [])
            self.assertEqual((self.result.returncode, self.status()), (0, 'SUCCESS'))
        self.assertEqual(calls(self.result, 'ping'), ['ping -c 4 192.168.2.1', 'ping -c 4 1.1.1.1'])
        self.assertEqual(self.errors(), 10 * ['Failed to ping 192.168.2.1'])

    # ---- No connection

    def test_no_connection(self):
        """The modem is reset before rebooting the router"""
        self.check()
        self.disconnect()
        self.assertEqual((self.check(), self.status()), ([], 'FAILURE'), 'might be a short interruption')
        self.assertEqual(self.result.returncode, 1)
        self.assertEqual((self.check(), self.status()), (MODEM_RESET, 'RESET'))
        self.assertEqual((self.check(), self.status()), (REBOOT, ''))
        failed = ['Failed to ping 192.168.2.1', 'Failed to ping 1.1.1.1']
        self.assertEqual(self.errors(), failed + failed + ['Modem reset'] + failed + ['System reboot'])

    def test_modem_is_powered_off_and_on(self):
        self.router.write(STATUS, 'FAILURE\n')
        self.disconnect()
        self.assertEqual(self.check(), MODEM_RESET)
        self.assertEqual([(c['args'], c['power']) for c in self.result.calls if c['name'] == 'sleep'],
                         [(['5'], '0'), (['10'], '1')])
        self.assertEqual(self.result.calls[-1]['name'], 'modem-init', 'after the modem has started')
        self.assertEqual(self.router.read('sys/class/gpio/pci_power/value'), '1\n')

    def test_restored_by_the_modem_reset(self):
        self.router.write(STATUS, 'RESET\n')
        self.assertEqual((self.check(), self.status()), ([], 'SUCCESS'))
        self.disconnect()
        self.assertEqual([self.check() for _ in range(3)], [[], MODEM_RESET, REBOOT], 'starts again')

    def test_short_interruptions(self):
        self.check()
        for _ in range(5):
            self.disconnect()
            self.assertEqual(self.check(), [])
            self.connect('1.1.1.1')
            self.assertEqual(self.check(), [])

    # ---- After starting the router

    def test_just_started(self):
        """The connection might not be established yet"""
        self.disconnect()
        for uptime in ('0.05', '599.99'):
            with self.subTest(uptime):
                self.router.write(STATUS, '')
                self.router.write('proc/uptime', f'{uptime} 1.23\n')
                self.assertEqual((self.check(), self.status()), ([], 'FAILURE'))
        self.router.write('proc/uptime', '2400.00 1.23\n')
        self.assertEqual([self.check() for _ in range(2)], [MODEM_RESET, REBOOT])

    def test_no_connection_since_startup(self):
        """The modem might hang, don't wait for the next check"""
        self.assertIsNone(self.router.read(STATUS))
        self.router.write('proc/uptime', '600.00 1.23\n')
        self.disconnect()
        self.assertEqual((self.check(), self.status()), (MODEM_RESET, 'RESET'))
        self.assertEqual(self.check(), REBOOT)

    # ---- Options and log files

    def test_dry_run(self):
        """Prints the action without doing or saving anything"""
        for status, servers, text in (('SUCCESS', ['1.1.1.1'], 'Successfully pinged 1.1.1.1'),
                                      ('SUCCESS', [], 'Failed to ping 1.1.1.1'),
                                      ('FAILURE', [], 'Modem reset'), ('RESET', [], 'System reboot')):
            with self.subTest(text):
                self.router.write(STATUS, status + '\n')
                self.connect(*servers)
                self.assertEqual(self.check('-n'), [])
                self.assertIn(text, self.result.stdout)
                self.assertEqual((self.status(), calls(self.result, 'logger', 'sleep')), (status, []))
        self.assertEqual((self.router.read(LOG), self.router.read(ERRORS)), (None, None))
        self.assertEqual(self.router.read('sys/class/gpio/pci_power/value'), '1\n')

    def test_unknown_option(self):
        self.result = self.router.run('system_watchdog_khr', '-x')
        self.assertEqual(self.result.returncode, 2)
        self.assertEqual(calls(self.result, 'ping'), [])

    def test_log_files_are_limited(self):
        lines = [f'line {i}' for i in range(800)]
        for name in (LOG, ERRORS):
            self.router.write(name, '\n'.join(lines) + '\n')
        self.check()
        self.assertEqual(self.router.read(ERRORS).splitlines(), lines[-500:])
        self.assertEqual(self.router.read(LOG).splitlines()[:500], lines[-500:])

    def test_messages(self):
        self.check()
        log = self.router.read(LOG)
        self.assertIn('System startup', log)
        self.assertEqual(log, self.result.stdout)
        self.assertEqual(calls(self.result, 'logger')[-1],
                         'logger -t system_watchdog_khr Successfully pinged 192.168.2.1')


if __name__ == '__main__':
    unittest.main()
