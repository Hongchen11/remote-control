# Contributing

Thanks for your interest. Issues and pull requests are welcome.

## Pull requests and required checks

`main` is protected. Send all changes as a pull request. Direct pushes to
`main` are blocked. A pull request can merge only after these required
checks pass:

- `Python tests`
- `Android build and unit tests`

Keep your branch up to date with `main` before you merge.

## Before you open a pull request

1. Keep the change focused. One topic per pull request.
2. Run the checks:

   ```bash
   cd agent && python -m pytest -q
   cd ../android && ./gradlew testDebugUnitTest assembleDebug
   ```

3. If you change the wire protocol, regenerate the test vectors and update
   [docs/PROTOCOL.md](docs/PROTOCOL.md):

   ```bash
   cd agent && python tools/gen_vectors.py
   ```

4. Update [CHANGELOG.md](CHANGELOG.md) under a new version heading.
5. Do not commit secrets, keystores, APKs, logs or personal IP addresses.
6. Maintainers: follow [docs/RELEASE.md](docs/RELEASE.md) for a version
   release.

## Code style

- Python: standard library where possible, type hints, small functions.
- Kotlin: plain Android framework, no new runtime dependencies without a good
  reason.
- Android UI: follow the [Android design guide](docs/ANDROID_DESIGN.md).
- Comments explain why, not what.

## Security

Do not report security problems in a public issue. See
[SECURITY.md](SECURITY.md).

For Python changes, please also run the linter from the repository root:

```bash
python -m pip install -r agent/requirements-dev.txt
python -m ruff check agent
```
