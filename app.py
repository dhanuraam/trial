#!/usr/bin/env python3
"""
Single-file prototype: lightweight browser car simulator with precise start locations.

Run:
    python app.py
Then open:
    http://127.0.0.1:8000

Notes:
- No build step and no Python dependencies.
- The simulator itself is procedural and data-light: no map tiles are downloaded.
- Google Maps / Street View are opened only when the user requests them, avoiding
  heavy background data usage and API-key requirements for this prototype.
"""
from __future__ import annotations

import gzip
import hashlib
import html
import http.server
import json
import os
import socketserver
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from http import HTTPStatus
from typing import Any

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))
GEOCODE_CACHE: dict[str, dict[str, Any]] = {}

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#08111f">
<title>Precision Drive Prototype</title>
<style>
:root{color-scheme:dark;--bg:#08111f;--panel:#0e1c31d9;--ink:#eaf2ff;--muted:#9eb1cf;--hot:#59d5ff;--good:#8dffb2;--warn:#ffd166;--bad:#ff7d7d;--road:#202b3f;--edge:#43536f;--grass:#0e271e;--lane:#e6f0ff}*{box-sizing:border-box}html,body{height:100%;margin:0;overflow:hidden;background:radial-gradient(circle at 30% 20%,#11284d 0,#08111f 45%,#03070d 100%);font:14px/1.35 system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif;color:var(--ink)}button,input{font:inherit}#sim{position:fixed;inset:0;width:100vw;height:100vh;display:block;background:#0b1d16;touch-action:none}.hud{position:fixed;inset:12px auto auto 12px;width:min(390px,calc(100vw - 24px));background:var(--panel);border:1px solid #24405f;border-radius:18px;box-shadow:0 18px 70px #0009;backdrop-filter:blur(12px);padding:14px}.hud h1{font-size:18px;margin:0 0 8px;letter-spacing:.2px}.muted{color:var(--muted)}.grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}.wide{grid-column:1/-1}.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.field{width:100%;padding:11px 12px;border-radius:12px;border:1px solid #2f4f72;background:#071323;color:var(--ink);outline:0}.field:focus{border-color:var(--hot);box-shadow:0 0 0 3px #59d5ff22}.btn{cursor:pointer;border:0;border-radius:12px;padding:10px 12px;color:#06111d;background:linear-gradient(135deg,#78e2ff,#8dffb2);font-weight:800}.btn.secondary{background:#162844;color:var(--ink);border:1px solid #2d4b6e}.btn.warn{background:#302914;color:var(--warn);border:1px solid #665323}.btn:disabled{opacity:.55;cursor:not-allowed}.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:10px 0}.metric{background:#081526;border:1px solid #203a58;border-radius:12px;padding:8px}.metric b{display:block;font-size:18px}.pill{display:inline-flex;gap:6px;align-items:center;padding:5px 8px;border:1px solid #2d4b6e;border-radius:999px;color:var(--muted);background:#09182a}.ok{color:var(--good)}.warnText{color:var(--warn)}#mini{position:fixed;right:12px;top:12px;width:180px;height:180px;border-radius:18px;border:1px solid #24405f;background:#081526dd;box-shadow:0 12px 44px #0008}#driveHelp{position:fixed;left:50%;bottom:12px;transform:translateX(-50%);display:flex;gap:8px;flex-wrap:wrap;justify-content:center;max-width:min(760px,calc(100vw - 24px))}.key{padding:8px 10px;border-radius:10px;background:#0e1c31d9;border:1px solid #24405f;color:var(--muted)}#toast{position:fixed;right:12px;bottom:12px;max-width:min(430px,calc(100vw - 24px));padding:12px 14px;border-radius:14px;background:#0e1c31e8;border:1px solid #365b81;box-shadow:0 16px 50px #0008;color:var(--ink);opacity:0;transform:translateY(8px);transition:.18s}.show{opacity:1!important;transform:none!important}.hidden{display:none}.tiny{font-size:12px}.links a{color:var(--hot);text-decoration:none}.links a:hover{text-decoration:underline}@media(max-width:720px){.hud{inset:8px 8px auto;width:auto;padding:12px}#mini{width:120px;height:120px;top:auto;bottom:92px}.metrics{grid-template-columns:repeat(3,1fr)}.hideSmall{display:none}}@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style>
</head>
<body>
<canvas id="sim" aria-label="Driving simulator canvas"></canvas><canvas id="mini" width="180" height="180" aria-label="Mini map"></canvas>
<section class="hud" id="panel">
  <h1>Precision Drive <span class="muted">single-file prototype</span></h1>
  <div id="setup">
    <p class="muted">Start with GPS, coordinates, or a place name. The road network is generated locally to save data; Google Maps and Street View are opened only on demand.</p>
    <div class="grid">
      <input id="where" class="field wide" autocomplete="street-address" placeholder="Start: city, address, or lat,lng (e.g. 37.7749,-122.4194)">
      <button id="gps" class="btn secondary" title="Use browser geolocation">Use GPS</button>
      <button id="start" class="btn">Start drive</button>
    </div>
    <p class="tiny muted">For best precision, allow GPS in your browser. Place search uses a tiny server-side geocode request and caches results for the session.</p>
  </div>
  <div id="drive" class="hidden">
    <div class="row"><span class="pill">📍 <span id="locName">local route</span></span><span class="pill">Seed <span id="seedOut"></span></span></div>
    <div class="metrics"><div class="metric"><span class="muted">Speed</span><b><span id="speed">0</span> km/h</b></div><div class="metric"><span class="muted">Heading</span><b id="heading">N</b></div><div class="metric"><span class="muted">Precision</span><b id="precision" class="ok">—</b></div></div>
    <div class="row links"><button class="btn secondary" id="reset">Reset</button><button class="btn secondary" id="togglePanel">Compact HUD</button><button class="btn warn" id="openMap">Google Maps</button><button class="btn warn" id="openStreet">Street View</button><button class="btn warn" id="openEarth">Google Earth</button></div>
    <p class="tiny muted hideSmall">Drive with WASD / arrow keys. Space brakes. Generated roads are deterministic from the start location and avoid continuous tile downloads.</p>
  </div>
</section>
<div id="driveHelp"><span class="key">↑/W accelerate</span><span class="key">↓/S brake</span><span class="key">←/A steer</span><span class="key">→/D steer</span><span class="key">Space handbrake</span></div>
<div id="toast" role="status" aria-live="polite"></div>
<script>
(()=>{"use strict";const $=id=>document.getElementById(id),canvas=$('sim'),ctx=canvas.getContext('2d',{alpha:false,desynchronized:true}),mini=$('mini').getContext('2d',{alpha:false});let W=0,H=0,DPR=1,last=performance.now(),compact=false;const keys=Object.create(null),toast=$('toast');const state={started:false,lat:0,lng:0,label:'',accuracy:null,seed:1,car:{x:0,y:0,a:0,v:0},roads:[],buildings:[],trees:[]};function msg(t){toast.textContent=t;toast.classList.add('show');clearTimeout(msg.t);msg.t=setTimeout(()=>toast.classList.remove('show'),3600)}function resize(){DPR=Math.min(devicePixelRatio||1,2);W=innerWidth;H=innerHeight;canvas.width=W*DPR;canvas.height=H*DPR;canvas.style.width=W+'px';canvas.style.height=H+'px';ctx.setTransform(DPR,0,0,DPR,0,0)}addEventListener('resize',resize,{passive:true});resize();function hash(s){let h=2166136261>>>0;for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}return h>>>0}function rng(seed){let s=seed>>>0;return()=>{s=(s+0x6D2B79F5)|0;let t=Math.imul(s^s>>>15,1|s);t^=t+Math.imul(t^t>>>7,61|t);return((t^t>>>14)>>>0)/4294967296}}function parseCoords(s){const m=s.trim().match(/^\s*(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)\s*$/);if(!m)return null;const lat=+m[1],lng=+m[2];return Math.abs(lat)<=90&&Math.abs(lng)<=180?{lat,lng,label:`${lat.toFixed(6)}, ${lng.toFixed(6)}`,accuracy:null}:null}async function geocode(q){const c=parseCoords(q);if(c)return c;const res=await fetch('/api/geocode?q='+encodeURIComponent(q),{cache:'force-cache'});if(!res.ok)throw Error('geocode failed');return await res.json()}function road(a,b,w=34){state.roads.push({a,b,w})}function gen(){state.roads=[];state.buildings=[];state.trees=[];const r=rng(state.seed),main=7+Math.floor(r()*4),spacing=150+r()*80,ang=(r()*Math.PI)-Math.PI/2;for(let i=-main;i<=main;i++){let off=i*spacing;let p1={x:-2400*Math.cos(ang)-off*Math.sin(ang),y:-2400*Math.sin(ang)+off*Math.cos(ang)},p2={x:2400*Math.cos(ang)-off*Math.sin(ang),y:2400*Math.sin(ang)+off*Math.cos(ang)};road(p1,p2,38+(i%3===0?10:0));if(i%2===0){let ca=ang+Math.PI/2+(r()-.5)*.18;road({x:-2300*Math.cos(ca)+off*Math.cos(ang),y:-2300*Math.sin(ca)+off*Math.sin(ang)},{x:2300*Math.cos(ca)+off*Math.cos(ang),y:2300*Math.sin(ca)+off*Math.sin(ang)},30)}}for(let i=0;i<18;i++){let a=r()*Math.PI*2,rad=300+r()*1700,cx=Math.cos(a)*rad,cy=Math.sin(a)*rad,sides=5+Math.floor(r()*5),prev=null,first=null;for(let j=0;j<sides;j++){let aa=a+j/sides*Math.PI*2+r()*.2,rr=90+r()*190,p={x:cx+Math.cos(aa)*rr,y:cy+Math.sin(aa)*rr};if(prev)road(prev,p,24);else first=p;prev=p}road(prev,first,24)}for(let i=0;i<430;i++){const x=(r()-.5)*4600,y=(r()-.5)*4600,near=nearestRoad(x,y).d;if(near>42&&near<175&&r()>.28)state.buildings.push({x,y,w:22+r()*70,h:22+r()*90,a:r()*Math.PI,c:`hsl(${205+r()*55} 32% ${18+r()*16}%)`});else if(near>80)state.trees.push({x,y,s:5+r()*13})}}function nearestRoad(x,y){let best={d:1e9,t:0,road:null,px:0,py:0};for(const rd of state.roads){const ax=rd.a.x,ay=rd.a.y,bx=rd.b.x,by=rd.b.y,dx=bx-ax,dy=by-ay,l=dx*dx+dy*dy;let t=((x-ax)*dx+(y-ay)*dy)/l;t=Math.max(0,Math.min(1,t));const px=ax+dx*t,py=ay+dy*t,d=Math.hypot(x-px,y-py)-rd.w/2;if(d<best.d)best={d,t,road:rd,px,py}}return best}function toGeo(){const metersPerDegLat=111320,metersPerDegLng=111320*Math.max(.1,Math.cos(state.lat*Math.PI/180));return{lat:state.lat+state.car.y/metersPerDegLat,lng:state.lng+state.car.x/metersPerDegLng}}function update(dt){if(!state.started)return;const c=state.car,acc=(keys.ArrowUp||keys.w?250:0)-(keys.ArrowDown||keys.s?170:0);c.v+=acc*dt;c.v*=keys[' '] ? .90 : .985;c.v=Math.max(-55,Math.min(145,c.v));const steer=(keys.ArrowLeft||keys.a?-1:0)+(keys.ArrowRight||keys.d?1:0);c.a+=steer*(1.8/(1+Math.abs(c.v)/80))*dt*Math.sign(c.v||1);c.x+=Math.sin(c.a)*c.v*dt;c.y-=Math.cos(c.a)*c.v*dt;const nr=nearestRoad(c.x,c.y);if(nr.d>18)c.v*=.992;if(nr.d>80)c.v*=.94;$('speed').textContent=Math.round(Math.abs(c.v)*3.6);const deg=(c.a*180/Math.PI+360)%360,dirs=['N','NE','E','SE','S','SW','W','NW'];$('heading').textContent=dirs[Math.round(deg/45)%8]}function draw(){ctx.fillStyle='#0c241a';ctx.fillRect(0,0,W,H);if(!state.started){ctx.fillStyle='#9eb1cf';ctx.textAlign='center';ctx.font='600 18px system-ui';ctx.fillText('Choose a start location to generate an efficient local driving world',W/2,H*.62);return}const c=state.car,scale=Math.max(.42,Math.min(.9,1-Math.abs(c.v)/360));ctx.save();ctx.translate(W/2,H*.57);ctx.scale(scale,scale);ctx.rotate(-c.a);ctx.translate(-c.x,-c.y);ctx.fillStyle='#12301f';ctx.fillRect(c.x-W/scale,c.y-H/scale,W*2/scale,H*2/scale);for(const t of state.trees){if(Math.abs(t.x-c.x)>1500||Math.abs(t.y-c.y)>1200)continue;ctx.fillStyle='#153d28';ctx.beginPath();ctx.arc(t.x,t.y,t.s,0,7);ctx.fill()}for(const b of state.buildings){if(Math.abs(b.x-c.x)>1600||Math.abs(b.y-c.y)>1300)continue;ctx.save();ctx.translate(b.x,b.y);ctx.rotate(b.a);ctx.fillStyle='#050b12';ctx.fillRect(-b.w/2+4,-b.h/2+6,b.w,b.h);ctx.fillStyle=b.c;ctx.fillRect(-b.w/2,-b.h/2,b.w,b.h);ctx.restore()}ctx.lineCap='round';ctx.lineJoin='round';for(const rd of state.roads){ctx.strokeStyle='#111927';ctx.lineWidth=rd.w+10;ctx.beginPath();ctx.moveTo(rd.a.x,rd.a.y);ctx.lineTo(rd.b.x,rd.b.y);ctx.stroke();ctx.strokeStyle='#263449';ctx.lineWidth=rd.w;ctx.stroke();ctx.setLineDash([22,26]);ctx.strokeStyle='rgba(230,240,255,.65)';ctx.lineWidth=2;ctx.stroke();ctx.setLineDash([])}ctx.restore();ctx.save();ctx.translate(W/2,H*.57);ctx.rotate(0);ctx.fillStyle='#05070a';ctx.fillRect(-12,-20,24,42);ctx.fillStyle='#59d5ff';ctx.fillRect(-9,-16,18,32);ctx.fillStyle='#d8f7ff';ctx.fillRect(-6,-9,12,10);ctx.fillStyle='#ff6b6b';ctx.fillRect(-9,14,18,4);ctx.restore();drawMini()}function drawMini(){const m=mini.canvas.width,mm=mini.canvas.height;mini.fillStyle='#081526';mini.fillRect(0,0,m,mm);if(!state.started)return;mini.save();mini.translate(m/2,mm/2);mini.scale(.035,.035);mini.translate(-state.car.x,-state.car.y);mini.strokeStyle='#43536f';mini.lineWidth=42;for(const rd of state.roads){mini.beginPath();mini.moveTo(rd.a.x,rd.a.y);mini.lineTo(rd.b.x,rd.b.y);mini.stroke()}mini.restore();mini.fillStyle='#8dffb2';mini.beginPath();mini.arc(m/2,mm/2,5,0,7);mini.fill()}function loop(now){const dt=Math.min(.05,(now-last)/1000);last=now;update(dt);draw();requestAnimationFrame(loop)}requestAnimationFrame(loop);addEventListener('keydown',e=>{keys[e.key]=true;if(['ArrowUp','ArrowDown','ArrowLeft','ArrowRight',' '].includes(e.key))e.preventDefault()},{passive:false});addEventListener('keyup',e=>{keys[e.key]=false});$('gps').onclick=()=>{if(!navigator.geolocation)return msg('Geolocation is not available in this browser.');$('gps').disabled=true;navigator.geolocation.getCurrentPosition(p=>{state.lat=p.coords.latitude;state.lng=p.coords.longitude;state.accuracy=p.coords.accuracy;$('where').value=`${state.lat.toFixed(6)}, ${state.lng.toFixed(6)}`;$('gps').disabled=false;msg('GPS location captured. Press Start drive.');},err=>{msg(err.message||'GPS permission denied.');$('gps').disabled=false;},{enableHighAccuracy:true,timeout:9000,maximumAge:15000})};$('start').onclick=async()=>{const q=$('where').value.trim();if(!q)return msg('Enter a start location or use GPS.');$('start').disabled=true;try{const g=await geocode(q);state.lat=+g.lat;state.lng=+g.lng;state.label=g.label||q;state.accuracy=g.accuracy??state.accuracy;state.seed=hash(`${state.lat.toFixed(5)},${state.lng.toFixed(5)}:${state.label}`);state.car={x:0,y:0,a:0,v:0};gen();state.started=true;$('setup').classList.add('hidden');$('drive').classList.remove('hidden');$('locName').textContent=state.label;$('seedOut').textContent=(state.seed>>>0).toString(16);$('precision').textContent=state.accuracy?`±${Math.round(state.accuracy)}m`:'map';msg('Local AI-style road world generated. No map tiles are streaming.')}catch(e){msg('Could not resolve that place. Try precise coordinates like 37.7749,-122.4194.')}finally{$('start').disabled=false}};$('reset').onclick=()=>{state.car={x:0,y:0,a:0,v:0}};$('togglePanel').onclick=()=>{compact=!compact;$('panel').style.width=compact?'min(250px,calc(100vw - 24px))':'';$('panel').querySelectorAll('.muted,.metrics,.hideSmall').forEach(el=>el.style.display=compact?'none':'')};$('openMap').onclick=()=>{const g=toGeo();open(`https://www.google.com/maps/search/?api=1&query=${g.lat.toFixed(7)},${g.lng.toFixed(7)}`,'_blank','noopener')};$('openStreet').onclick=()=>{const g=toGeo(),heading=((state.car.a*180/Math.PI)+360)%360;open(`https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${g.lat.toFixed(7)},${g.lng.toFixed(7)}&heading=${heading.toFixed(0)}&pitch=0&fov=80`,'_blank','noopener')};$('openEarth').onclick=()=>{const g=toGeo();open(`https://earth.google.com/web/search/${g.lat.toFixed(7)},${g.lng.toFixed(7)}`,'_blank','noopener')};})();
</script>
</body>
</html>"""


def json_response(handler: http.server.BaseHTTPRequestHandler, status: int, payload: Any) -> None:
    body = json.dumps(payload, separators=(",", ":")).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "private, max-age=300")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def geocode_place(query: str) -> dict[str, Any] | None:
    key = query.strip().lower()
    if not key:
        return None
    if key in GEOCODE_CACHE:
        return GEOCODE_CACHE[key]

    # Tiny no-key geocode fallback for the prototype. The driving world remains
    # local/procedural, so users do not download map tiles while driving.
    params = urllib.parse.urlencode({"format": "jsonv2", "limit": "1", "q": query})
    req = urllib.request.Request(
        f"https://nominatim.openstreetmap.org/search?{params}",
        headers={"User-Agent": "precision-drive-prototype/0.1 (single-file demo)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=4) as res:
            data = json.loads(res.read(16_384).decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None

    if not data:
        return None
    hit = data[0]
    result = {
        "lat": float(hit["lat"]),
        "lng": float(hit["lon"]),
        "label": html.unescape(hit.get("display_name", query)),
        "accuracy": None,
    }
    GEOCODE_CACHE[key] = result
    return result


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "PrecisionDrive/0.1"

    def do_GET(self) -> None:  # noqa: N802 - stdlib callback name
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/":
            self.serve_html()
        elif parsed.path == "/api/geocode":
            query = urllib.parse.parse_qs(parsed.query).get("q", [""])[0][:300]
            result = geocode_place(query)
            if result is None:
                digest = hashlib.blake2s(query.encode(), digest_size=8).digest()
                # Deterministic approximate fallback keeps the prototype usable
                # without network geocoding, while making clear it is not precise.
                lat = int.from_bytes(digest[:4], "big") / 2**32 * 140 - 70
                lng = int.from_bytes(digest[4:], "big") / 2**32 * 360 - 180
                result = {"lat": lat, "lng": lng, "label": f"Generated seed for {query}", "accuracy": None}
            json_response(self, HTTPStatus.OK, result)
        elif parsed.path == "/healthz":
            json_response(self, HTTPStatus.OK, {"ok": True, "time": int(time.time())})
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def serve_html(self) -> None:
        raw = HTML.encode("utf-8")
        etag = hashlib.sha256(raw).hexdigest()[:16]
        if self.headers.get("If-None-Match") == etag:
            self.send_response(HTTPStatus.NOT_MODIFIED)
            self.end_headers()
            return
        accepts_gzip = "gzip" in self.headers.get("Accept-Encoding", "")
        body = gzip.compress(raw, compresslevel=6) if accepts_gzip else raw
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "public, max-age=3600")
        self.send_header("ETag", etag)
        if accepts_gzip:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))


class ThreadingServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main() -> None:
    with ThreadingServer((HOST, PORT), Handler) as server:
        print(f"Precision Drive running at http://{HOST}:{PORT}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down.")


if __name__ == "__main__":
    main()
