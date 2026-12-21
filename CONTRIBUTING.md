# Contributing

Use a feature branch and describe the behavior change and how you tested it.
Keep German and English Linux UI strings in sync. Use synthetic profiles and documentation
addresses in tests and screenshots. Follow [SECURITY.md](SECURITY.md) for private reports.

- Linux with Docker: `ci/dev.sh sh -c 'ruff check . && pytest -q && packaging/build-deb.sh'`
- Windows x64 with .NET Framework 4.8 and Inno Setup 6: `./windows/build.ps1` in PowerShell.
- From the repository root: `python3 ci/privacy.py` checks tracked paths and address literals.

Run the installation checks only inside disposable test systems.
Contributions are distributed under the project's [MIT license](LICENSE).
