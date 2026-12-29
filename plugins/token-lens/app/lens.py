"""Token Lens local plugin. The HTTP interface listens on loopback only."""
import argparse
import hashlib
import http.client
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import fingerprint as fp
from usage import HOME, Usage

ROOT = Path(__file__).resolve().parent
def build_identity():
    digest = hashlib.sha256((str(ROOT)+"|"+str(HOME)).encode())
    for name in ("lens.py","fingerprint.py","usage.py","index.html","style.css","panel.js","finger.js"):
        digest.update((ROOT/name).read_bytes())
    return digest.hexdigest()[:18]


INSTANCE = build_identity()
ENDPOINT = Path(tempfile.gettempdir())/("TokenLens-"+INSTANCE+".json")
STATIC = {"/":("index.html","text/html"), "/style.css":("style.css","text/css"),
          "/panel.js":("panel.js","text/javascript"),"/finger.js":("finger.js","text/javascript"),
          "/logo.svg":("../assets/logo.svg","image/svg+xml")}


class Panel(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self, port=0):
        super().__init__(("127.0.0.1", port), Handler)
        self.secret = secrets.token_urlsafe(32)
        self.address = f"127.0.0.1:{self.server_port}"
        self.origin = "http://"+self.address
        self.last = time.monotonic()
        self.usage = Usage()
        self.score_lock = threading.Lock()
        self.sampler = fp.Sampler(self.score_lock)


class Handler(BaseHTTPRequestHandler):
    server_version = "TokenLens"
    sys_version = ""
    timeout = 12

    def log_message(self, *args):
        pass

    def reply(self, status, data, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Cross-Origin-Resource-Policy","same-origin")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; "
                         "style-src 'self' 'unsafe-inline'; img-src 'self'; connect-src 'self'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def authorized(self):
        if self.headers.get("Host") != self.server.address:
            return False
        origin = self.headers.get("Origin")
        if (origin is not None or self.command == "POST") and origin != self.server.origin:
            return False
        if self.path.startswith("/api/") or self.command=="POST":
            supplied = self.headers.get("X-Token-Lens","")
            return supplied.isascii() and secrets.compare_digest(supplied, self.server.secret)
        return True

    def dispatch(self):
        s = self.server
        if not self.authorized():
            return self.reply(403, {"error":"访问校验失败，请从插件重新打开。"})
        path = self.path
        s.last = time.monotonic()
        if self.command=="GET":
            if path in STATIC:
                filename, mime = STATIC[path]
                content = (ROOT/filename).read_bytes()
                if path=="/":
                    content = content.replace(b"__NONCE__",s.secret.encode())
                return self.reply(200, content, mime)
            if path=="/ping":
                return self.reply(200, {"instance":INSTANCE})
            if path=="/api/usage":
                return self.reply(200, s.usage.snapshot())
            if path=="/api/setup":
                return self.reply(200, dict(built=fp.META["built_at"], known=sorted(fp.KNOWN),
                    models=fp.models(), cli=bool(fp.find_cli()), challenges=fp.challenges()))
            if path=="/api/history":
                return self.reply(200, fp.history())
            if path=="/api/job":
                return self.reply(200, s.sampler.status())
        else:
            if self.headers.get_content_type()!="application/json" or self.headers.get("Transfer-Encoding"):
                return self.reply(415, {"error":"需要 JSON 数据。"})
            try:
                size = int(self.headers.get("Content-Length", "-1"))
                if not 0 < size <= 250000:
                    raise ValueError()
                obj = json.loads(self.rfile.read(size))
                if not isinstance(obj, dict):
                    raise ValueError()
            except (ValueError, RecursionError):
                return self.reply(400, {"error":"格式有误或内容过长。"})
            if path=="/api/challenges":
                return self.reply(200, fp.challenges())
            if path=="/api/score":
                with s.score_lock:
                    report = fp.score(obj.get("outputs"), obj.get("expected",""))
                return self.reply(200, report)
            if path=="/api/start":
                return self.reply(202, s.sampler.start(obj))
            if path=="/api/cancel":
                s.sampler.cancel()
                return self.reply(200, s.sampler.status())
            if path=="/api/clear" and obj.get("confirm") is True:
                with s.score_lock:
                    fp.clear_history()
                    s.sampler.discard_completed()
                return self.reply(200, {"ok":True})
        return self.reply(404, {"error":"未知页面。"})

    def do_GET(self):
        try:
            self.dispatch()
        except fp.FriendlyError as exc:
            self.reply(400, {"error":str(exc)})
        except (ConnectionError, TimeoutError):
            pass
        except Exception:
            self.reply(500, {"error":"本机处理失败，请检查依赖或重新启动。"})
    do_POST = do_GET


def endpoint():
    try:
        port = json.loads(ENDPOINT.read_bytes())["port"]
        if type(port) is not int or not 1024 <= port <= 65535:
            return None
        client = http.client.HTTPConnection("127.0.0.1", port, timeout=0.7)
        try:
            client.request("GET","/ping")
            if json.loads(client.getresponse().read(1024))["instance"]==INSTANCE:
                return port
        finally:
            client.close()
    except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException):
        return None
    return None


def serve(publish=False, port=0):
    with Panel(port) as server:
        port = server.server_port
        if publish:
            staging = ENDPOINT.with_suffix(f".{os.getpid()}.tmp")
            staging.write_text(json.dumps({"port":port}),encoding="utf-8")
            os.replace(staging, ENDPOINT)
        if sys.stdout is not None:
            print(server.origin+"/",flush=True)
        server.timeout=1
        try:
            while time.monotonic()-server.last<300 or server.sampler.status()["phase"]=="running":
                server.handle_request()
        finally:
            server.sampler.cancel()
            if publish:
                try:
                    if json.loads(ENDPOINT.read_bytes()).get("port")==port:
                        ENDPOINT.unlink()
                except (ValueError, OSError):
                    pass


def launch(tab, link_only=False):
    port = endpoint()
    if not port:
        opts = (dict(creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP)
                if os.name=="nt" else dict(start_new_session=True))
        child = subprocess.Popen([sys.executable,"-B",str(ROOT/"lens.py"),"serve","--publish"],
            cwd=tempfile.gettempdir(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **opts)
        for _ in range(80):
            time.sleep(0.1)
            port = endpoint()
            if port or child.poll() is not None:
                break
    if not port:
        raise SystemExit("Token Lens could not start. Run lens.py serve to diagnose.")
    url = f"http://127.0.0.1:{port}/#{tab}"
    print(url, flush=True)
    if not link_only:
        webbrowser.open(url)


def main():
    cli = argparse.ArgumentParser(description="Token Lens · Codex usage and Dubias")
    commands = cli.add_subparsers(dest="action")
    ui = commands.add_parser("open")
    ui.add_argument("--tab",choices=["usage","fingerprint"],default="usage")
    ui.add_argument("--link-only",action="store_true")
    server = commands.add_parser("serve")
    server.add_argument("--publish",action="store_true")
    server.add_argument("--port",type=int,default=0)
    stats = commands.add_parser("stats")
    stats.add_argument("--days",type=int,default=1)
    commands.add_parser("history")
    commands.add_parser("doctor")
    args=cli.parse_args()
    if args.action=="stats":
        if not 1<=args.days<=366:
            cli.error("days must be in 1..366")
        print(json.dumps(Usage().summary(args.days)))
    elif args.action=="history":
        print(json.dumps(fp.history(10)))
    elif args.action=="doctor":
        import usage
        print(json.dumps(dict(bank=fp.engine()[1].built_at, references=len(fp.KNOWN),
            codex_cli=bool(fp.find_cli()), compressed_logs=bool(usage.zstandard),
            ui_files=all((ROOT/name).exists() for name,_ in STATIC.values()))))
    elif args.action=="serve":
        serve(args.publish,args.port)
    else:
        launch(getattr(args,"tab","usage"),getattr(args,"link_only",False))


if __name__=="__main__":
    main()
