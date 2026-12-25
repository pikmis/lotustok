<div align="center">

<img src="assets/lotustok_banner.png" width="820" alt="LotusTok">

**A customizable TikTok experience for Android**

[![Source](https://img.shields.io/badge/source-1.5.1-7965C1?style=flat-square)](CHANGELOG.md)
[![TikTok](https://img.shields.io/badge/TikTok-47.2.41-202027?style=flat-square)](#build-from-source)
[![Android](https://img.shields.io/badge/Android-arm64--v8a-387960?style=flat-square)](#build-from-source)
[![License](https://img.shields.io/badge/license-GPL--3.0--or--later-7965C1?style=flat-square)](#credits-and-license)

[Build](#build-from-source) · [Architecture](docs/architecture.md) · [Plugin API](docs/plugins.md) · [Release notes](CHANGELOG.md) · [Community](#community)

</div>

LotusTok patches a TikTok APK you supply. You can change the look of chats, simplify the feed, and install small Java plugins. Open **Settings and privacy → LotusTok** inside TikTok to get started. No root access is required.

Built on [MargyT](https://git.narez.xyz/narezany/MargyT). This independent project distributes patch sources. TikTok owns its app and trademarks.

## Inside LotusTok

| Area | What you can do |
| --- | --- |
| Appearance | Use your wallpaper palette on Android 12+, enable **Compact section list** in Theme to hide subtitles on the LotusTok settings home, tune navigation, and switch on Material 3 styling for TikTok settings. |
| Conversations | Organize chats into folders, show message timestamps, and customize bubbles independently of the settings theme. |
| Privacy | Control selected TikTok analytics, performance reports, and screenshot listeners. [See the limits](docs/architecture.md#data-and-trust). |
| Winter tree | Verify your account, complete tasks, play two mini-games, and hang an ornament. Zoom in and tap any decoration to see who placed it. Participation requires an open event on the server. |
| Plugins | Load an `.mtp` package or write your first one with the [Hello example](examples/hello). |

## Build from source

Use **Python 3.12**, **JDK 17**, and a universal **TikTok 47.2.41** APK for **arm64-v8a**. Split bundles are unsupported. The first build downloads Android tools and caches them locally.

```bash
git clone https://github.com/pikmis/lotustok.git
cd lotustok
python -m margyt path/to/tiktok.apk -o build/lotustok.apk
```

The signed output is `build/lotustok.apk`. The default signer uses a debug key. Use your own persistent signing key for builds you intend to update. Run `python -m margyt --help` for signing options.

> [!IMPORTANT]
> LotusTok uses TikTok’s package name, `com.zhiliaoapp.musically`. Android requires matching signatures for updates. Back up local drafts before uninstalling anything. Removing an app can erase its local data.

[Build troubleshooting](docs/architecture.md#build-notes) · [Source releases](https://github.com/pikmis/lotustok/releases) · [Contributing](CONTRIBUTING.md)

## Write a plugin

```bash
python -m margyt.plugin examples/hello
```

The example writes a line to the in-app diary at startup. Start with its [manifest](examples/hello/manifest.json), then explore [hooks and UI callbacks](docs/plugins.md).

**Only install plugins you trust.** Plugins share the host app’s process, permissions, and account session.

## Community

[Announcements](https://t.me/LotusTok) · [Discussion](https://t.me/lotustokforum) · [FAQ](https://t.me/lotustokfaq) · [Report a bug](https://github.com/pikmis/lotustok/issues)

| Accounts seen | Active in 7 days | First seen in 7 days | APK responses in available update logs |
| ---: | ---: | ---: | ---: |
| **906** | **303** | **155** | **73** |

Account snapshot taken on **22 December 2026**. The update logs cover a separate period, **1 November – 21 December 2026**. [Counting method and limitations](docs/usage.md).

## Credits and license

LotusTok builds on **narezany’s [MargyT](https://git.narez.xyz/narezany/MargyT)**. The original build command and Java namespace remain for compatibility. Thanks to [ReLotus](https://github.com/RabNedoCoder/ReLotus) for the Material themes, chat styling and telemetry changes adapted here, and @furamira for ghost mode ideas.

[GPL-3.0-or-later](LICENSE) with [additional terms under Section 7](ADDITIONAL-TERMS.md). Keep upstream attribution and support notices visible in derivative builds. Google’s Material icons under [icons](icons/) use Apache 2.0.
