#!/bin/bash
# Runs test.html in headless Chrome and reports each check (-v: also the plugin's debug log).
# A small local HTTP server serves the package directory and receives the page's result.
# Needs: python3, ffmpeg, google-chrome (or $CHROME), and reveal.js with reveal.js-plugins in
# $NODE_MODULES (default /usr/local/lib/node_modules, where BISOS's revealJs-sbom.pcs puts them).
set -e
cd "$(dirname "$0")"
CHROME="${CHROME:-google-chrome}"
NODE_MODULES="${NODE_MODULES:-/usr/local/lib/node_modules}"

[ -L node_modules ] || ln -s "$NODE_MODULES" node_modules
[ -f audio/spanA.mp3 ] || ./makeAudio.sh

exec python3 -I - "$CHROME" "$@" <<'EOF'
import http.server, json, os, subprocess, sys, tempfile, threading

chrome, verbose = sys.argv[1], "-v" in sys.argv[2:]
root = os.path.dirname(os.getcwd())          # the package directory: test/ and ../plugin.js
result = {}
done = threading.Event()

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=root, **k)
    def log_message(self, *a): pass
    def do_GET(self):
        # Byte ranges: without them Chrome cannot seek in a media file (currentTime falls back to 0).
        rng = self.headers.get("Range", "")
        path = self.translate_path(self.path)
        if not rng.startswith("bytes=") or not os.path.isfile(path):
            return super().do_GET()
        size = os.path.getsize(path)
        first, _, last = rng[6:].partition("-")
        first = int(first) if first else 0
        last = min(int(last), size - 1) if last else size - 1
        with open(path, "rb") as f:
            f.seek(first); data = f.read(last - first + 1)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes"); super().end_headers()
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        result.update(json.loads(body)); self.send_response(204); self.end_headers(); done.set()

server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/test/test.html"
profile = tempfile.mkdtemp(prefix="spanTest-")
proc = subprocess.Popen([chrome, "--headless=new", "--no-sandbox", "--disable-gpu",
                         "--autoplay-policy=no-user-gesture-required", f"--user-data-dir={profile}", url],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    finished = done.wait(90)
finally:
    proc.terminate()
    try: proc.wait(10)
    except subprocess.TimeoutExpired: proc.kill()
    subprocess.run(["rm", "-rf", profile])
    server.shutdown()

if not finished:
    print("no result within 90 s: the page did not finish"); sys.exit(2)
bad = [c for c in result["checks"] if not c["ok"]]
if verbose or bad:
    print("\n".join(result["logs"])); print()
for c in result["checks"]:
    print(("ok   " if c["ok"] else "FAIL ") + c["name"] + ("" if c["ok"] else f"\n       got: {c['got']}"))
print(f"\n{len(result['checks']) - len(bad)} ok, {len(bad)} failed")
sys.exit(1 if bad else 0)
EOF
