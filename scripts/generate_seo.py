#!/usr/bin/env python3
"""
一杯拿鐵 A Latte — 全自動 SEO 獨立書頁與 Sitemap 產生器
每次修改 index.html 並推送至 GitHub 後，GitHub Actions 會自動執行此腳本：
1. 讀取 index.html 內的 NOVELS 書單資料
2. 為每本小說產出獨立靜態網頁 books/{id}.html（含專屬標題、簡介、OG 預覽圖與 Book 結構化資料）
3. 自動更新全站 sitemap.xml 與 robots.txt
"""
import html
import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import quote

SITE_URL = "https://elaine202508.github.io/a-latte"
SITE_NAME = "一杯拿鐵 A Latte"
SHOPEE_URL = "https://tw.shp.ee/zGseYJ9R"
RUTEN_URL = "https://www.ruten.com.tw/store/p0970162900710/"

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX_PATH = os.path.join(ROOT_DIR, "index.html")
BOOKS_DIR = os.path.join(ROOT_DIR, "books")
SITEMAP_PATH = os.path.join(ROOT_DIR, "sitemap.xml")
ROBOTS_PATH = os.path.join(ROOT_DIR, "robots.txt")


def extract_novels(index_html: str) -> list:
    m = re.search(r"const\s+NOVELS\s*=\s*(\[[\s\S]*?\])\s*;", index_html)
    if not m:
        raise RuntimeError("無法在 index.html 中找到 const NOVELS = [...] 陣列")
    return json.loads(m.group(1))


def first_chinese_alias(aliases: str) -> str:
    if not aliases:
        return ""
    parts = [p.strip() for p in re.split(r"[/／、,，|\s]+", aliases) if p.strip()]
    for p in parts:
        if re.search(r"[\u4e00-\u9fff]", p):
            return p
    return ""


def clean_one_line(text: str, max_len: int = 155) -> str:
    s = re.sub(r"\s+", " ", (text or "")).strip()
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip() + "…"
    return s


def render_book_page(novel: dict, all_novels: list) -> str:
    nid = novel["id"]
    title = novel["title"]
    aliases = novel.get("aliases", "") or ""
    korean_title = novel.get("koreanTitle", "") or ""
    author = novel.get("author", "") or ""
    genre = novel.get("genre", "") or ""
    tags = novel.get("tags", []) or []
    synopsis = novel.get("synopsis", "") or ""
    trial_url = novel.get("trialUrl", "") or ""
    cover_rel = novel.get("cover", f"covers/{nid}.jpg")

    page_url = f"{SITE_URL}/books/{nid}.html"
    cover_abs = f"{SITE_URL}/{cover_rel}"

    zh_alias = first_chinese_alias(aliases)
    if zh_alias and zh_alias != title and zh_alias not in title:
        seo_title = f"{title}（{zh_alias}）｜韓國小說簡介與免費試閱｜{SITE_NAME}"
    else:
        seo_title = f"{title}｜韓國小說簡介與免費試閱｜{SITE_NAME}"

    desc_prefix = f"{title}"
    if zh_alias and zh_alias not in title:
        desc_prefix += f"（又名：{zh_alias}）"
    if author:
        desc_prefix += f"，作者 {author}"
    if korean_title:
        desc_prefix += f"（{korean_title}）"
    desc_prefix += "。"
    meta_desc = clean_one_line(desc_prefix + synopsis, 158)

    kw_list = [title]
    if aliases:
        kw_list.extend([p.strip() for p in re.split(r"[/／、,，]+", aliases) if p.strip()])
    if korean_title:
        kw_list.append(korean_title)
    if author:
        kw_list.append(author)
    if genre:
        kw_list.append(genre)
    kw_list.extend(tags)
    kw_list.extend(["韓國小說", "繁中精校", "免費試閱", "一杯拿鐵"])
    keywords = ", ".join(dict.fromkeys(kw_list))

    alt_names = [p.strip() for p in re.split(r"[/／、,，]+", aliases) if p.strip()]
    if korean_title:
        alt_names.append(korean_title)

    book_ld = {
        "@context": "https://schema.org",
        "@type": "Book",
        "name": title,
        "url": page_url,
        "image": cover_abs,
        "inLanguage": "zh-Hant",
        "genre": genre,
        "description": clean_one_line(synopsis, 300),
    }
    if alt_names:
        book_ld["alternateName"] = alt_names
    if author:
        book_ld["author"] = {"@type": "Person", "name": author}

    breadcrumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": f"{SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "全場書單", "item": f"{SITE_URL}/#catalog"},
            {"@type": "ListItem", "position": 3, "name": title, "item": page_url},
        ],
    }

    paras = [p.strip() for p in re.split(r"\n{2,}", synopsis) if p.strip()]
    synopsis_html = "\n".join(
        f'          <p>{html.escape(p).replace(chr(10), "<br>")}</p>' for p in paras
    )

    tags_html = "\n".join(
        f'          <a href="../index.html#tag={quote(t)}" class="tag-link">#{html.escape(t)}</a>'
        for t in tags
    )

    same_author = [n for n in all_novels if n["id"] != nid and author and n.get("author") == author]
    same_genre = [
        n for n in all_novels
        if n["id"] != nid and n.get("genre") == genre and n not in same_author
    ][:6]

    related_sections = []
    if same_author:
        items = "\n".join(
            f'            <li><a href="{n["id"]}.html" class="rel-link"><span class="rel-id">{html.escape(n["id"])}</span> {html.escape(n["title"])}</a></li>'
            for n in same_author
        )
        related_sections.append(
            f'\n      <section class="related-block">\n'
            f'        <h2 class="section-label">同作者作品（{html.escape(author)}）</h2>\n'
            f'        <ul class="rel-list">\n{items}\n        </ul>\n      </section>'
        )

    if same_genre:
        items = "\n".join(
            f'            <li><a href="{n["id"]}.html" class="rel-link"><span class="rel-id">{html.escape(n["id"])}</span> {html.escape(n["title"])}</a></li>'
            for n in same_genre
        )
        related_sections.append(
            f'\n      <section class="related-block">\n'
            f'        <h2 class="section-label">更多{html.escape(genre)}推薦</h2>\n'
            f'        <ul class="rel-list">\n{items}\n        </ul>\n      </section>'
        )

    related_html = "\n".join(related_sections)

    aliases_block = f'          <p class="aliases">別名：{html.escape(aliases)}</p>' if aliases else ""
    korean_block = f'          <p class="korean-title">{html.escape(korean_title)}</p>' if korean_title else ""
    author_block = (
        f'          <p class="author-line">作者：<a href="../index.html#author={quote(author)}" class="author-link">{html.escape(author)}</a></p>'
        if author
        else ""
    )
    trial_btn = (
        f'          <a href="{html.escape(trial_url)}" target="_blank" rel="noopener noreferrer" class="trial-btn">免費試閱（15 頁 PDF）</a>'
        if trial_url
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(seo_title)}</title>
  <meta name="description" content="{html.escape(meta_desc)}">
  <meta name="keywords" content="{html.escape(keywords)}">
  <link rel="canonical" href="{html.escape(page_url)}">
  <meta property="og:type" content="book">
  <meta property="og:site_name" content="{html.escape(SITE_NAME)}">
  <meta property="og:title" content="{html.escape(seo_title)}">
  <meta property="og:description" content="{html.escape(meta_desc)}">
  <meta property="og:url" content="{html.escape(page_url)}">
  <meta property="og:image" content="{html.escape(cover_abs)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{html.escape(seo_title)}">
  <meta name="twitter:description" content="{html.escape(meta_desc)}">
  <meta name="twitter:image" content="{html.escape(cover_abs)}">
  <script type="application/ld+json">{json.dumps(book_ld, ensure_ascii=False)}</script>
  <script type="application/ld+json">{json.dumps(breadcrumb_ld, ensure_ascii=False)}</script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@400;500&family=Noto+Sans+KR:wght@300;400&family=Noto+Sans+TC:wght@300;400;500&family=Noto+Serif+TC:wght@400;500&display=swap');
    :root {{
      --bg-canvas: #EFECE6;
      --line: rgba(53, 65, 67, 0.13);
      --line-strong: rgba(53, 65, 67, 0.28);
      --ink-title: #354143;
      --ink-body: #4A5557;
      --ink-muted: #7C8787;
      --accent: #7E8D85;
      --accent-hover: #697870;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: var(--bg-canvas);
      color: var(--ink-body);
      font-family: 'Noto Sans TC', 'Noto Sans KR', sans-serif;
      font-weight: 300;
      line-height: 1.8;
      -webkit-font-smoothing: antialiased;
    }}
    .wrap {{
      max-width: 960px;
      margin: 0 auto;
      padding: 0 22px 64px;
    }}
    header {{
      text-align: center;
      padding: 36px 0 20px;
      border-bottom: 1px solid var(--line);
    }}
    .brand-zh {{
      display: block;
      font-family: 'Noto Serif TC', serif;
      font-size: 28px;
      letter-spacing: 0.28em;
      color: var(--ink-title);
      text-decoration: none;
    }}
    .brand-en {{
      display: block;
      font-family: 'Cormorant Garamond', serif;
      font-size: 13px;
      letter-spacing: 0.26em;
      color: var(--ink-muted);
      margin-top: 4px;
      text-decoration: none;
    }}
    nav.top-nav {{
      display: flex;
      justify-content: center;
      flex-wrap: wrap;
      gap: 22px;
      padding: 14px 0;
      border-bottom: 1px solid var(--line);
      font-size: 13px;
      letter-spacing: 0.14em;
    }}
    nav.top-nav a {{
      color: var(--ink-title);
      text-decoration: none;
      transition: opacity 0.2s;
    }}
    nav.top-nav a:hover {{ opacity: 0.65; }}
    .back-bar {{
      padding: 18px 0 8px;
      font-size: 13px;
    }}
    .back-bar a {{
      color: var(--ink-muted);
      text-decoration: none;
    }}
    .back-bar a:hover {{ color: var(--ink-title); }}
    .book-grid {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 28px;
      padding: 20px 0 36px;
      border-bottom: 1px solid var(--line);
    }}
    @media (min-width: 768px) {{
      .book-grid {{
        grid-template-columns: 280px 1fr;
        gap: 44px;
        align-items: start;
      }}
    }}
    .cover-col {{
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 16px;
    }}
    .cover-img {{
      width: 220px;
      max-width: 100%;
      aspect-ratio: 2 / 3;
      object-fit: cover;
      border-radius: 6px;
      border: 1px solid var(--line);
    }}
    @media (min-width: 768px) {{
      .cover-img {{ width: 260px; }}
    }}
    .trial-btn {{
      display: inline-block;
      background: var(--accent);
      color: #F7F5F0;
      text-decoration: none;
      font-size: 13px;
      letter-spacing: 0.14em;
      padding: 10px 26px;
      border-radius: 999px;
      transition: background 0.2s;
    }}
    .trial-btn:hover {{ background: var(--accent-hover); }}
    .meta-kicker {{
      font-size: 12px;
      letter-spacing: 0.16em;
      color: var(--ink-muted);
      margin-bottom: 8px;
    }}
    h1.book-title {{
      font-family: 'Noto Serif TC', serif;
      font-size: 26px;
      font-weight: 500;
      color: var(--ink-title);
      line-height: 1.4;
      margin-bottom: 8px;
    }}
    .korean-title {{
      font-family: 'Noto Sans KR', sans-serif;
      font-size: 14px;
      color: var(--ink-muted);
      margin-bottom: 6px;
    }}
    .aliases {{
      font-size: 13px;
      color: var(--ink-muted);
      margin-bottom: 8px;
    }}
    .author-line {{
      font-size: 14px;
      color: var(--ink-body);
      margin-bottom: 20px;
    }}
    .author-link {{
      color: var(--ink-title);
      text-decoration: none;
      border-bottom: 1px solid var(--line-strong);
      padding-bottom: 1px;
    }}
    .author-link:hover {{ opacity: 0.7; }}
    .section-label {{
      font-family: 'Noto Serif TC', serif;
      font-size: 13px;
      font-weight: 400;
      letter-spacing: 0.2em;
      color: var(--ink-muted);
      margin-bottom: 12px;
    }}
    .synopsis {{
      border-top: 1px solid var(--line);
      padding-top: 20px;
      margin-bottom: 24px;
    }}
    .synopsis p {{
      font-size: 15px;
      line-height: 1.95;
      color: var(--ink-body);
      margin-bottom: 14px;
    }}
    .synopsis p:last-child {{ margin-bottom: 0; }}
    .tags-wrap {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px 14px;
      padding-top: 16px;
      border-top: 1px solid var(--line);
    }}
    .tag-link {{
      font-size: 13px;
      color: var(--ink-muted);
      text-decoration: none;
    }}
    .tag-link:hover {{ color: var(--ink-title); }}
    .related-block {{
      padding: 26px 0;
      border-bottom: 1px solid var(--line);
    }}
    .rel-list {{
      list-style: none;
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
      gap: 10px 20px;
    }}
    .rel-link {{
      font-size: 14px;
      color: var(--ink-title);
      text-decoration: none;
    }}
    .rel-link:hover {{ opacity: 0.65; }}
    .rel-id {{
      font-size: 12px;
      color: var(--ink-muted);
      margin-right: 4px;
    }}
    footer {{
      text-align: center;
      padding-top: 32px;
    }}
    .store-links {{
      display: flex;
      justify-content: center;
      flex-wrap: wrap;
      gap: 14px;
      margin-top: 12px;
    }}
    .store-btn {{
      display: inline-block;
      border: 1px solid var(--line-strong);
      color: var(--ink-title);
      text-decoration: none;
      font-size: 13px;
      letter-spacing: 0.14em;
      padding: 8px 20px;
      border-radius: 999px;
      transition: background 0.2s;
    }}
    .store-btn:hover {{ background: rgba(53, 65, 67, 0.06); }}
    .copyright {{
      margin-top: 22px;
      font-size: 12px;
      color: var(--ink-muted);
      letter-spacing: 0.1em;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <a href="../index.html" class="brand-zh">一杯拿鐵</a>
      <a href="../index.html" class="brand-en">A Latte</a>
    </header>
    <nav class="top-nav" aria-label="主導覽">
      <a href="../index.html#home">回到首頁</a>
      <a href="../index.html#search">搜尋小說</a>
      <a href="../index.html#catalog">全場書單</a>
      <a href="../index.html#store">收藏全本</a>
    </nav>
    <div class="back-bar">
      <a href="../index.html#catalog">← 返回全場書單</a>
    </div>
    <main>
      <article class="book-grid">
        <div class="cover-col">
          <img src="../{html.escape(cover_rel)}" alt="{html.escape(title)} 封面" class="cover-img">
{trial_btn}
        </div>
        <div class="info-col">
          <p class="meta-kicker">{html.escape(nid)} &nbsp;·&nbsp; {html.escape(genre)}</p>
          <h1 class="book-title">{html.escape(title)}</h1>
{korean_block}
{aliases_block}
{author_block}
          <section class="synopsis">
            <h2 class="section-label">故事簡介</h2>
{synopsis_html}
          </section>
          <section>
            <h2 class="section-label">標籤</h2>
            <div class="tags-wrap">
{tags_html}
            </div>
          </section>
        </div>
      </article>
{related_html}
    </main>
    <footer>
      <p class="section-label">收藏全本</p>
      <div class="store-links">
        <a href="{SHOPEE_URL}" target="_blank" rel="noopener noreferrer" class="store-btn">前往蝦皮書屋 →</a>
        <a href="{RUTEN_URL}" target="_blank" rel="noopener noreferrer" class="store-btn">前往露天書屋 →</a>
      </div>
      <p class="copyright">一杯拿鐵 A Latte · 韓國小說繁中精校書單</p>
    </footer>
  </div>
</body>
</html>
"""


def main():
    with open(INDEX_PATH, "r", encoding="utf-8") as f:
        index_html = f.read()

    novels = extract_novels(index_html)
    os.makedirs(BOOKS_DIR, exist_ok=True)

    valid_files = set()
    for novel in novels:
        fname = f'{novel["id"]}.html'
        valid_files.add(fname)
        out_path = os.path.join(BOOKS_DIR, fname)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(render_book_page(novel, novels))

    for existing in os.listdir(BOOKS_DIR):
        if existing.endswith(".html") and existing not in valid_files:
            os.remove(os.path.join(BOOKS_DIR, existing))

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    urls = [
        f"""  <url>
    <loc>{SITE_URL}/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>1.0</priority>
  </url>"""
    ]
    for novel in novels:
        urls.append(
            f"""  <url>
    <loc>{SITE_URL}/books/{novel["id"]}.html</loc>
    <lastmod>{today}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>"""
        )

    sitemap_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )
    with open(SITEMAP_PATH, "w", encoding="utf-8") as f:
        f.write(sitemap_xml)

    robots_txt = (
        "User-agent: *\n"
        "Allow: /\n\n"
        f"Sitemap: {SITE_URL}/sitemap.xml\n"
    )
    with open(ROBOTS_PATH, "w", encoding="utf-8") as f:
        f.write(robots_txt)

    print(f"Generated {len(novels)} book pages in books/, plus sitemap.xml and robots.txt.")


if __name__ == "__main__":
    main()
