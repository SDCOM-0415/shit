"""Stream numeric macOS samples to the hub's loopback socket via SSH."""

import fcntl
import os
import signal
import atexit
import pathlib
import json
import re
import subprocess
import sys
import time

import psutil


def gpu_usage():
    try:
        info = subprocess.check_output(
            ["ioreg", "-r", "-c", "IOAccelerator", "-l"], timeout=2
        )
        values = re.findall(rb'"Device Utilization %"\s*=\s*(\d+)', info)
        return max((int(v) for v in values if int(v) <= 100), default=None)
    except (OSError, subprocess.SubprocessError):
        return None


def counters():
    interfaces = psutil.net_io_counters(pernic=True)
    physical = [v for k, v in interfaces.items() if re.fullmatch(r"en\d+", k)]
    disk = psutil.disk_io_counters()
    return time.monotonic(), (
        sum(n.bytes_recv for n in physical),
        sum(n.bytes_sent for n in physical),
        disk.read_bytes if disk else None,
        disk.write_bytes if disk else None,
    )


def samples():
    psutil.cpu_percent(percpu=True)
    then, prev = counters()
    while True:
        time.sleep(2)
        now, curr = counters()
        rates = [
            round((x - y) / (now - then), 2)
            if x is not None and y is not None and x >= y
            else None
            for x, y in zip(curr, prev)
        ]
        then, prev = now, curr
        cores = psutil.cpu_percent(percpu=True)
        mem = psutil.virtual_memory()
        io = [round(v / 1048576, 2) if v is not None else None for v in rates[2:]]
        yield dict(
            cores=cores,
            cpu=round(sum(cores) / len(cores), 1),
            gpu=gpu_usage(),
            total=mem.total // 1048576,
            used=(mem.total - mem.available) // 1048576,
            vused=None,
            vtotal=None,
            rx=rates[0],
            tx=rates[1],
            disk={"Mac": [None, *io]},
            efree=None,
        )


def main():
    script = pathlib.Path(__file__).resolve()
    pidfile = script.with_suffix(".pid")
    if sys.argv[1:] == ["--stop"]:
        if not pidfile.exists():
            return
        pid = int(pidfile.read_text())
        if pid < 2:
            return
        cmd = subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True)
        if str(script) + " " in cmd.stdout:
            os.kill(pid, signal.SIGTERM)
        return
    handle = script.open()
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("Mac 采集已启动")
        return
    host = sys.argv[1] if len(sys.argv) > 1 else "winserver"
    if host.startswith("-"):
        raise SystemExit("Expected an SSH host alias")
    pidfile.write_text(str(os.getpid()))
    atexit.register(pidfile.unlink, missing_ok=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    print("Mac →", host, "· Control+C 停止", flush=True)
    while True:
        proc = subprocess.Popen(
            [
                "ssh",
                "-T",
                "-o",
                "BatchMode=yes",
                "-o",
                "ConnectTimeout=6",
                "-o",
                "ServerAliveInterval=8",
                "-o",
                "ServerAliveCountMax=2",
                "-W",
                "127.0.0.1:18766",
                host,
            ],
            stdin=subprocess.PIPE,
            bufsize=0,
        )
        try:
            for row in samples():
                proc.stdin.write((json.dumps(row) + "\n").encode())
        except BrokenPipeError:
            print("连接中断，5 秒后重试", flush=True)
        finally:
            proc.terminate()
            proc.wait()
        time.sleep(5)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
