import base64, re, html, sys, os
D = os.path.dirname(os.path.abspath(__file__))
import json
CFG = {'q': ['Is the Hybrid goosefoot', 'flowering?'], 'ui_caption': 'UI result screen, service 2.3.2',
       'note': ['Example photo: P02 from CropAndWeed.', 'Internal demo only, not for publishing.'], 'out': 'weed_finder_containers.svg'}
if len(sys.argv) > 1: CFG.update(json.load(open(sys.argv[1])))
def b64(name):
    return "data:image/jpeg;base64," + base64.b64encode(open(f"{D}/img/{name}", "rb").read()).decode()

hf_src = open(f"{D}/hf.svg").read()
hf_inner = re.search(r"<svg[^>]*>(.*)</svg>", hf_src, re.S).group(1)
hf_inner = re.sub(r"<metadata>.*?</metadata>", "", hf_inner, flags=re.S)  # c2pa: prefix is declared on the dropped <svg>

W, H = 1560, 905
INK = "#17231B"; MUTE = "#55645A"; TECH = "#2E6B3A"; ACC = "#2E6B3A"; SETUP = "#7D8882"
out = []
def a(s): out.append(s)
def esc(t): return html.escape(t, quote=False)

def text(x, y, s, size=13, fill=INK, weight=400, anchor="start", cls="", family=None, rot=None):
    fam = f' font-family="{family}"' if family else ""
    tr = f' transform="rotate({rot} {x} {y})"' if rot is not None else ""
    c = f' class="{cls}"' if cls else ""
    a(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}"{fam}{tr}{c}>{esc(s)}</text>')

def lab(x, y, lines, anchor="middle", size=12, fill=INK, step=14):
    for i, l in enumerate(lines):
        text(x, y + i * step, l, size=size, fill=fill, anchor=anchor, cls="lab")

def rect(x, y, w, h, fill="#fff", stroke="#9FB2A5", sw=1.2, rx=10, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

# ---------- icons (24x24, stroke) ----------
ICONS = {
 "browser": '<rect x="2.5" y="4" width="19" height="16" rx="2.5"/><path d="M2.5 8.5h19"/><circle cx="5.6" cy="6.3" r=".6"/><circle cx="7.8" cy="6.3" r=".6"/>',
 "terminal": '<rect x="2.5" y="4" width="19" height="16" rx="2.5"/><path d="M6.5 10l3 2.5-3 2.5M11.5 15.5h5"/>',
 "container": '<path d="M12 2.8l8.2 4.6v9.2L12 21.2l-8.2-4.6V7.4z"/><path d="M3.8 7.4L12 12l8.2-4.6M12 12v9.2"/>',
 "chip": '<rect x="6" y="6" width="12" height="12" rx="1.5"/><rect x="9.5" y="9.5" width="5" height="5" rx=".6"/><path d="M9 6V3M12 6V3M15 6V3M9 21v-3M12 21v-3M15 21v-3M6 9H3M6 12H3M6 15H3M21 9h-3M21 12h-3M21 15h-3"/>',
 "disk": '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
 "download": '<path d="M7 17.5H6a4 4 0 01-.6-7.95A6 6 0 0117 8a4.5 4.5 0 01.9 8.9"/><path d="M12 11v9M8.8 17l3.2 3.2 3.2-3.2"/>',
 "registry": '<rect x="3" y="13" width="8" height="7" rx="1"/><rect x="13" y="13" width="8" height="7" rx="1"/><rect x="8" y="4" width="8" height="7" rx="1"/>',
 "engine": '<rect x="2.5" y="9" width="5" height="5" rx=".8"/><rect x="9.5" y="9" width="5" height="5" rx=".8"/><rect x="16.5" y="9" width="5" height="5" rx=".8"/><rect x="9.5" y="2.5" width="5" height="5" rx=".8"/><path d="M2 17.5c3 2.5 17 2.5 20 0"/>',
 "camera": '<path d="M4 7.5h3l1.6-2.5h6.8L17 7.5h3a1.5 1.5 0 011.5 1.5v9A1.5 1.5 0 0120 19.5H4A1.5 1.5 0 012.5 18V9A1.5 1.5 0 014 7.5z"/><circle cx="12" cy="13.2" r="3.6"/>',
 "chat": '<path d="M4 5h16a1.5 1.5 0 011.5 1.5v9A1.5 1.5 0 0120 17h-9l-5 3.5V17H4a1.5 1.5 0 01-1.5-1.5v-9A1.5 1.5 0 014 5z"/>',
 "laptop": '<rect x="4.5" y="5" width="15" height="10.5" rx="1.5"/><path d="M2 19h20l-1.5-3.5h-17z"/>',
 "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 2.6 3.8 5.6 3.8 9S14.6 18.4 12 21M12 3C9.4 5.6 8.2 8.6 8.2 12S9.4 18.4 12 21"/>',
 "user": '<circle cx="12" cy="8" r="3.8"/><path d="M4.5 20c.8-4 3.8-6 7.5-6s6.7 2 7.5 6"/>',
}
def icon(name, x, y, s=22, color=INK):
    if name == "hf":
        a(f'<svg x="{x-3}" y="{y-3}" width="{s+6}" height="{s+6}" viewBox="0 0 256 256">{hf_inner}</svg>')
        return
    a(f'<g transform="translate({x} {y}) scale({s/24})" fill="none" stroke="{color}" stroke-width="{1.7*24/s:.2f}" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')

def box(x, y, w, h, ic, title, tech=None, job=(), fill="#fff", stroke="#9FB2A5", sw=1.2, dash=None, tag=None, tag_fill=None, title_size=15):
    rect(x, y, w, h, fill, stroke, sw, 10, dash)
    icon(ic, x + 13, y + 12)
    text(x + 44, y + 29, title, size=title_size, weight=700)
    if tag:
        tw = len(tag) * 6.4 + 18
        if tag_fill:
            a(f'<rect x="{x+w-tw-12}" y="{y+13}" width="{tw}" height="22" rx="11" fill="{tag_fill}"/>')
            text(x + w - 12 - tw / 2, y + 28.5, tag, size=11.5, fill="#fff", weight=600, anchor="middle")
        else:
            text(x + w - 14, y + 28, tag, size=12, fill=MUTE, anchor="end", family="'JetBrains Mono','DejaVu Sans Mono',monospace")
    yy = y + 52
    if tech:
        for t in (tech if isinstance(tech, (list, tuple)) else [tech]):
            text(x + 14, yy, t, size=12.5, fill=TECH, weight=600); yy += 16
        yy += 4
    for j in job:
        mono = j.startswith("§")
        if mono:
            nm, _, sz = j[1:].partition("|")
            text(x + 14, yy, nm, size=12, fill=INK, family="'JetBrains Mono','DejaVu Sans Mono',monospace")
            if sz: text(x + w - 14, yy, sz, size=12, fill=MUTE, anchor="end")
        else:
            text(x + 14, yy, j, size=13, fill=INK)
        yy += 17

def arrow(pts, kind="req", head=True, gap=False):
    d = "M" + " L".join(f"{px} {py}" for px, py in pts)
    if gap:
        a(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="7"/>')
    if kind == "req":
        a(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="1.9" marker-end="url(#hReq)"/>')
    else:
        a(f'<path d="{d}" fill="none" stroke="{SETUP}" stroke-width="1.9" stroke-dasharray="2 4.5" stroke-linecap="round" marker-end="url(#hSet)"/>')

def badge(x, y, n):
    a(f'<circle cx="{x}" cy="{y}" r="10" fill="{ACC}" stroke="#fff" stroke-width="2"/>')
    text(x, y + 4.2, n, size=11.5, fill="#fff", weight=700, anchor="middle")

def img(x, y, w, h, name, rx=8, border=True):
    cid = "c" + name.split(".")[0]
    a(f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/></clipPath>')
    a(f'<image href="{b64(name)}" x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice" clip-path="url(#{cid})"/>')
    if border:
        a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="none" stroke="#B9C4BC" stroke-width="1"/>')

def group(x, y, w, h, fill, stroke, ic, title, sub, dash=None):
    rect(x, y, w, h, fill, stroke, 1.4, 16, dash)
    icon(ic, x + 16, y + 14, 22, INK)
    text(x + 46, y + 31, title, size=16, weight=700)
    text(x + 16, y + 54, sub, size=12.5, fill=MUTE)

# ================= SVG =================
a(f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Inter, \'Helvetica Neue\', Arial, sans-serif" role="img" aria-labelledby="dgT dgD">')
a('<title id="dgT">Weed finder service architecture, version 2.3.2</title>')
a('<desc id="dgD">A browser sends a field photo and questions over HTTP port 8000 to the app container. The app calls the llm-gpu container (llama.cpp, port 8080) with LoRA scale 0 to list weeds or 1 to answer, segments each plant with SAM 2.1, and returns masks, advice and checked answers. Model files come once from Hugging Face and Meta; container images come from GitHub Container Registry.</desc>')
a(f'''<defs>
<marker id="hReq" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0.8L9.5 5L0 9.2z" fill="{INK}"/></marker>
<marker id="hSet" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0.8L9.5 5L0 9.2z" fill="{SETUP}"/></marker>
<style>.lab{{paint-order:stroke;stroke:#fff;stroke-width:5px;stroke-linejoin:round}}</style>
</defs>''')
a(f'<rect width="{W}" height="{H}" fill="#fff"/>')

# ---- groups ----
group(300, 40, 270, 450, "#EEF2F7", "#C3CEDB", "user", "User device", "Any browser that reaches port 8000")
group(690, 40, 542, 846, "#EDF5EE", "#B6D1BA", "laptop", "Laptop GPU host", "Windows 11 · WSL2 Ubuntu 24.04 · Docker Compose --profile gpu")
group(1290, 506, 255, 384, "#F7F7F3", "#D3D3C9", "globe", "Internet", "External services, fetched once")

# ---- input column ----
icon("camera", 20, 44, 22); text(50, 61, "Input", size=16, weight=700)
text(20, 84, "Whole-system input", size=12.5, fill=MUTE)
img(20, 100, 210, 118, "input.jpg")
text(20, 236, "Field photo, file or camera", size=12.5, fill=MUTE)
a(f'<rect x="20" y="248" width="210" height="44" rx="14" fill="{ACC}"/>')
if len(CFG["q"]) == 1:
    text(125, 274, CFG["q"][0], size=12.5, fill="#fff", anchor="middle", weight=500)
else:
    text(125, 266, CFG["q"][0], size=12.5, fill="#fff", anchor="middle", weight=500)
    text(125, 282, CFG["q"][1], size=12.5, fill="#fff", anchor="middle", weight=500)

icon("chat", 20, 316, 22); text(50, 333, "Output", size=16, weight=700)
text(20, 356, "Whole-system output", size=12.5, fill=MUTE)
img(20, 368, 210, 118, "mask.jpg")
text(20, 504, "Numbered masks, species, advice", size=12.5, fill=MUTE)
img(20, 516, 210, 146, "chat.jpg")
text(20, 680, "Answers checked against the masks", size=12.5, fill=MUTE)

# ---- user device ----
box(314, 100, 242, 120, "browser", "Weed finder UI", "HTML · CSS · JS, served at /ui",
    ["Sends the photo and questions,", "draws numbered masks and chat."], stroke="#93A6BC")
box(314, 236, 242, 82, "terminal", "API clients", "curl · scripts · Swagger /docs",
    ["Call the same JSON API."], stroke="#93A6BC")
img(314, 334, 242, 127, "ui.jpg", rx=6)
text(314, 478, CFG["ui_caption"], size=12.5, fill=MUTE)

# ---- host ----
box(720, 100, 492, 216, "container", "app", "Python · FastAPI · Uvicorn · PyTorch (CPU) · SAM 2.1 tiny",
    ["Serves the UI and the API: /describe, /ask, /analyze, /health.",
     "Turns the model's plant list into numbered boxes, cuts a mask",
     "per box with SAM, hides masks that are not green, adds cited",
     "advice, and checks every chat answer against the marked plants."],
    tag="weed-vlm-service:2.3.2", stroke="#7F9F88", sw=1.4)
text(734, 302, "Port 8000, published to the host", size=12, fill=MUTE)

box(720, 386, 492, 130, "chip", "llm-gpu", "llama.cpp server b12169, CUDA build · port 8080",
    ["Runs Qwen3-VL-8B (merged v5, Q4_K_M) with its vision encoder.",
     "Difference LoRA at scale 0 lists the weeds; at scale 1 it answers."],
    fill="#DDEFDF", stroke=ACC, sw=2.2, tag="NVIDIA GPU · 8 GB · peak 7.6 GB", tag_fill=ACC)

box(720, 596, 280, 180, "disk", "models/ folder", "Bind mount, read by both containers",
    ["§weed_vlm_v2-Q4_K_M.gguf|5.03 GB", "§weed_vlm_v2-mmproj-F16.gguf|1.16 GB",
     "§…v5_to_pilot_diff-lora.gguf|175 MB", "§sam2.1_hiera_tiny.pt|156 MB"])
box(1048, 596, 164, 180, "terminal", "download_", None, [], title_size=14.5)
text(1062, 646, "models.sh", size=14.5, weight=700)
text(1062, 670, "bash · hf CLI", size=12.5, fill=TECH, weight=600)
text(1062, 686, "sha256 checks", size=12.5, fill=TECH, weight=600)
for i, l in enumerate(["Run once: fetches", "and checks every", "model file."]):
    text(1062, 712 + i * 17, l, size=13)

box(720, 806, 492, 62, "engine", "Docker Engine", None, [], stroke="#7F9F88")
text(892, 829, "Pulls both images, runs them on one network.", size=13)
text(892, 848, "--profile cpu runs llm-cpu instead (no GPU).", size=12.5, fill=MUTE)

# ---- cloud ----
box(1306, 566, 226, 100, "hf", "Hugging Face Hub", "Private model repo, sign-in",
    ["Hosts the three GGUF files."], stroke="#6F7A74", dash="6 4")
box(1306, 678, 226, 92, "download", "Meta SAM 2.1", "Public release download",
    ["Hosts the SAM checkpoint."], stroke="#6F7A74", dash="6 4")
box(1306, 782, 226, 100, "registry", "GitHub Container Reg.", "ghcr.io",
    ["App image (GitHub Actions", "builds it per tag) + llama.cpp."], stroke="#6F7A74", dash="6 4", title_size=14.5)

# ---- legend ----
rect(1290, 40, 255, 448, "#fff", "#D3D3C9", 1.2, 14)
text(1308, 70, "Legend", size=16, weight=700)
ly = 98
def legrow(draw, l1, l2=None):
    global ly
    draw(1308, ly)
    text(1366, ly + 5, l1, size=12.5)
    if l2: text(1366, ly + 21, l2, size=12.5, fill=MUTE)
    ly += 44 if l2 else 34
legrow(lambda x, y: a(f'<path d="M{x} {y} L{x+44} {y}" stroke="{INK}" stroke-width="1.9" marker-end="url(#hReq)"/>'), "Per request, while in use")
legrow(lambda x, y: a(f'<path d="M{x} {y} L{x+44} {y}" stroke="{SETUP}" stroke-width="1.9" stroke-dasharray="2 4.5" stroke-linecap="round" marker-end="url(#hSet)"/>'), "Setup or startup,", "not per request")
legrow(lambda x, y: rect(x, y - 11, 44, 22, "#fff", "#6F7A74", 1.2, 5, "6 4"), "External service")
legrow(lambda x, y: rect(x, y - 11, 44, 22, "#DDEFDF", ACC, 2.2, 5), "Runs on the GPU")
legrow(lambda x, y: rect(x, y - 11, 44, 22, "#fff", "#7F9F88", 1.4, 5), "Container, file or script")
def sw3(x, y):
    rect(x, y - 11, 13, 22, "#EEF2F7", "#C3CEDB", 1, 3); rect(x + 15, y - 11, 13, 22, "#EDF5EE", "#B6D1BA", 1, 3); rect(x + 30, y - 11, 14, 22, "#F7F7F3", "#D3D3C9", 1, 3)
legrow(sw3, "Shaded area: where it runs")
legrow(lambda x, y: badge(x + 22, y, "1"), "Step in the list below")
a(f'<path d="M1308 {ly-6} L1527 {ly-6}" stroke="#E2E5E1"/>')
text(1308, ly + 16, "s = LoRA scale: 0 describe, 1 ask", size=12.5)
text(1308, ly + 36, "Ports: 8000 app, 8080 llama.cpp", size=12.5)
for k, nl in enumerate(CFG["note"]):
    text(1308, ly + 60 + 15 * k, nl, size=11.5, fill=MUTE)

# ---- arrows ----
# input -> UI
arrow([(232, 160), (312, 160)])
lab(272, 132, ["photo or", "question"]); lab(272, 178, ["file, camera,", "keyboard"], fill=MUTE)
# UI -> app request
arrow([(558, 135), (718, 135)])
lab(638, 93, ["photo or question", "POST /describe, /ask", "HTTP :8000"])
# app -> UI response
arrow([(718, 200), (558, 200)])
lab(638, 218, ["JSON: plants, boxes,", "masks, advice, answer"])
# API clients -> app
arrow([(558, 277), (718, 277)])
lab(638, 268, ["same JSON API, :8000"])
# app <-> llm
arrow([(760, 318), (760, 384)])
lab(772, 345, ["POST /v1/chat/completions · HTTP :8080", "JPEG (base64) + prompt + LoRA scale s"], anchor="start")
arrow([(1150, 384), (1150, 318)])
lab(1138, 345, ["plant list or", "answer text"], anchor="end")
# models -> llm (startup)
arrow([(800, 594), (800, 518)], kind="setup")
lab(812, 552, ["GGUF files, read at startup", "local disk, read-only"], anchor="start", fill=MUTE)
# models -> app (SAM checkpoint)
arrow([(720, 690), (705, 690), (705, 300), (718, 300)], kind="setup")
text(701, 520, "SAM 2.1 checkpoint, local disk", size=12, fill=MUTE, anchor="middle", rot=-90, cls="lab")
# script -> models
arrow([(1046, 690), (1002, 690)], kind="setup")
lab(1024, 680, ["writes"], fill=MUTE)
# cloud -> script / engine
arrow([(1304, 616), (1214, 616)], kind="setup")
lab(1259, 606, ["GGUF files"], fill=MUTE); lab(1259, 634, ["HTTPS :443"], fill=MUTE)
arrow([(1304, 724), (1214, 724)], kind="setup")
lab(1259, 714, ["SAM .pt"], fill=MUTE); lab(1259, 742, ["HTTPS :443"], fill=MUTE)
arrow([(1304, 836), (1214, 836)], kind="setup")
lab(1259, 812, ["images,", "docker pull"], fill=MUTE); lab(1259, 854, ["HTTPS :443"], fill=MUTE)
# UI -> output
arrow([(312, 397), (232, 397)])
lab(272, 373, ["masks,", "answers"]); lab(272, 415, ["drawn in", "the page"], fill=MUTE)

# ---- badges ----
badge(592, 135, "1"); badge(760, 351 - 0, "2") if False else None
badge(744, 343, "2")
badge(1162, 351, "3") if False else None
badge(1192, 190, "3")
badge(592, 200, "4")
badge(684, 135, "5")
badge(1192, 222, "6")
badge(744, 368, "5")

# ---- steps panel ----
rect(20, 714, 650, 172, "#FAFBF9", "#DCE2DD", 1.2, 14)
text(38, 744, "One photo, step by step", size=16, weight=700)
steps = [
 ("1", "The browser posts the photo to /describe."),
 ("2", "app sends it to llm-gpu with s = 0 and gets the plant list."),
 ("3", "app masks each box with SAM 2.1 and adds cited advice."),
 ("4", "JSON comes back; the page draws the numbered masks."),
 ("5", "A question goes to /ask; app calls llm-gpu with s = 1."),
 ("6", "app checks species and count against the masks, then replies."),
]
for i, (n, s) in enumerate(steps):
    col, row = divmod(i, 3)
    x = 40 + col * 318; y = 778 + row * 34
    badge(x + 8, y - 4, n)
    # wrap at ~38 chars
    words = s.split(); lines = [""]
    for w_ in words:
        if len(lines[-1]) + len(w_) + 1 > 43: lines.append(w_)
        else: lines[-1] = (lines[-1] + " " + w_).strip()
    for k, l in enumerate(lines):
        text(x + 26, y + k * 15 - (7 if len(lines) > 1 else 0), l, size=12.5)
a('</svg>')
svg = "\n".join(out)
open(os.path.join(D, CFG["out"]), "w").write(svg)
print("svg bytes", len(svg))
