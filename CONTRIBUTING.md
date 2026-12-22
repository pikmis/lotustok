# Contributing to LotusTok

Start with the [architecture guide](docs/architecture.md). If a change only needs the public plugin API, try the [Hello plugin](examples/hello) first. A plugin can be rebuilt independently of the full app.

## Reproduce an issue

Include the LotusTok version, TikTok base version, Android version, device model and shortest sequence of steps that triggers the issue. For a visual problem, include the theme and whether Monet is active. Check whether disabling optional plugins changes the result.

Remove account IDs, messages, faces, tokens, signing details and private server addresses from attachments. Avoid posting sensitive reports in public issues. Contact the maintainer privately through the [project community](https://t.me/lotustokforum) to arrange a private channel.

## Run checks

Use Python 3.12 and JDK 17. From the repository root, run this focused set for changes to the chat UI, settings, patcher or winter event.

```bash
python -m unittest discover -s tests -k material_port -k settings_row_hook -k dexcache -k chat_folders -k settings_safety -k winter
```

For the full suite, run `python -m unittest discover tests`. Some Android runtime tests compile Java sources against small stand-ins for platform classes. Report failing test names and compare them against the same command on the base commit. See the [release notes](CHANGELOG.md) for known limitations.

The tiny [fixture APK](tests/data/fixture.apk) comes from [test resources](tests/fixture). Use synthetic inputs in new tests. Keep proprietary APKs, disassembled code, server databases and signing keys outside commits.

## Send a change

1. Branch from the latest `main`. Keep one observable change per pull request.
2. Add a regression test for each fixed bug. For a bytecode hook, check the matching and unrelated cases and apply the rewrite twice.
3. If you change the UI, check light and dark themes and the disabled state on a device when available.
4. Explain the behavior, tests run and any checks still pending. Update the English docs and credit upstream work where applicable.
