"""Generate two manual, background-only macOS launchers beside mac_agent.py."""
import pathlib
import plistlib

root = pathlib.Path(__file__).resolve().parent
for action, name in [("start", "启动Mac采集"), ("stop", "停止Mac采集")]:
    contents = root / (name + ".app") / "Contents"
    executable = contents / "MacOS" / "monitor"
    executable.parent.mkdir(parents=True, exist_ok=True)
    (contents / "Info.plist").write_bytes(plistlib.dumps(dict(
        CFBundleIdentifier="local.winmonitor." + action,
        CFBundleName=name,
        CFBundleExecutable="monitor",
        CFBundlePackageType="APPL",
        CFBundleVersion="1",
        LSUIElement=True,
    )))
    executable.write_text("""#!/bin/zsh
set -eu
cd "${0:A:h:h:h:h}"
umask 077
exec "$PWD/.venv/bin/python" "$PWD/mac_agent.py" """ +
        ("--stop" if action == "stop" else "winserver") +
        ' </dev/null >"mac-' + action + '.log" 2>&1\n')
    executable.chmod(0o755)
