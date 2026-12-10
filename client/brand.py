import argparse
import base64
import io
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageOps


NAME = "KK远程工具"
WEBSITE = "https://auto-pe.com/"
VERSION = "1.5.5"
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def replace_once(source, before, after):
    if source.count(after) == 1 and source.count(before) == after.count(before):
        return source
    if source.count(before) != 1:
        raise ValueError(f"Expected one occurrence of {before!r}")
    return source.replace(before, after, 1)


def patch_text(root, settings, lite=False):
    name = NAME + ('精简版' if lite else '')
    network_defaults = "\n".join(
        f"        ({json.dumps(key)}, {json.dumps(value)})," for key, value in settings.items()
    )
    api_url = settings["api-server"]
    edits = {
        "src/common.rs": [
            (
                "pub fn load_custom_client() {",
                'pub fn load_custom_client() {\n'
                '    include!("kk_deployment.rs");\n'
                '    config::DEFAULT_DISPLAY_SETTINGS.write().unwrap().insert(\n'
                '        keys::OPTION_VIEW_STYLE.to_owned(),\n'
                '        "adaptive".to_owned(),\n'
                '    );\n'
                '    config::OVERWRITE_LOCAL_SETTINGS.write().unwrap().insert(\n'
                '        keys::OPTION_ENABLE_CHECK_UPDATE.to_owned(),\n'
                '        "N".to_owned(),\n'
                '    );',
            ),
        ],
        "src/flutter.rs": [
            (
                'let name = crate::platform::wide_string(&crate::get_app_name());',
                f'let name = crate::platform::wide_string("{name}");',
            ),
        ],
        "src/lang.rs": [
            (
                '        if !crate::is_rustdesk() {',
                f'        if matches!(name.as_str(), "install_tip" | "About RustDesk" | "android_input_permission_tip2") {{\n'
                f'            return s.replace("RustDesk", "{NAME}");\n'
                '        }\n'
                '        if !crate::is_rustdesk() {',
            ),
        ],
        "flutter/lib/consts.dart": [
            (
                'const String kOptionViewStyle = "view_style";',
                f"const kKkProductName = '{name}';\n"
                f"const kKkWebsite = '{WEBSITE}';\n"
                f"const kKkDownloads = '{api_url}/downloads/';\n\n"
                'const String kOptionViewStyle = "view_style";',
            ),
        ],
        "flutter/lib/common.dart": [
            ('final name = bind.mainGetAppNameSync();\n  switch (overrideType',
             'const name = kKkProductName;\n  switch (overrideType'),
        ],
        "flutter/lib/main.dart": [
            ('          title: isWeb\n'
             "              ? '${bind.mainGetAppNameSync()} Web Client V2 (Preview)'\n"
             '              : bind.mainGetAppNameSync(),',
             '          title: kKkProductName,'),
        ],
        "flutter/lib/desktop/pages/connection_page.dart": [
            ('const url = "https://rustdesk.com/pricing";', 'const url = kKkWebsite;'),
        ],
        "flutter/lib/desktop/pages/desktop_home_page.dart": [
            ("Uri.parse('https://rustdesk.com/download')", 'Uri.parse(kKkDownloads)'),
            ('        child: loadLogo(),',
             '        child: Row(\n'
             '          mainAxisSize: MainAxisSize.min,\n'
             '          children: [\n'
             '            loadIcon(28),\n'
             '            const SizedBox(width: 8),\n'
             '            const Flexible(\n'
             '              child: Text(kKkProductName, overflow: TextOverflow.ellipsis),\n'
             '            ),\n'
             '          ],\n'
             '        ).marginOnly(top: 12),'),
        ],
        "flutter/lib/desktop/pages/desktop_setting_page.dart": [
            ("launchUrlString('https://rustdesk.com');", 'launchUrlString(kKkWebsite);'),
        ],
        "flutter/lib/desktop/pages/file_manager_page.dart": [
            (
                '    final items = SelectedItems(isLocal: false);\n'
                '    for (var file in details.files) {',
                '    final items = SelectedItems(isLocal: true);\n'
                '    for (var file in details.files) {',
            ),
            (
                '    final otherSideData = model.localController.directoryData();\n'
                '    model.remoteController.sendFiles(items, otherSideData);',
                '    final destination = model.remoteController.directoryData();\n'
                '    if (destination.directory.path.isEmpty) return;\n'
                '    model.localController.sendFiles(items, destination);',
            ),
            (
                "                    MenuButton(\n                      tooltip: translate('Create Folder'),",
                "                    if (!isLocal && !isWeb)\n"
                "                      MenuButton(\n"
                "                        tooltip: '对方桌面',\n"
                "                        onPressed: () async {\n"
                "                          if (!await controller.openRemoteDesktop()) {\n"
                "                            showToast('未找到对方的桌面目录');\n"
                "                          }\n"
                "                        },\n"
                "                        child: const Icon(Icons.desktop_windows_outlined, size: 16),\n"
                "                        color: Theme.of(context).cardColor,\n"
                "                        hoverColor: Theme.of(context).hoverColor,\n"
                "                      ),\n"
                "                    MenuButton(\n                      tooltip: translate('Create Folder'),",
            ),
        ],
        "flutter/lib/models/file_model.dart": [
            (
                '    var opened = await tryOpenReadyDirs();',
                '    var opened = await tryOpenReadyDirs();\n'
                '    if (opened && !isLocal && !isWeb && savedDir.isEmpty) {\n'
                '      await openRemoteDesktop();\n'
                '    }',
            ),
            (
                '  void goToHomeDirectory() {',
                '  Future<bool> openRemoteDesktop() async {\n'
                '    if (isLocal || homePath.isEmpty) return false;\n'
                '    final windows = options.value.isWindows;\n'
                '    final parts = homePath.split(RegExp(r"[\\\\/]"));\n'
                '    final base = parts.lastWhere((part) => part.isNotEmpty, orElse: () => "");\n'
                '    if (base.toLowerCase() == "desktop") return openDirectory(homePath);\n'
                '    return openDirectory(PathUtil.join(homePath, "Desktop", windows));\n'
                '  }\n\n'
                '  void goToHomeDirectory() {',
            ),
        ],
        "flutter/lib/desktop/widgets/tabbar_widget.dart": [
            ('                              "RustDesk",', '                              kKkProductName,'),
        ],
        "flutter/lib/mobile/pages/connection_page.dart": [
            ("final url = 'https://rustdesk.com/download';", 'const url = kKkDownloads;'),
        ],
        "flutter/lib/mobile/pages/settings_page.dart": [
            ("\nconst url = 'https://rustdesk.com/';", '\nconst url = kKkWebsite;'),
            ("              const url = 'https://rustdesk.com/';", '              const url = kKkWebsite;'),
            ("                  child: Text('rustdesk.com',", "                  child: Text('auto-pe.com',"),
            ("\n              child: Text('rustdesk.com',", "\n              child: Text('auto-pe.com',"),
        ],
        "flutter/lib/mobile/pages/remote_page.dart": [
            (
                "final initText = '1' * 1024;",
                "part 'kk_remote_controls.dart';\n\nfinal initText = '1' * 1024;",
            ),
            (
                "    HardwareKeyboard.instance.removeHandler(_handleLocalKeyEvent);",
                "    if (isAndroid) {\n"
                "      unawaited(SystemChrome.setPreferredOrientations([]));\n"
                "    }\n"
                "    HardwareKeyboard.instance.removeHandler(_handleLocalKeyEvent);",
            ),
            (
                "    final showActionButton = !_showBar || keyboardIsVisible || _showGestureHelp;",
                "    final model = context.watch<FfiModel>();\n"
                "    final customControls = isAndroid && model.pi.displays.isNotEmpty;\n"
                "    final sideControls = customControls &&\n"
                "        MediaQuery.orientationOf(context) == Orientation.landscape;\n"
                "    final showActionButton = !_showBar || keyboardIsVisible || _showGestureHelp;",
            ),
            (
                "                  _bottomWidget(),",
                "                  if (_showGestureHelp || !customControls)\n"
                "                    _bottomWidget()\n"
                "                  else if (!sideControls && _showBar && !keyboardIsVisible)\n"
                "                    _kkToolbar(vertical: false),",
            ),
            (
                "          body: Obx(\n",
                "          body: _kkSessionBody(\n"
                "            showRail: sideControls && _showBar && !keyboardIsVisible && !_showGestureHelp,\n"
                "            body: Obx(\n",
            ),
            (
                "          )),\n    );\n  }\n\n  bool _handleLocalKeyEvent",
                "          )),\n    ));\n  }\n\n  bool _handleLocalKeyEvent",
            ),
        ],
        "flutter/windows/runner/main.cpp": [
            ('std::wstring app_name = L"RustDesk";',
             'std::wstring app_name = L"' + name.encode("unicode_escape").decode("ascii") + '";'),
        ],
        "flutter/windows/runner/Runner.rc": [
            ('"FileDescription", "RustDesk Remote Desktop"', f'"FileDescription", "{name}"'),
            ('"ProductName", "RustDesk"', f'"ProductName", "{name}"'),
        ],
        "flutter/macos/Runner/Info.plist": [
            ('\t<key>CFBundleName</key>\n\t<string>$(PRODUCT_NAME)</string>',
             f'\t<key>CFBundleDisplayName</key>\n\t<string>{NAME}</string>\n'
             f'\t<key>CFBundleName</key>\n\t<string>{NAME}</string>'),
        ],
        "flutter/linux/my_application.cc": [
            ('gtk_header_bar_set_title(header_bar, "rustdesk");', f'gtk_header_bar_set_title(header_bar, "{NAME}");'),
            ('gtk_window_set_title(window, "rustdesk");', f'gtk_window_set_title(window, "{NAME}");'),
        ],
        "res/rustdesk.desktop": [("Name=RustDesk", f"Name={NAME}")],
        "res/rustdesk-link.desktop": [("Name=RustDesk", f"Name={NAME}")],
        "flutter/android/app/src/main/AndroidManifest.xml": [
            ('android:label="RustDesk"', f'android:label="{NAME}"'),
            ('android:label="RustDesk Input"', f'android:label="{NAME} Input"'),
        ],
        "flutter/android/app/build.gradle": [
            ('applicationId "com.carriez.flutter_hbb"', 'applicationId "com.autope.kkremote"'),
        ],
    }
    if (settings["custom-rendezvous-server"] in ("182.42.125.227", "182.42.125.227:21116")
            and api_url == "https://oa.auto-pe.com/kk-remote"):
        edits["src/client.rs"] = [
            (
                "        // Same relay gate as the v6 socket below:",
                "        // The KK OSS rendezvous server has no account-token handshake.\n"
                "        // Keep the API login and the authenticated peer handshake intact.\n"
                "        let token = if cfg!(target_os = \"android\")\n"
                "            && other_server.is_empty()\n"
                '            && rendezvous_server == "182.42.125.227:21116"\n'
                "        {\n"
                '            ""\n'
                "        } else {\n"
                "            token\n"
                "        };\n\n"
                "        // Same relay gate as the v6 socket below:",
            ),
        ]
    if lite:
        edits['libs/hbb_common/src/config.rs'] = [
            ('pub static ref APP_NAME: RwLock<String> = RwLock::new("RustDesk".to_owned());',
             'pub static ref APP_NAME: RwLock<String> = RwLock::new("KKRemoteLite".to_owned());'),
        ]
        edits['libs/portable/src/main.rs'] = [
            ('    let _child = cmd.spawn();',
             '    let _child = cmd.spawn();\n'
             '    #[cfg(windows)]\n'
             '    if _child.is_ok() && exe.is_file() {\n'
             '        kk_startup::register(&exe);\n'
             '    }'),
            ('mod ui;', 'mod ui;\n#[cfg(windows)]\nmod kk_startup;'),
        ]
    staged = {}
    for relative, replacements in edits.items():
        path = root / relative
        source = path.read_bytes().decode("utf-8")
        newline = "\r\n" if "\r\n" in source else "\n"
        source = source.replace("\r\n", "\n")
        try:
            for before, after in replacements:
                source = replace_once(source, before, after)
        except ValueError as error:
            raise ValueError(f"{relative}: {error}") from error
        staged[path] = source.replace("\n", newline).encode("utf-8")
    for path, content in staged.items():
        path.write_bytes(content)
    (root / "flutter/lib/mobile/pages/kk_remote_controls.dart").write_bytes(
        Path(__file__).with_name("kk_remote_controls.dart").read_bytes()
    )

    lite_settings = ''
    if lite:
        lite_settings = (
            '    config::HARD_SETTINGS.write().unwrap().extend([\n'
            '        ("conn-type", "incoming"), ("disable-installation", "Y"),\n'
            '        ("disable-settings", "Y"), ("disable-account", "Y"), ("disable-ab", "Y"),\n'
            '    ].into_iter().map(|(key, value)| (key.to_owned(), value.to_owned())));\n'
        )
        (root / 'libs/portable/src/kk_startup.rs').write_bytes(
            Path(__file__).with_name('kk_startup.rs').read_bytes()
        )
    (root / 'src/kk_deployment.rs').write_text(
        '{\n'
        '    config::OVERWRITE_SETTINGS.write().unwrap().extend([\n'
        f'{network_defaults}\n'
        '    ].into_iter().map(|(key, value)| (key.to_owned(), value.to_owned())));\n'
        '    config::DEFAULT_SETTINGS.write().unwrap().extend([\n'
        '        ("enable-clipboard", "Y"), ("enable-file-transfer", "Y"),\n'
        '    ].into_iter().map(|(key, value)| (key.to_owned(), value.to_owned())));\n'
        f'{lite_settings}'
        '    config::BUILTIN_SETTINGS.write().unwrap().insert(\n'
        '        "hide-server-settings".to_owned(),\n'
        '        "Y".to_owned(),\n'
        '    );\n'
        '}\n',
        encoding='utf-8',
    )


def write_icons(root, custom_logo):
    icon = Image.new("RGBA", (1024, 1024))
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((30, 30, 994, 994), radius=218, fill="#0d5cce")
    mark = [(214, 252), (307, 252), (307, 465), (492, 252), (611, 252),
            (389, 503), (630, 772), (502, 772), (307, 550), (307, 772), (214, 772)]
    polygons = []
    for offset, color in ((285, "#99eaff"), (0, "#ffffff")):
        points = [(left + offset, top) for left, top in mark]
        draw.polygon(points, fill=color)
        coords = " ".join(f"{left},{top}" for left, top in points)
        polygons.append(f'<polygon points="{coords}" fill="{color}"/>')
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">'
           '<rect x="30" y="30" width="964" height="964" rx="218" fill="#0d5cce"/>'
           + "".join(polygons) + "</svg>\n")
    if custom_logo:
        with Image.open(custom_logo) as source:
            logo = ImageOps.contain(source.convert("RGBA"), (1024, 1024), Image.Resampling.LANCZOS)
        icon = Image.new("RGBA", (1024, 1024))
        icon.paste(logo, ((1024 - logo.width) // 2, (1024 - logo.height) // 2))
        png = io.BytesIO()
        icon.save(png, format="PNG")
        encoded = base64.b64encode(png.getvalue()).decode("ascii")
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
               'viewBox="0 0 1024 1024"><image width="1024" height="1024" '
               f'xlink:href="data:image/png;base64,{encoded}"/></svg>\n')
    for relative in ("flutter/assets/icon.svg", "res/scalable.svg"):
        (root / relative).write_text(svg, encoding="utf-8")
    icons = {
        "flutter/assets/icon.png": 256,
        "flutter/assets/logo.png": 256,
        "res/icon.png": 512,
        "res/32x32.png": 32,
        "res/128x128.png": 128,
        "res/128x128@2x.png": 256,
    }
    for relative, side in icons.items():
        icon.resize((side, side), Image.Resampling.LANCZOS).save(root / relative)
    for relative in ("flutter/windows/runner/resources/app_icon.ico", "res/icon.ico", "res/tray-icon.ico"):
        icon.save(root / relative, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    icon.save(root / "flutter/macos/Runner/AppIcon.icns")
    for path in (root / "flutter/android/app/src/main/res").glob("mipmap-*/ic_launcher*.png"):
        with Image.open(path) as old:
            dimensions = old.size
        bitmap = icon.resize(dimensions, Image.Resampling.LANCZOS)
        if path.stem.endswith("_foreground"):
            bitmap = Image.new("RGBA", dimensions)
            inset = tuple(round(side * 0.61) for side in dimensions)
            bitmap.paste(icon.resize(inset, Image.Resampling.LANCZOS),
                         tuple((side - size) // 2 for side, size in zip(dimensions, inset)))
        bitmap.save(path)


def main():
    parser = argparse.ArgumentParser(description=f"Apply KK branding to RustDesk {VERSION}")
    parser.add_argument("source", type=Path)
    parser.add_argument("--logo", type=Path, default=Path(__file__).with_name('logo.png'))
    parser.add_argument("--lite", action="store_true", help="Build the Windows incoming-only edition")
    args = parser.parse_args()
    root = args.source.resolve()
    if f'version = "{VERSION}"' not in (root / "Cargo.toml").read_text(encoding="utf-8"):
        parser.error(f"The source tree must be RustDesk {VERSION}")
    settings = {
        "custom-rendezvous-server": os.environ.get("RUSTDESK_ID_SERVER", "182.42.125.227").strip(),
        "relay-server": os.environ.get("RUSTDESK_RELAY_SERVER", "182.42.125.227:21117").strip(),
        "api-server": os.environ.get("RUSTDESK_API_URL", "https://oa.auto-pe.com/kk-remote").strip().rstrip("/"),
        "key": os.environ.get("RUSTDESK_SERVER_KEY", "").strip(),
    }
    if not settings['key']:
        settings['key'] = (PROJECT_ROOT / 'server/rustdesk-server.pub').read_text(encoding='ascii').strip()
    for key in ("custom-rendezvous-server", "relay-server"):
        if not re.fullmatch(r"[a-zA-Z0-9.\-:\[\]]+", settings[key]):
            parser.error(f"Invalid server address: {key}")
    api = urlsplit(settings["api-server"])
    if api.scheme != "https" or not api.hostname or not re.fullmatch(
        r"https://[a-zA-Z0-9.\-]+(?::[0-9]+)?(?:/[a-zA-Z0-9_-]+)*", settings["api-server"]
    ):
        parser.error("RUSTDESK_API_URL must be an HTTPS URL")
    if not re.fullmatch(r"[A-Za-z0-9+/]{43}=", settings["key"]):
        parser.error("RUSTDESK_SERVER_KEY must contain the server's Ed25519 public key")
    if args.lite:
        settings.update({
            'verification-method': 'use-temporary-password',
            'temporary-password-length': '8',
            'approve-mode': 'both',
            'allow-only-conn-window-open': 'Y',
            'allow-hide-cm': 'N',
        })
    patch_text(root, settings, args.lite)
    write_icons(root, args.logo)
    print(f"Applied KK branding to {root}")


if __name__ == "__main__":
    main()
