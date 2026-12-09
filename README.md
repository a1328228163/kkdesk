# KK Remote

Builds KK-branded clients from the pinned RustDesk 1.5.5 sources. The workflow
produces Windows x64, macOS Intel, macOS Apple Silicon, and a universal Android APK.

The workflow's `edition` selector also supports `windows-standard` and
`windows-lite` for Windows-only builds. Lite accepts incoming support sessions
using the displayed one-time password or local approval. First launch creates
a current-user startup entry named **KK Remote Lite**. It can be disabled in
Windows **Settings → Apps → Startup**.

Set the Actions secrets `RUSTDESK_ID_SERVER`, `RUSTDESK_RELAY_SERVER`,
`RUSTDESK_API_URL`, and `RUSTDESK_SERVER_KEY`, then run **Build KK Remote clients**.
These four values will be embedded in the generated clients. Download the packages
and SHA-256 checksums from the workflow run.

The overlays in `client/brand.py` and `client/logo.png` apply to the [pinned RustDesk
source](https://github.com/rustdesk/rustdesk/tree/c8fcee54fa301850cbe22190e0c2dc38ba4f67bf),
which is distributed under the GNU Affero General Public License, version 3.
