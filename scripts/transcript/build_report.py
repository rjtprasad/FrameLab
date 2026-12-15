"""
Makes timeline_report.html: every word and pause in order, with the voice-over and karaoke text,
so the user can hear whether the times match. This file is never run on its own:
check_transcript.py imports build_report().
"""
import base64
import html
import json

MIME = {".mp3": "audio/mpeg", ".mpeg": "audio/mpeg", ".mpga": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4",
        ".mp4": "audio/mp4", ".flac": "audio/flac", ".ogg": "audio/ogg", ".webm": "audio/webm"}
LINE_WORDS = 8        # most words in one karaoke line
MIN_SHOW = 0.2        # a word stays highlighted at least this long (seconds), so a short one doesn't flash
WHY = {"in a pause": "pause mein tha", "too long": "bahut lamba tha", "too short": "bahut chhota tha"}

PAGE = """<!DOCTYPE html>
<html lang="hi" translate="no" class="notranslate"><head><meta name="google" content="notranslate"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Timeline report: __PROJECT__</title><style>
body{margin:0;background:#1b1b1b;color:#eee;font:16px/1.5 "Segoe UI","Nirmala UI",sans-serif}
main{max-width:860px;margin:auto;padding:24px 16px 80px}h1{font-size:24px;margin:0 0 6px}p{margin:6px 0;color:#c4c4c4}
.key{color:#1b1b1b;background:#f2b134;padding:1px 8px}.key.f{color:#eee;background:#1f4a35}.warn{color:#ffb4a8}
.bar{position:sticky;top:0;background:#1b1b1b;padding:12px 0;border-bottom:1px solid #444;z-index:2}audio{width:100%;display:block;margin-bottom:10px}
#k{min-height:2.9em;display:flex;flex-wrap:wrap;align-content:center;justify-content:center;gap:2px 8px;font-size:clamp(20px,3.6vw,28px);font-weight:600;line-height:1.45;margin-bottom:10px;border:2px solid #444;border-radius:8px;padding:4px 8px}
#k span{color:#fff;padding:0 6px;border-radius:6px;cursor:pointer}#k .on{background:#e0a100;text-shadow:0 0 3px #000,0 0 3px #000,0 1px 2px #000}
button{background:#333;color:#eee;border:1px solid #666;border-radius:6px;padding:6px 12px;font:inherit;cursor:pointer;margin-right:6px}button.on{background:#eee;color:#111}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th{text-align:left;padding:10px 12px}td{padding:7px 12px;border-top:1px solid #333}
tr[data-s]{cursor:pointer}.n{font-size:18px}small{display:block;color:#b9d8c8}
.pause td{background:#f2b134;color:#1b1b1b;font-weight:600}.fixed td{background:#1f4a35}
tr.now td{box-shadow:inset 0 2px #6cc5ff,inset 0 -2px #6cc5ff}
.only .word:not(.fixed):not(.near),.only .pause:not(.near),.ponly .word{display:none}
</style></head><body><main><h1>Timeline report: __PROJECT__</h1>
<p>__SUMMARY__</p>
<p><b class="key">Peela</b> = pause &nbsp; <b class="key f">Hara</b> = code ne is word ka time theek kiya</p>
__WARNINGS__
<p>Kisi bhi row par click karo, sirf utna hissa bajega. Karaoke text ke word par click karo, wahan se aage bajega.</p>
<div class="bar"><audio controls src="data:__MIME__;base64,__AUDIO__"></audio><div id="k"></div>
<button data-v="" class="on">Poori timeline</button><button data-v="only">Sirf theek kiye hue</button><button data-v="ponly">Sirf pauses</button></div>
<table><thead><tr><th>#</th><th>Time</th><th>Kya hai</th><th>Lambai</th><th>Result</th></tr></thead><tbody>
__ROWS__
</tbody></table></main><script>
const a=document.querySelector("audio"),R=[...document.querySelectorAll("tr[data-s]")],T=document.querySelector("table");
const L=__LINES__,K=document.getElementById("k");let stop=null,cur=-1;   // line: [start, end, word, highlight ends]
function kar(t){let i=0;while(i+1<L.length&&t>=L[i+1][0][0])i++;
if(i!==cur){cur=i;K.replaceChildren(...L[i].map(w=>{const x=document.createElement("span");x.textContent=w[2];
x.onclick=()=>{stop=null;a.currentTime=w[0];a.play()};return x}))}
L[i].forEach((w,j)=>{K.children[j].className=t>=w[0]&&t<w[3]?"on":""})}
R.forEach((r,i)=>{if(r.classList.contains("fixed"))[i-1,i+1,i+2].forEach(j=>R[j]&&R[j].classList.add("near"));
r.onclick=()=>{a.currentTime=+r.dataset.s;stop=+r.dataset.e;a.play()}});
a.onseeking=()=>{if(stop!==null&&a.currentTime>stop)stop=null};
setInterval(()=>{if(stop!==null&&a.currentTime>=stop){a.pause();stop=null}},10);
(function f(){const t=a.currentTime;kar(t);
if(!a.paused)R.forEach(r=>r.classList.toggle("now",t>=+r.dataset.s&&t<+r.dataset.e));requestAnimationFrame(f)})();
document.querySelectorAll("button").forEach(b=>b.onclick=()=>{T.className=b.dataset.v;
document.querySelectorAll("button").forEach(x=>x.classList.toggle("on",x===b))});
</script></body></html>
"""


def karaoke_lines(words, pauses):
    """Lines of [start, end, word, when its highlight ends]. A pause always starts a new line.
    The highlight stays until the next word starts, unless a pause comes in between."""
    groups = [[]]
    for i, w in enumerate(words):
        nxt = words[i + 1]["start"] if i + 1 < len(words) else None
        pause = nxt is None or any(w["start"] < p["end"] and p["start"] < nxt for p in pauses)
        until = max(w["end"], w["start"] + MIN_SHOW) if pause else nxt
        groups[-1].append([w["start"], w["end"], w["word"], round(min(until, nxt) if nxt else until, 2)])
        if pause:
            groups.append([])
    lines = []
    for g in filter(None, groups):
        parts = -(-len(g) // LINE_WORDS)
        size = -(-len(g) // parts)
        lines += [g[i:i + size] for i in range(0, len(g), size)]
    return lines


def build_report(transcript, fixes, warnings, audio_path):
    """The whole page as text. fixes: {word id: {start, end, why}} with the time before the fix."""
    words, pauses = transcript["words"], transcript["pauses"]
    items = [(w["start"], 0, w) for w in words] + [(p["start"], 1, {**p, "id": i}) for i, p in enumerate(pauses, 1)]
    rows = []
    for start, is_pause, x in sorted(items, key=lambda t: t[:2]):
        if is_pause:
            cls, number, name, result = "pause", "", f"pause {x['id']}", ""
        else:
            cls, number, name, result = "word", x["id"], html.escape(x["word"]), "✅"
            if x["id"] in fixes:
                f = fixes[x["id"]]
                cls += " fixed"
                why = ", ".join(WHY.get(y, y) for y in f["why"].split(", "))
                result = f"🔧 {why} <small>pehle {f['start']:.2f}–{f['end']:.2f}</small>"
        rows.append(f'<tr class="{cls}" data-s="{start:.2f}" data-e="{x["end"]:.2f}"><td>{number}</td>'
                    f'<td>{start:.2f}–{x["end"]:.2f}</td><td class="n">{name}</td>'
                    f'<td>{x["end"] - start:.2f} s</td><td>{result}</td></tr>')
    summary = (f"{len(words)} words (wav2vec2) aur {len(pauses)} pauses (ffmpeg). "
               f"{len(fixes)} words ka time code ne theek kiya. Ab koi word pause mein nahi hai.")
    page = PAGE
    for tag, value in (("__PROJECT__", html.escape(transcript["metadata"]["project"])), ("__SUMMARY__", summary),
                       ("__WARNINGS__", "\n".join(f'<p class="warn">⚠ {html.escape(w)}</p>' for w in warnings)),
                       ("__MIME__", MIME.get(audio_path.suffix.lower(), "audio/mpeg")), ("__ROWS__", "\n".join(rows)),
                       ("__LINES__", json.dumps(karaoke_lines(words, pauses), ensure_ascii=False).replace("<", "\\u003c")),
                       ("__AUDIO__", base64.b64encode(audio_path.read_bytes()).decode())):
        page = page.replace(tag, value)
    return page
