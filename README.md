# lx-scripts

Linux scripts for workstation setup and development.

Source the environment from Bash (works from any directory; repeated sourcing
adds the scripts directory to `PATH` only once):

```bash
source /path/to/lx-scripts/settings.sh
```

To start Codex remote control at boot, run these commands from the repository
as the user signed in to Codex. The system service runs under that account
and looks for `codex` in `~/.local/bin` and the system PATH.

```bash
sudo install -D -m 0755 scripts/lx-init.sh /usr/local/libexec/lx-init.sh
sed "s/@USER@/$(id -un)/" systemd/lxctrl.service.in | sudo install -m 0644 /dev/stdin /etc/systemd/system/lxctrl.service
sudo systemctl daemon-reload
sudo systemctl enable --now lxctrl.service
```

Check startup with `systemctl status lxctrl` and `journalctl -b -u lxctrl`.
The launcher exits after starting or reusing the Codex daemon, so
`active (exited)` is expected. Check the daemon with
`codex app-server daemon version`. Stopping or restarting `lxctrl` stops the
shared Codex daemon and can disconnect remote sessions. After editing
`scripts/lx-init.sh`, repeat the first install command to update the boot copy.

Preview Yocto repositories and initialize a checkout:

```bash
lx-clone-yocto-world.sh --list
lx-clone-yocto-world.sh --only poky --root "$HOME/src/yocto-distros"
lx-clone-yocto-world.sh --only poky --root "$HOME/src/yocto-distros" --apply
lx-init-yocto-world.sh --id poky
lx-init-yocto-world.sh --id poky --apply
```

Both Yocto commands use `scripts/data/yocto-repositories.txt`. Each row contains
`id|clone type|description|repository URL|initialization type`. Manifest
workspaces need `--sync` to download their sources; vendor SDKs are installed
separately. Clone updates skip dirty repositories and stop on Git failures.
`--apply` on the initializer opens a child shell; exit it to return.

Developer setup scripts expose `--help` with their supported distributions,
package selections, and preview options. Defaults differ: `lx-kernel-dev.sh`,
`lx-ffmpeg-dev.sh`, and `lx-yocto.sh` install unless given `--dry-run`.
Use `lx-rsync-backup.sh --help` for snapshot backups.

`lx-create-gpg-key.sh` previews OpenPGP key creation by default; `--apply`
creates a certification key and separate signing/encryption subkeys. The default
is NIST P-521 (ECDSA/ECDH), with SHA-512 signatures and AES-256 first in the
public key's cipher preferences. P-521 targets about 256-bit classical security
([NIST SP 800-186](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=935198)).
Use `--algorithm ed25519` for Ed25519/Curve25519, or `--algorithm rsa4096` for
older software. Check recipient support before choosing a curve.
`--algorithm rsa8192` (also `rsa-8192`) creates 8192-bit RSA certification,
signing, and encryption keys using a GnuPG build with large-RSA support.
Generation can take several minutes; the script checks every generated key's
size and refuses a smaller key.

Run the offline regression suite with Bash, Git, and Python 3:

```bash
python3 -m unittest discover -s tests -v
shellcheck --severity=error settings.sh scripts/*.sh
```

Tests cover shell syntax, help, environment setup, Yocto selection/initialization,
and a real local Git clone/update, including dirty checkouts and update failures.
The repo manifest tool is stubbed; tests do not install packages, reboot, send
mail, or build firmware. No SDK is needed for these tests. Keep downloaded SDKs
and source/build trees outside this repository.

Optional GnuPG integration checks generate disposable keys in temporary
keyrings, verify all three RSA-8192 key sizes and roles, and test rejection of
a silently reduced key size. Run as a normal user with GnuPG and Pinentry:

```bash
LX_TEST_GPG=1 python3 -m unittest discover -s tests -v
```

These checks can take several minutes. Only their disposable test keys bypass
Pinentry; normal key creation always uses it.
