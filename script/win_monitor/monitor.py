import gzip
import base64
import collections
import json
import pathlib
import subprocess
import threading
import time
import sys
import webbrowser
import queue
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

root = pathlib.Path(__file__).resolve().parent
address = "127.0.0.1:18765"
url = "http://" + address + "/"
# Compress the sampler to fit the Windows command line limit.
_sampler = "\n".join(
    line.strip()
    for line in (root / "sample.ps1").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.strip().startswith("#")
).encode("utf-8")
payload = base64.b64encode(gzip.compress(_sampler, compresslevel=9)).decode()
script = f". ([scriptblock]::Create([IO.StreamReader]::new([IO.Compression.GzipStream]::new([IO.MemoryStream]::new([Convert]::FromBase64String('{payload}')),[IO.Compression.CompressionMode]0)).ReadToEnd()))"
ps = base64.b64encode(script.encode("utf-16le")).decode()
command = [
    "ssh",
    "-T",
    "-o",
    "BatchMode=yes",
    "-o",
    "ConnectTimeout=6",
    "-o",
    "ServerAliveInterval=10",
    "win",
    "powershell.exe -NoLogo -NoProfile -NonInteractive -EncodedCommand " + ps,
]
local = "--local" in sys.argv
local_command = [
    "powershell.exe",
    "-NoLogo",
    "-NoProfile",
    "-NonInteractive",
    "-EncodedCommand",
    ps,
]
if local:
    command = local_command
history = collections.deque(maxlen=7200)
status = "正在采集本机数据" if local else "正在连接 win"
stop = threading.Event()
lock = threading.Lock()
processes = set()


def read_samples(stream, lines):
    # Windows select() only accepts sockets, not subprocess pipes.
    with stream:
        for line in stream:
            lines.put(line)
    lines.put(None)


def collect(cmd=None, samples=None, ready=None):
    global status
    if samples is None:
        samples = history
    delay = 5
    while not stop.is_set():
        if ready and not ready():
            stop.wait(10)
            delay = 5
            continue
        proc = None
        try:
            proc = subprocess.Popen(
                cmd or command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            processes.add(proc)
            lines = queue.Queue()
            threading.Thread(
                target=read_samples, args=(proc.stdout, lines), daemon=True
            ).start()
            timeout = 60
            while not stop.is_set():
                line = lines.get(timeout=timeout)
                timeout = 20
                if line is None:
                    raise EOFError("Sampler exited")
                if ready and not ready():
                    proc.terminate()
                    break
                delay = 5
                row = json.loads(line)
                row["t"] = int(time.time() * 1000)
                with lock:
                    samples.append(row)
                    status = ""
        except Exception as exc:
            if stop.is_set():
                break
            status = "正在重启本机采集" if local else "采集中断，正在重连 win"
            print(
                "local" if cmd is local_command else "win",
                "retry",
                repr(exc),
                flush=True,
            )
        finally:
            if proc:
                processes.discard(proc)
                try:
                    proc.wait(timeout=2)
                except (OSError, subprocess.TimeoutExpired):
                    proc.kill()
                    proc.wait()
        stop.wait(delay)
        delay = min(300, delay * 2)


class Page(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Host") != address:
            return self.send_error(403)
        if self.path == "/":
            data = (root / "index.html").read_bytes()
            mime = "text/html"
        elif self.path in ("/data", "/history"):
            with lock:
                rows = list(history)
                state = status
            if self.path == "/data":
                rows = rows[-160:]
            data = json.dumps(dict(rows=rows, status=state)).encode()
            mime = "application/json"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 18765), Page)
    thread = threading.Thread(target=collect, daemon=True)
    thread.start()
    print(url, "  按 Control+C 停止监控", flush=True)
    if "--open" in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
        for proc in list(processes):
            if proc.poll() is None:
                proc.terminate()
        thread.join(3)
