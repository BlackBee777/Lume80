#!/usr/bin/env python3
"""Предпросмотр README без публикации: build/preview.html и картинка для ссылок docs/img/social.png."""

import base64
import json
import re
import sys
from pathlib import Path

import markdown
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lume80 import dotfont

BIG = 3
OUT = ROOT / "build/preview.html"
files = {}


def slug(text):
    return re.sub(r"[^\w\- ]", "", re.sub(r"<[^>]+>", "", text).strip().lower()).replace(" ", "-")


def page(name):
    html = markdown.markdown((ROOT / name).read_text(), extensions=["tables", "fenced_code", "sane_lists"])
    html = re.sub(r"<h([1-3])>(.*?)</h\1>", lambda m: f'<h{m[1]} id="{slug(m[2])}">{m[2]}</h{m[1]}>', html, flags=re.S)

    def picture(m):
        dark, light = re.search(r'srcset="([^"]+)"', m[0])[1], re.search(r'src="([^"]+)"', m[0])[1]
        rest = re.search(r"<img [^>]*>", m[0])[0].replace(f'src="{light}"', f'data-dark="{dark}" data-light="{light}"')
        files[dark] = files[light] = None
        return rest

    html = re.sub(r"<picture>.*?</picture>", picture, html, flags=re.S)
    for src in re.findall(r'<img src="([^"]+)"', html):
        files[src] = None
    html = re.sub(r'<img src="([^"]+)"', r'<img data-dark="\1" data-light="\1"', html)
    missing = [f for f in re.findall(r'href="([^"#:]+)"', html) if not (ROOT / f).exists()]
    anchors = set(re.findall(r'id="([^"]+)"', html))
    missing += ["#" + a for a in re.findall(r'href="#([^"]+)"', html) if a not in anchors]
    assert not missing, f"{name}: битые ссылки {missing}"
    return html


def dots(draw, text, y, pitch, color):
    points, width = dotfont.dots(text)
    left, r = 640 * BIG - width * pitch / 2, pitch * 0.47
    for x, row in points:
        cx, cy = left + (x + 0.5) * pitch, y + (row + 0.5) * pitch
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)


def social():
    """Картинка для ссылок 1280x640. GitHub в списках срезает по 75 пикселей сверху и снизу,
    поэтому всё важное стоит между 80 и 560."""
    hero = Image.open(ROOT / "docs/img/hero-dark.webp")
    hero.seek(50)
    board = hero.convert("RGBA").crop((14, 140, 1246, 694))
    board = board.resize((round(366 * board.width / board.height), 366), Image.LANCZOS)
    card = Image.new("RGBA", (1280 * BIG, 640 * BIG), "#1D1E20")  # буквы рисуем крупно и сглаживаем
    draw = ImageDraw.Draw(card)
    dots(draw, "LUME80", 88 * BIG, 8.2 * BIG, "#F0F1F2")
    dots(draw, "LIVE RGB FOR NUPHY WH80", 155 * BIG, 2.7 * BIG, "#A3A6AB")
    card = card.resize((1280, 640), Image.LANCZOS)
    card.alpha_composite(board, ((1280 - board.width) // 2, 194))
    card.convert("RGB").save(ROOT / "docs/img/social.png", optimize=True)


social()
ru, en = page("README.ru.md"), page("README.md")
data = {f: f"data:image/webp;base64,{base64.b64encode((ROOT / f).read_bytes()).decode()}" for f in files}
about = json.loads((ROOT / "tools/about.json").read_text())
social_src = "data:image/png;base64," + base64.b64encode((ROOT / "docs/img/social.png").read_bytes()).decode()
topics = "".join(f"<span>{t}</span>" for t in about["topics"])
OUT.parent.mkdir(exist_ok=True)
OUT.write_text(f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Предпросмотр страницы Lume80</title>
<style>
:root {{ --bg:#fff; --fg:#1f2328; --soft:#59636e; --line:#d1d9e0; --alt:#f6f8fa; --link:#0969da; --code:#818b981f; color-scheme:light }}
:root.dark {{ --bg:#0d1117; --fg:#f0f6fc; --soft:#9198a1; --line:#3d444d; --alt:#151b23; --link:#4493f8; --code:#656c7633; color-scheme:dark }}
* {{ box-sizing:border-box }}
body {{ margin:0; background:var(--bg); color:var(--fg); font:16px/1.5 -apple-system,"Segoe UI","Noto Sans",Helvetica,Arial,sans-serif }}
.bar {{ position:sticky; top:0; z-index:5; display:flex; flex-wrap:wrap; gap:8px 20px; align-items:center; padding:10px 24px; background:var(--alt); border-bottom:1px solid var(--line) }}
.bar b {{ margin-right:auto; font-weight:600 }}
.bar div {{ display:flex; border:1px solid var(--line); border-radius:8px; overflow:hidden }}
.bar button {{ font:inherit; font-size:14px; padding:5px 14px; border:0; background:transparent; color:var(--fg); cursor:pointer }}
.bar button[aria-pressed=true] {{ background:var(--fg); color:var(--bg) }}
.bar button:focus-visible {{ outline:2px solid var(--link); outline-offset:-2px }}
.wrap {{ max-width:1280px; margin:0 auto; padding:24px; display:grid; grid-template-columns:minmax(0,1fr) 296px; gap:24px }}
.narrow {{ max-width:430px; grid-template-columns:minmax(0,1fr) }}
article {{ border:1px solid var(--line); border-radius:6px; padding:32px; min-width:0; overflow-wrap:break-word }}
.narrow article {{ padding:16px }}
article[hidden] {{ display:none }}
aside h2 {{ font-size:16px; margin:0 0 8px }}
aside p {{ margin:0 0 12px }}
aside span {{ display:inline-block; margin:0 4px 6px 0; padding:0 10px; font-size:12px; line-height:22px; border-radius:2em; background:color-mix(in srgb,var(--link) 14%,transparent); color:var(--link) }}
aside img {{ width:100%; border:1px solid var(--line); border-radius:6px }}
aside small {{ color:var(--soft); display:block; margin:6px 0 20px }}
article h1 {{ font-size:2em; margin:0 0 16px }}
article h2 {{ font-size:1.5em; margin:24px 0 16px; padding-bottom:.3em; border-bottom:1px solid var(--line); scroll-margin-top:64px }}
article p,article ul,article table,article pre,article details {{ margin:0 0 16px }}
article ul {{ padding-left:2em }} article li+li {{ margin-top:.25em }}
article img {{ max-width:100%; vertical-align:middle }}
article a {{ color:var(--link) }}
article table {{ display:block; width:max-content; max-width:100%; overflow:auto; border-collapse:collapse }}
article td,article th {{ border:1px solid var(--line); padding:6px 13px }}
article tr:nth-child(2n) {{ background:var(--alt) }}
article code {{ font:85%/1.45 ui-monospace,"Noto Sans Mono",monospace; background:var(--code); padding:.2em .4em; border-radius:6px }}
article pre {{ background:var(--alt); padding:16px; border-radius:6px; overflow:auto }} article pre code {{ background:none; padding:0 }}
summary {{ cursor:pointer }}
@media (max-width:1011px) {{ .wrap {{ grid-template-columns:minmax(0,1fr) }} }}
</style></head><body>
<div class="bar"><b>Предпросмотр, ещё не опубликовано</b>
<div data-set="theme"><button data-v="dark">Тёмная</button><button data-v="light">Светлая</button></div>
<div data-set="lang"><button data-v="ru">Русский</button><button data-v="en">English</button></div>
<div data-set="width"><button data-v="wide">Компьютер</button><button data-v="narrow">Телефон</button></div></div>
<div class="wrap"><main><article id="ru">{ru}</article><article id="en" hidden>{en}</article></main>
<aside><h2>Описание и метки для поиска</h2><p>{about["description"]}</p><p>{topics}</p>
<h2>Картинка, когда ссылкой делятся</h2><img src="{social_src}" alt="Lume80 и светящаяся клавиатура"><small>Reddit, Discord и Telegram покажут её рядом со ссылкой.</small></aside></div>
<script>
const files={json.dumps(data)};
const state={{theme:'dark',lang:'ru',width:'wide'}};
function show(){{
  document.documentElement.classList.toggle('dark',state.theme==='dark');
  document.documentElement.lang=state.lang;
  for(const l of ['ru','en'])document.getElementById(l).hidden=l!==state.lang;
  document.querySelector('.wrap').classList.toggle('narrow',state.width==='narrow');
  for(const i of document.querySelectorAll('article:not([hidden]) img[data-dark]')){{
    const f=i.dataset[state.theme]; if(i.dataset.now!==f){{i.dataset.now=f;i.src=files[f]}}}}
  for(const g of document.querySelectorAll('[data-set]'))for(const b of g.children)b.setAttribute('aria-pressed',state[g.dataset.set]===b.dataset.v);
}}
document.querySelector('.bar').onclick=e=>{{const v=e.target.dataset.v;if(v){{state[e.target.parentNode.dataset.set]=v;show()}}}};
document.addEventListener('click',e=>{{const a=e.target.closest('article a');if(!a)return;const h=a.getAttribute('href');
  if(h==='README.md'||h==='README.ru.md'){{e.preventDefault();state.lang=h==='README.md'?'en':'ru';show();scrollTo(0,0)}}
  else if(h[0]!=='#'&&!h.startsWith('http'))e.preventDefault()}});
show();
</script></body></html>""")
print(f"{OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1e6:.1f} МБ, картинок {len(data)}, ссылки целы")
