#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세무법인 선율 홈페이지 정적 빌드 스크립트 (표준 라이브러리만 사용)

하는 일:
  1) assets/_footer.html, _float.html 조각을 각 페이지의 <!--#FOOTER#--> / <!--#FLOAT#--> 자리에 주입
  2) content/*.json 중 status=="published" 인 글만 읽어 insights/<slug>/index.html 생성
  3) insights/index.html 목록을 published 글로 자동 생성 (글 0건이면 noindex + '준비 중')
  4) sitemap.xml 자동 생성 (published 글 URL 포함)
  5) robots.txt 보존 확인

실행:  python3 -I scripts/build.py
승인된 소스와 공개 자산만 읽어 _site/에 신규 정적 산출물을 생성합니다. 원본 index.html은 건드리지 않습니다.
"""
import os, json, glob, html, datetime, sys, shutil, re
from html.parser import HTMLParser
from urllib.parse import urlparse

SOURCE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.join(SOURCE, "_site")
SITE = "https://sunyultax.com"

def read(p):
    with open(p, encoding="utf-8") as f: return f.read()
def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: f.write(s)

FOOTER = read(os.path.join(SOURCE, "assets", "_footer.html"))
FLOAT  = read(os.path.join(SOURCE, "assets", "_float.html"))

def inject(path):
    """페이지의 공통 조각 자리 치환 (상대경로 보정)"""
    s = read(path)
    depth = path.replace(ROOT, "").count(os.sep) - 1  # 루트=0, academy/=1, insights/slug/=2
    up = "../" * depth
    foot = FOOTER.replace('<!--#UP#-->',up)
    flo  = FLOAT
    s = s.replace("<!--#FOOTER#-->", foot).replace("<!--#FLOAT#-->", flo)
    # footer/float 안의 상대 에셋 경로는 없음(외부링크·tel뿐)이라 보정 불필요
    write(path, s)

def esc(x): return html.escape(x or "", quote=True)

def valid_date(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value): raise ValueError("날짜 형식: YYYY-MM-DD")
    return datetime.date.fromisoformat(value)

def safe_url(value):
    if not isinstance(value,str): return False
    u=urlparse(value)
    return (u.scheme=="https" and bool(u.netloc) and not u.username and not u.password) or (value.startswith("/") and not value.startswith("//") and not u.scheme and not u.netloc)

class SafeBody(HTMLParser):
    tags={"h2","h3","p","ul","ol","li","strong","em","b","i","a","blockquote","table","thead","tbody","tr","th","td","br"}
    def handle_starttag(self,tag,attrs):
        if tag not in self.tags: raise ValueError("본문 금지 태그: "+tag)
        for k,v in attrs:
            if tag=="a" and k=="href" and safe_url(v): continue
            raise ValueError("본문 금지 속성: "+k)
    def handle_endtag(self,tag):
        if tag not in self.tags: raise ValueError("본문 금지 태그: "+tag)
    def handle_startendtag(self,tag,attrs): self.handle_starttag(tag,attrs)

def validate(a,p,seen):
    required=["slug","status","category","title","description","author","as_of","published","source_review","reviewed_on","approved_by","approved_on","sources","body_html"]
    if not all(k in a and a[k] for k in required): raise ValueError("필수 항목 누락: "+p)
    slug=a["slug"]
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",slug) or len(slug)>90 or os.path.basename(p)!=slug+".json" or slug in seen: raise ValueError("중복/잘못된 slug: "+p)
    seen.add(slug)
    if a["author"]!="황효건 대표세무사" or a["approved_by"]!="황효건 대표세무사" or a["source_review"]!="GPT 최종검수 완료": raise ValueError("작성자/검수/승인 확인 필요: "+p)
    dates={k:valid_date(a[k]) for k in ["as_of","published","reviewed_on","approved_on"]}
    release=valid_date(a["updated"]) if a.get("updated") else dates["published"]
    if not dates["published"]<=release<=datetime.date.today(): raise ValueError("발행/수정일 확인")
    if not dates["as_of"]<=dates["reviewed_on"]<=dates["approved_on"]<=release: raise ValueError("기준일/검수/승인/발행 또는 수정일 순서 확인")
    if a.get("updated") and dates["reviewed_on"]<dates["published"]: raise ValueError("수정 글은 다시 검수 및 승인 필요")
    if not isinstance(a["sources"],list) or not a["sources"]: raise ValueError("공식 근거 필요")
    for r in a["sources"]:
        if not r.get("title") or not safe_url(r.get("url")) or not r["url"].startswith("https://"): raise ValueError("공식 근거 URL 확인")
    for r in a.get("related_links",[]):
        if not r.get("text") or not safe_url(r.get("url")): raise ValueError("관련 링크 확인")
    if not isinstance(a["body_html"],str): raise ValueError("본문 형식")
    SafeBody().feed(a["body_html"])

def load_published():
    arts=[];seen=set()
    for p in sorted(glob.glob(os.path.join(SOURCE,"content","*.json"))):
        if os.path.basename(p).startswith("_"): continue
        a=json.loads(read(p))
        if a.get("status")!="published": raise ValueError("공개 저장소에는 승인된 글만 보관: "+p)
        validate(a,p,seen);arts.append(a)
    arts.sort(key=lambda a:a["published"],reverse=True)
    return arts

def home_insights(arts):
    if not arts: return ""
    cards=[]
    for a in arts[:3]:
        cards.append(f'<a class="ins-card" href="insights/{esc(a["slug"])}/"><span class="cat">{esc(a["category"])}</span><h3>{esc(a["title"])}</h3><time datetime="{esc(a["published"])}">{esc(a["published"])}</time></a>')
    return '<section class="home-insights" id="columns"><div class="wrap"><div class="ins-head"><h2 class="serif">최근 세무 칼럼</h2><a href="insights/">전체보기 →</a></div><div class="ins-grid">'+"".join(cards)+'</div></div></section>'

# Published links from the firm's existing public Naver blog; not local article drafts.
PUBLIC_BLOG_FEATURES = [
    ("학원비 환불 시 현금영수증 취소·부분취소, 꼭 챙겨야 할 3가지", "2026-12-24", "https://blog.naver.com/sunyul6000/224524278692"),
    ("교습소 개원 고정비, 한 달에 얼마 나가고 원생 몇 명부터 남을까요?", "2026-12-22", "https://blog.naver.com/sunyul6000/224524252868"),
    ("학원 두 곳 운영하면 매출이 합산될까? 성실신고확인 대상 판정 기준은?(학원 2호점)", "2026-12-05", "https://blog.naver.com/sunyul6000/224504512614"),
]

def academy_insights(arts):
    cards=[]
    if arts:
        for a in arts[:3]:
            cards.append(f'<a class="ins-card" href="../insights/{esc(a["slug"])}/"><div class="cat">{esc(a["category"])}</div><h3>{esc(a["title"])}</h3><time class="meta" datetime="{esc(a["published"])}">{esc(a["published"])}</time></a>')
        more='<a class="columns-more" href="../insights/">칼럼 전체보기 →</a>'
    else:
        for title, date, url in PUBLIC_BLOG_FEATURES:
            cards.append(f'<a class="ins-card" href="{esc(url)}" target="_blank" rel="noopener"><div class="cat">네이버 블로그</div><h3>{esc(title)}</h3><time class="meta" datetime="{esc(date)}">{esc(date)}</time></a>')
        more='<a class="columns-more" href="https://blog.naver.com/sunyul6000" target="_blank" rel="noopener">네이버 블로그 전체보기 →</a>'
    return '<section class="academy-columns" id="academy-columns"><div class="wrap"><div class="columns-head"><h2 class="serif">학원 세무 칼럼</h2>'+more+'</div><div class="ins-list">'+''.join(cards)+'</div></div></section>'

def prepare_public(arts):
    if os.path.exists(ROOT): shutil.rmtree(ROOT)
    os.makedirs(ROOT)
    # Explicit allowlist: no source JSON, docs, build scripts, workflow or preview.
    names=["index.html","academy/index.html","assets/site.css","assets/site.js","robots.txt","CNAME","favicon.png","og-image.png","profile.jpg"]
    for name in names:
        src=os.path.join(SOURCE,name)
        if not os.path.isfile(src): raise FileNotFoundError("필수 파일 누락: "+name)
        dst=os.path.join(ROOT,name);os.makedirs(os.path.dirname(dst),exist_ok=True);shutil.copy2(src,dst)
    for pattern in ["naver*.html","google*.html"]:
        for src in glob.glob(os.path.join(SOURCE,pattern)):
            if os.path.isfile(src): shutil.copy2(src,os.path.join(ROOT,os.path.basename(src)))
    for name in ["index.html","academy/index.html"]:
        path=os.path.join(ROOT,name);page=read(path)
        if not arts:
            page=re.sub(r'<li data-insights-menu>.*?</li>',"",page)
            page=re.sub(r'<a class="b2" data-insights-cta[^>]*>.*?</a>','<a class="b2" href="https://blog.naver.com/sunyul6000" target="_blank" rel="noopener">네이버 블로그 보기</a>',page)
        if name=="index.html":
            page=page.replace("<!--#HOME_INSIGHTS#-->",home_insights(arts))
        elif name=="academy/index.html":
            page=page.replace("<!--#ACADEMY_INSIGHTS#-->",academy_insights(arts))
        write(path,page)

ARTICLE_TPL = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<script>document.documentElement.classList.add('menu-ready');</script>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | 세무법인 선율</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canon}">
<meta name="robots" content="index, follow">
<meta property="og:type" content="article">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{site}/og-image.png">
<meta property="og:site_name" content="세무법인 선율">
<meta property="og:locale" content="ko_KR">
<link rel="icon" type="image/png" href="../../favicon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Nanum+Myeongjo:wght@400;700;800&family=Noto+Sans+KR:wght@300;400;500;700;900&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../../assets/site.css?v=20261228b">
<script type="application/ld+json">
{ldjson}
</script>
</head>
<body>
<header class="navy-head">
  <div class="wrap nav">
    <a class="logo" href="../../">
      <svg class="logo-mark" viewBox="0 0 218 96" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <ellipse cx="166.75" cy="60" rx="39" ry="29" fill="rgba(214,184,138,.25)"/><rect x="161" y="29" width="11.5" height="49" fill="#D6B88A"/>
        <path d="M15,69 H64 A11.5,11.5 0 0 0 64,46 H24 A10,10 0 0 1 24,26 H70 L93,50 Q99,56.5 105,50 L130,26 H203" fill="none" stroke="#D6B88A" stroke-width="7.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
      <span class="logo-txt">세무법인 <span>선율</span></span>
    </a>
    <ul class="nav-links" id="navLinks">
      <li><a href="../../#about">법인 소개</a></li>
      <li><a href="../../#why">선율의 차이</a></li>
      <li><a href="../../#practice">업무 분야</a></li>
      <li><a href="../../#profile">구성원 소개</a></li>
      <li><a href="../../#contact">오시는 길</a></li>
      <li class="nav-links-cta"><a href="../../#contact">상담 신청</a></li>
    </ul>
    <a class="nav-cta" href="../../#contact">상담 신청</a>
    <button class="menu-btn" id="menuBtn" aria-label="메뉴 열기" aria-controls="navLinks" aria-expanded="false">≡</button>
  </div>
</header>
<main id="main-content">
<section class="ins-article-page">
  <div class="wrap">
    <a class="back-link" href="../../insights/">← 세무 칼럼 목록으로</a>
    <article class="article">
      <div class="acat">{category}</div>
      <h1>{title}</h1>
      <div class="byline">세무법인 선율 · 작성: {author} · 기준일 {as_of} · 발행일 {published}{updated_txt}</div>
      {body}
      <div class="src">
        <b>작성</b> {author} · <b>발행일</b> {published}{updated_txt2}<br>
        <b>공식 근거</b><ul>{sources}</ul>
        {related}
      </div>
    </article>
    <div style="margin-top:36px"><a class="btn-navy" href="tel:010-4145-1318">이 주제로 상담하기</a></div>
  </div>
</section>
</main>
<!--#FOOTER#-->
<!--#FLOAT#-->
<script src="../../assets/site.js"></script>
</body>
</html>
"""

def build_article(a):
    slug = a["slug"]; canon = f"{SITE}/insights/{slug}/"
    pub = a.get("published","") or "(발행일 미기재)"
    upd = a.get("updated","")
    updated_txt  = f" · 수정일 {esc(upd)}" if upd else ""
    updated_txt2 = f" · <b>수정일</b> {esc(upd)}" if upd else ""
    related = ""
    for r in a.get("related_links", []):
        related += f'<b>관련</b> <a href="{esc(r["url"])}">{esc(r["text"])}</a><br>'
    sources="".join(f'<li><a href="{esc(r["url"])}" target="_blank" rel="noopener">{esc(r["title"])}</a></li>' for r in a["sources"])
    ldjson = json.dumps({
        "@context":"https://schema.org","@type":"Article",
        "headline": a["title"],
        "description": a.get("description",""),
        "datePublished": a.get("published",""),
        "dateModified": a.get("updated","") or a.get("published",""),
        "mainEntityOfPage": canon,
        "author": {"@type":"Person","@id":SITE+"/#representative","name":"황효건","url":SITE+"/#profile"},
        "publisher": {"@type":"Organization","@id":SITE+"/#firm","name":"세무법인 선율","url": SITE,"logo":{"@type":"ImageObject","url":SITE+"/favicon.png"}}
    }, ensure_ascii=False, indent=2).replace("<","\\u003c")
    out = ARTICLE_TPL.format(
        title=esc(a["title"]), desc=esc(a.get("description","")),
        canon=canon, site=SITE, category=esc(a.get("category","")),
        author=esc(a.get("author","세무법인 선율")), published=esc(pub),
        updated_txt=updated_txt, updated_txt2=updated_txt2,
        source_review=esc(a.get("source_review","")),
        body=a.get("body_html",""), related=related, ldjson=ldjson, sources=sources, as_of=esc(a["as_of"])
    )
    path = os.path.join(ROOT, "insights", slug, "index.html")
    write(path, out)
    inject(path)
    return canon

INS_HEAD = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<script>document.documentElement.classList.add('menu-ready');</script>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>인사이트 | 세무법인 선율 — 학원·세무 이야기</title>
<meta name="description" content="학원·교육업과 개인사업자가 자주 마주치는 세무 주제를 세무법인 선율이 실제 현장 기준으로 정리합니다.">
<link rel="canonical" href="https://sunyultax.com/insights/">
<meta name="robots" content="{robots}">
<meta property="og:type" content="website">
<meta property="og:title" content="인사이트 | 세무법인 선율">
<meta property="og:description" content="학원·세무 인사이트 — 세무법인 선율">
<meta property="og:url" content="https://sunyultax.com/insights/">
<meta property="og:image" content="https://sunyultax.com/og-image.png">
<meta property="og:site_name" content="세무법인 선율">
<link rel="icon" type="image/png" href="../favicon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Nanum+Myeongjo:wght@400;700;800&family=Noto+Sans+KR:wght@300;400;500;700;900&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../assets/site.css?v=20261228b">
</head>
<body>
<header class="navy-head">
  <div class="wrap nav">
    <a class="logo" href="../">
      <svg class="logo-mark" viewBox="0 0 218 96" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <ellipse cx="166.75" cy="60" rx="39" ry="29" fill="rgba(214,184,138,.25)"/><rect x="161" y="29" width="11.5" height="49" fill="#D6B88A"/>
        <path d="M15,69 H64 A11.5,11.5 0 0 0 64,46 H24 A10,10 0 0 1 24,26 H70 L93,50 Q99,56.5 105,50 L130,26 H203" fill="none" stroke="#D6B88A" stroke-width="7.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
      <span class="logo-txt">세무법인 <span>선율</span></span>
    </a>
    <ul class="nav-links" id="navLinks">
      <li><a href="../#about">법인 소개</a></li>
      <li><a href="../#why">선율의 차이</a></li>
      <li><a href="../#practice">업무 분야</a></li>
      <li><a href="../#profile">구성원 소개</a></li>
      <li><a href="../#contact">오시는 길</a></li>
      <li class="nav-links-cta"><a href="../#contact">상담 신청</a></li>
    </ul>
    <a class="nav-cta" href="../#contact">상담 신청</a>
    <button class="menu-btn" id="menuBtn" aria-label="메뉴 열기" aria-controls="navLinks" aria-expanded="false">≡</button>
  </div>
</header>
<main id="main-content">
<section class="ins-hero">
  <div class="wrap">
    
    <h1>세무법인 선율 세무 칼럼</h1>
    <p>학원·교육업과 개인사업자가 자주 마주치는 세무 주제를, 선율이 실제 현장에서 다루는 기준으로 정리합니다. </p>
  </div>
</section>
<section style="padding-top:48px">
  <div class="wrap">
"""
INS_FOOT = """  </div>
</section>
</main>
<!--#FOOTER#-->
<!--#FLOAT#-->
<script src="../assets/site.js"></script>
</body>
</html>
"""

def build_insights(arts):
    # 글 0건이면 noindex + 준비 중 안내, 1건 이상이면 index + 카드 목록
    robots = "index, follow" if arts else "noindex, follow"
    body = INS_HEAD.format(robots=robots)
    if not arts: body=re.sub(r'<li data-insights-menu>.*?</li>',"",body)
    if arts:
        body += '    <div class="ins-list">\n'
        for a in arts:
            body += (f'      <a class="ins-card" href="{esc(a["slug"])}/">'
                     f'<div class="cat">{esc(a.get("category",""))}</div>'
                     f'<h2>{esc(a["title"])}</h2>'
                     f'<p>{esc(a.get("description",""))}</p>'
                     f'<div class="meta">{esc(a.get("published","")) }</div></a>\n')
        body += '    </div>\n'
    else:
        body += ('    <div class="ins-empty">인사이트 글을 준비하고 있습니다. '
                 '세법 검수와 대표세무사 승인을 거친 글이 곧 공개됩니다.<br><br>'
                 '그 사이 더 많은 세무 이야기는 '
                 '<a href="https://blog.naver.com/sunyul6000" target="_blank" rel="noopener" style="color:var(--brass)">네이버 블로그</a>에서 보실 수 있습니다.</div>\n')
    body += INS_FOOT
    path = os.path.join(ROOT, "insights", "index.html")
    write(path, body); inject(path)

def build_sitemap(arts):
    urls = [f"{SITE}/", f"{SITE}/academy/"]
    if arts:
        urls.append(f"{SITE}/insights/")
        for a in arts:
            urls.append(f"{SITE}/insights/{a['slug']}/")
    modified={f"{SITE}/insights/{a['slug']}/":a.get("updated") or a["published"] for a in arts}
    x = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        pr = "1.0" if u==f"{SITE}/" else ("0.8" if "/academy/" in u else "0.6")
        x.append(f"  <url><loc>{u}</loc>"+(f"<lastmod>{modified[u]}</lastmod>" if u in modified else "")+f"</url>")
    x.append("</urlset>")
    write(os.path.join(ROOT,"sitemap.xml"), "\n".join(x)+"\n")

def main():
    arts = load_published()
    prepare_public(arts)
    # 1) 홈·academy 공통 조각 주입
    for p in [os.path.join(ROOT,"index.html"), os.path.join(ROOT,"academy","index.html")]:
        if os.path.exists(p): inject(p)
    # 2) 글 페이지
    for a in arts: build_article(a)
    # 3) 인사이트 목록
    build_insights(arts)
    # 4) sitemap
    build_sitemap(arts)
    print(f"빌드 완료 — 발행 글 {len(arts)}건")
    for a in arts: print(f"  · /insights/{a['slug']}/  ({a['title']})")
    if not arts:
        print("  · 발행 글 0건 → insights 목록 noindex, sitemap에 글 URL 없음")

if __name__ == "__main__":
    main()
