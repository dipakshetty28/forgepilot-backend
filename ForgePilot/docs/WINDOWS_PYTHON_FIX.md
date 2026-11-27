# Windows Python 3.11 installation fix

The original ForgePilot installer required `py -3.12` even though the requirements support Python 3.11–3.13. This release checks for Python 3.12 first, then 3.11, then 3.13.

From a **Command Prompt** in the ForgePilot root:

```cmd
py --version
py -0p
scripts\install_windows.cmd
scripts\start_windows.cmd
```

Then visit http://127.0.0.1:8000.

If you have only Python 3.11 and installation reports a wheel/build error for a dependency, upgrade to the latest maintained Python 3.11 patch version or install Python 3.12 side-by-side, and run the installer again. This build has not been tested with your specific Windows configuration.

Manual alternative:

```cmd
py -3.11 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
scripts\start_windows.cmd
```

Do not paste API keys into chat or commit `.env` to source control.
