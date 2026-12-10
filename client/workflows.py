"""Select the required build jobs from the pinned RustDesk workflows."""

import argparse
import re
from copy import deepcopy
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
WINDOWS_LITE = "${{ inputs.edition == 'windows-lite' && '--lite' || '' }}"
WINDOWS_SUFFIX = "${{ inputs.edition == 'windows-lite' && '-lite' || '' }}"
WINDOWS_RELEASE = "${{ inputs.edition == 'windows-standard' && '1.5.5-kk2' || '1.5.5' }}"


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
    release = '1.5.5-kk2' if platform == 'android-universal.apk' else '1.5.5'
    return [
        {'name': 'Package KK download', 'shell': 'bash',
         'env': {'BUILD_PACKAGE': source, 'SIGNED_PACKAGE': signed_source},
         'run': f'python kk-overlay/client/package.py kk-remote-{release}-{platform}'},
        {'name': 'Upload KK package', 'uses': UPLOAD,
         'with': {'name': f'kk-remote-{platform}', 'path': 'kk-artifact/', 'if-no-files-found': 'error', 'retention-days': 3}},
    ]


def apply_windows_editions(jobs):
    windows = jobs['build-for-windows-flutter']
    for step in windows['steps']:
        if step.get('name') == 'Configure KK branding and servers':
            step['run'] = step['run'].replace('client/brand.py .\n', f'client/brand.py . {WINDOWS_LITE}\n')
        if step.get('name') == 'Build self-extracted executable':
            step.setdefault('env', {})['KK_EDITION'] = '${{ inputs.edition }}'
            step['run'] = step['run'].replace(
                'pushd ./libs/portable\n',
                'exe=rustdesk.exe\n'
                'if [[ "$KK_EDITION" == "windows-lite" ]]; then\n'
                '  exe=kkremotelite.exe\n'
                '  mv "./rustdesk/rustdesk.exe" "./rustdesk/$exe"\n'
                'fi\n'
                'pushd ./libs/portable\n',
            ).replace('../../rustdesk/rustdesk.exe', '"../../rustdesk/$exe"')
    for name in JOBS[3:]:
        jobs[name]['if'] = "${{ inputs.edition == 'standard' || inputs.edition == 'android' }}"
    jobs['build-for-macOS']['if'] = "${{ inputs.edition == 'standard' }}"
    for name in JOBS[1:3]:
        jobs[name]['if'] = "${{ inputs.edition != 'android' }}"
    package, upload = windows['steps'][-2:]
    package['run'] = f'python kk-overlay/client/package.py kk-remote-{WINDOWS_RELEASE}-windows-x64{WINDOWS_SUFFIX}.exe'
    upload['with']['name'] = f'kk-remote-windows-x64{WINDOWS_SUFFIX}.exe'


def android_maven_mirror():
    return {
        'name': 'Use the Maven Central mirror for Android packaging',
        'shell': 'bash',
        'run': """mkdir -p "$HOME/.gradle/init.d"
cat > "$HOME/.gradle/init.d/kk-maven-central.gradle" <<'GRADLE'
import org.gradle.api.artifacts.repositories.MavenArtifactRepository

def useMirror = { repo ->
    if (repo instanceof MavenArtifactRepository &&
        repo.url.host in ['repo.maven.apache.org', 'repo1.maven.org']) {
        repo.setUrl('https://maven-central.storage-download.googleapis.com/maven2/')
    }
}

gradle.beforeSettings { settings ->
    settings.pluginManagement.repositories.all(useMirror)
    settings.dependencyResolutionManagement.repositories.all(useMirror)
}
gradle.allprojects { project ->
    project.repositories.all(useMirror)
    project.buildscript.repositories.all(useMirror)
}
GRADLE
""",
    }


def android_recovery_workflow(build):
    job = deepcopy(build['jobs']['build-rustdesk-android-universal'])
    job.pop('needs')
    job['steps'] = [
        step for step in job['steps']
        if step.get('name') not in ('Free Disk Space (Ubuntu)', 'Install dependencies')
    ]
    job['steps'].insert(0, {
        'uses': 'actions/setup-java@c5195efecf7bdfc987ee8bae7a71cb8b11521c00',
        'with': {'distribution': 'temurin', 'java-version': '17'},
    })
    for step in job['steps']:
        if step.get('uses', '').startswith('actions/download-artifact@'):
            step['with'].update({
                'run-id': '${{ inputs.native-run-id }}',
                'github-token': '${{ github.token }}',
            })
        if step.get('name') == 'Build rustdesk':
            step.pop('env')
            step['run'] = step['run'].removeprefix('export PATH=/usr/lib/jvm/java-17-openjdk-amd64/bin:$PATH\n')
    return {
        'name': 'Package KK Remote Android from an existing build',
        'on': {'workflow_dispatch': {'inputs': {'native-run-id': {
            'description': 'Run ID containing the compatible Rust libraries and Flutter bridge',
            'type': 'string',
            'required': True,
        }}}},
        'permissions': {'actions': 'read', 'contents': 'read'},
        'env': build['env'],
        'jobs': {'package-android': job},
    }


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
            if name == universal and step_name == 'Build rustdesk':
                steps.append(android_maven_mirror())
                step['run'] = step['run'].replace(
                    'flutter build apk ', 'flutter build apk --build-name=1.5.5-kk2 --build-number=74 ', 1
                )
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
    apply_windows_editions(jobs)
    trigger = {'workflow_dispatch': {'inputs': {'edition': {
        'description': 'Client build to run',
        'type': 'choice',
        'options': ['standard', 'windows-lite', 'windows-standard', 'android'],
        'default': 'standard',
    }}}}
    return {'name': 'Build KK Remote clients', 'on': trigger,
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
        if source == 'flutter-build.yml':
            recovery = ROOT / '.github/workflows/kk-android-package.yml'
            recovery.write_text(f'# Generated from RustDesk {REVISION} by client/workflows.py.\n'
                                + yaml.safe_dump(android_recovery_workflow(document), sort_keys=False, width=160))


if __name__ == '__main__':
    main()
