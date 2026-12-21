"""Validate the entire Git diff for one same-stream base image upgrade."""

import argparse
import re
import subprocess
import sys


PATH = re.compile(rb"build-args(?:\.[a-zA-Z0-9_-]+)?/[a-zA-Z0-9_.-]+\.conf")
PIN = re.compile(
    rb"[ \t]*(?P<key>BASE_IMAGE|APP_BASE_IMAGE)[ \t]*=[ \t]*(?P<quote>[\"']?)"
    rb"(?P<image>[^:\s]+):(?P<tag>[0-9.]+-[0-9]+)(?P=quote)[ \t]*(?:#.*)?\r?"
)
AIPCC = re.compile(rb"quay\.io/aipcc/base-images/[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*")


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args])


def check_file(path, before, after, family, stream):
    if not PATH.fullmatch(path) or b'\0' in before or b'\0' in after:
        raise ValueError('unexpected path or binary file')
    if family == 'aipcc':
        key = b'BASE_IMAGE'
        image = AIPCC
        tag = re.compile(re.escape(stream) + rb'\.(\d+)-(\d+)')
    else:
        key = b'APP_BASE_IMAGE'
        image = re.compile(rb'registry\.redhat\.io/rhel' + stream.replace(b'.', b'-') + rb'-els/rhel')
        tag = re.compile(re.escape(stream) + rb'-(\d+)')
        if not stream.startswith(b'9.') or not path.startswith(b'build-args/'):
            raise ValueError('unexpected RHEL configuration')

    old_lines, new_lines = before.split(b'\n'), after.split(b'\n')
    if len(old_lines) != len(new_lines):
        raise ValueError('lines added or removed')
    changes = set()
    for old, new in zip(old_lines, new_lines):
        if old == new:
            continue
        left, right = PIN.fullmatch(old), PIN.fullmatch(new)
        if not left or not right or left['key'] != key or not image.fullmatch(left['image']):
            raise ValueError('not an eligible base image assignment')
        if old[:left.start('tag')] + right['tag'] + old[left.end('tag'):] != new:
            raise ValueError('only the tag may change')
        versions = [tag.fullmatch(m['tag']) for m in (left, right)]
        if not all(versions):
            raise ValueError('tag outside the selected production stream')
        previous, proposed = [tuple(map(int, v.groups())) for v in versions]
        if proposed <= previous:
            raise ValueError('not a version increase')
        changes.add((left['image'], right['tag']))
    return changes


def verify(base, head, family, stream):
    if not all(re.fullmatch(r'[0-9a-f]{40}', sha) for sha in (base, head)):
        raise ValueError('expected full commit SHAs')
    if not re.fullmatch(r'[0-9]+\.[0-9]+', stream):
        raise ValueError('expected a major.minor stream')
    git('merge-base', '--is-ancestor', base, head)
    raw = git('diff-tree', '-r', '--raw', '--no-abbrev', '--no-renames',
              '--ignore-submodules=none', '-z', base, head, '--')
    fields = raw.split(b'\0')
    changes = set()
    for i in range(0, len(fields) - 1, 2):
        old_mode, new_mode, old, new, status = fields[i].split()
        if (old_mode, new_mode, status) != (b':100644', b'100644', b'M'):
            raise ValueError('only existing regular files may be modified')
        changes.update(check_file(fields[i + 1], git('cat-file', 'blob', old),
                                  git('cat-file', 'blob', new), family, stream.encode()))
    if len(changes) != 1:
        raise ValueError('expected exactly one image and target tag')
    return len(fields) // 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True)
    parser.add_argument('--head', required=True)
    parser.add_argument('--family', choices=['aipcc', 'rhel'], required=True)
    parser.add_argument('--stream', required=True)
    try:
        count = verify(**vars(parser.parse_args()))
    except (ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f'Not eligible: {exc}')
    print(f'One base image upgrade in {count} file(s)')
