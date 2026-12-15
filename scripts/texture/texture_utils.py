"""
Shared functions for the texture step (Step 3). This file is never run on its own:
show_texture.py and build_texture.py import these functions and call them in order.

  load_scenes()       reads scenes.json (from Step 2) and checks it has a genre and beats
  load_categories()   reads references/texture/categories.json
  show_texture()      prints the genre, the categories and the beats for the AI
  check_plan()        finds every mistake in the AI's plan
  make_textures()     turns the plan into textures.json data: times, hex colours, texture, accent
  save_textures()     writes textures.json
  save_preview()      writes texture_preview.html: every beat's background as it will look

Python 3, standard library only.
"""
import html
import json
import sys
from pathlib import Path

# ---- Settings ----
SCENES_FILE = "scenes.json"        # input, in the video's folder (from Step 2)
TEXTURES_FILE = "textures.json"    # output, in the video's folder
PREVIEW_FILE = "texture_preview.html"   # output, in the video's folder: open it in a browser
CATEGORIES_FILE = Path(__file__).resolve().parents[2] / "references" / "texture" / "categories.json"
STYLE_FILE = Path(__file__).resolve().parents[2] / "config" / "texture_style.json"
# ------------------


def utf8_console():
    """Print and read Hindi safely on Windows (no-op on Mac/Linux)."""
    for stream in (sys.stdout, sys.stdin):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def load_scenes():
    """scenes.json as a dict. None if the file is missing. ValueError if it has no genre or beats."""
    path = Path(SCENES_FILE)
    if not path.exists():
        return None
    sc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(sc.get("genre"), str) or not sc["genre"].strip():
        raise ValueError(f"{SCENES_FILE} has no 'genre'")
    if not isinstance(sc.get("beats"), list) or not sc["beats"]:
        raise ValueError(f"{SCENES_FILE} has no beats")
    return sc


def load_categories():
    """{category: {...}}. Keys starting with '_' are notes, not categories."""
    data = json.loads(CATEGORIES_FILE.read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def show_texture(sc, cats):
    """Print what the AI reads before choosing: the genre, the categories, the beats."""
    print("━━ 1. Video ━━")
    print(f"genre: {sc['genre']}")
    print(f"{len(sc['beats'])} beats, {sc['duration']}s")
    print()
    print("━━ 2. Categories (pick the nearest one to the genre) ━━")
    for name, c in cats.items():
        print(f"{name}: {c['about']}  [texture: {c['texture']}]")
        for colour, p in c["palette"].items():
            print(f"    {colour:<10} {p['mood']}")
    print()
    print("━━ 3. Beats (give each one a colour from the chosen category's palette) ━━")
    for b in sc["beats"]:
        narration = " ".join(s["narration"] for s in b["scenes"])
        print(f"{b['id']}. {b['beat']}  ({b['type']}, {b['start']:.2f}-{b['end']:.2f}s)")
        print(f"   purpose: {b['purpose']}")
        print(f"   {narration}")
    print()
    print("Two beats in a row never get the same colour.")


def check_plan(plan, sc, cats):
    """Every mistake in the plan, as a list of messages (empty = the plan is fine)."""
    if not isinstance(plan, dict) or not isinstance(plan.get("beats"), list):
        return ['the plan must be {"category": "...", "beats": [{"id": 1, "colour": "..."}, ...]}']
    errors = []
    cat = plan.get("category")
    if cat not in cats:
        errors.append(f"'category' is {cat!r}; pick the nearest of: {', '.join(cats)}")
        palette = {}
    else:
        palette = cats[cat]["palette"]
    n = len(sc["beats"])
    if len(plan["beats"]) != n:
        errors.append(f"the plan has {len(plan['beats'])} beats; scenes.json has {n}, give one entry per beat")
    prev = None
    for i, b in enumerate(plan["beats"], 1):
        if not isinstance(b, dict):
            errors.append(f"entry {i} is not an object")
            prev = None
            continue
        if b.get("id") != i:
            errors.append(f"entry {i} has id {b.get('id')!r}; ids must be 1, 2, 3, ... in order")
        colour = b.get("colour")
        if palette and colour not in palette:
            errors.append(f"beat {i}: colour {colour!r} is not in the {cat} palette ({', '.join(palette)})")
        if colour is not None and colour == prev:
            errors.append(f"beat {i}: same colour {colour!r} as beat {i - 1}; two beats in a row must differ")
        prev = colour
    return errors


def make_textures(plan, sc, cats):
    """textures.json data from a checked plan. Times come from scenes.json, colours from categories.json."""
    cat = cats[plan["category"]]
    beats = []
    for b, p in zip(sc["beats"], plan["beats"]):
        c = cat["palette"][p["colour"]]
        beats.append({"id": b["id"], "beat": b["beat"], "type": b["type"],
                      "start": b["start"], "end": b["end"],
                      "colour": p["colour"], "hex": {"colour": c["colour"], "dark": c["dark"]}})
    return {"project": sc.get("project"), "genre": sc["genre"], "category": plan["category"],
            "texture": cat["texture"], "accent": cat["accent"], "duration": sc["duration"],
            "total_beats": len(beats), "beats": beats}


def save_textures(data):
    Path(TEXTURES_FILE).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# ---- Preview (texture_preview.html) ----
# The browser draws each beat's background from the same settings the video step will use.
# It is close to the final video, not pixel-exact.

_TEXTURE_SVG = {   # svg noise filter, how it blends, how strong at texture_strength 100
    "smoke": ("<feTurbulence type='fractalNoise' baseFrequency='0.012' numOctaves='4' seed='3'/>", 300, "overlay", 0.7),
    "paper": ("<feTurbulence type='turbulence' baseFrequency='0.05 0.45' numOctaves='3' seed='7'/>", 300, "overlay", 0.5),
    "canvas": ("<feTurbulence type='fractalNoise' baseFrequency='0.35' numOctaves='2' seed='6' result='n'/>"
               "<feDiffuseLighting in='n' surfaceScale='1.6' lighting-color='white'>"
               "<feDistantLight azimuth='45' elevation='60'/></feDiffuseLighting>", 200, "overlay", 0.7),
    "frosted_glass": ("<feTurbulence type='fractalNoise' baseFrequency='0.25' numOctaves='1' seed='31'/>", 200, "soft-light", 0.9),
}
_GRAIN_SVG = ("<feTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='2' stitchTiles='stitch'/>", 200)


def _svg_url(filt, size):
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='{size}' height='{size}'><filter id='f'>{filt}"
           "<feColorMatrix type='saturate' values='0'/></filter>"
           "<rect width='100%' height='100%' filter='url(%23f)'/></svg>")
    return 'url("data:image/svg+xml;utf8,' + svg + '")'


def save_preview(data, sc):
    """Write texture_preview.html: one 9:16 tile per beat, in order, with its background."""
    style = {k: v for k, v in json.loads(STYLE_FILE.read_text(encoding="utf-8")).items() if not k.startswith("_")}
    tex = _TEXTURE_SVG.get(data["texture"])
    tex_css = ""
    if tex:
        tex_css = (f"background-image:{_svg_url(tex[0], tex[1])};background-size:cover;"
                   f"mix-blend-mode:{tex[2]};opacity:{style.get('texture_strength', 50) / 100 * tex[3]:.3f}")
    grain_css = (f"background-image:{_svg_url(*_GRAIN_SVG)};mix-blend-mode:overlay;"
                 f"opacity:{style.get('grain', 100) / 100 * 0.6:.3f}")
    first_lines = {b["id"]: b["scenes"][0]["narration"] for b in sc["beats"]}
    accent = html.escape(data["accent"])

    tiles = []
    for b in data["beats"]:
        tiles.append(
            f'<figure><div class="tile" data-c="{b["hex"]["colour"]}" data-d="{b["hex"]["dark"]}">'
            f'<canvas></canvas><div style="{html.escape(tex_css)}"></div><div style="{html.escape(grain_css)}"></div>'
            f'<div class="t">Sample <b style="color:{accent}">title</b></div></div>'
            f'<figcaption><b>{b["id"]}. {html.escape(b["colour"])}</b> · {html.escape(b["type"])} · '
            f'{b["start"]:.2f}–{b["end"]:.2f}s<br><span class="n">{html.escape(b["beat"])}</span><br>'
            f'<span class="h">{html.escape(first_lines.get(b["id"], ""))}</span></figcaption></figure>')

    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Texture preview: {html.escape(str(data.get("project") or ""))}</title>
<style>
body{{margin:0;padding:24px;background:#111;color:#ddd;font:14px/1.5 system-ui,sans-serif}}
h1{{font-size:20px;font-weight:500;margin:0 0 4px}} p.m{{margin:0 0 20px;color:#999}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:18px}}
figure{{margin:0}} .tile{{position:relative;aspect-ratio:9/16;border-radius:10px;overflow:hidden}}
.tile canvas,.tile>div{{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}}
.tile .t{{inset:auto 10px auto 10px;top:10%;height:auto;width:auto;color:#fff;font-size:17px;font-weight:600}}
figcaption{{margin-top:6px;font-size:12px;color:#aaa}} figcaption b{{color:#eee}}
.n{{color:#888}} .h{{color:#bbb}} .sw{{display:inline-block;width:12px;height:12px;border-radius:3px;vertical-align:-2px}}
</style></head><body>
<h1>{html.escape(data["genre"])} → {html.escape(data["category"])}</h1>
<p class="m">texture: {html.escape(data["texture"])} · accent <span class="sw" style="background:{accent}"></span> {accent} ·
{data["total_beats"]} beats · {data["duration"]}s · black {style.get("black")}%, grain {style.get("grain")}, texture {style.get("texture_strength")}%, corner {html.escape(str(style.get("corner")))}</p>
<div class="grid">
{chr(10).join(tiles)}
</div>
<script>
const S={json.dumps(style)};
const hx=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
const lin=c=>{{c/=255;return c<=.04045?c/12.92:Math.pow((c+.055)/1.055,2.4)}};
const srgb=c=>{{c=Math.max(0,c);c=c<=.0031308?c*12.92:1.055*Math.pow(c,1/2.4)-.055;return c*255}};
const ease=t=>t*t*(3-2*t);
const corner={{"top-right":[1,0],"top-left":[0,0],"bottom-right":[1,1],"bottom-left":[0,1]}}[S.corner]||[1,0];
document.querySelectorAll('.tile').forEach(t=>{{
  const cv=t.querySelector('canvas'),W=270,H=480;cv.width=W;cv.height=H;
  const x=cv.getContext('2d'),im=x.createImageData(W,H);
  const D=hx(t.dataset.d).map(lin),k=(S.colour_intensity??100)/100,bl=(S.black??80)/100;
  const C=hx(t.dataset.c).map(lin).map((v,i)=>D[i]+(v-D[i])*k);
  for(let j=0;j<H;j++)for(let i=0;i<W;i++){{
    const dx=(i-corner[0]*W)/(W*1.6),dy=(j-corner[1]*H)/(H*1.1);
    const f=ease(Math.min(1,Math.hypot(dx,dy)))*bl,o=(j*W+i)*4;
    for(let c=0;c<3;c++){{let v=srgb(C[c]+(D[c]-C[c])*f);if(S.dither!==false)v+=(Math.random()+Math.random()-1)*2.2;
      im.data[o+c]=Math.max(0,Math.min(255,Math.round(v)));}}
    im.data[o+3]=255;}}
  x.putImageData(im,0,0);}});
</script></body></html>
"""
    Path(PREVIEW_FILE).write_text(page, encoding="utf-8")
