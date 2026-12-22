# LotusTok changes

## 1.5.1 · Source preview

This snapshot targets **TikTok 47.2.41** on Android arm64. Build it with your own compatible APK using the [build guide](README.md#build-from-source).

### Appearance and privacy

- Pick up the system wallpaper palette with Monet on Android 12 and newer.
- Style TikTok’s settings rows, icons, cards and sheets with Material 3.
- Customize chat bubbles independently of the settings theme.
- Control selected TikTok analytics, performance reports and screen capture listeners. [Scope and limitations](docs/architecture.md#data-and-trust).

### Community

- Explore a shared winter tree with pinch zoom, panning and ornament profiles.
- Earn ornaments through daily tasks, a matching game and a present-catching game. The server checks participation, validates rounds and awards milestone badges.
- Add winter badge artwork and in-app announcements. The server operator controls when the event closes.

### Maintenance

- Update navigation spacing and the Windows build helper. Retire the old calculator and home-screen widget.
- Add regression tests for chat and settings hooks, event rewards, concurrent placement, replay protection and event closure.
- Adapt Material styling and telemetry hooks from [ReLotus](https://github.com/RabNedoCoder/ReLotus) to the supported TikTok base.

### Known limitations

The APK built and installed on a TECNO LI6. Visual behavior across Android versions still needs device testing. All 233 tests passed from a clean source archive on Windows with Python 3.12 and JDK 17. The Java runtime tests use stand-ins for Android components. See [test instructions](CONTRIBUTING.md#run-checks).

## Earlier source snapshots

| Version | Date | Highlights |
| --- | --- | --- |
| [1.4.0](https://github.com/pikmis/lotustok/commit/dbce7ff) | 19 Nov 2026 | Ghost mode, inbox styling and profile frames |
| [1.3.0](https://github.com/pikmis/lotustok/commit/f645c8c) | 6 Nov 2026 | Supporter badges, private-message assistant and server-hosted badge artwork |
| [1.2.0](https://github.com/pikmis/lotustok/commit/845a7e5) | 4 Nov 2026 | Multi-photo actions, settings preview and memory improvements |

These links point to historical commits. The 1.5.1 notes summarize changes since the last published source snapshot.
