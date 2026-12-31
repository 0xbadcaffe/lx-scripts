#!/usr/bin/env bash
set -euo pipefail

if [[ ${BASH_SOURCE[0]} != "$0" ]]; then
    printf 'Run lx-init.sh as a command.\n' >&2
    return 2
fi

usage() {
    printf 'Usage: lx-init.sh [start|stop]\nStart Codex remote control (default) or stop its daemon.\n'
}

if (( $# > 1 )); then
    usage >&2
    exit 2
fi
case ${1-start} in
    -h|--help) usage; exit 0 ;;
    start|stop) ;;
    *) usage >&2; exit 2 ;;
esac

if (( EUID == 0 )); then
    printf 'Run lx-init.sh as the user signed in to Codex.\n' >&2
    exit 1
fi

# systemd does not read the user's shell profile.
export PATH="$HOME/.local/bin:$PATH"
if [[ ${1-start} == stop ]]; then
    exec codex remote-control stop
fi
exec codex remote-control
