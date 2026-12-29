#!/usr/bin/env python3
"""把仓库 Markdown 生成一个无外部依赖的可离线阅读 index.html。
构建依赖：mistune>=3,<4；产物本身无依赖。
"""
from pathlib import Path
import html
import json
import re
from urllib.parse import unquote

try:
    import mistune
except ImportError as exc:
    raise SystemExit("缺少构建依赖。先运行：python3 -m pip install -r requirements-build.txt") from exc

ROOT = Path(__file__).resolve().parents[1]
md = mistune.create_markdown(plugins=["table", "strikethrough", "task_lists", "url"])
chapters = sorted((ROOT / "docs").glob("*.md"))
chapters = [ROOT / "README.md"] + chapters

# 重定向各个 MD 里的相对链接，使 index.html 内可以跳到对应章节。
labels = {p.name: f"chapter-{i:02d}" for i, p in enumerate(chapters)}
summaries = json.loads((ROOT / 'templates/chapter-summaries.json').read_text(encoding='utf-8'))
html_text = (ROOT / 'templates/reader.html').read_text(encoding='utf-8')
footer = html_text.partition("<footer>")[2].partition("</footer>")[0]
sections = []
navs = []
for i, path in enumerate(chapters):
    content = path.read_text(encoding="utf-8")
    # The README has a repository-only signature. Keep the site's existing footer once.
    if i == 0:
        body, _, tail = content.rpartition("\n---\n")
        signature = re.fullmatch(
            r"微信：`([^`]+)` · 公司官网：\[[^\]]+\]\((https://[^)]+)\) · 个人官网：\[[^\]]+\]\((https://[^)]+)\)",
            tail.strip(),
        )
        if body and signature and all(value in footer for value in signature.groups()):
            content = body
    title_match = re.search(r"^#\s+(.+)$", content, re.M)
    title = (title_match.group(1) if title_match else path.stem).strip()
    content = re.sub(r'<!--\s*andy-[\w:-]+\s*-->', '', content)
    markup = md(re.sub(r'^#\s+.+$', '', content, count=1, flags=re.M))
    def remap(match):
        raw = html.unescape(match.group(1))
        decoded = unquote(raw)
        if decoded in ("index.html", "./index.html"):
            return 'href="#chapter-00"'
        if decoded.startswith(("http://", "https://", "mailto:", "#")):
            return match.group(0)
        file_name = Path(decoded.split("#")[0]).name
        if file_name in labels:
            return f'href="#{labels[file_name]}"'
        if decoded.startswith("../") and path.parent.name == "docs":
            return f'href="{html.escape(decoded[3:], quote=True)}"'
        return match.group(0)
    markup = re.sub(r'href="([^"]+)"', remap, markup)
    markup = markup.replace('<pre>', '<pre tabindex="0">')
    short = title.partition('｜')[2] or '全书导读'
    en_title, summary = summaries.get(path.name, (short, 'Full chapter available below in Chinese.'))
    label = f'{i - 1:02d}' if i else '00'
    badge = f'CH. {label}' if i else 'INTRO'
    sections.append(
        f'<section class="chapter" id="chapter-{i:02d}" tabindex="-1" data-search="{html.escape(en_title)}">'
        f'<div class="chapter-index">{badge} / {len(chapters)-1:02d}</div>'
        f'<h2 class="chapter-title">{html.escape(short)}</h2>'
        f'<div class="en-only abstract" lang="en"><p>{html.escape(summary)}</p><b>Full chapter in Chinese ↓</b></div>'
        f'<div data-original lang="zh-CN">{markup}</div></section>'
    )
    navs.append(f'<a class="navlink" href="#chapter-{i:02d}"><span class="navnum">{label if i else "•"}</span><span>{html.escape(short)}</span></a>')

html_text = html_text.replace("__NAV__", "\n".join(navs)).replace("__CHAPTERS__", "\n".join(sections))
(ROOT / "index.html").write_text(html_text, encoding="utf-8")
print("index.html generated, chapters:", len(chapters), "bytes:", len(html_text.encode("utf-8")))
