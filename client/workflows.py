"""Select the required build jobs from the pinned RustDesk workflows."""

import argparse
import re
from pathlib import Path

import yaml


REVISION = 'c8fcee54fa301850cbe22190e0c2dc38ba4f67bf'
CHECKOUT = 'actions/checkout@34e114876b0b11c390a56381ad16ebd13914f8d5'
UPLOAD = 'actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a'
PYTHON = 'actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065'
ROOT = Path(__file__).resolve().parents[1]
JOBS = (
    'generate-bridge', 'build-RustDeskTempTopMostWindow', 'build-for-windows-flutter',
    'build-for-macOS', 'build-rustdesk-android', 'build-rustdesk-android-universal',
)


class Loader(yaml.SafeLoader):
    pass


BOOL = 'tag:yaml.org,2002:bool'
Loader.yaml_implicit_resolvers = {
    key: [item for item in resolvers if item[0] != BOOL]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
Loader.add_implicit_resolver(BOOL, re.compile(r'^(true|false)$', re.I), list('tTfF'))


def checkout_source(step):
    step.setdefault('with', {}).update({
        'repository': 'rustdesk/rustdesk', 'ref': REVISION, 'persist-credentials': False,
    })


def branding_steps():
    return [
        {'name': 'Checkout KK branding', 'uses': CHECKOUT,
         'with': {'path': 'kk-overlay', 'persist-credentials': False}},
        {'uses': PYTHON, 'with': {'python-version': '3.12'}},
        {'name': 'Configure KK branding and servers', 'shell': 'bash',
         'env': {
             'RUSTDESK_SERVER_KEY': '${{ secrets.RUSTDESK_SERVER_KEY }}',
             'RUSTDESK_ID_SERVER': '${{ secrets.RUSTDESK_ID_SERVER }}',
             'RUSTDESK_RELAY_SERVER': '${{ secrets.RUSTDESK_RELAY_SERVER }}',
             'RUSTDESK_API_URL': '${{ secrets.RUSTDESK_API_URL }}',
         },
         'run': 'python -m pip install Pillow==11.3.0\n'
                'python kk-overlay/client/brand.py .\n'},
    ]


def artifact(platform, source, signed_source=''):
    return [
        {'name': 'Package KK download', 'shell': 'bash',
         'env': {'BUILD_PACKAGE': source, 'SIGNED_PACKAGE': signed_source},
         'run': f'python kk-overlay/client/package.py kk-remote-1.5.5-{platform}'},
        {'name': 'Upload KK package', 'uses': UPLOAD,
         'with': {'name': f'kk-remote-{platform}', 'path': 'kk-artifact/',
                  'if-no-files-found': 'error', 'retention-days': 3}},
    ]


def build_workflow(document):
    env = document['env']
    env.update({'UPLOAD_ARTIFACT': 'true', 'PUBLISH_UPDATE_METADATA': 'false'})
    for key in ('TAG_NAME', 'SIGN_BASE_URL'):
        env.pop(key)
    windows, mac, android, universal = JOBS[2:]
    jobs = {name: document['jobs'][name] for name in JOBS}
    for name in JOBS[:2]:
        jobs[name].pop('needs', None)
    jobs[JOBS[0]]['uses'] = './.github/workflows/kk-bridge.yml'
    jobs[JOBS[0]]['with']['use-cache'] = False
    jobs[JOBS[1]]['uses'] = './.github/workflows/kk-windows-helper.yml'
    jobs[JOBS[1]]['with']['upload-artifact'] = True
    jobs[JOBS[1]]['strategy']['matrix']['job'] = jobs[JOBS[1]]['strategy']['matrix']['job'][:1]
    jobs[windows]['strategy']['matrix']['job'] = jobs[windows]['strategy']['matrix']['job'][:1]
    jobs[universal].pop('if', None)

    end_steps = {windows: 'Build self-extracted executable', android: 'Upload Rustdesk library to Artifacts'}
    for name in (windows, mac, android, universal):
        steps = []
        for step in jobs[name]['steps']:
            step_name = step.get('name', '')
            condition = step.get('if', '')
            if (step_name.startswith(('Publish ', 'Upload unsigned', 'Upload signed'))
                    or step_name == 'Upload Artifacts' or '!inputs.upload-artifact' in condition
                    or 'env.SIGN_BASE_URL' in condition or 'env.PUBLISH_UPDATE_METADATA' in condition):
                continue
            if condition == '${{ inputs.upload-artifact }}':
                step.pop('if')
            if step.get('with', {}).get('doNotCache') == '${{ inputs.upload-artifact }}':
                step['with']['doNotCache'] = True
            if 'vcpkg-cache' in step.get('env', {}).get('VCPKG_BINARY_SOURCES', ''):
                step['env']['VCPKG_BINARY_SOURCES'] = 'clear'
            steps.append(step)
            if step.get('uses', '').startswith('actions/checkout@'):
                checkout_source(step)
                steps.extend(branding_steps())
            if name == mac and step_name == 'Build rustdesk':
                steps.append({
                    'name': 'Seal the macOS test bundle',
                    'shell': 'bash',
                    'run': 'app=flutter/build/macos/Build/Products/Release/RustDesk.app\n'
                           'codesign --force --sign - "$app/Contents/MacOS/service"\n'
                           'codesign --force --sign - --preserve-metadata=entitlements,requirements,flags,runtime "$app"\n'
                           'codesign --verify --deep --strict "$app"\n',
                })
            if step_name == end_steps.get(name):
                break
        jobs[name]['steps'] = steps
    jobs[windows]['steps'].extend(artifact('windows-x64.exe', './SignOutput/rustdesk-1.5.5-x86_64.exe'))
    arch = "${{ matrix.job.arch == 'aarch64' && 'apple-silicon' || 'intel' }}"
    jobs[mac]['steps'].extend(artifact(f'macos-{arch}.dmg', 'rustdesk-1.5.5-${{ matrix.job.arch }}.dmg'))
    jobs[universal]['steps'].extend(artifact('android-universal.apk', 'signed-apk/rustdesk-1.5.5-universal.apk',
                                            '${{ steps.sign-rustdesk.outputs.signedReleaseFile }}'))
    return {'name': 'Build KK Remote clients', 'on': {'workflow_dispatch': {}},
            'permissions': {'contents': 'read'}, 'env': env, 'jobs': jobs}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('upstream', type=Path)
    args = parser.parse_args()
    upstream = args.upstream / '.github/workflows'
    for source, target in (
        ('flutter-build.yml', 'kk-client.yml'), ('bridge.yml', 'kk-bridge.yml'),
        ('third-party-RustDeskTempTopMostWindow.yml', 'kk-windows-helper.yml'),
    ):
        document = yaml.load((upstream / source).read_text(), Loader=Loader)
        if source == 'flutter-build.yml':
            document = build_workflow(document)
        elif source == 'bridge.yml':
            for step in document['jobs']['generate_bridge']['steps']:
                if step.get('uses', '').startswith('actions/checkout@'):
                    checkout_source(step)
        else:
            for options in document['on']['workflow_call']['inputs'].values():
                if options.get('required'):
                    options.pop('default', None)
        output = ROOT / '.github/workflows' / target
        output.write_text(f'# Generated from RustDesk {REVISION} by client/workflows.py.\n'
                          + yaml.safe_dump(document, sort_keys=False, allow_unicode=True, width=160))


if __name__ == '__main__':
    main()
