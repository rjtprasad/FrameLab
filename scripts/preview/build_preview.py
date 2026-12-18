"""
TEMPORARY preview (until the editor exists): plays the voice-over with the texture background,
the titles and the captions together, as they will roughly look in the video. Run it from the
video's folder:

    python <SKILL_DIR>/scripts/preview/build_preview.py

It reads textures.json (Step 3), captions.json (Step 6), titles.json (Step 7), the voice-over and
config/texture_style.json, caption_style.json and title_style.json, and writes preview.html.
Anything missing is left out (at least textures.json is needed). Fonts come from assets/fonts
(font_file in the configs, copied into the page), so it works offline. Close to the final video, not pixel-exact.

Output (first word):
  DONE         preview.html saved
  NO_TEXTURES  textures.json is missing: run Step 3
  ERROR        something could not be read

Python 3, standard library only.
"""
import base64
import html
import json
import sys
from pathlib import Path
from urllib.parse import quote

SKILL = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SKILL / "scripts" / "texture"))
from texture_utils import _TEXTURE_SVG, _GRAIN_SVG, _svg_url  # noqa: E402

OUT_FILE = "preview.html"
AUDIO_EXT = (".mp3", ".wav", ".m4a")


def read_json(path):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def plain(d):
    return {k: v for k, v in (d or {}).items() if not k.startswith("_")}


def main():
    for s in (sys.stdout,):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    try:
        tx = read_json("textures.json")
        if tx is None:
            print("NO_TEXTURES textures.json not found in this folder: run Step 3")
            sys.exit(1)
        caps = read_json("captions.json")
        titles = read_json("titles.json")
        sc = read_json("scenes.json")
        tex_style = plain(read_json(SKILL / "config" / "texture_style.json"))
        cap_style = plain(read_json(SKILL / "config" / "caption_style.json"))
        title_style = plain(read_json(SKILL / "config" / "title_style.json"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"ERROR could not read the input: {e}")
        sys.exit(1)

    audio = next((f.name for f in sorted(Path.cwd().iterdir()) if f.suffix.lower() in AUDIO_EXT), None)
    scenes = [{"scene": s["scene"], "start": s["start"], "end": s["end"], "idea": s.get("idea", "")}
              for b in (sc or {}).get("beats", []) for s in b.get("scenes", [])]

    tex = _TEXTURE_SVG.get(tx.get("texture"))
    tex_css = ""
    if tex:
        tex_css = (f"background-image:{_svg_url(tex[0], tex[1])};background-size:cover;"
                   f"mix-blend-mode:{tex[2]};opacity:{tex_style.get('texture_strength', 50) / 100 * tex[3]:.3f}")
    grain_css = (f"background-image:{_svg_url(*_GRAIN_SVG)};mix-blend-mode:overlay;"
                 f"opacity:{tex_style.get('grain', 100) / 100 * 0.6:.3f}")

    # fonts: the files in assets/fonts (font_file in the configs), copied into the page
    # (browsers block fonts read from file://). A missing file leaves the browser's own font.
    faces, missing_fonts = [], []
    for st, family in ((title_style, "TitleFont"), (cap_style, "CaptionFont")):
        f = SKILL / st.get("font_file", "")
        if st.get("font_file") and f.is_file():
            data = base64.b64encode(f.read_bytes()).decode()
            faces.append(f"@font-face{{font-family:'{family}';src:url(data:font/ttf;base64,{data})}}")
        else:
            missing_fonts.append(st.get("font_file") or "font_file")
    font_tags = f"<style>{''.join(faces)}</style>" if faces else ""

    data = {"beats": tx["beats"], "captions": (caps or {}).get("pages", []), "titles": (titles or {}).get("titles", []),
            "scenes": scenes, "tex": tex_style, "cap": cap_style, "title": title_style}
    missing = [n for n, v in (("captions.json", caps), ("titles.json", titles), ("voice-over", audio)) if not v] + missing_fonts
    note = f"Not found: {', '.join(missing)}." if missing else ""
    audio_tag = f'<audio id="au" controls src="{html.escape(quote(audio))}"></audio>' if audio else '<audio id="au"></audio>'

    page = PAGE.replace("__TITLE__", html.escape(str(tx.get("project", ""))))
    page = page.replace("__FONTS__", font_tags)
    page = page.replace("__TEX__", html.escape(tex_css)).replace("__GRAIN__", html.escape(grain_css))
    page = page.replace("__AUDIO__", audio_tag).replace("__NOTE__", html.escape(note))
    page = page.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    Path(OUT_FILE).write_text(page, encoding="utf-8")
    print(f"DONE {OUT_FILE}: {len(data['titles'])} titles, {len(data['captions'])} caption pages, "
          f"{len(tx['beats'])} beats" + (f" ({note})" if note else ""))


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Preview: __TITLE__</title>
__FONTS__
<style>
body{margin:0;background:#111;color:#ddd;font:14px/1.5 system-ui,sans-serif;display:flex;gap:28px;padding:20px;box-sizing:border-box;height:100vh}
#wrap{flex:none;position:relative;overflow:hidden;border-radius:12px;background:#000}
#stage{position:absolute;left:0;top:0;width:1080px;height:1920px;transform-origin:0 0;overflow:hidden}
#stage canvas,.ov{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
#stage canvas{transition:none}
#title{position:absolute;display:none}
#title .ln{display:block;white-space:nowrap;line-height:1.02;text-transform:uppercase;-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent;transform-origin:0 50%}
#cap{position:absolute;left:0;right:0;text-align:center;display:none}
#cap .ln{display:block;white-space:nowrap;line-height:1.25}
#cap .w{display:inline-block;margin:0 .2em;transition:transform .08s,color .08s}
#side{flex:1;min-width:0;display:flex;flex-direction:column;gap:10px}
#side h1{font-size:18px;font-weight:500;margin:0}
#info{color:#aaa;font-variant-numeric:tabular-nums}
audio{width:100%}
#list{overflow:auto;flex:1;border-top:1px solid #333;padding-top:6px}
.row{padding:4px 6px;border-radius:6px;cursor:pointer;color:#bbb;font-size:13px}
.row:hover{background:#222}.row.on{background:#2a2a2a;color:#fff}
.row b{color:#f2c14e;font-weight:600}
.note{color:#e88}
</style></head><body>
<div id="wrap"><div id="stage">
<div id="bgs"></div><div class="ov" style="__TEX__"></div><div class="ov" style="__GRAIN__"></div>
<div id="title"></div><div id="cap"></div>
</div></div>
<div id="side">
<h1>Preview: __TITLE__ <span style="color:#777;font-size:13px">(temporary, until the editor is ready)</span></h1>
<div class="note">__NOTE__</div>
__AUDIO__
<div id="info">0.00s</div>
<div id="list"></div>
</div>
<script>
const D=__DATA__, S=D.tex, C=D.cap, T=D.title;
const W=1080,H=1920, stage=document.getElementById('stage'), wrap=document.getElementById('wrap');
function fit(){const h=window.innerHeight-40, k=h/H; wrap.style.width=W*k+'px'; wrap.style.height=h+'px'; stage.style.transform=`scale(${k})`;}
addEventListener('resize',fit); fit();

// ---- backgrounds: one canvas per beat, same drawing as texture_preview.html ----
const hx=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
const lin=c=>{c/=255;return c<=.04045?c/12.92:Math.pow((c+.055)/1.055,2.4)};
const srgb=c=>{c=Math.max(0,c);c=c<=.0031308?c*12.92:1.055*Math.pow(c,1/2.4)-.055;return c*255};
const ease=t=>t*t*(3-2*t);
const corner={"top-right":[1,0],"top-left":[0,0],"bottom-right":[1,1],"bottom-left":[0,1]}[S.corner]||[1,0];
const bgs=D.beats.map(b=>{
  const cv=document.createElement('canvas'),w=270,h=480;cv.width=w;cv.height=h;
  const x=cv.getContext('2d'),im=x.createImageData(w,h);
  const Dk=hx(b.hex.dark).map(lin),k=(S.colour_intensity??100)/100,bl=(S.black??80)/100;
  const Cc=hx(b.hex.colour).map(lin).map((v,i)=>Dk[i]+(v-Dk[i])*k);
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const dx=(i-corner[0]*w)/(w*1.6),dy=(j-corner[1]*h)/(h*1.1);
    const f=ease(Math.min(1,Math.hypot(dx,dy)))*bl,o=(j*w+i)*4;
    for(let c=0;c<3;c++){let v=srgb(Cc[c]+(Dk[c]-Cc[c])*f);if(S.dither!==false)v+=(Math.random()+Math.random()-1)*2.2;
      im.data[o+c]=Math.max(0,Math.min(255,Math.round(v)));}
    im.data[o+3]=255;}
  x.putImageData(im,0,0); cv.style.opacity=0; document.getElementById('bgs').appendChild(cv); return cv;});
function drawBg(t){
  const fade=S.fade_seconds||1.2;
  // later beats lie on top: each fades in over the one before it, centred on its start
  D.beats.forEach((b,i)=>{
    const o=i===0?1:(t-(b.start-fade/2))/fade;
    bgs[i].style.opacity=Math.max(0,Math.min(1,o));});
}

// ---- title ----
const tEl=document.getElementById('title');
tEl.style.left=T.left+'px'; tEl.style.top=T.top+'px'; tEl.style.fontFamily=`'TitleFont',Impact,sans-serif`;
tEl.style.filter=`drop-shadow(${T.shadow||'0 8px 18px rgba(0,0,0,.7)'})`;
const maxW=W*(T.max_width_percent||75)/100-T.left;
function lighter(h,k){return '#'+hx(h).map(v=>Math.round(v+(255-v)*k).toString(16).padStart(2,'0')).join('')}
let shownTitle=null;
function drawTitle(t){
  const ti=D.titles.find(x=>t>=x.start&&t<x.end)||null;
  if(ti!==shownTitle){
    shownTitle=ti; tEl.innerHTML='';
    if(ti){
      const top=ti.colour==='white'?T.default_colour:lighter(ti.hex,0.45), bot=ti.colour==='white'?(T.gradient_bottom||T.default_colour):ti.hex;
      ti.lines.forEach((ln,i)=>{const d=document.createElement('span');d.className='ln';d.textContent=ln.text;
        d.style.fontSize=(ln.size==='big'?T.big_size:T.small_size)+'px';
        if(i>0)d.style.marginTop=(T.line_gap||0)+'px';
        d.style.backgroundImage=`linear-gradient(180deg,${top},${bot})`; tEl.appendChild(d);});
      tEl.style.display='block';
      tEl.querySelectorAll('.ln').forEach(d=>{const w=d.scrollWidth; if(w>maxW){d.style.fontSize=parseFloat(d.style.fontSize)*maxW/w+'px';}});
    } else tEl.style.display='none';
  }
  if(ti){const a=Math.min(1,(t-ti.start)/0.15); tEl.style.opacity=a; tEl.style.transform=`scale(${0.92+0.08*a})`;}
}

// ---- captions ----
const cEl=document.getElementById('cap');
cEl.style.bottom=(H-C.bottom_y)+'px'; cEl.style.fontFamily=`'CaptionFont',sans-serif`;
cEl.style.fontSize=C.font_size+'px'; cEl.style.color=C.colour;
(function(){const o=C.outline_px||0, sh=[];
  for(let a=0;a<16;a++){const r=a*Math.PI/8; sh.push(`${(Math.cos(r)*o).toFixed(1)}px ${(Math.sin(r)*o).toFixed(1)}px 0 ${C.outline_colour}`);}
  if(C.shadow)sh.push('0 6px 14px rgba(0,0,0,.6)'); cEl.style.textShadow=sh.join(',');})();
let shownPage=null;
function drawCap(t){
  const pg=D.captions.find(p=>t>=p.start&&t<p.end)||null;
  if(pg!==shownPage){
    shownPage=pg; cEl.innerHTML='';
    if(pg){pg.lines.forEach(line=>{const d=document.createElement('span');d.className='ln';
      line.forEach(w=>{const s=document.createElement('span');s.className='w';s.textContent=w.text;s._w=w;d.appendChild(s);});
      cEl.appendChild(d);}); cEl.style.display='block';}
    else cEl.style.display='none';
  }
  if(pg)cEl.querySelectorAll('.w').forEach(s=>{const on=t>=s._w.start&&t<s._w.end;
    s.style.color=on?C.highlight_colour:C.colour; s.style.transform=on?`scale(${C.highlight_scale||1})`:'none';});
}

// ---- side list: scenes with their titles ----
const list=document.getElementById('list'), rows=[];
(D.scenes.length?D.scenes:D.beats.map(b=>({scene:b.id,start:b.start,end:b.end,idea:b.beat}))).forEach(s=>{
  const r=document.createElement('div');r.className='row';
  const tt=D.titles.filter(x=>x.start>=s.start&&x.start<s.end).map(x=>x.lines.map(l=>l.text).join(' / '));
  r.innerHTML=`${s.scene}. <span style="color:#777">${s.start.toFixed(1)}s</span> ${s.idea.replace(/</g,'&lt;')}`+(tt.length?` &nbsp;<b>${tt.join(' · ').replace(/</g,'&lt;')}</b>`:'');
  r.onclick=()=>{au.currentTime=s.start+0.01; au.play();}; r._s=s; list.appendChild(r); rows.push(r);});

const au=document.getElementById('au'), info=document.getElementById('info');
function frame(ts){
  let t=au.currentTime||0;
  drawBg(t); drawTitle(t); drawCap(t);
  const sc=rows.find(r=>t>=r._s.start&&t<r._s.end);
  rows.forEach(r=>r.classList.toggle('on',r===sc));
  info.textContent=`${t.toFixed(2)}s`+(sc?` · scene ${sc._s.scene}`:'');
  requestAnimationFrame(frame);}
requestAnimationFrame(frame);
document.fonts.ready.then(()=>{shownTitle=undefined;shownPage=undefined;});   // re-measure once the fonts are in
addEventListener('keydown',e=>{if(e.code==='Space'&&e.target.tagName!=='AUDIO'){e.preventDefault();au.paused?au.play():au.pause();}});
</script></body></html>
"""

if __name__ == "__main__":
    main()
