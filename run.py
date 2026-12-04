#!/usr/bin/env python3
"""Start the selected official coding client with its native settings."""

import os
import shutil
import sys


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ('codex', 'claude'):
        raise SystemExit('Usage: python3 run.py {codex|claude} [client arguments...]')
    client, *arguments = sys.argv[1:]
    executable = shutil.which(client)
    if executable is None:
        raise SystemExit(f'Install the official {client} CLI first.')
    os.execv(executable, [client, *arguments])


if __name__ == '__main__':
    main()
