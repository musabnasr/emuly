#!/usr/bin/env python3
import json
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ADB = "/opt/android-sdk/platform-tools/adb"
SERIAL = "emulator-5554"
BOOT_SCRIPT = Path(__file__).with_name("cloud_phone_boot.sh")
BOOT_LOG = Path.home() / "cloud-phone" / "boot.log"
CAPTURE_LOCK = threading.Lock()
BOOT_LOCK = threading.Lock()
BOOT_PROCESS = None

HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>Musab Android Phone</title>
<style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#101114;color:#eee;font:14px system-ui;display:flex;min-height:100vh;align-items:center;justify-content:center}.wrap{display:grid;gap:10px;padding:12px;max-width:760px;width:100%}.bar{display:flex;gap:8px;flex-wrap:wrap;justify-content:center}button,input{font:inherit;border:1px solid #444;border-radius:8px;background:#202329;color:#fff;padding:9px 12px}button{cursor:pointer}input{flex:1;min-width:180px}.phone{margin:auto;position:relative;line-height:0;background:#000;border:1px solid #333;border-radius:14px;overflow:hidden;box-shadow:0 12px 40px #0008;touch-action:none}.phone img{display:block;max-height:calc(100vh - 130px);max-width:100%;width:auto;height:auto;user-select:none;-webkit-user-drag:none}.status{text-align:center;color:#aaa;line-height:1.4}
</style></head><body><main class="wrap">
<div class="bar"><button data-key="4">Back</button><button data-key="3">Home</button><button data-key="187">Recents</button><button data-key="26">Power</button><button id="rotate">Rotate</button></div>
<div class="phone"><img id="screen" src="/screen.png" alt="Android phone screen"></div>
<div class="bar"><input id="text" placeholder="Type text on the phone"><button id="send">Type</button></div>
<div class="status" id="status">Private GitHub Codespaces port · drag to swipe · click to tap</div>
</main><script>
const img=document.querySelector('#screen'), status=document.querySelector('#status');let down=null,busy=false;
function refresh(){if(!busy){img.src='/screen.png?t='+Date.now()}setTimeout(refresh,650)}
img.onload=()=>{busy=false;status.textContent='Connected · '+img.naturalWidth+'×'+img.naturalHeight};img.onerror=()=>{busy=false;status.textContent='Waiting for Android…'};
function point(e){const r=img.getBoundingClientRect();return {x:Math.round((e.clientX-r.left)*img.naturalWidth/r.width),y:Math.round((e.clientY-r.top)*img.naturalHeight/r.height)}}
async function action(body){busy=true;try{const r=await fetch('/action',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});if(!r.ok)throw Error(await r.text())}catch(e){status.textContent='Action failed: '+e.message}finally{busy=false;img.src='/screen.png?t='+Date.now()}}
img.addEventListener('pointerdown',e=>{e.preventDefault();img.setPointerCapture(e.pointerId);down={...point(e),t:Date.now()}});
img.addEventListener('pointerup',e=>{if(!down)return;const up=point(e),d=Math.hypot(up.x-down.x,up.y-down.y);if(d<12)action({type:'tap',x:up.x,y:up.y});else action({type:'swipe',x1:down.x,y1:down.y,x2:up.x,y2:up.y,ms:Math.max(120,Math.min(1200,Date.now()-down.t))});down=null});
document.querySelectorAll('[data-key]').forEach(b=>b.onclick=()=>action({type:'key',key:b.dataset.key}));
document.querySelector('#rotate').onclick=()=>action({type:'rotate'});
function send(){const el=document.querySelector('#text');if(el.value){action({type:'text',text:el.value});el.value=''}}document.querySelector('#send').onclick=send;document.querySelector('#text').onkeydown=e=>{if(e.key==='Enter')send()};refresh();
</script></body></html>'''

def adb(*args, timeout=15, binary=False):
    return subprocess.run([ADB, "-s", SERIAL, *map(str, args)], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=timeout, check=True,
                          text=not binary).stdout

def android_ready():
    try:
        return adb("shell", "getprop", "sys.boot_completed", timeout=5).strip() == "1"
    except Exception:
        return False

def start_android_if_needed():
    global BOOT_PROCESS
    if android_ready():
        return
    with BOOT_LOCK:
        if BOOT_PROCESS is not None and BOOT_PROCESS.poll() is None:
            return
        BOOT_LOG.parent.mkdir(parents=True, exist_ok=True)
        log = BOOT_LOG.open("ab")
        try:
            BOOT_PROCESS = subprocess.Popen(
                ["bash", str(BOOT_SCRIPT)],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        finally:
            log.close()

def monitor_android():
    while True:
        start_android_if_needed()
        time.sleep(15)

class Handler(BaseHTTPRequestHandler):
    server_version = "CloudPhone/1"
    def log_message(self, fmt, *args):
        print(f"{self.client_address[0]} {fmt % args}", flush=True)
    def headers_common(self, content_type, length):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data:; connect-src 'self'")
        self.end_headers()
    def do_GET(self):
        path=urlparse(self.path).path
        if path == "/":
            body=HTML.encode()
            self.headers_common("text/html; charset=utf-8",len(body)); self.wfile.write(body); return
        if path == "/screen.png":
            try:
                with CAPTURE_LOCK:
                    body=adb("exec-out","screencap","-p",timeout=20,binary=True)
                self.headers_common("image/png",len(body)); self.wfile.write(body)
            except Exception as e:
                body=f"Android unavailable: {type(e).__name__}".encode(); self.send_response(503); self.send_header("Content-Type","text/plain"); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
            return
        if path == "/health":
            ready=android_ready()
            if not ready: start_android_if_needed()
            body=json.dumps({"ready":ready}).encode(); self.headers_common("application/json",len(body)); self.wfile.write(body); return
        self.send_error(404)
    def do_POST(self):
        if urlparse(self.path).path != "/action": self.send_error(404); return
        try:
            size=int(self.headers.get("content-length","0"))
            if size<1 or size>8192: raise ValueError("invalid body")
            data=json.loads(self.rfile.read(size))
            kind=data.get("type")
            if kind=="tap": adb("shell","input","tap",int(data["x"]),int(data["y"]))
            elif kind=="swipe": adb("shell","input","swipe",int(data["x1"]),int(data["y1"]),int(data["x2"]),int(data["y2"]),int(data.get("ms",300)))
            elif kind=="key": adb("shell","input","keyevent",int(data["key"]))
            elif kind=="text":
                text=str(data.get("text",""))[:1000].replace(" ","%s")
                adb("shell","input","text",text)
            elif kind=="rotate":
                current=adb("shell","settings","get","system","user_rotation").strip()
                adb("shell","settings","put","system","accelerometer_rotation","0")
                adb("shell","settings","put","system","user_rotation",(int(current or 0)+1)%4)
            else: raise ValueError("unknown action")
            body=b'{"ok":true}'; self.headers_common("application/json",len(body)); self.wfile.write(body)
        except Exception as e:
            body=json.dumps({"ok":False,"error":str(e)[:200]}).encode(); self.send_response(400); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)

if __name__ == "__main__":
    print("Cloud phone UI listening on 0.0.0.0:6080", flush=True)
    threading.Thread(target=monitor_android, name="android-monitor", daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0",6080),Handler).serve_forever()
