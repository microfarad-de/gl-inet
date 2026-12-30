"""Simulated router: runs the unmodified scripts in a sandbox using BusyBox ash

The scripts see their usual absolute paths, but the files are located in a temporary
directory. Commands which access the hardware or the network are replaced by "fake"."""
import json
import os
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.environ.get('SCRIPTS', os.path.join(HERE, '..')))  # Allows testing other versions

FAKES = ['ping', 'sleep', 'gl_modem', 'iwinfo', 'curl', 'jsonfilter', 'logger', 'reboot']
APPLETS = ['awk', 'cat', 'date', 'echo', 'grep', 'mv', 'printf', 'sed', 'tail', 'touch', 'tr', 'wc']
DIRECTORIES = ['root', 'var/log', 'tmp', 'etc/config', 'etc/init.d', 'sys/class/gpio/pci_power', 'proc/gl-hw-info',
               'sim/bin']

# Taken from the router, 192.168.2.1 is only reachable through the tunnel
DHCP = """
config dnsmasq
	option domainneeded '1'
	option noresolv '1'
	list server '192.168.2.1'
	list server '1.1.1.1'
"""


def missing_tools():
    return [tool for tool in ('bwrap', 'busybox') if not shutil.which(tool)]


class Router:
    def __init__(self):
        self.directory = tempfile.TemporaryDirectory()
        for path in DIRECTORIES:
            os.makedirs(self.path(path))
        busybox = os.path.realpath(shutil.which('busybox'))
        for name in APPLETS:
            os.symlink(busybox, self.path('sim/bin', name))
        for name in FAKES:
            os.symlink('/test/fake', self.path('sim/bin', name))
        os.symlink('/test/fake', self.path('etc/init.d/modem-init'))
        self.write('etc/config/dhcp', DHCP)
        self.write('proc/gl-hw-info/build-in-modem', '1-1.2\n')
        self.write('sys/class/gpio/pci_power/value', '1\n')
        self.write('proc/uptime', '86400.12 80000.34\n')
        self.scenario = {
            'reachable': ['192.168.2.1', '1.1.1.1'],
            'modem': '', 'scan': {}, 'position': 7, 'address': 7,  # 7: exit code of curl, no connection
        }

    def close(self):
        self.directory.cleanup()

    # ---- Files

    def path(self, *names):
        return os.path.join(self.directory.name, *names)

    def write(self, name, text):
        with open(self.path(name), 'w') as f:
            f.write(text)

    def read(self, name):
        """Content of a file, None if it doesn't exist"""
        try:
            with open(self.path(name)) as f:
                return f.read()
        except FileNotFoundError:
            return None

    # ---- Execution

    def run(self, script, *args):
        """Run a script, the result contains the exit code, the output and the calls of simulated commands"""
        self.write('sim/scenario.json', json.dumps(self.scenario))
        self.write('sim/calls.json', '')
        command = ['bwrap', '--unshare-all', '--die-with-parent', '--clearenv', '--setenv', 'PATH', '/sim/bin',
                   '--ro-bind', '/usr', '/usr', '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
                   '--dev', '/dev', '--ro-bind', HERE, '/test', '--ro-bind', ROOT, '/scripts']
        for name in sorted({path.split('/')[0] for path in DIRECTORIES}):
            command += ['--bind', self.path(name), '/' + name]
        command += [os.path.realpath(shutil.which('busybox')), 'ash', '/scripts/' + script, *args]
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        with open(self.path('sim/calls.json')) as f:
            result.calls = [json.loads(line) for line in f]
        return result


def calls(result, *names):
    """Calls of the given commands as text"""
    return [' '.join([c['name'], *c['args']]) for c in result.calls if c['name'] in names]
