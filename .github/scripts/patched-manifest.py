"""Prepare the Jellyfin catalog for releases from the pa-dross fork."""

import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

MANIFEST = Path('manifest.json')
PROJECT = Path('IntroSkipper/IntroSkipper.csproj')
REPO = 'https://github.com/pa-dross/intro-skipper'


def version_parts(version):
    if not re.fullmatch(r'\d+\.\d+\.\d+\.\d+', version):
        raise ValueError(f'Invalid version: {version}')
    return tuple(map(int, version.split('.')))


def next_version(current, entries, remote_refs):
    major, minor, patch, _ = version_parts(current)
    versions = [version_parts(entry['version']) for entry in entries]
    pattern = rf'refs/tags/{major}\.{minor}/v(\d+\.\d+\.\d+\.\d+)'
    for line in remote_refs.splitlines():
        if match := re.search(pattern + r'$', line):
            versions.append(version_parts(match[1]))
    return f'{major}.{minor}.{max([patch, *(v[2] for v in versions if v[:2] == (major, minor))]) + 1}.0'


def main(args):
    action, *args = args
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    plugin, = manifest
    versions = plugin['versions']
    if action == 'next-version':
        current, = args
        print(next_version(current, versions, sys.stdin.read()))
        return

    if action != 'update':
        raise ValueError(f'Unknown command: {action}')

    version, archive, tag, timestamp = args
    controller = ET.parse(PROJECT).find('.//PackageReference[@Include="Jellyfin.Controller"]')
    abi = controller.attrib['Version']
    if re.fullmatch(r'\d+\.\d+\.\d+', abi):
        abi += '.0'
    version_parts(abi)
    with Path(archive).open('rb') as asset:
        checksum = hashlib.file_digest(asset, 'md5').hexdigest()  # Jellyfin manifest format.
    entry = {
        'version': version,
        'changelog': f'See the [release notes]({REPO}/releases/tag/{tag}).',
        'targetAbi': abi,
        'sourceUrl': f'{REPO}/releases/download/{tag}/{Path(archive).name}',
        'checksum': checksum,
        'timestamp': timestamp,
    }
    plugin['versions'] = sorted(
        [entry, *(v for v in versions if v['version'] != version)],
        key=lambda v: version_parts(v['version']), reverse=True,
    )
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1:])
