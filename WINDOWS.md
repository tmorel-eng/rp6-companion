# Windows x64 launcher

Extract the entire project or offline ZIP to a short local path. Use a current 64-bit Windows 10 or 11 desktop with [tar.exe](https://learn.microsoft.com/en-us/windows/tar) and Windows PowerShell 5.1. No Python installation or administrator access is required.

**Double-click `Start_Windows.bat`.** In a source checkout, the first run asks before downloading the pinned CPython archive from Astral. Declining cancels the launch. The verified archive stays in `%LOCALAPPDATA%\RP6Companion`. Each launch verifies the archive, extracts a temporary private runtime and tests Tk. The launcher removes its temporary directory on normal exit. A forced shutdown can leave a temporary directory behind.

**The offline ZIP includes the original Python archive and its license notices.** Its launcher always uses the included archive. If it is missing or fails SHA-256 verification, extract a fresh trusted copy of the complete ZIP. The launcher never falls back to the Internet or another Python installation. No games, BIOS, keys, private reports, ADB or converters are bundled. Optional downloads inside the running app remain separate.

## Check or export

In the source ZIP, double-click **Create_Portable.bat** to run the portable export and keep its messages visible. To run individual checks, use these commands from the extracted folder in Command Prompt. Use a writable project folder for export.

- `Start_Windows.bat --self-test` tests Tk and creates temporary English and French demo reports. It checks HTML, JSON and CSV and returns zero on success. **In a source checkout, explicitly selecting this option authorizes an unattended download of the pinned runtime if absent.** The offline ZIP runs this test without a download.
- `Start_Windows.bat --portable` runs the same checks and builds `RP6-Companion-<version>-Offline-Windows-x64.zip` beside the launcher. It asks for consent if a source checkout needs its first download. It prints a SHA-256 checksum and refuses to replace an existing ZIP. Move the old ZIP first. Extract the new ZIP and repeat the self-test in the enclosed `RP6-Companion` folder before sharing it.

The self-test uses example data. It does not test an Android device, game, or emulator. Keep the console window open until the GUI closes. If organizational policy prevents PowerShell execution, use an approved installation of Python with Tk or contact your administrator.

## Runtime provenance

The [Astral uv manifest](https://github.com/astral-sh/uv/blob/26bb5c78b06c26b55bf29f766eeb5ab703ad0f1d/crates/uv-python-managed/download-metadata.json#L82515-L82516) identifies the [official Astral standalone CPython 3.12.16 Windows x64 build](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215). The [upstream Windows tests](https://github.com/astral-sh/python-build-standalone/blob/20261215/pythonbuild/disttests/__init__.py#L396-L422) check Tcl/Tk packaging. The offline exporter keeps the original compressed archive intact.

The archive SHA-256 is `51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da`. This checks the Python archive only. Verify the entire ZIP against a checksum from the trusted distributor before opening it.
