#!/usr/bin/env python3
"""Check local link targets in the public Markdown documentation."""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[2]
INLINE_LINK = re.compile(
    r'!?\[[^\]\n]*\]\(\s*(?:<([^>\n]+)>|([^\s)]+))'
    r'(?:\s+["\'][^\n]*?["\'])?\s*\)'
)
REFERENCE = re.compile(
    r'^ {0,3}\[[^\]\n]+\]:\s*(?:<([^>\n]+)>|(\S+))', re.MULTILINE
)


def prose(text):
    """Keep line numbers while excluding comments and fenced/inline code."""
    text = re.sub(r'<!--.*?-->', lambda m: '\n' * m[0].count('\n'), text, flags=re.DOTALL)
    lines = []
    fence = None
    for line in text.splitlines(keepends=True):
        marker = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
        if fence:
            if re.match(r'^ {0,3}' + re.escape(fence[0]) + r'{'+str(len(fence))+r',}\s*$', line):
                fence = None
            lines.append('\n' if line.endswith('\n') else '')
        elif marker:
            fence = marker[1]
            lines.append('\n' if line.endswith('\n') else '')
        else:
            lines.append(re.sub(r'(`+).*?\1', '', line))
    return ''.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rust', action='store_true', help='include the Rust workspace and its projects')
    args = parser.parse_args()
    files = [ROOT / 'README.md', *sorted((ROOT / 'docs').rglob('*.md'))]
    if args.rust:
        rust = ROOT / 'rust'
        files += sorted(rust.glob('*.md')) + sorted(rust.glob('*/*.md'))
    errors = []
    checked = 0

    versions_path = ROOT / 'docs' / 'VERSIONS.json'
    try:
        versions = json.loads(versions_path.read_text(encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        errors.append(f'docs/VERSIONS.json: invalid versions file: {exc}')
        versions = {}

    patch = versions.get('patch')
    release = versions.get('release')
    output_files = versions.get('output_files')
    if not isinstance(patch, int) or patch < 1:
        errors.append('docs/VERSIONS.json: patch must be a positive integer')
    if not isinstance(release, str) or not release:
        errors.append('docs/VERSIONS.json: release must be a non-empty string')
    if not isinstance(output_files, int) or output_files < 1:
        errors.append('docs/VERSIONS.json: output_files must be a positive integer')

    if isinstance(patch, int):
        patch_list = ROOT / 'rust' / 'PATCHES.sha256'
        try:
            count = sum(
                1 for line in patch_list.read_text(encoding='utf-8').splitlines()
                if line.strip()
            )
            if count != patch:
                errors.append(
                    f'rust/PATCHES.sha256: has {count} patches, '
                    f'docs/VERSIONS.json declares {patch}'
                )
        except FileNotFoundError:
            errors.append('rust/PATCHES.sha256: missing patch list')

        if isinstance(output_files, int):
            prepare = ROOT / 'rust' / 'prepare-current-engine.py'
            try:
                match = re.search(
                    r'^EXPECTED_FILE_COUNT\s*=\s*(\d+)\s*$',
                    prepare.read_text(encoding='utf-8'),
                    re.MULTILINE,
                )
                if not match:
                    errors.append(
                        'rust/prepare-current-engine.py: missing EXPECTED_FILE_COUNT'
                    )
                elif int(match.group(1)) != output_files:
                    errors.append(
                        'rust/prepare-current-engine.py: EXPECTED_FILE_COUNT '
                        f'is {match.group(1)}, docs/VERSIONS.json declares '
                        f'{output_files}'
                    )
            except FileNotFoundError:
                errors.append('rust/prepare-current-engine.py: missing file')

    release_label = release.rsplit('-', 1)[-1].title() if release else None
    if release_label:
        release_label = release_label.replace('Alpha.', 'Alpha.')
    active_requirements = {
        ROOT / 'README.md': (release_label,),
        ROOT / 'docs' / 'STATUS.md': (f'Patch {patch}',),
        ROOT / 'docs' / 'CHANGELOG.md': (f'Patch {patch}',),
        ROOT / 'docs' / 'RUST-PORT.md': (f'{patch} patches', f'{output_files:,} output files'),
        ROOT / 'rust' / 'WEITERARBEIT.md': (
            f'{patch} Integrationspatches',
            f'{output_files:,}'.replace(',', '.') + ' Dateien',
        ),
    }
    for path, required in active_requirements.items():
        if not path.exists():
            errors.append(f'{path.relative_to(ROOT)}: missing active documentation')
            continue
        text = path.read_text(encoding='utf-8')
        for value in required:
            if value and value not in text:
                errors.append(f'{path.relative_to(ROOT)}: missing current value {value}')

    for path in files:
        text = path.read_text(encoding='utf-8')
        body = prose(text)
        for number, line in enumerate(body.splitlines(), 1):
            if re.match(r'^(<<<<<<< |>>>>>>> )', line):
                errors.append(f'{path.relative_to(ROOT)}:{number}: merge conflict marker')
        for pattern in (INLINE_LINK, REFERENCE):
            for match in pattern.finditer(body):
                target = match[1] or match[2]
                number = body.count('\n', 0, match.start()) + 1
                try:
                    url = urlsplit(target)
                except ValueError:
                    errors.append(f'{path.relative_to(ROOT)}:{number}: invalid target: {target}')
                    continue
                if url.scheme or url.netloc or not url.path or url.path.startswith('/'):
                    continue
                checked += 1
                destination = (path.parent / unquote(url.path)).resolve()
                if not destination.is_relative_to(ROOT) or not destination.exists():
                    errors.append(f'{path.relative_to(ROOT)}:{number}: missing local target: {target}')
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(f'PASS: {len(files)} Markdown files; {checked} local link targets.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
