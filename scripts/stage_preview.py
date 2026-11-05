"""Assemble a Vercel static deployment from one complete set of preview packages."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

DOWNLOAD_REPO = '15Sachin2000/computer-remote-downloads'
APK = 'ComputerRemote-Android-preview.apk'
ASSETS = (
    APK,
    'ComputerRemote-Mac-AppleSilicon-preview.zip',
    'ComputerRemote-Mac-Intel-preview.zip',
    'ComputerRemote-Windows-x64-preview.zip',
)


def stage(site: Path, packages: Path, output: Path, revision: str, tag: str):
    if not re.fullmatch(r'[0-9a-f]{40}', revision) or not re.fullmatch(r'preview-[a-z0-9-]+', tag):
        raise ValueError('Expected a full source commit and a preview release tag')
    for name in ASSETS:
        package = packages / name
        if not package.is_file() or package.stat().st_size == 0:
            raise ValueError(f'Missing package: {name}')

    base = f'https://github.com/{DOWNLOAD_REPO}/releases/download'
    apk_path = f'/downloads/{tag}/{APK}'
    html = (site / 'public/index.html').read_text(encoding='utf-8')
    for name in ASSETS:
        target = apk_path if name == APK else f'{base}/{tag}/{name}'
        pattern = rf'href="{re.escape(base)}/[^"/]+/{re.escape(name)}"'
        html, replaced = re.subn(pattern, f'href="{target}"', html)
        if replaced != 1:
            raise ValueError(f'Expected exactly one download link for {name}')

    static = output / 'static'
    shutil.copytree(site / 'public', static, ignore=shutil.ignore_patterns('*.apk', '*.zip'))
    (static / 'index.html').write_text(html, encoding='utf-8')
    (static / apk_path.lstrip('/')).parent.mkdir(parents=True)
    shutil.copyfile(packages / APK, static / apk_path.lstrip('/'))

    checksums = [
        'Computer Remote automated preview',
        f'Source revision: {revision}',
        f'Release: https://github.com/{DOWNLOAD_REPO}/releases/tag/{tag}',
        'Android debug-signed APK, locally signed Mac bundles and unsigned Windows portable ZIP.',
        'Package checks cover startup and local HTTPS. Physical-device interaction is not verified by CI.',
        '',
        'SHA-256:',
    ]
    for name in ASSETS:
        with (packages / name).open('rb') as file:
            checksums.append(f'{hashlib.file_digest(file, "sha256").hexdigest()}  {name}')
    (static / 'downloads/checksums.txt').write_text('\n'.join(checksums) + '\n', encoding='utf-8')

    config = json.loads((site / 'vercel.json').read_text(encoding='utf-8'))
    routes = [
        {
            'src': f'^{entry["source"]}$',
            'headers': {header['key']: header['value'] for header in entry['headers']},
            'continue': True,
        }
        for entry in config['headers']
    ]
    routes.extend([
        {
            'src': f'^{re.escape(apk_path)}$',
            'headers': {
                'Content-Type': 'application/vnd.android.package-archive',
                'Content-Disposition': f'attachment; filename="{APK}"',
                'Cache-Control': 'public, max-age=31536000, immutable',
            },
            'continue': True,
        },
        {'src': '^/$', 'dest': '/index.html'},
        {'handle': 'filesystem'},
    ])
    (output / 'config.json').write_text(json.dumps({'version': 3, 'routes': routes}) + '\n', encoding='utf-8')
    print(f'Staged {tag} with a direct APK and matching desktop download links.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('site', type=Path)
    parser.add_argument('packages', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('revision')
    parser.add_argument('tag')
    args = parser.parse_args()
    stage(args.site, args.packages, args.output, args.revision, args.tag)
