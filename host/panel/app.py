"""Loopback-only RCA controller. Run from Terminal in the logged-in GUI session."""
import atexit
import json
import os
from pathlib import Path
import re
import secrets
import select
import signal
import subprocess
import sys
import threading
import time
from flask import Flask, abort, jsonify, render_template, request

ROOT=Path(__file__).resolve().parents[2]
HOST="127.0.0.1"
PORT=18842
TOKEN=secrets.token_urlsafe(32)
app=Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=4096, TRUSTED_HOSTS=[HOST,"localhost"])
DEFAULTS={"source":"virtual","virtual_size":"512x288","resolution":"512x288",
          "delta":"raw","dither":4,"fps":25,"baud":2000000,"title":"Bad Apple"}
CHOICES={"source":("virtual","display","pip"),"virtual_size":("256x144","512x288","1024x576"),
         "resolution":("256x144","512x288","512x576"),"delta":("raw","raw-full","compressed","rect"),
         "dither":(0,2,4,8),"baud":(115200,460800,921600,1000000,1500000,2000000,3000000)}

class Controller:
    def __init__(self):
        self.lock=threading.RLock()
        self.job_lock=threading.Lock()
        self.stream=None; self.owner=None
        self.virtual=None; self.settings=DEFAULTS.copy()
        self.phase="stopped"; self.error=""; self.lines=[]
        self.metrics={"fps":0,"average":0,"ack":0,"captured":0,"retries":0,"wire":0}
        self.busy=False
        self.display_cache=[]; self.display_time=0

    def append(self,line):
        with self.lock:
            self.lines=(self.lines+[line])[-30:]
            m=re.search(r"FPS NOW=\s*([\d.]+)\s*\| AVG=\s*([\d.]+).*?captured=(\d+) ack=(\d+).*?retries=(\d+).*?wire=(\d+)",line)
            if m:
                self.metrics=dict(zip(("fps","average","captured","ack","retries","wire"),
                                      (float(m[1]),float(m[2]),*map(int,m.groups()[2:]))))
                self.phase="running"
            if line.startswith("first frame hash:"):
                self.phase="running"
            if line.startswith(("RuntimeError:","TimeoutError:","ValueError:","Capture stopped:","Screen Recording permission required")):
                self.error=line

    def read_stream(self,p):
        for line in p.stdout:
            self.append(line.rstrip())
        rc=p.wait()
        with self.lock:
            if self.stream is p:
                self.stream=None
                self.phase="stopped" if rc==0 else "error"
                if rc and not self.error:self.error=f"Sender exited ({rc})"
                self.metrics["fps"]=0

    def displays(self,force=False):
        if force or time.monotonic()-self.display_time>3:
            try:
                raw=subprocess.check_output([str(ROOT/"logs/virtual-display"),"--list"],timeout=3)
                self.display_cache=json.loads(raw)
                self.display_time=time.monotonic()
            except (OSError,ValueError,subprocess.SubprocessError):pass
        return self.display_cache

    def terminate(self,p,interrupt=False):
        if p and p.poll() is None:
            p.send_signal(signal.SIGINT if interrupt else signal.SIGTERM)
            try:p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.terminate()
                try:p.wait(timeout=3)
                except subprocess.TimeoutExpired:p.kill();p.wait()

    def stop_output(self):
        p=self.stream
        if p:
            with self.lock:self.phase="stopping"
            self.terminate(p,True)
            with self.lock:self.stream=None
        with self.lock:
            self.phase="stopped"
            self.metrics["fps"]=0

    def stop_virtual(self):
        self.terminate(self.owner)
        with self.lock:self.owner=None;self.virtual=None
        self.displays(True)

    def ensure_virtual(self,size):
        if self.owner and self.owner.poll() is None and self.virtual and self.virtual["requested"]==size:return
        self.stop_virtual()
        p=subprocess.Popen([str(ROOT/"logs/virtual-display"),*size.split("x")],
                           cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        self.owner=p
        try:
            if not select.select([p.stdout],[],[],15)[0]:raise RuntimeError("Virtual display creation timed out")
            did,w,h=map(int,p.stdout.readline().split())
            with self.lock:self.virtual={"id":did,"width":w,"height":h,"requested":size}
            self.append(f"Virtual display ID {did}: {w}x{h} (requested {size})")
            self.displays(True)
        except BaseException:
            self.stop_virtual()
            raise
        def read_owner():
            for line in p.stderr:self.append(line.rstrip())
            p.wait()
            with self.lock:
                if self.owner is p:self.virtual=None;self.owner=None
        threading.Thread(target=read_owner,daemon=True).start()

    def start(self,s):
        self.stop_output()
        with self.lock:
            self.settings=s.copy();self.phase="starting";self.error=""
            self.lines=[];self.metrics={k:0 for k in self.metrics}
        if s["source"]=="virtual":
            self.ensure_virtual(s["virtual_size"])
        else:self.stop_virtual()
        command=[sys.executable,"-u",str(ROOT/"host/capture/pip_stream.py"),
                 "--source",s["source"],"--resolution",s["resolution"],"--delta",s["delta"],
                 "--dither",str(s["dither"]),"--fps",str(s["fps"]),"--baud",str(s["baud"]),
                 "--title",s["title"],"--dither-location","host","--report-idle"]
        if s["source"]=="virtual":
            v=self.virtual
            command.extend(["--display-id",str(v["id"]),"--capture-size",f'{v["width"]}x{v["height"]}'])
        p=subprocess.Popen(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
        with self.lock:self.stream=p
        threading.Thread(target=self.read_stream,args=(p,),daemon=True).start()

    def schedule(self,action,settings=None):
        if not self.job_lock.acquire(blocking=False):return False
        with self.lock:self.busy=True
        def work():
            try:
                if action=="start":self.start(settings)
                elif action=="stop":self.stop_output();self.stop_virtual()
                elif action=="pause":self.stop_output()
            except Exception as e:
                with self.lock:self.phase="error";self.error=str(e)
                self.append(str(e))
            finally:
                with self.lock:self.busy=False
                self.job_lock.release()
        threading.Thread(target=work,daemon=True).start()
        return True

    def status(self):
        displays=self.displays()
        with self.lock:
            return dict(phase=self.phase,busy=self.busy,error=self.error,settings=self.settings,
                        virtual=self.virtual,metrics=self.metrics,lines=self.lines,displays=displays,
                        running=bool(self.stream and self.stream.poll() is None))

    def close(self):
        with self.job_lock:
            self.stop_output();self.stop_virtual()

controller=Controller()
atexit.register(controller.close)

@app.before_request
def guard():
    if request.method=="POST":
        if request.headers.get("X-RCA-Token")!=TOKEN:abort(403)
        if request.headers.get("Origin") not in (None,f"http://{HOST}:{PORT}"):abort(403)
        if not request.is_json:abort(415)

@app.after_request
def headers(response):
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Content-Security-Policy"]="default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'; connect-src 'self'"
    return response

@app.get("/")
def index():return render_template("index.html",token=TOKEN)

@app.get("/api/health")
def health():return jsonify(service="rca-control")

@app.get("/api/status")
def status():return jsonify(controller.status())

@app.post("/api/start")
def start():
    data=request.get_json(silent=True)
    if not isinstance(data,dict) or set(data)!=set(DEFAULTS):return jsonify(error="Invalid settings"),400
    if any(data[k] not in choices for k,choices in CHOICES.items()):return jsonify(error="Unsupported setting"),400
    if type(data["fps"]) is not int or not 1<=data["fps"]<=25:return jsonify(error="FPS 1–25"),400
    if not isinstance(data["title"],str) or not data["title"].strip() or len(data["title"])>120:return jsonify(error="Invalid title"),400
    if not controller.schedule("start",data):return jsonify(error="Busy"),409
    return jsonify(ok=True),202

@app.post("/api/stop")
def stop():
    if not controller.schedule("stop"):return jsonify(error="Busy"),409
    return jsonify(ok=True),202

@app.post("/api/pause")
def pause():
    if not controller.schedule("pause"):return jsonify(error="Busy"),409
    return jsonify(ok=True),202

@app.post("/api/displays")
def open_displays():
    subprocess.Popen(["/usr/bin/open","x-apple.systempreferences:com.apple.Displays-Settings.extension"])
    return jsonify(ok=True)

if __name__=="__main__":
    if "--autostart" in sys.argv:controller.schedule("start",DEFAULTS.copy())
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(0))
    app.run(host=HOST,port=PORT,debug=False,use_reloader=False,threaded=True)
