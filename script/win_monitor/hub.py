"""Multi-host dashboard. The Mac stream enters through SSH direct-tcpip."""

import argparse
import socket
import ctypes
import collections
import ipaddress
import json
import os
import socketserver
import threading
import time
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

import monitor as m

history = {k: collections.deque(maxlen=7200) for k in ("win", "winserver", "mac")}
history["win"] = m.history


last_view = float("-inf")


def direct_route(peer):
    if not peer:
        return True
    # MIB_IPFORWARDROW.dwForwardType is 3 for a directly connected route.
    row = (ctypes.c_uint32 * 14)()
    ip = lambda addr: int.from_bytes(socket.inet_aton(addr), "little")
    return (
        ctypes.windll.iphlpapi.GetBestRoute(ip(peer), ip(bind), ctypes.byref(row))
        == 0
        and row[5] == 3
        and row[3] == 0
        and bound()
    )


def bound():
    with socket.socket() as sock:
        try:
            sock.bind((bind, 0))
            return True
        except OSError:
            return False


def active():
    with m.lock:
        return time.monotonic() - last_view < 30 or any(
            history[h] and time.time() * 1000 - history[h][-1]["t"] < 12000
            for h in history if h != "winserver"
        )


class MacStream(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(20)
        try:
            while line := self.rfile.readline(16384):
                row = json.loads(line)
                if set(row["disk"]) != {"Mac"} or not all(
                    isinstance(x, (float, int)) for x in row["cores"]
                ):
                    return
                # Only numeric telemetry is accepted from the local SSH endpoint.
                fields = [
                    "gpu",
                    "cpu",
                    "total",
                    "used",
                    "vtotal",
                    "vused",
                    "rx",
                    "tx",
                    "efree",
                ]
                if not all(
                    x is None or type(x) in (int, float)
                    for x in [row[k] for k in fields] + row["disk"]["Mac"]
                ):
                    return
                row["t"] = int(time.time() * 1000)
                with m.lock:
                    history["mac"].append(row)
        except (OSError, ValueError, TypeError, KeyError):
            return


class Dashboard(m.Page):
    def do_GET(self):
        if (
            ipaddress.ip_address(self.client_address[0]) not in network
            or self.headers.get("Host") != m.address
        ):
            return self.send_error(403)
        global last_view
        last_view = time.monotonic()
        path = urlsplit(self.path)
        if path.path not in ("/data", "/history"):
            return super().do_GET()
        machine = parse_qs(path.query).get("host", ["win"])[0]
        if machine not in history:
            return self.send_error(404)
        with m.lock:
            now = int(time.time() * 1000)
            online = {
                k: bool(q and now - q[-1]["t"] < 12000) for k, q in history.items()
            }
            rows = list(history[machine])
        if path.path == "/data":
            rows = rows[-160:]
        body = json.dumps(
            dict(
                rows=rows,
                online=online,
                now=now,
                status="" if online[machine] else "离线 · 等待采样",
            )
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--allow", default="127.0.0.1/32")
    parser.add_argument("--ssh-config")
    parser.add_argument("--peer", type=str)
    parser.add_argument("--winpad", help="Direct LAN address of the optional WinPad host")
    args = parser.parse_args()
    network = ipaddress.IPv4Network(args.allow)
    bind = str(ipaddress.IPv4Address(args.bind))
    m.address = bind + ":18765"
    if args.ssh_config:
        m.command[1:1] = ["-F", args.ssh_config]
    if args.peer and ipaddress.IPv4Address(args.peer) not in network:
        parser.error("peer must be on the allowed LAN")
    if args.winpad:
        if ipaddress.IPv4Address(args.winpad) not in network:
            parser.error("winpad must be on the allowed LAN")
        history["winpad"] = collections.deque(maxlen=7200)
    while not bound():
        time.sleep(10)
    server = ThreadingHTTPServer((bind, 18765), Dashboard)
    receiver = socketserver.ThreadingTCPServer(("127.0.0.1", 18766), MacStream)
    receiver.daemon_threads = True
    (m.root / "monitor.pid").write_text(str(os.getpid()))
    saved = m.root / "transfer.json"
    if saved.exists():
        snapshot = json.loads(saved.read_text())
        if "rows" in snapshot:
            snapshot = {"win": snapshot["rows"]}
        for name, rows in snapshot.items():
            history[name].extend(rows)
        saved.unlink()
    if args.winpad:
        pad = m.command[:-2] + ["-o", "Hostname=" + args.winpad, "winpad", m.command[-1]]
        threading.Thread(target=m.collect,
                         args=(pad, history["winpad"], lambda: direct_route(args.winpad)),
                         daemon=True).start()
    for target, params in [
        (receiver.serve_forever, ()),
        (m.collect, (None, None, lambda: direct_route(args.peer))),
        (m.collect, (m.local_command, history["winserver"], active)),
    ]:
        threading.Thread(target=target, args=params, daemon=True).start()
    print("http://" + m.address + "/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        m.stop.set()
        receiver.shutdown()
        receiver.server_close()
        server.server_close()
        for proc in list(m.processes):
            if proc.poll() is None:
                proc.terminate()
