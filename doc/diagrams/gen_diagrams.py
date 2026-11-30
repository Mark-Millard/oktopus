#!/usr/bin/env python3
"""Draws the Oktopus architecture diagrams used by Oktopus-Docker-Architecture.docx.
Usage: gen_diagrams.py OUTDIR   (writes overview.png, dataflow.png, webflow.png)"""
import sys, os
from PIL import Image, ImageDraw, ImageFont

S = 2  # supersampling: coordinates below are in 1x units
FD = "/usr/share/fonts/truetype/liberation/"
def font(sz, bold=False): return ImageFont.truetype(FD + ("LiberationSans-Bold.ttf" if bold else "LiberationSans-Regular.ttf"), int(sz * S))
COL = {  # fill, outline
  "ext": ("#FFFFFF", "#666666"), "mtp": ("#E3F1E3", "#3B7D3B"), "core": ("#F0E4F7", "#7B3F98"),
  "web": ("#E1EBFA", "#2F5496"), "bus": ("#FFE9B8", "#B7791F"), "db": ("#F0E4F7", "#7B3F98")}
LINE = "#444444"

class Canvas:
    def __init__(self, w, h):
        self.im = Image.new("RGB", (w * S, h * S), "white"); self.d = ImageDraw.Draw(self.im)
    def box(self, cx, cy, w, h, text, kind, sub=None, bold=True):
        f, o = COL[kind]
        x0, y0, x1, y1 = [v * S for v in (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)]
        self.d.rounded_rectangle((x0, y0, x1, y1), radius=10 * S, fill=f, outline=o, width=2 * S)
        lines = [(text, font(15, bold))] + ([(sub, font(12))] if sub else [])
        th = sum(fn.getbbox("Ag")[3] + 4 * S for _, fn in lines)
        y = cy * S - th / 2
        for t, fn in lines:
            tw = self.d.textlength(t, font=fn)
            self.d.text((cx * S - tw / 2, y), t, font=fn, fill="#111111"); y += fn.getbbox("Ag")[3] + 4 * S
        return (cx, cy, w, h)
    def text(self, x, y, t, sz=12, bold=False, anchor="l", fill="#222222"):
        fn = font(sz, bold); tw = self.d.textlength(t, font=fn)
        x = x * S - (tw if anchor == "r" else tw / 2 if anchor == "c" else 0)
        self.d.text((x, y * S), t, font=fn, fill=fill)
    def head(self, x, y, dx, dy):  # arrow head at (x,y) pointing in (dx,dy)
        a = 9; b = 5
        if dx: pts = [(x, y), (x - a * dx, y - b), (x - a * dx, y + b)]
        else:  pts = [(x, y), (x - b, y - a * dy), (x + b, y - a * dy)]
        self.d.polygon([(px * S, py * S) for px, py in pts], fill=LINE)
    def path(self, pts, start=False, end=True, dashed=False, color=LINE, width=2):
        P = [(x * S, y * S) for x, y in pts]
        if dashed:
            for (x0, y0), (x1, y1) in zip(P, P[1:]):
                L = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** .5; n = int(L // (10 * S)) + 1
                for i in range(0, n, 2):
                    a, b = i / n, min((i + 1) / n, 1)
                    self.d.line((x0 + (x1 - x0) * a, y0 + (y1 - y0) * a, x0 + (x1 - x0) * b, y0 + (y1 - y0) * b), fill=color, width=width * S)
        else:
            self.d.line(P, fill=color, width=width * S)
        def dirn(a, b):
            dx, dy = b[0] - a[0], b[1] - a[1]; return (int(dx > 0) - int(dx < 0), int(dy > 0) - int(dy < 0))
        if end:   self.head(*pts[-1], *dirn(pts[-2], pts[-1]))
        if start: self.head(*pts[0], *dirn(pts[1], pts[0]))
    def save(self, p): self.im.save(p)

def bottom(b): return (b[0], b[1] + b[3] / 2)
def top(b): return (b[0], b[1] - b[3] / 2)
def left(b): return (b[0] - b[2] / 2, b[1])
def right(b): return (b[0] + b[2] / 2, b[1])

def overview(out):
    c = Canvas(1240, 740)
    W, H = 150, 62
    R1, R2, R3, RN, R5 = 80, 195, 320, 450, 585
    c.text(20, 6, "Oktopus Docker environment (all containers on usp_network 172.16.235.0/24)", 13, True)
    usp = c.box(250, R1, W + 30, H, "USP devices", "ext", "MQTT / WS / STOMP")
    cw  = c.box(600, R1, W, H, "CWMP devices", "ext", "TR-069")
    br  = c.box(930, R1, W, H, "Browser / API", "ext")
    mq = c.box(90, R2, W, H, "mqtt", "mtp", ":1883 / :8883"); ws = c.box(255, R2, W, H, "ws", "mtp", ":8080"); st = c.box(420, R2, W, H, "stomp", "mtp", ":61613")
    acs = c.box(600, R2, W, H, "acs", "core", ":9292 CWMP ACS")
    ng = c.box(930, R2, W, H, "nginx", "web", ":80 edge proxy")
    ma = c.box(90, R3, W, H, "mqtt-adapter", "mtp"); wa = c.box(255, R3, W, H, "ws-adapter", "mtp"); sa = c.box(420, R3, W, H, "stomp-adapter", "mtp")
    so = c.box(760, R3, W, H, "socketio", "web", ":5000 real-time")
    fs = c.box(930, R3, W, H, "file-server", "web", ":8004")
    fe = c.box(1100, R3, W, H, "frontend", "web", ":3000")
    nats = c.box(560, RN, 1060, 58, "NATS message broker", "bus", ":4222  TLS + JetStream")
    ad = c.box(440, R5, W, H, "adapter", "core", "generic")
    mo = c.box(660, R5, W, H, "MongoDB", "db", ":27017")
    ct = c.box(930, R5, W, H, "controller", "core", ":8000 REST API + USP")
    nb = nats[1] - nats[3] / 2; nt = nats[1] + nats[3] / 2
    # devices -> MTP servers (USP devices fan out)
    for b in (mq, ws, st):
        c.path([(250 if b is ws else (200 if b is mq else 300), R1 + H / 2), (250 if b is ws else (200 if b is mq else 300), 133), (b[0], 133), (b[0], R2 - H / 2)])
    c.path([bottom(cw), top(acs)])
    c.path([bottom(br), top(ng)])
    # MTP server <-> adapter, adapter <-> NATS
    for s, a in ((mq, ma), (ws, wa), (st, sa)):
        c.path([bottom(s), top(a)], start=True)
        c.path([bottom(a), (a[0], nb)], start=True)
    c.path([bottom(acs), (600, nb)], start=True)
    c.path([bottom(so), (760, nb)], start=True)
    c.path([(430, nt), (440, R5 - H / 2)] if False else [(440, nt), (440, R5 - H / 2)], start=True)
    c.path([(930, nt), (930, R5 - H / 2)], start=True)
    c.path([right(ad), left(mo)]); c.path([left(ct), right(mo)])
    # nginx -> file-server / frontend / controller(/api)
    c.path([(900, R2 + H / 2), (900, R3 - H / 2)]); c.path([(960, R2 + H / 2), (960, 255), (1100, 255), (1100, R3 - H / 2)])
    c.path([right(ng), (1190, R2), (1190, R5), right(ct)]); c.text(1196, 230, "/api", 12, True)
    c.text(894, 252, "/images", 11, anchor="r"); c.text(1030, 236, "/", 12, True)
    # browser -> socketio (dashed)
    c.path([left(br), (760, R1), (760, R3 - H / 2)], dashed=True)
    c.text(808, R1 - 20, "events", 11, anchor="c")
    # legend
    lx, ly = 20, 660
    for i, (k, t) in enumerate((("mtp", "Message Transfer Protocols"), ("core", "Core services / database"), ("web", "Web layer"), ("bus", "Message broker"), ("ext", "External"))):
        x = lx + i * 235; f, o = COL[k]
        c.d.rounded_rectangle((x * S, ly * S, (x + 26) * S, (ly + 18) * S), radius=4 * S, fill=f, outline=o, width=2 * S)
        c.text(x + 34, ly + 1, t, 12)
    c.text(20, 700, "Solid arrows: traffic; double-headed: both directions; dashed: browser to socketio. Portainer (:9443) is optional and not shown.", 11)
    c.save(out)

def dataflow(out):
    lanes = ["USP device", "MTP server\n(mqtt / ws / stomp)", "MTP adapter", "NATS", "controller", "MongoDB"]
    kinds = ["ext", "mtp", "mtp", "bus", "core", "db"]
    c = Canvas(1240, 700); xs = [110 + i * 204 for i in range(6)]
    c.text(20, 6, "USP message flow (CWMP uses acs in place of the MTP server and adapter)", 13, True)
    for x, l, k in zip(xs, lanes, kinds):
        a, _, b = l.partition("\n"); c.box(x, 62, 170, 56, a, k, b or None)
        c.path([(x, 92), (x, 660)], end=False, dashed=True, color="#999999", width=1)
    steps = [(0, 1, "1  USP message (MQTT / WS / STOMP)"), (1, 2, "2  hand to adapter"), (2, 3, "3  publish on NATS"),
             (3, 4, "4  deliver to controller"), (4, 5, "5  read / store device data"),
             (4, 3, "6  publish request / response"), (3, 2, "7  deliver to adapter"), (2, 1, "8  hand to MTP server"), (1, 0, "9  send to device")]
    y = 135
    for a, b, t in steps:
        c.path([(xs[a], y), (xs[b], y)], end=True)
        lo, hi = sorted((xs[a], xs[b])); c.text((lo + hi) / 2, y - 20, t, 12, True, "c"); y += 58
    c.save(out)

def webflow(out):
    c = Canvas(1240, 420); W, H = 170, 62
    c.text(20, 6, "Browser access paths", 13, True)
    br = c.box(110, 150, 150, H, "Browser", "ext")
    ng = c.box(400, 150, W, H, "nginx", "web", ":80 edge proxy")
    fe = c.box(780, 65, W, H, "frontend", "web", ":3000")
    ct = c.box(780, 150, W, H, "controller", "core", ":8000 REST API")
    fs = c.box(780, 235, W, H, "file-server", "web", ":8004")
    mo = c.box(1100, 150, 150, H, "MongoDB", "db", ":27017")
    so = c.box(400, 355, W, H, "socketio", "web", ":5000 real-time")
    nt = c.box(780, 355, W, H, "NATS", "bus", ":4222")
    c.path([right(br), left(ng)]); c.text(250, 128, "HTTP :80", 11, anchor="c")
    c.path([right(ng), (600, 150), (600, 65), left(fe)], end=True); c.text(650, 43, "/  (UI)", 11, True, "c")
    c.path([(485, 150), left(ct)]); c.text(650, 128, "/api", 11, True, "c")
    c.path([(600, 150), (600, 235), left(fs)]); c.text(650, 213, "/images", 11, True, "c")
    c.path([right(ct), left(mo)])
    c.path([bottom(br), (110, 355), left(so)], dashed=True); c.text(122, 330, "real-time events", 11)
    c.path([right(so), left(nt)], start=True, dashed=True)
    c.save(out)

if __name__ == "__main__":
    o = sys.argv[1] if len(sys.argv) > 1 else "."; os.makedirs(o, exist_ok=True)
    overview(os.path.join(o, "overview.png")); dataflow(os.path.join(o, "dataflow.png")); webflow(os.path.join(o, "webflow.png"))
