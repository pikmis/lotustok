# How LotusTok works

The Python build runs on a computer. The injected Java code runs on Android. The optional community services run on a separate server.

```mermaid
flowchart LR
    A[Local TikTok APK] --> B[Python patcher]
    J[LotusTok Java sources] --> D[Compiled DEX]
    B --> P[Repack and sign]
    D --> P
    P --> R[Android app]
    R --> U[Settings and chat hooks]
    R --> L[Plugin loader]
    R --> S[Community services]
```

## Follow a patch

1. [The build driver](../margyt/build.py) opens the APK, reads the manifest and identifies its Android API level and DEX format. [AXML](../margyt/axml.py) and [ARSC](../margyt/arsc.py) handle binary XML and resources.
2. [DEX rules](../margyt/dexpatch.py) locate target classes and methods. For example, `rewrite_compose_settings_m3` inserts calls that choose corner sizes, colors and icon treatments in TikTok’s settings rows.
3. [TikTokSettingsM3](../inject/java/cat/narezany/margyt/TikTokSettingsM3.java) reads preferences at runtime. [Monet](../inject/java/cat/narezany/margyt/Monet.java) reads Android palette resources. [ChatM3](../inject/java/cat/narezany/margyt/ChatM3.java) handles message backgrounds independently.
4. The build adds the compiled mod DEX, rewrites the archive with [apkzip](../margyt/apkzip.py), and signs the output. Required hook checks catch missing targets. Optional hooks still need device testing.

When updating TikTok, compare the hook counts with the previous build. Obfuscated names and Compose layouts can change between versions. [Material hook fixtures](../tests/test_material_port.py) show how to test a rewrite twice without duplicating it.

## Community services

[WinterEvent](../inject/java/cat/narezany/margyt/WinterEvent.java) talks to the [account service](../lotustokserver/badges.py). The server verifies participation and delegates task progress, game rounds, ornament placement and milestone rewards to [winter.py](../lotustokserver/winter.py). The client renders the tree and handles gestures. [Server tests](../tests/test_winter_server.py) exercise concurrent placement, replay protection, expiration and event closure.

## Data and trust

- [Telemetry](../inject/java/cat/narezany/margyt/Telemetry.java) gates selected TikTok logging, performance and screen capture callbacks. Other network requests continue. This switch cannot guarantee anonymity.
- LotusTok’s own account check-ins include an account ID and app version. The server tracks first and last contact. The shared tree can display the contributor’s nickname and avatar to other participants.
- [Plugins](plugins.md) run inside the host process. Inspect both the source and the origin of a package before loading it.

## Build notes

Use a short writable workspace on Windows if a generated class path is too long. For example, pass `--work C:\\lt-work` on a dedicated scratch directory. Keep personal files out of that directory.

[The DEX cache](../margyt/dexcache.py) keeps disassembly and rewrite results between builds. Set `MARGYT_WORKERS=1` on a memory-constrained machine or `MARGYT_NO_CACHE=1` to diagnose stale output. Run the [test commands](../CONTRIBUTING.md) before changing the target APK.
