# Windows gaming performance monitor

To monitor the Windows PC itself, install Python 3.9 or later, keep the entire `script/win_monitor/` folder together and double-click `start.bat`. No SSH setup is required. Use `start.bat --no-open` to skip opening the browser. Press **Ctrl+C** to stop. Nothing runs at login.

Watch a Windows PC from a Mac or Linux browser over SSH. The tool starts manually and installs no Windows service.

## Start monitoring

Use Python 3.9+ and OpenSSH on the monitoring computer. The Windows host needs an SSH server, Windows PowerShell 5.1 and access to performance counters. Configure the SSH alias `win`, verify its host key and set up key authentication. Keep all files in `script/win_monitor/` together.

From the repository root, check that the first command prints the remote account without prompting, then start the dashboard.

```sh
ssh -o BatchMode=yes win whoami
python3 script/win_monitor/monitor.py --open
```

On macOS you can also double-click `启动监控.command`. Without `--open`, visit the [local dashboard](http://127.0.0.1:18765/) on the monitoring computer. It listens only on loopback.

## Read and export results

Select a 1, 3 or 5 minute window. Samples arrive roughly every two seconds and may miss brief stalls. FPS and temperature are not collected.

- CPU shows individual logical processors and their mean. GPU shows the busiest engine after adding usage across processes per engine. Sampling intervals can differ from Task Manager.
- Memory reflects OS-visible RAM. The sampler selects the adapter using the most dedicated memory and reads VRAM capacity from the Radeon registry entry. Check the selection on multi-GPU systems.
- Network rates combine active physical adapters, including LAN traffic. Disk activity and throughput cover C, E and D, using the first matching letter on each physical disk.

A dash indicates unavailable data. Check counter permissions, GPU drivers and network connectivity. If startup fails, repeat the SSH check and verify that port 18765 is free.

Click **导出 CSV** before stopping to save up to 7,200 samples with UTC timestamps and network rates in bytes per second. Closing the page leaves sampling active. Press **Control+C** in the terminal to stop and discard in-memory history.

## Three-device dashboard

Run commands from `script/win_monitor`. On Windows Server, configure the SSH alias `win` for key access to the gaming PC. Run `python hub.py` for loopback access or adapt `python hub.py --bind 192.168.1.20 --allow 192.168.1.0/24` to a trusted LAN. Use `--ssh-config ssh_config` for a separate SSH configuration. HTTP on port 18765 is unencrypted and unauthenticated. Never expose it to the internet.

On macOS, configure the SSH alias `winserver` with key login and forwarding to the server's loopback port 18766. Run the following commands.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mac.txt
./mac.command
```

Select Win, WinServer or Mac to view and export that host's latest 7,200 samples. Export before stopping the hub. After 12 seconds without samples the device appears offline. Mac reports aggregate en interfaces and disk throughput. Unsupported GPU or memory readings appear as dashes. Control+C stops the Mac stream independently.

For a background session, run `python3 build_mac_apps.py` once. Double-click 启动Mac采集.app to start or 停止Mac采集.app to stop. Keep both beside the agent. No login items are created.
