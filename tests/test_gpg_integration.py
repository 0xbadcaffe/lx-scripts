"""Opt-in real GnuPG checks: LX_TEST_GPG=1 python3 -m unittest discover -s tests -v."""
import os
from pathlib import Path
import pty
import select
import shutil
import subprocess
import sys
import tempfile
import time
import unittest


@unittest.skipUnless(os.environ.get('LX_TEST_GPG') == '1', 'set LX_TEST_GPG=1 for real key generation')
@unittest.skipUnless(os.geteuid() != 0 and all(shutil.which(cmd) for cmd in
                                            ('gpg', 'gpgconf', 'gpg-connect-agent', 'pinentry')),
                     'requires a normal user, GnuPG, and Pinentry')
class GpgIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='lx-gpg-test-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.keyring = self.home / 'keyring'
        bindir = self.home / 'bin'
        bindir.mkdir()
        self.gpg = shutil.which('gpg')
        self.gpgconf = shutil.which('gpgconf')
        wrapper = bindir / 'gpg'
        # Only disposable test keys bypass interactive Pinentry. Production
        # still uses Pinentry and never receives a passphrase from this script.
        wrapper.write_text(f'''#!{sys.executable}
import os, pathlib, sys
args = ['loopback' if arg == 'ask' else arg for arg in sys.argv[1:]]
if os.environ.get('LX_TEST_DOWNGRADE') == '1' and '--generate-key' in args:
    params = pathlib.Path(args[-1])
    params.write_text(params.read_text().replace('Key-Length: 8192', 'Key-Length: 1024'))
os.execv({self.gpg!r}, ['gpg', '--batch', '--passphrase', '', *args])
''')
        wrapper.chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.home), GNUPGHOME=str(self.keyring),
                        PATH=f'{bindir}:/usr/bin:/bin',
                        GIT_CONFIG_GLOBAL=str(self.home / 'gitconfig'))
        self.env.pop('LX_TEST_DOWNGRADE', None)
        self.addCleanup(subprocess.run,
                        [self.gpgconf, '--homedir', str(self.keyring), '--kill', 'all'],
                        env=self.env, capture_output=True)

    def create(self, expected_status=0):
        script = Path(__file__).resolve().parents[1] / 'scripts/lx-create-gpg-key.sh'
        master, slave = pty.openpty()
        process = subprocess.Popen(
            ['bash', str(script), '--algorithm', 'rsa8192', '--name', 'Integration Test',
             '--email', 'test@example.invalid', '--apply'],
            env=self.env, stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        os.close(slave)
        output = bytearray()
        confirmed = False
        deadline = time.monotonic() + 900
        try:
            while time.monotonic() < deadline:
                if select.select([master], [], [], 0.1)[0]:
                    try:
                        data = os.read(master, 65536)
                    except OSError:
                        break
                    if not data:
                        break
                    output.extend(data)
                    if not confirmed and b'Type CREATE' in output:
                        os.write(master, b'CREATE\n')
                        confirmed = True
                elif process.poll() is not None:
                    break
            result = output.decode(errors='replace')
            self.assertEqual(process.wait(timeout=5), expected_status, result)
            return result
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            os.close(master)

    def test_rsa8192_key_sizes_roles_and_self_tests(self):
        self.assertIn('SUCCESS:', self.create())
        listing = subprocess.check_output(
            [self.gpg, '--no-options', '--homedir', str(self.keyring),
             '--with-colons', '--list-secret-keys'], env=self.env, text=True)
        keys = [line.split(':') for line in listing.splitlines()
                if line.startswith(('sec:', 'ssb:'))]
        self.assertEqual(len(keys), 3, listing)
        self.assertEqual([key[0] for key in keys], ['sec', 'ssb', 'ssb'], listing)
        self.assertTrue(all(key[2:4] == ['8192', '1'] for key in keys), listing)
        roles = [''.join(c for c in key[11] if c.islower()) for key in keys]
        self.assertEqual(roles, ['c', 's', 'e'], listing)
        self.assertTrue(all(key[6] == keys[0][6] for key in keys), listing)
        public_key, = (self.home / '.local/share/openpgp').glob('*/public-key.asc')
        info = public_key.with_name('INFO.txt').read_text()
        self.assertIn('Encryption algorithm: rsa8192', info)
        self.assertIn('Local signature verification and encrypt/decrypt self-tests passed.', info)

    def test_rsa8192_rejects_silent_size_reduction(self):
        self.env['LX_TEST_DOWNGRADE'] = '1'
        self.assertIn('refusing a smaller key', self.create(expected_status=1))
        self.assertEqual(list((self.home / '.local/share/openpgp').glob('*/public-key.asc')), [])


if __name__ == '__main__':
    unittest.main()
