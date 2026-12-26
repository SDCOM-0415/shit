import gzip
import base64, collections, json, pathlib, subprocess, threading, time, sys, webbrowser, queue
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

root = pathlib.Path(__file__).resolve().parent
address = "127.0.0.1:18765"
url = "http://" + address + "/"
# Compress the sampler to fit the Windows command line limit.
payload = base64.b64encode(gzip.compress((root / "sample.ps1").read_bytes())).decode()
script = f"""$m=[IO.MemoryStream]::new([Convert]::FromBase64String('{payload}'))
$z=[IO.Compression.GzipStream]::new($m,[IO.Compression.CompressionMode]::Decompress)
. ([scriptblock]::Create([IO.StreamReader]::new($z).ReadToEnd()))"""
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
if local:
    command = ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
               "-EncodedCommand", ps]
history = collections.deque(maxlen=7200)
status = "正在采集本机数据" if local else "正在连接 win"
stop = threading.Event()
lock = threading.Lock()
proc = None


def read_samples(stream, lines):
    # Windows select() only accepts sockets, not subprocess pipes.
    with stream:
        for line in stream:
            lines.put(line)
    lines.put(None)


def collect():
    global proc, status
    while not stop.is_set():
        try:
            proc = subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE
            )
            lines = queue.Queue()
            threading.Thread(target=read_samples, args=(proc.stdout, lines), daemon=True).start()
            while not stop.is_set():
                line = lines.get(timeout=20)
                if line is None:
                    raise EOFError("Sampler exited")
                row = json.loads(line)
                row["t"] = int(time.time() * 1000)
                with lock:
                    history.append(row)
                    status = ""
        except Exception as exc:
            if stop.is_set():
                break
            status = "正在重启本机采集" if local else "采集中断，正在重连 win"
            print(status, exc, flush=True)
        finally:
            if proc:
                try:
                    proc.wait(timeout=2)
                except (OSError, subprocess.TimeoutExpired):
                    proc.kill()
                    proc.wait()
        stop.wait(4)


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
        if proc and proc.poll() is None:
            proc.terminate()
        thread.join(3)
