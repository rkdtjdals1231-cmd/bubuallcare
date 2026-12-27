#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""동네별 시공사례 아카이브 빌더 (`/cases/`, `/area/`, `/about/`).

- 원고: /workspace/downloads/naver-blog/posts/ 의 보일러 원고 84건
  (001~082, 093~094 / 에어컨 083~092 제외) + 000_첫인사(소개 페이지)
- 생성물:
    cases/index.html                     전체 시공사례 목록
    cases/{slug}/index.html              개별 시공사례 84개
    area/index.html                      지역별 허브 목록
    area/{area}/index.html               집중 출동 지역 16곳 허브
    about/index.html                     부부홈올케어 소개(000_첫인사 기반)
    images/case-stories/{slug}/NN.jpg    원고 사진(가로 820px JPEG 최적화)
    images/case-stories/about/brand-header.jpg
    sitemap.xml                          전체 URL 갱신
- 기존 index.html / style.css / images/ 등은 건드리지 않고, 새 페이지만 만든다.
  (index.html 링크 반영은 tools/link-case-archive.py 가 따로 처리)

실행: python3 tools/build-case-archive.py [--force-images]
"""
import argparse
import datetime
import html
import json
import os
import re
import sys

from PIL import Image, ImageOps

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)  # bubuallcare 저장소
sys.path.insert(0, TOOLS)

from case_archive_data import (  # noqa: E402
    AREAS, OTHER_AREAS, CASES, WORK_OVERRIDES, REPRESENTATIVE_CASES, EXTRA_POST_DIRS, HOME_OVERRIDES,
    TITLE_OVERRIDES,
    SITE, STYLE_VERSION, CASES_CSS_VERSION, SCRIPT_VERSION, BUILD_DATE,
    PHONE, PHONE_TEL, KAKAO,
)
from case_record_data import RECORD_CASES, PHOTO_SRC_DIR, photo_dir  # noqa: E402

POSTS_DIR = os.environ.get('POSTS_DIR', '/workspace/downloads/naver-blog/posts')
STORIES_DIR = os.path.join(ROOT, 'images', 'case-stories')
CASES_DIR = os.path.join(ROOT, 'cases')
AREA_DIR = os.path.join(ROOT, 'area')
ABOUT_DIR = os.path.join(ROOT, 'about')
SITEMAP = os.path.join(ROOT, 'sitemap.xml')

SMARTSTORE = 'https://smartstore.naver.com/bubuallcare'
BIZ_ID = SITE + '/#business'

# GA4 (부부홈올케어 홈페이지 웹 스트림) — 모든 아카이브 페이지 <head>에 삽입
GA_MEASUREMENT_ID = 'G-Z8N8YSX28J'
GA_TAG = f'''<!-- Google tag (gtag.js) — GA4 부부홈올케어 -->
<script async src="https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  gtag('config', '{GA_MEASUREMENT_ID}');
</script>'''

MAX_W = 820
QUALITY = 76

FORBIDDEN = ['경기 북동부', '서울 동북권', '수도권 동북부', '동북권', '북동부']

AREA_BY_KEY = {a['key']: a for a in AREAS}
OTHER_BY_KEY = {a['key']: a for a in OTHER_AREAS}
ALL_AREA_BY_KEY = {**AREA_BY_KEY, **OTHER_BY_KEY}


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def esc(s):
    return html.escape(str(s), quote=True)


def device(c):
    """'귀뚜라미 보일러'처럼 항상 '보일러'로 끝나는 기기 표기."""
    m = c['model_label']
    return m if m.endswith('보일러') else m + ' 보일러'


def scene_phrase(c):
    """alt 문구용: '귀뚜라미 보일러 교체', '보일러 위치 변경' 처럼 자연스럽게 잇는다."""
    d, w = device(c), c['work']
    if w == '보일러 교체':
        return f'{d} 교체'
    if w.startswith('보일러'):
        rest = w[4:] if w.startswith('보일러 ') else w[3:]
        if d == '보일러':
            return '보일러' + rest
        return (d + rest) if rest.startswith('·') else f'{d} {rest.strip()}'
    return f'{d} {w}'


def record_scene(c):
    """장부 기반 사례의 alt·캡션용 짧은 시공 문구."""
    if c['work'] == '분배기 교체':
        return '난방 분배기 교체'
    return f"{c['model_label']} 보일러 교체" if not c['model_label'].endswith('보일러') else f"{c['model_label']} 교체"



def shorten(text, limit=110):
    """문장 경계에서 자른다."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    idx = max(cut.rfind('. '), cut.rfind('다.'), cut.rfind('요.'))
    if idx >= limit * 0.55:
        return cut[:idx + 1]
    return cut.rstrip(' ,·') + '…'


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def jsonld(obj):
    return ('<script type="application/ld+json">\n'
            + json.dumps(obj, ensure_ascii=False, indent=2)
            + '\n</script>')


# --------------------------------------------------------------------------- #
# 1. 원고 파싱
# --------------------------------------------------------------------------- #
BOILER_API_RE = re.compile(r'^\s*(보일러 교체 상담은 전화|보일러 상담은 전화)\s*010-2115-9363')


def is_boilerplate(line):
    s = line.strip()
    if not s:
        return True
    if BOILER_API_RE.match(s):
        return True
    if s.startswith('홈페이지 https://'):
        return True
    if s.startswith('유튜브 @'):
        return True
    if s.startswith('인스타그램 @'):
        return True
    if s.startswith('부부 홈 올케어 대표부부가'):
        return True
    if s.startswith('※ 사진'):
        return True
    return False


def parse_post(dirname):
    """'[제목]..[본문]..[태그]' 형식의 글-복붙용.md 를 파싱한다."""
    path = os.path.join(POSTS_DIR, dirname, '글-복붙용.md')
    md = open(path, encoding='utf-8').read()
    m = re.search(r'\[제목\]\s*\n(.+?)\n', md)
    title = m.group(1).strip()
    body = md.split('[본문]', 1)[1]
    tags = []
    if '[태그]' in body:
        body, tagpart = body.split('[태그]', 1)
        tags = re.findall(r'#([^\s#]+)', tagpart)
    # '※ 사진 N장은...' 이후는 버림
    items = []
    for raw in body.split('\n'):
        line = raw.strip()
        if is_boilerplate(line):
            continue
        if line.startswith('■'):
            items.append(('h2', line.lstrip('■').strip()))
            continue
        pm = re.match(r'^\[사진\s*(\d+)\s*:\s*사진/(.+?)\]$', line)
        if pm:
            items.append(('img', pm.group(2).strip()))
            continue
        # 본문 소제목 뒤에 남은 잔여 안내문이 아닌 일반 문단
        items.append(('p', line))
    return dict(dirname=dirname, title=title, items=items, tags=tags)


def first_photo(items):
    for kind, val in items:
        if kind == 'img':
            return val
    return None


def prose_paragraphs(items):
    return [v for k, v in items if k == 'p']


# --------------------------------------------------------------------------- #
# 2. 사진 최적화
# --------------------------------------------------------------------------- #
def optimize_image(src, dest, max_w=MAX_W, quality=QUALITY):
    if os.path.exists(dest) and not FORCE_IMAGES:
        if os.path.getmtime(dest) >= os.path.getmtime(src):
            with Image.open(dest) as im:
                return im.size
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ('RGBA', 'LA', 'P'):
            im = im.convert('RGBA')
            bg = Image.new('RGB', im.size, (10, 20, 32))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert('RGB')
        if im.width > max_w:
            h = round(im.height * max_w / im.width)
            im = im.resize((max_w, h), Image.LANCZOS)
        im.save(dest, 'JPEG', quality=quality, optimize=True, progressive=True)
        return im.size


# --------------------------------------------------------------------------- #
# 3. 공통 레이아웃
# --------------------------------------------------------------------------- #
def header_html(active=''):
    def cls(key):
        return ' class="is-active" aria-current="page"' if active == key else ''
    return f'''<header class="site-header" id="top">
  <div class="header-inner">
    <a class="brand" href="/" aria-label="부부홈올케어 홈">
      <img class="brand-mark" src="/images/logo-mark.png" alt="부부홈올케어 마스코트" width="44" height="44">
      <span class="brand-text">
        <strong>부부홈올케어</strong>
        <span>보일러 · 에어컨 설치 전문</span>
      </span>
    </a>
    <nav class="nav" id="nav" aria-label="주요 메뉴">
      <a href="/cases/"{cls('cases')}>시공사례</a>
      <a href="/area/"{cls('area')}>지역별</a>
      <a href="/#gallery">시공사진</a>
      <a href="/#reviews">시공후기</a>
      <a class="nav-store" href="/#store">온라인 스토어</a>
      <a href="/#price-table">가격표</a>
      <a href="/#faq">FAQ</a>
      <a class="nav-call" href="tel:{PHONE}">{PHONE}</a>
    </nav>
    <button class="nav-toggle" id="navToggle" aria-label="메뉴 열기" aria-expanded="false" aria-controls="nav">
      <span></span><span></span><span></span>
    </button>
  </div>
</header>'''


def footer_html():
    return f'''<footer class="site-footer">
  <div class="container footer-grid">
    <div class="footer-brand">
      <img src="/images/logo.png" alt="부부홈올케어 로고" width="200" height="200" loading="lazy">
      <p>보일러·에어컨 설치 전문<br>대표부부가 100% 직접 시공합니다.</p>
    </div>
    <div class="footer-info">
      <dl>
        <div><dt>상호</dt><dd>부부홈올케어</dd></div>
        <div><dt>대표</dt><dd>강성민</dd></div>
        <div><dt>사업자등록번호</dt><dd>505-23-20271</dd></div>
        <div><dt>전화</dt><dd><a href="tel:{PHONE}">{PHONE}</a></dd></div>
        <div><dt>카카오톡</dt><dd><a href="{KAKAO}" target="_blank" rel="noopener noreferrer">1:1 상담하기</a></dd></div>
        <div><dt>주소</dt><dd>경기 남양주시 진접읍 장현로 122</dd></div>
        <div><dt>상담 시간</dt><dd>08:00 - 24:00</dd></div>
      </dl>
    </div>
    <div class="footer-menu">
      <a href="/">홈</a>
      <a href="/cases/">시공사례 아카이브</a>
      <a href="/area/">지역별 시공사례</a>
      <a href="/about/">부부홈올케어 소개</a>
      <a href="/#store">온라인 스토어</a>
      <a href="/#gallery">시공 사진</a>
      <a href="/#reviews">시공후기</a>
      <a href="/#price-table">가격표</a>
      <a href="/#faq">자주 묻는 질문</a>
      <a href="/#cert">자격·인증</a>
    </div>
  </div>
  <div class="container footer-bottom">
    <p>© <span id="year">2026</span> 부부홈올케어. All rights reserved.</p>
    <p>도시가스 정식 등록 · 난방시공업 2종 · 가스시공업 3종 보유 · 삼성화재 배상책임보험 가입</p>
  </div>
</footer>'''


MOBILE_BAR = f'''<div class="mobile-bar" aria-hidden="false">
  <a class="mobile-bar-btn mobile-bar-btn--call" href="tel:{PHONE}">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.6 10.8c1.4 2.8 3.8 5.1 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.4.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1C10.6 21 3 13.4 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.4 0 .8-.2 1l-2.3 2.2z"/></svg>
    전화 상담
  </a>
  <a class="mobile-bar-btn mobile-bar-btn--sms" href="sms:{PHONE}">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 2H4a2 2 0 0 0-2 2v18l4-4h14a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2zm-3 11H7v-2h10v2zm0-4H7V7h10v2z"/></svg>
    문자 상담
  </a>
  <a class="mobile-bar-btn mobile-bar-btn--kk" href="{KAKAO}" target="_blank" rel="noopener noreferrer" aria-label="카카오톡 1:1 상담 열기 (새 창)">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3C6.5 3 2 6.6 2 11c0 2.8 1.8 5.3 4.6 6.7l-1.2 4.3c-.1.3.2.6.5.4l5-3.3c.4.1.7.1 1.1.1 5.5 0 10-3.6 10-8s-4.5-8-10-8z"/></svg>
    카톡 상담
  </a>
</div>'''


def cta_html(sub='보일러실 구조와 제조명판 사진을 보내주시면 구조에 맞춰 정확하게 안내드립니다.'):
    return f'''<section class="cta" aria-labelledby="cta-title">
  <div class="container cta-inner">
    <div>
      <h2 id="cta-title">보일러·에어컨, <em>사진 한 장</em>으로 상담 시작하세요</h2>
      <p>{esc(sub)}</p>
    </div>
    <div class="cta-actions">
      <a class="btn btn--primary btn--lg" href="tel:{PHONE}">{PHONE} 전화</a>
      <a class="btn btn--kakao btn--lg" href="{KAKAO}" target="_blank" rel="noopener noreferrer" aria-label="카카오톡 1:1 상담 열기 (새 창)">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3C6.5 3 2 6.6 2 11c0 2.8 1.8 5.3 4.6 6.7l-1.2 4.3c-.1.3.2.6.5.4l5-3.3c.4.1.7.1 1.1.1 5.5 0 10-3.6 10-8s-4.5-8-10-8z"/></svg>
        카카오톡 1:1 상담
      </a>
      <a class="btn btn--ghost btn--lg" href="sms:{PHONE}">문자 상담</a>
      <a class="btn btn--naver btn--lg" href="{SMARTSTORE}" target="_blank" rel="noopener noreferrer">스마트스토어 가격 보기</a>
    </div>
  </div>
</section>'''


def breadcrumb_html(trail):
    """trail: [(name, url|None), ...] 마지막 항목은 현재 페이지."""
    lis = []
    for name, url in trail:
        if url:
            lis.append(f'<li><a href="{url}">{esc(name)}</a></li>')
        else:
            lis.append(f'<li aria-current="page">{esc(name)}</li>')
    return ('<nav class="crumb" aria-label="현재 위치"><div class="container"><ol>'
            + ''.join(lis) + '</ol></div></nav>')


def breadcrumb_ld(trail):
    items = []
    for i, (name, url) in enumerate(trail, 1):
        it = {'@type': 'ListItem', 'position': i, 'name': name}
        if url:
            it['item'] = SITE + url if url.startswith('/') else url
        items.append(it)
    return {'@type': 'BreadcrumbList', 'itemListElement': items}


def page_shell(*, title, desc, canonical, keywords, og_image, og_image_w, og_image_h,
               jsonld_blocks, body, active='', og_type='website'):
    if isinstance(jsonld_blocks, list):
        ld = '\n'.join(jsonld(b) for b in jsonld_blocks)
    else:
        ld = jsonld(jsonld_blocks)
    kw = ', '.join(keywords) if isinstance(keywords, (list, tuple)) else keywords
    return f'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
{GA_TAG}
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="keywords" content="{esc(kw)}">
<meta name="theme-color" content="#0a1420">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="부부홈올케어">
<meta property="og:locale" content="ko_KR">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{esc(og_image)}">
<meta property="og:image:width" content="{og_image_w}">
<meta property="og:image:height" content="{og_image_h}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{esc(og_image)}">
<link rel="icon" href="/images/favicon.png">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="/style.css?v={STYLE_VERSION}">
<link rel="stylesheet" href="/cases/cases.css?v={CASES_CSS_VERSION}">
{ld}
</head>
<body class="subpage">
{header_html(active)}
<main id="content">
{body}
</main>
{footer_html()}
{MOBILE_BAR}
<script src="/script.js?v={SCRIPT_VERSION}"></script>
</body>
</html>
'''


def img_tag(src, alt, w, h, cls='', loading='lazy', fetchpriority=None):
    fp = f' fetchpriority="{fetchpriority}"' if fetchpriority else ''
    c = f' class="{cls}"' if cls else ''
    return (f'<img src="{esc(src)}" alt="{esc(alt)}" width="{w}" height="{h}"{c}'
            f' loading="{loading}" decoding="async"{fp}>')


# --------------------------------------------------------------------------- #
# 4. 사례 데이터 구성
# --------------------------------------------------------------------------- #
BRAND_WORDS = ['린나이', '귀뚜라미', '경동나비엔', '대성쎌틱']
HOME_TYPES = ['오피스텔', '아파트', '다세대', '다가구', '원룸', '빌라', '단독주택', '주택']


def detect_brand(text):
    hits = []
    for b in BRAND_WORDS:
        for m in re.finditer(re.escape(b), text):
            hits.append((m.start(), b))
    if not hits:
        return ''
    hits.sort()
    return hits[-1][1]


def detect_home_type(title, first_para, tags):
    for t in HOME_TYPES:
        if t in title or t in first_para:
            return t
    for t in HOME_TYPES:
        if t + '보일러' in tags:
            return t
    return ''


def load_cases():
    out = []
    for num, slug, area_key, loc, hood, model_extra in CASES:
        if num in EXTRA_POST_DIRS:
            dirname = EXTRA_POST_DIRS[num]
        else:
            dirname = None
            for d in os.listdir(POSTS_DIR):
                if d.startswith(num + '_'):
                    dirname = d
                    break
        if not dirname:
            raise SystemExit(f'원고 폴더 없음: {num}')
        post = parse_post(dirname)
        if num in TITLE_OVERRIDES:
            post['title'] = TITLE_OVERRIDES[num]
        # 원고 맨 앞에 붙은 브랜드 배너(_브랜드.jpg)는 시공 사진이 아니므로 본 사례 페이지에서는 뺀다
        post['items'] = [it for it in post['items']
                         if not (it[0] == 'img' and '브랜드' in os.path.basename(it[1]))]
        paras = prose_paragraphs(post['items'])
        first_para = paras[0] if paras else post['title']
        brand = detect_brand(post['title'] + ' ' + first_para)
        home = detect_home_type(post['title'], first_para, ' '.join(post['tags']))
        if num in HOME_OVERRIDES:
            home = HOME_OVERRIDES[num]
        work = WORK_OVERRIDES.get(num, '보일러 교체')
        if model_extra:
            model_label = (brand + ' ' + model_extra).strip()
        else:
            model_label = (brand + ' 보일러').strip() if brand else '보일러'
        # 대표 이미지(원고 첫 사진)
        hero_src = first_photo(post['items'])
        photos = [v for k, v in post['items'] if k == 'img']
        area = ALL_AREA_BY_KEY[area_key]
        src_dir = dirname if os.path.isabs(dirname) else os.path.join(POSTS_DIR, dirname)
        out.append(dict(
            num=num, slug=slug, dirname=dirname, src_dir=src_dir, area_key=area_key,
            area=area, is_hub=area_key in AREA_BY_KEY,
            loc=loc, hood=hood, title=post['title'], items=post['items'],
            tags=post['tags'], excerpt=first_para,
            brand=brand, home=home, work=work, model_label=model_label,
            hero_src=hero_src, photos=photos,
            url=f'/cases/{slug}/',
            canonical=f'{SITE}/cases/{slug}/',
            is_record=False,
        ))
    # 장부·매니저 기록 기반 시공사례(사진 유/무)
    for i, r in enumerate(RECORD_CASES, 1):
        area = ALL_AREA_BY_KEY[r['area_key']]
        pd = photo_dir(r['slug'])
        n_photos = len(pd[1]) if pd else 0
        photos = [f'{k:02d}.jpg' for k in range(1, n_photos + 1)]
        sections = r['sections']
        _y, _m, _d = r['date'].split('-')
        _md = f"{int(_m)}월 {int(_d)}일"
        if r['work'] == '분배기 교체':
            excerpt = f"{r['loc']}에서 {_md} 진행한 난방 분배기 교체 현장입니다. 분배기와 연결 배관을 정비했습니다."
        else:
            excerpt = f"{r['loc']}에서 {_md} 진행한 보일러 교체 현장입니다. {r['model_label']} 보일러를 설치했습니다."
            if r.get('home'):
                excerpt += f" {r['home']} 현장입니다."
        num = str(1000 + i)
        out.append(dict(
            num=num, slug=r['slug'], dirname=None, src_dir=None, area_key=r['area_key'],
            area=area, is_hub=r['area_key'] in AREA_BY_KEY,
            loc=r['loc'], hood=r['hood'], title=r['title'], items=[],
            tags=[], excerpt=excerpt,
            brand=r['brand'], home=r['home'], work=r['work'], model_label=r['model_label'],
            hero_src=photos[0] if photos else None, photos=photos,
            url=f'/cases/{r["slug"]}/',
            canonical=f'{SITE}/cases/{r["slug"]}/',
            is_record=True, sections=sections, rec_date=r['date'], detail=r.get('detail', []),
            photo_src_dir=pd[0] if pd else None,
        ))
    return out


# --------------------------------------------------------------------------- #
# 5. 최적화 (사진)
# --------------------------------------------------------------------------- #
def build_images(cases):
    dims = {}
    for c in cases:
        out_dir = os.path.join(STORIES_DIR, c['slug'])
        if c['is_record']:
            src_dir = c.get('photo_src_dir') or ''
            for i, fname in enumerate(c['photos'], 1):
                src = os.path.join(src_dir, fname)
                dest = os.path.join(out_dir, f'{i:02d}.jpg')
                w, h = optimize_image(src, dest)
                dims[(c['slug'], i)] = (w, h)
        else:
            src_dir = os.path.join(c['src_dir'], '사진')
            override = os.path.join(PHOTO_SRC_DIR, c['slug'])
            for i, fname in enumerate(c['photos'], 1):
                src = os.path.join(src_dir, fname)
                cand = os.path.join(override, f'{i:02d}.jpg')
                if os.path.isdir(override) and os.path.exists(cand):
                    src = cand
                dest = os.path.join(out_dir, f'{i:02d}.jpg')
                w, h = optimize_image(src, dest)
                dims[(c['slug'], i)] = (w, h)
        # 번호가 바뀌며 남은 예전 파일 정리
        keep = {f'{i:02d}.jpg' for i in range(1, len(c['photos']) + 1)}
        if os.path.isdir(out_dir) and keep:
            for fn in os.listdir(out_dir):
                if fn not in keep:
                    os.remove(os.path.join(out_dir, fn))
    # 소개 페이지 대표 이미지 (000_첫인사 브랜드 헤더)
    about_src = os.path.join(POSTS_DIR, '000_첫인사_부부홈올케어', '사진', '01-브랜드-헤더.png')
    about_dest = os.path.join(STORIES_DIR, 'about', 'brand-header.jpg')
    optimize_image(about_src, about_dest, max_w=860, quality=82)
    dims[('about', 1)] = Image.open(about_dest).size
    return dims


# --------------------------------------------------------------------------- #
# 6. 개별 시공사례 페이지
# --------------------------------------------------------------------------- #
def section_id(n):
    return f'step-{n}'


def render_record_body(c, dims):
    """장부·매니저 기록 기반 사례 본문. 사진은 두 번째 섹션 뒤에 모아 보여 준다."""
    slug = c['slug']
    out = []
    figs = []
    for idx in range(2, len(c['photos']) + 1):
        w, h = dims[(slug, idx)]
        src = f'/images/case-stories/{slug}/{idx:02d}.jpg'
        alt = f"{c['loc']} {record_scene(c)} 시공 현장 사진 {idx}"
        cap = f"사진 {idx} · {c['loc']} {record_scene(c)} 시공 현장"
        figs.append(
            f'<figure class="case-fig">'
            f'{img_tag(src, alt, w, h)}'
            f'<figcaption>{esc(cap)}</figcaption></figure>'
        )
    for si, (h, ps) in enumerate(c['sections'], 1):
        out.append(f'<h2>{esc(h)}</h2>')
        for p in ps:
            out.append(f'<p>{esc(p)}</p>')
        if si == 2 and figs:
            out.append('<div class="case-figs">\n' + '\n'.join(figs) + '\n</div>')
    if figs and len(c['sections']) < 2:
        out.append('<div class="case-figs">\n' + '\n'.join(figs) + '\n</div>')
    return '\n'.join(out), []


def render_case_body(c, dims):
    if c.get('is_record'):
        return render_record_body(c, dims)
    slug = c['slug']
    items = c['items']
    # 첫 사진은 상단 대표 이미지(hero)로 쓰므로 본문에서는 건너뛴다
    skipped_first = False
    out = []
    toc = []
    figs_buf = []
    sec_no = 0

    def flush_figs():
        nonlocal figs_buf
        if figs_buf:
            out.append('<div class="case-figs">\n' + '\n'.join(figs_buf) + '\n</div>')
            figs_buf = []

    lead_skipped = False
    for kind, val in items:
        if kind == 'img':
            idx = c['photos'].index(val) + 1
            if not skipped_first:
                skipped_first = True
                continue
            w, h = dims[(slug, idx)]
            src = f'/images/case-stories/{slug}/{idx:02d}.jpg'
            alt = f"{c['loc']} {scene_phrase(c)} 시공 현장 사진 {idx}"
            cap = f"사진 {idx} · {c['loc']} {device(c)} 시공 현장"
            figs_buf.append(
                f'<figure class="case-fig">'
                f'{img_tag(src, alt, w, h)}'
                f'<figcaption>{esc(cap)}</figcaption></figure>'
            )
            continue
        if kind == 'h2':
            flush_figs()
            sec_no += 1
            sid = section_id(sec_no)
            toc.append((sid, val))
            out.append(f'<h2 id="{sid}">{esc(val)}</h2>')
            continue
        # paragraph (첫 문단은 상단 리드에 이미 있으므로 본문에서는 건너뛴다)
        if not lead_skipped and sec_no == 0 and not out and val.strip() == c['excerpt'].strip():
            lead_skipped = True
            continue
        lead_skipped = True
        flush_figs()
        text = val
        text = text.replace('보일러 보일러', '보일러')
        out.append(f'<p>{esc(text)}</p>')
    flush_figs()
    return '\n'.join(out), toc


def case_card(c, dims, heading='h3', lazy=True):
    generic = (c['model_label'] == '보일러')
    meta1 = c['work'] if generic else c['model_label']
    meta2 = '' if (generic or c['work'] == '보일러 교체') else f"<span>{esc(c['work'])}</span>"
    if c['photos']:
        w, h = dims[(c['slug'], 1)]
        src = f"/images/case-stories/{c['slug']}/01.jpg"
        alt = f"{c['loc']} {scene_phrase(c)} 현장 사진"
        media = f'<div class="case-card-media">{img_tag(src, alt, w, h, loading="lazy" if lazy else "eager")}</div>'
    else:
        tag = c['home'] if c.get('home') else '시공 기록'
        media = (f'<div class="case-card-media case-card-media--text" aria-hidden="true">'
                 f'<span class="ccm-tag">{esc(tag)}</span>'
                 f'<strong class="ccm-title">{esc(c["hood"])}</strong>'
                 f'<em class="ccm-sub">{esc(c["model_label"])}</em>'
                 f'<small>{esc(c["work"])}</small></div>')
    return f'''<article class="case-card">
  <a class="case-card-link" href="{c['url']}">
    {media}
    <div class="case-card-body">
      <p class="case-card-loc">{esc(c['area']['name'])} · {esc(c['hood'])}</p>
      <{heading} class="case-card-title">{esc(c['title'])}</{heading}>
      <p class="case-card-meta"><span>{esc(meta1)}</span>{meta2}</p>
    </div>
  </a>
</article>'''


def build_case_page(c, dims, cases):
    slug = c['slug']
    body_html, toc = render_case_body(c, dims)
    has_photo = bool(c['photos'])
    if has_photo:
        w1, h1 = dims[(slug, 1)]
        ogw, ogh = w1, h1
        og_url = SITE + f'/images/case-stories/{slug}/01.jpg'
    else:
        w1, h1 = dims[('about', 1)]
        ogw, ogh = w1, h1
        og_url = SITE + '/images/case-stories/about/brand-header.jpg'
    hero = f'/images/case-stories/{slug}/01.jpg'

    desc = c['excerpt']
    if len(desc) > 155:
        desc = desc[:152].rstrip() + '…'
    title_cat = '난방 분배기 교체' if c['work'] == '분배기 교체' else '보일러 교체'
    title = f"{c['title']} | {c['area']['short']} {title_cat} | 부부홈올케어"

    if c['work'] == '분배기 교체':
        model_kw = '난방 분배기 교체'
    else:
        model_kw = c['model_label'].replace('보일러', '').strip() + ' 보일러'
    keywords = [f"{c['hood']} 보일러 교체", f"{c['hood']} 보일러", f"{c['area']['name']} 보일러 교체",
                f"{c['area']['short']} 보일러 교체", model_kw,
                '보일러 당일 설치', '도시가스 신고 대행']
    keywords = [k for k in keywords if k and not k.startswith(' 보일러')]
    # 원고 태그도 키워드에 합친다
    for t in c['tags'][:14]:
        keywords.append(t)
    seen = set()
    keywords = [k for k in keywords if not (k in seen or seen.add(k))]

    # 같은 지역 다른 사례
    same_area = [x for x in cases if x['area_key'] == c['area_key'] and x['slug'] != slug]
    idx = next((i for i, x in enumerate(same_area) if x['num'] > c['num']), len(same_area))
    # 가까운 번호 순으로 5건
    same_area_sorted = sorted(same_area, key=lambda x: (abs(int(x['num']) - int(c['num'])), x['num']))[:5]

    chips = [f'<li><span>지역</span>{esc(c["loc"])}</li>']
    if c['model_label'] != '보일러':
        chips.append(f'<li><span>{"시공" if c["work"] == "분배기 교체" else "보일러"}</span>{esc(c["model_label"])}</li>')
    chips.append(f'<li><span>시공</span>{esc(c["work"])}</li>')
    if c['home']:
        chips.append(f'<li><span>주거 형태</span>{esc(c["home"])}</li>')
    if c.get('rec_date'):
        y, m, dd = c['rec_date'].split('-')
        chips.append(f'<li><span>시공일</span>{y}.{m}.{dd}</li>')

    toc_html = ''
    if len(toc) > 1:
        toc_html = ('<div class="side-card toc-card"><h2>이 현장의 시공 과정</h2><ol class="side-toc">'
                    + ''.join(f'<li><a href="#{sid}">{esc(name)}</a></li>' for sid, name in toc)
                    + '</ol></div>')

    def _mini(x):
        if x['photos']:
            img = (f'<img src="/images/case-stories/{x["slug"]}/01.jpg" alt="{esc(x["loc"])} {esc(record_scene(x) if x.get("is_record") else device(x))} 시공사례" '
                   f'width="96" height="96" loading="lazy" decoding="async">')
        else:
            img = f'<span class="mini-case-ph" aria-hidden="true">{esc(x["hood"])}</span>'
        sub = x['work'] if x['model_label'] == '보일러' else x['model_label']
        return (f'''<li><a class="mini-case" href="{x['url']}">
  {img}
  <span><strong>{esc(x['hood'])} · {esc(sub)}</strong><small>{esc(x['title'])}</small></span>
</a></li>''')

    related_html = ''.join(_mini(x) for x in same_area_sorted)

    area = c['area']
    area_link = f'<a href="/area/{area["slug"]}/">{esc(area["short"])} 시공사례 전체 보기</a>' if c['is_hub'] else '<a href="/cases/">전체 시공사례 보기</a>'

    info_rows = [('지역', c['loc'])]
    if c['model_label'] != '보일러':
        info_rows.append(('분배기' if c['work'] == '분배기 교체' else '보일러', c['model_label']))
    info_rows.append(('시공', c['work']))
    if c['home']:
        info_rows.append(('주거 형태', c['home']))
    if c.get('rec_date'):
        info_rows.append(('시공일', c['rec_date']))
    info_rows += [
        ('당일 설치', '오전 상담 시 당일 설치 우선 출동 (상담 08:00~24:00)'),
        ('도시가스 신고', '시공 후 지역 도시가스 회사에 신고 대행'),
        ('보증', '3년 무상 A/S · 시공하자보증 1년'),
    ]
    info_html = ''.join(f'<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>' for k, v in info_rows)

    trail = [('홈', '/'), ('시공사례', '/cases/')]
    if c['is_hub']:
        trail.append((area['short'], f'/area/{area["slug"]}/'))
    trail.append((c['hood'], None))

    if has_photo:
        cap_txt = c['loc'] + ' · ' + (c['work'] if c['model_label'] == '보일러' else c['model_label'] + ' · ' + c['work'])
        hero_alt = f"{c['loc']} {record_scene(c) if c.get('is_record') else scene_phrase(c)} 시공 현장"
        hero_html = (f'<figure class="case-hero">\n        '
                     + img_tag(hero, hero_alt, w1, h1, loading='eager', fetchpriority='high')
                     + f'\n        <figcaption>{esc(cap_txt)}</figcaption>\n      </figure>')
    else:
        hero_html = (f'<div class="case-record-note">'
                     f'<span class="crn-tag">현장 기록</span>'
                     f'<strong>{esc(c["loc"])} · {esc(c["model_label"])}</strong>'
                     f'<p>이 현장은 사진 대신 시공 날짜와 모델, 작업 내용을 기록으로 정리했습니다. 같은 조건의 설치 견적이 궁금하시면 보일러 사진 한 장으로 바로 안내드립니다.</p></div>')

    body = f'''{breadcrumb_html(trail)}
<article class="case-page">
  <div class="container case-layout">
    <div class="case-main">
      <header class="case-head">
        <p class="eyebrow"><span class="dot"></span> {esc(area['short'])} {esc(title_cat)} 시공사례</p>
        <h1>{esc(c['title'])}</h1>
        <p class="case-lead">{esc(c['excerpt'])}</p>
        <ul class="case-chips">{''.join(chips)}</ul>
      </header>

      {hero_html}

      <div class="case-body">
{body_html}
      </div>

      <div class="case-inline-cta">
        <p><strong>{esc(c['hood'])} 보일러 교체 상담</strong> — 현재 보일러 사진과 설치 위치를 보내주시면 모델과 견적을 바로 안내드립니다.</p>
        <div class="case-inline-cta-btns">
          <a class="btn btn--primary" href="tel:{PHONE}">전화 상담 {PHONE}</a>
          <a class="btn btn--kakao" href="{KAKAO}" target="_blank" rel="noopener noreferrer">카카오톡 1:1 상담</a>
          <a class="btn btn--line" href="/#price-table">보일러 가격표 보기</a>
        </div>
      </div>
    </div>

    <aside class="case-side" aria-label="시공 정보와 상담">
      <div class="side-card info-card">
        <h2>시공 정보</h2>
        <dl>{info_html}</dl>
        <a class="btn btn--primary btn--block" href="tel:{PHONE}">전화 상담 {PHONE}</a>
        <a class="btn btn--kakao btn--block" href="{KAKAO}" target="_blank" rel="noopener noreferrer">카카오톡 1:1 상담</a>
        <a class="btn btn--line btn--block" href="{SMARTSTORE}" target="_blank" rel="noopener noreferrer">스마트스토어 가격 보기</a>
      </div>
      {toc_html}
      <div class="side-card">
        <h2>같은 지역 시공사례</h2>
        <ul class="mini-list">{related_html or '<li class="mini-empty">같은 지역의 다른 사례가 준비 중입니다.</li>'}</ul>
        <p class="side-more">{area_link} · <a href="/cases/">전체 시공사례</a></p>
      </div>
    </aside>
  </div>
</article>
{cta_html(f"{c['loc']} {'보일러·분배기' if c['work'] == '분배기 교체' else '보일러 교체·설치'} 상담은 전화 {PHONE} 또는 카카오톡으로. 사진 한 장이면 모델과 용량을 바로 확인해 드립니다.")}'''

    graph = [
        {
            '@type': 'Article',
            '@id': c['canonical'] + '#article',
            'headline': c['title'],
            'description': c['excerpt'],
            'inLanguage': 'ko',
            **({'image': [f'{SITE}/images/case-stories/{slug}/{i:02d}.jpg' for i in range(1, len(c['photos']) + 1)]} if has_photo else {}),
            'datePublished': BUILD_DATE,
            'dateModified': BUILD_DATE,
            'author': {'@type': 'Organization', '@id': BIZ_ID, 'name': '부부홈올케어', 'url': SITE + '/'},
            'publisher': {
                '@type': 'Organization', '@id': BIZ_ID, 'name': '부부홈올케어',
                'logo': {'@type': 'ImageObject', 'url': SITE + '/images/logo.png'},
            },
            'mainEntityOfPage': {'@type': 'WebPage', '@id': c['canonical']},
            'about': {'@type': 'Thing', 'name': f"{c['loc']} {c['work']}" + ("" if c['model_label'] in ('보일러', '분배기 교체') else f" ({c['model_label']})")},
            'spatialCoverage': {'@type': 'Place', 'name': c['loc']},
            'keywords': ', '.join(keywords[:12]),
            'articleSection': f"{area['short']} {title_cat} 시공사례",
            'isPartOf': {'@id': SITE + '/cases/#archive'},
            'url': c['canonical'],
        },
        breadcrumb_ld(trail),
        {
            '@type': 'Service',
            '@id': c['canonical'] + '#service',
            'name': f"{c['loc']} {c['work']}·설치",
            'serviceType': f"{c['work']}·설치",
            'description': f"{c['loc']} 현장에서 {record_scene(c) if c.get('is_record') else scene_phrase(c)} 시공. 대표부부 100% 직접 시공, 오전 상담 시 당일 설치 우선 출동, 도시가스 시공 신고 대행.",
            'provider': {'@id': BIZ_ID},
            'areaServed': {'@type': 'Place', 'name': c['loc']},
            'availableChannel': {
                '@type': 'ServiceChannel',
                'servicePhone': {'@type': 'ContactPoint', 'telephone': '+82-10-2115-9363', 'contactType': 'customer service', 'availableLanguage': 'ko'},
                'serviceUrl': KAKAO,
            },
            'url': SITE + '/#price-table',
        },
    ]

    return page_shell(
        title=title, desc=desc, canonical=c['canonical'], keywords=keywords,
        og_image=og_url, og_image_w=ogw, og_image_h=ogh,
        jsonld_blocks={'@context': 'https://schema.org', '@graph': graph},
        body=body, active='cases', og_type='article',
    )


# --------------------------------------------------------------------------- #
# 7. 지역 허브 페이지
# --------------------------------------------------------------------------- #
def area_faqs(area, area_cases):
    short = area['short']
    faqs = [
        (f"{short}에서 보일러 당일 설치가 가능한가요?",
         f"네. 오전에 전화({PHONE})나 카카오톡으로 상담하시면 그날 바로 출동해 설치하는 일정을 우선으로 잡습니다. "
         f"{area['name']} {', '.join(area['hoods'][:4])} 등은 이동 시간이 짧아 당일 설치 일정을 먼저 확인해 드립니다. "
         "작업은 기존 보일러 철거부터 새 보일러 설치·시운전까지 보통 2~3시간 정도 걸립니다."),
        (f"도시가스 신고는 따로 해야 하나요?",
         "아니요. 부부홈올케어가 시공 후 도시가스 시공 신고를 대행합니다. 지역 도시가스 회사에 맞춰 시공확인서와 시공사진을 접수하고, "
         "고객님은 확인과 서명만 해 주시면 됩니다."),
    ]
    if area_cases:
        faqs.append((f"{short} 보일러 교체 시공사례는 어디서 볼 수 있나요?",
                     f"이 페이지 아래의 {short} 시공사례 목록에서 사진과 함께 확인하실 수 있습니다. "
                     "아파트·빌라·다세대·다가구·오피스텔·단독주택 등 현장별로 설치 전 점검부터 시공, 마무리 점검까지 정리했습니다."))
    return faqs


def faq_html(faqs):
    items = []
    for i, (q, a) in enumerate(faqs, 1):
        op = ' open' if i == 1 else ''
        items.append(f'''      <details class="faq-item"{op} id="faq-{i}">
        <summary><span class="faq-q" aria-hidden="true">Q</span><h3 class="faq-q-text">{esc(q)}</h3></summary>
        <div class="faq-a"><p>{esc(a)}</p></div>
      </details>''')
    return '<div class="faq-list">\n' + '\n'.join(items) + '\n    </div>'


def faq_ld(faqs):
    return {
        '@type': 'FAQPage',
        'mainEntity': [
            {'@type': 'Question', 'name': q,
             'acceptedAnswer': {'@type': 'Answer', 'text': a}}
            for q, a in faqs
        ],
    }


def build_area_page(area, area_cases, dims, all_cases):
    slug = area['slug']
    canonical = f'{SITE}/area/{slug}/'
    n = len(area_cases)
    short = area['short']
    title = f"{area['hub_title']} | 부부홈올케어"
    if n:
        desc = (f"{area['name']} 보일러 교체 시공사례를 사진과 함께 정리했습니다. "
                "대표부부 100% 직접 시공, 오전 상담 시 당일 설치 우선 출동, 도시가스 시공 신고 대행. "
                f"상담 {PHONE}.")
    else:
        desc = (f"{area['name']} 보일러 교체·당일 설치 출동 안내. 대표부부 100% 직접 시공, "
                f"도시가스 시공 신고 대행. 상담 {PHONE}.")
    cover_case = next((x for x in area_cases if x['photos']), None)
    og = SITE + (f"/images/case-stories/{cover_case['slug']}/01.jpg" if cover_case else '/images/case-stories/about/brand-header.jpg')
    ogw, ogh = dims[(cover_case['slug'], 1)] if cover_case else dims[('about', 1)]

    keywords = [f"{short} 보일러 교체", f"{short} 보일러", f"{short} 보일러 설치", f"{area['name']} 보일러 교체",
                f"{short} 보일러 당일 설치", f"{short} 도시가스 신고"]
    for hname in area['hoods']:
        clean = re.sub(r'\(.*\)', '', hname).strip()
        keywords.append(f"{clean} 보일러 교체")
        keywords.append(f"{clean} 보일러")

    # 동네·브랜드 요약
    hoods_with_cases = []
    for c in area_cases:
        if c['hood'] not in hoods_with_cases:
            hoods_with_cases.append(c['hood'])
    brand_count = {}
    for c in area_cases:
        if c['brand']:
            brand_count[c['brand']] = brand_count.get(c['brand'], 0) + 1
    brand_phrase = ' · '.join(b for b, _ in sorted(brand_count.items(), key=lambda kv: (-kv[1], kv[0])))

    stats = ['<li><strong>당일 설치</strong><span>오전 상담 시 우선 출동</span></li>',
             '<li><strong>100%</strong><span>대표부부 직접 시공</span></li>',
             '<li><strong>08~24시</strong><span>상담 시간</span></li>',
             '<li><strong>도시가스</strong><span>시공 신고 대행</span></li>']

    hood_tags = ''.join(f'<li>{esc(h)}</li>' for h in area['hoods'])

    if area_cases:
        cards = '\n'.join(case_card(c, dims) for c in area_cases)
        summary_line = (f"{esc(area['name'])}에서 대표부부가 직접 시공한 현장입니다. "
                        + (f"시공 지역: {esc(', '.join(hoods_with_cases))}. " if hoods_with_cases else '')
                        + (f"시공 보일러: {esc(brand_phrase)}." if brand_phrase else ''))
        cases_section = f'''<div class="block-head">
      <h2>{esc(short)} 보일러 교체 시공사례</h2>
      <p>{summary_line}</p>
    </div>
    <div class="case-grid">
{cards}
    </div>'''
    else:
        rep_cases = [x for x in (next((c for c in all_cases if c['num'] == num), None)
                                 for num in REPRESENTATIVE_CASES.get(area['key'], [])) if x]
        rep_cards = '\n'.join(case_card(x, dims) for x in rep_cases)
        cases_section = f'''<div class="empty-box">
      <h3>{esc(short)} 보일러 교체·당일 설치 출동</h3>
      <p>{esc(area['name'])} 전 지역 출장·상담이 가능합니다. 오전에 전화·카카오톡으로 상담하시면 그날 바로 시공하는 당일 설치 일정을 우선으로 잡고, 시공 후 도시가스 신고 대행까지 진행합니다. 아래에는 가까운 지역에서 실제로 시공한 대표 사례를 모았습니다.</p>
      <div class="empty-actions">
        <a class="btn btn--primary" href="tel:{PHONE}">{esc(short)} 보일러 상담 {PHONE}</a>
        <a class="btn btn--kakao" href="{KAKAO}" target="_blank" rel="noopener noreferrer">카카오톡 상담</a>
        <a class="btn btn--line" href="/#price-table">보일러 가격표 보기</a>
        <a class="btn btn--naver" href="{SMARTSTORE}" target="_blank" rel="noopener noreferrer">스마트스토어 가격 보기</a>
      </div>
    </div>'''
        if rep_cases:
            cases_section += f'''
    <div class="block-head block-head--gap">
      <h2>대표 시공 사례</h2>
      <p>가까운 지역에서 대표부부가 직접 시공한 현장입니다. 같은 보일러·비슷한 주거 형태의 사례를 참고해 보세요.</p>
    </div>
    <div class="case-grid">
{rep_cards}
    </div>'''

    # 인근 지역(다른 허브) 링크
    other_areas = [a for a in AREAS if a['key'] != slug]
    other_links = ''.join(
        f'<li><a href="/area/{a["slug"]}/">{esc(a["short"])}</a></li>'
        for a in other_areas)

    faqs = area_faqs(area, area_cases)

    trail = [('홈', '/'), ('지역별 시공사례', '/area/'), (short, None)]

    body = f'''{breadcrumb_html(trail)}
<section class="area-hero">
  <div class="container">
    <p class="eyebrow"><span class="dot"></span> 지역별 시공사례 · {esc(area['region'])} {esc(short)}</p>
    <h1>{esc(area['hub_title'])}</h1>
    <p class="page-lead">{esc(area['blurb'])}</p>
    <ul class="area-stats">{''.join(stats)}</ul>
    <div class="page-cta">
      <a class="btn btn--primary btn--lg" href="tel:{PHONE}">{esc(short)} 보일러 상담 {PHONE}</a>
      <a class="btn btn--kakao btn--lg" href="{KAKAO}" target="_blank" rel="noopener noreferrer">카카오톡 1:1 상담</a>
      <a class="btn btn--ghost btn--lg" href="/#price-table">보일러 가격표 보기</a>
      <a class="btn btn--naver btn--lg" href="{SMARTSTORE}" target="_blank" rel="noopener noreferrer">스마트스토어 가격 보기</a>
    </div>
  </div>
</section>

<section class="section section--tight">
  <div class="container">
    <div class="area-info-grid">
      <div class="info-panel">
        <h2>{esc(short)} 출장 지역</h2>
        <ul class="hood-tags">{hood_tags}</ul>
        <p class="info-note">{esc(area['name'])} 전 지역 출장이 가능합니다. 서울 25개 구·경기 28개 시 전 지역 상담도 가능하며, 일부 외곽 지역은 출장비용이 발생할 수 있습니다.</p>
      </div>
      <div class="info-panel">
        <h2>{esc(short)} 보일러 교체 안내</h2>
        <ul class="check-bullets">
          <li><strong>당일 설치</strong> 오전 상담 시 당일 설치 우선 출동 (상담 08:00~24:00)</li>
          <li><strong>시공 시간</strong> 기존 보일러 철거·수거부터 설치·시운전까지 보통 2~3시간</li>
          <li><strong>도시가스 신고</strong> 시공 후 지역 도시가스 회사에 신고 대행</li>
          <li><strong>기본 설치 포함</strong> 기존 보일러 철거·수거, 표준연통(기본 1m) 교체, 내열 실리콘 마감, 무선 일산화탄소(CO) 경보기, 시운전</li>
          <li><strong>보증</strong> 3년 무상 A/S · 시공하자보증 1년 · 삼성화재 가스사고배상책임보험 3억·생산물배상책임보험</li>
        </ul>
      </div>
    </div>

    {cases_section}

    <div class="block-head">
      <h2>{esc(short)} 보일러 교체 <em>자주 묻는 질문</em></h2>
    </div>
    {faq_html(faqs)}

    <div class="block-head">
      <h2>다른 지역 시공사례</h2>
    </div>
    <ul class="area-link-grid">{other_links}</ul>
  </div>
</section>
{cta_html(f"{area['name']} 보일러 교체·설치 상담은 전화 {PHONE} 또는 카카오톡으로. 보일러 사진 한 장이면 모델과 용량을 바로 확인해 드립니다.")}'''

    collection = {
        '@type': 'CollectionPage',
        '@id': canonical + '#webpage',
        'url': canonical,
        'name': area['hub_title'],
        'description': desc,
        'inLanguage': 'ko',
        'isPartOf': {'@id': SITE + '/#website'},
        'about': {'@type': 'Place', 'name': area['name']},
    }
    if area_cases:
        collection['mainEntity'] = {
            '@type': 'ItemList',
            'name': f"{short} 보일러 교체 시공사례",
            'numberOfItems': n,
            'itemListElement': [
                {'@type': 'ListItem', 'position': i,
                 'url': SITE + c['url'], 'name': c['title']}
                for i, c in enumerate(area_cases, 1)
            ],
        }
    graph = [
        collection,
        breadcrumb_ld(trail),
        {
            '@type': 'Service',
            '@id': canonical + '#service',
            'name': f"{short} 보일러 교체·설치",
            'serviceType': '보일러 교체·설치',
            'description': f"{area['name']} 보일러 교체·설치 출장. 대표부부 100% 직접 시공, 오전 상담 시 당일 설치 우선 출동, 도시가스 시공 신고 대행.",
            'provider': {'@id': BIZ_ID},
            'areaServed': {'@type': 'Place', 'name': area['name']},
            'url': canonical,
        },
        faq_ld(faqs),
    ]

    return page_shell(
        title=title, desc=desc, canonical=canonical, keywords=keywords,
        og_image=og, og_image_w=ogw, og_image_h=ogh,
        jsonld_blocks={'@context': 'https://schema.org', '@graph': graph},
        body=body, active='area',
    )


# --------------------------------------------------------------------------- #
# 8. 전체 시공사례 목록 (/cases/)
# --------------------------------------------------------------------------- #
def build_cases_index(cases, dims):
    canonical = SITE + '/cases/'
    n = len(cases)
    title = '동네별 보일러 교체 시공사례 | 부부홈올케어'
    desc = ('부부홈올케어가 대표부부 직접 시공한 보일러 교체 현장을 동네별로 정리했습니다. '
            '남양주·구리·의정부·하남·양주·포천·성남·광주·김포·고양과 서울 중랑·노원·도봉·강북·성북·동대문·광진·성동·강동·송파·관악·영등포·서초·강남·은평·종로·용산·중구·구로·동작 등 '
            f'지역별 시공사례와 모델을 사진과 현장 기록으로 확인하세요. 상담 {PHONE}.')
    keywords = ['보일러 교체 시공사례', '보일러 교체 후기', '동네별 보일러 교체', '남양주 보일러 교체', '서울 보일러 교체',
                '구리 보일러 교체', '의정부 보일러 교체', '포천 보일러 교체', '성남 보일러 교체', '광주 보일러 교체',
                '중랑구 보일러 교체', '노원구 보일러 교체', '도봉구 보일러 교체', '성북구 보일러 교체', '강북구 보일러 교체',
                '동대문구 보일러 교체', '광진구 보일러 교체', '성동구 보일러 교체', '강동구 보일러 교체', '송파구 보일러 교체',
                '관악구 보일러 교체', '영등포구 보일러 교체', '서초구 보일러 교체', '강남구 보일러 교체', '은평구 보일러 교체',
                '종로구 보일러 교체', '용산구 보일러 교체', '중구 보일러 교체', '하남 보일러 교체', '양주 보일러 교체',
                '김포 보일러 교체', '고양 보일러 교체', '구로구 보일러 교체', '동작구 보일러 교체',
                '보일러 당일 설치', '도시가스 신고 대행']
    w, h = dims[('about', 1)]

    # 지역별 묶음 (모든 시공 지역이 AREAS 허브와 1:1)
    hub_groups = []
    for a in AREAS:
        grp = [c for c in cases if c['area_key'] == a['key']]
        hub_groups.append((a, grp))

    chips = ''.join(
        f'<li><a href="#area-{a["slug"]}">{esc(a["short"])}</a></li>'
        for a, g in hub_groups)

    sections = []
    for a, grp in hub_groups:
        if grp:
            cards = '\n'.join(case_card(c, dims) for c in grp)
            sections.append(f'''<section class="area-group" id="area-{a['slug']}">
  <div class="block-head block-head--row">
    <div>
      <h2>{esc(a['short'])} 보일러 교체 시공사례</h2>
      <p>{esc(a['blurb'])}</p>
    </div>
    <a class="block-more" href="/area/{a['slug']}/">{esc(a['short'])} 지역 허브 <span aria-hidden="true">→</span></a>
  </div>
  <div class="case-grid">
{cards}
  </div>
</section>''')
        else:
            sections.append(f'''<section class="area-group area-group--empty" id="area-{a['slug']}">
  <div class="block-head block-head--row">
    <div>
      <h2>{esc(a['short'])} 보일러 교체 <em>당일설치 출동</em></h2>
      <p>{esc(a['name'])} 전 지역 출장·상담이 가능합니다. 지역 허브에서 출장 지역과 대표 시공 사례, 가격표를 확인하실 수 있습니다.</p>
    </div>
    <a class="block-more" href="/area/{a['slug']}/">{esc(a['short'])} 지역 허브 <span aria-hidden="true">→</span></a>
  </div>
</section>''')

    trail = [('홈', '/'), ('시공사례', None)]
    body = f'''{breadcrumb_html(trail)}
<section class="area-hero">
  <div class="container">
    <p class="eyebrow"><span class="dot"></span> 시공사례 아카이브</p>
    <h1>동네별 보일러 교체 <em>시공사례</em></h1>
    <p class="page-lead">부부홈올케어 대표부부가 하청 없이 100% 직접 시공한 보일러 교체 현장을 동네별로 정리했습니다.
    설치 전 점검부터 시공, 배관·연도 마감, 시운전까지 현장마다 사진과 함께 확인하실 수 있습니다.</p>
    <ul class="area-stats">
      <li><strong>당일 설치</strong><span>오전 상담 시 우선 출동</span></li>
      <li><strong>100%</strong><span>대표부부 직접 시공</span></li>
      <li><strong>08~24시</strong><span>상담 시간</span></li>
      <li><strong>도시가스</strong><span>시공 신고 대행</span></li>
    </ul>
    <div class="page-cta">
      <a class="btn btn--primary btn--lg" href="tel:{PHONE}">보일러 상담 {PHONE}</a>
      <a class="btn btn--kakao btn--lg" href="{KAKAO}" target="_blank" rel="noopener noreferrer">카카오톡 1:1 상담</a>
      <a class="btn btn--ghost btn--lg" href="/#price-table">보일러 가격표 보기</a>
      <a class="btn btn--naver btn--lg" href="{SMARTSTORE}" target="_blank" rel="noopener noreferrer">스마트스토어 가격 보기</a>
    </div>
  </div>
</section>

<section class="section section--tight">
  <div class="container">
    <nav class="area-chips" aria-label="지역별 바로가기">
      <h2>지역별 바로가기</h2>
      <ul>{chips}</ul>
    </nav>
{chr(10).join(sections)}
  </div>
</section>
{cta_html('어느 동네인지 알려주시면 가까운 시공사례와 함께 당일 설치 가능 시간을 바로 확인해 드립니다.')}'''

    graph = [
        {
            '@type': 'CollectionPage',
            '@id': SITE + '/cases/#archive',
            'url': canonical,
            'name': '동네별 보일러 교체 시공사례',
            'description': desc,
            'inLanguage': 'ko',
            'isPartOf': {'@id': SITE + '/#website'},
            'mainEntity': {
                '@type': 'ItemList',
                'name': '부부홈올케어 보일러 교체 시공사례',
                'numberOfItems': n,
                'itemListElement': [
                    {'@type': 'ListItem', 'position': i, 'url': SITE + c['url'], 'name': c['title']}
                    for i, c in enumerate(cases, 1)
                ],
            },
        },
        breadcrumb_ld(trail),
    ]

    return page_shell(
        title=title, desc=desc, canonical=canonical, keywords=keywords,
        og_image=SITE + '/images/case-stories/about/brand-header.jpg', og_image_w=w, og_image_h=h,
        jsonld_blocks={'@context': 'https://schema.org', '@graph': graph},
        body=body, active='cases',
    )


# --------------------------------------------------------------------------- #
# 9. 지역 허브 목록 (/area/)
# --------------------------------------------------------------------------- #
def build_area_index(cases, dims):
    canonical = SITE + '/area/'
    title = '지역별 보일러 교체 시공사례 | 남양주·구리·의정부·성남·광주·서울 20개 구 | 부부홈올케어'
    desc = ('남양주·구리·의정부·하남·양주·포천·광주·성남·김포·고양과 서울 중랑·노원·도봉·성북·강북·동대문·광진·성동·강동·송파·관악·영등포·서초·강남·은평·종로·용산·중구·구로·동작 등 '
            f'30개 지역별 보일러 교체 시공사례와 출장 안내를 한 곳에 모았습니다. 상담 {PHONE}.')
    keywords = ['지역별 보일러 교체', '동네별 보일러 교체']
    for a in AREAS:
        keywords.append(f"{a['short']} 보일러 교체")
    w, h = dims[('about', 1)]

    cards = []
    for a in AREAS:
        grp = [c for c in cases if c['area_key'] == a['key']]
        cov = next((x for x in grp if x['photos']), None)
        if grp and cov:
            cover = f"/images/case-stories/{cov['slug']}/01.jpg"
            cw, ch = dims[(cov['slug'], 1)]
            media = img_tag(cover, f"{a['name']} 보일러 교체 시공사례", cw, ch)
            cta = '당일설치 출동 · 시공사례 보기'
        else:
            media = f'<span class="area-card2-empty">{esc(a["short"])} 보일러<br>당일설치 출동</span>'
            cta = '출동 지역·상담 안내 보기'
        media_cls = 'area-card2-media' if grp else 'area-card2-media area-card2-media--empty'
        cards.append(f'''<article class="area-card2">
  <a href="/area/{a['slug']}/">
    <div class="{media_cls}">{media}</div>
    <div class="area-card2-body">
      <h2>{esc(a['short'])} 보일러 교체</h2>
      <p>{esc(a['name'])} · {esc(', '.join(a['hoods'][:5]))}</p>
      <span class="area-card2-cta">{cta} <span aria-hidden="true">→</span></span>
    </div>
  </a>
</article>''')

    trail = [('홈', '/'), ('지역별 시공사례', None)]
    body = f'''{breadcrumb_html(trail)}
<section class="area-hero">
  <div class="container">
    <p class="eyebrow"><span class="dot"></span> 지역별 시공사례</p>
    <h1>지역별 보일러 교체 <em>시공사례</em></h1>
    <p class="page-lead">부부홈올케어가 출동하는 30개 지역의 보일러 교체 시공사례와 출장 안내입니다.
    지역을 선택하면 그 동네의 시공사례, 출장 지역, 당일 설치·도시가스 신고 안내, 자주 묻는 질문을 한 번에 볼 수 있습니다.</p>
    <div class="page-cta">
      <a class="btn btn--primary btn--lg" href="tel:{PHONE}">보일러 상담 {PHONE}</a>
      <a class="btn btn--kakao btn--lg" href="{KAKAO}" target="_blank" rel="noopener noreferrer">카카오톡 1:1 상담</a>
      <a class="btn btn--ghost btn--lg" href="/cases/">전체 시공사례 보기</a>
      <a class="btn btn--ghost btn--lg" href="/#price-table">보일러 가격표 보기</a>
    </div>
  </div>
</section>

<section class="section section--tight">
  <div class="container">
    <div class="area-card-grid">
{chr(10).join(cards)}
    </div>
    <p class="info-note">위 30개 지역 외에도 서울 25개 구·경기 28개 시 전 지역 상담과 출장이 가능합니다. 일부 외곽 지역은 출장비용이 발생할 수 있습니다.</p>
  </div>
</section>
{cta_html('지역을 선택해 시공사례를 확인하시거나, 전화·카카오톡으로 바로 상담하세요.')}'''

    graph = [
        {
            '@type': 'CollectionPage',
            '@id': SITE + '/area/#webpage',
            'url': canonical, 'name': '지역별 보일러 교체 시공사례', 'description': desc,
            'inLanguage': 'ko', 'isPartOf': {'@id': SITE + '/#website'},
            'mainEntity': {
                '@type': 'ItemList', 'name': '지역별 시공사례 허브', 'numberOfItems': len(AREAS),
                'itemListElement': [
                    {'@type': 'ListItem', 'position': i,
                     'url': f"{SITE}/area/{a['slug']}/", 'name': a['hub_title']}
                    for i, a in enumerate(AREAS, 1)
                ],
            },
        },
        breadcrumb_ld(trail),
    ]
    return page_shell(
        title=title, desc=desc, canonical=canonical, keywords=keywords,
        og_image=SITE + '/images/case-stories/about/brand-header.jpg', og_image_w=w, og_image_h=h,
        jsonld_blocks={'@context': 'https://schema.org', '@graph': graph},
        body=body, active='area',
    )


# --------------------------------------------------------------------------- #
# 10. 소개 페이지 (/about/) — 000_첫인사 기반
# --------------------------------------------------------------------------- #
def build_about_page(cases, dims):
    canonical = SITE + '/about/'
    title = '부부홈올케어 소개 | 하청 없이 대표부부가 100% 직접 시공합니다'
    desc = ('남양주 진접읍에서 보일러·에어컨을 설치하는 부부홈올케어. 하청 없이 대표부부가 100% 직접 시공하고, '
            '난방시공업 2종·가스시공업 3종 보유, 삼성화재 가스사고배상책임보험 3억 가입. 도시가스 시공 신고 대행. '
            f'상담 {PHONE}.')
    keywords = ['부부홈올케어', '부부홈올케어 소개', '남양주 보일러', '보일러 교체', '보일러 설치', '대표부부 직접 시공',
                '도시가스 신고 대행', '난방시공업 2종', '가스시공업 3종']
    w, h = dims[('about', 1)]
    n = len(cases)

    trail = [('홈', '/'), ('부부홈올케어 소개', None)]

    body = f'''{breadcrumb_html(trail)}
<article class="about-page">
  <div class="container about-layout">
    <div class="about-main">
      <p class="eyebrow"><span class="dot"></span> 부부홈올케어 소개</p>
      <h1>부부홈올케어는 <em>이렇게 일합니다</em></h1>
      <p class="page-lead">안녕하세요. 남양주에서 보일러와 에어컨을 설치하는 부부홈올케어입니다.
      보일러 교체를 앞두고 어디에 맡겨야 할지 고민되실 때, 저희가 어떤 방식으로 일하는지 먼저 보여드리려고 합니다.</p>

      <figure class="about-hero">
        {img_tag('/images/case-stories/about/brand-header.jpg', '부부홈올케어 브랜드 소개 — 하청 없이 대표부부가 100% 직접 시공합니다', w, h, loading='eager')}
      </figure>

      <h2>하청 없이 대표부부가 100% 직접 시공합니다</h2>
      <p>상담한 사람과 실제로 시공하는 사람이 같고, 마무리 확인까지 대표가 직접 합니다.
      작업 전에는 현재 보일러 사진과 배관 상태를 확인하고, 현장에 맞는 모델과 배관 방법을 먼저 안내드립니다.
      설치 후에는 난방·온수 작동, 배기 상태, 가스 누설까지 확인한 뒤 주변 정리까지 마치고 돌아섭니다.</p>

      <h2>자격과 보험</h2>
      <ul class="check-bullets">
        <li><strong>난방시공업 2종 · 가스시공업 3종</strong> 보유</li>
        <li>국가기술자격(온수온돌기능사) · 가스안전관리자격 · 에어컨 설치 기술자 1급 자격 보유</li>
        <li>삼성화재 가스사고배상책임보험 3억 · 생산물배상책임보험 가입, KB손해보험 배상책임보험 가입</li>
        <li>도시가스 정식 등록 업체</li>
      </ul>

      <h2>설치 가능 지역</h2>
      <p>서울 20개 구와 경기 10개 시를 집중 출동 지역으로 두고 있으며, 서울·경기 전 지역 상담과 출장이 가능합니다.
      그동안 시공한 지역은 남양주(다산·진접·별내·오남·호평·금곡·퇴계원·덕소), 구리, 의정부, 하남, 양주, 포천, 광주, 성남, 김포, 고양과
      서울 노원·도봉·중랑·성동·광진·강동·송파·강남·서초·관악·은평·용산·종로·동대문·성북·강북·중구·구로·동작 등입니다.</p>
      <ul class="hood-tags">
        <li>남양주</li><li>구리</li><li>의정부</li><li>하남</li><li>양주</li><li>포천</li><li>성남</li><li>광주</li><li>김포</li><li>고양</li>
        <li>서울 중랑구</li><li>노원구</li><li>도봉구</li><li>강북구</li><li>성북구</li><li>동대문구</li><li>광진구</li><li>성동구</li><li>강동구</li><li>송파구</li>
        <li>관악구</li><li>영등포구</li><li>서초구</li><li>강남구</li><li>은평구</li><li>종로구</li><li>용산구</li><li>중구</li><li>구로구</li><li>동작구</li>
      </ul>
      <p><a class="inline-link" href="/area/">지역별 시공사례 허브 보기 →</a> · <a class="inline-link" href="/cases/">동네별 시공사례 전체 보기 →</a></p>

      <h2>도시가스 시공 신고 대행 · 보증</h2>
      <p>시공 후 도시가스 시공 신고는 부부홈올케어가 대행합니다. 지역 도시가스 회사에 맞춰 시공확인서와 시공사진을 접수하고,
      고객님은 확인과 서명만 해 주시면 됩니다. 기본 설치에는 기존 보일러 철거·수거, 표준연통(기본 1m) 교체, 내열 실리콘 마감,
      무선 일산화탄소(CO) 경보기, 배관청소, 시운전이 포함됩니다. 3년 무상 A/S와 시공하자보증 1년을 드립니다.</p>
      <p>보일러 가격과 모델별 온라인 판매가는 <a class="inline-link" href="/#price-table">홈페이지 가격표</a>와
      <a class="inline-link" href="{SMARTSTORE}" target="_blank" rel="noopener noreferrer">스마트스토어</a>에서 확인하실 수 있습니다.</p>

      <h2>상담 안내</h2>
      <p>전화 {PHONE} (08:00 ~ 24:00), 카카오톡 1:1 상담, 문자 상담 모두 가능합니다.
      보일러 명판과 설치 공간 사진을 보내주시면 모델과 용량, 추가요금 여부를 먼저 안내드립니다.</p>
      <div class="case-inline-cta-btns">
        <a class="btn btn--primary" href="tel:{PHONE}">전화 상담 {PHONE}</a>
        <a class="btn btn--kakao" href="{KAKAO}" target="_blank" rel="noopener noreferrer">카카오톡 1:1 상담</a>
        <a class="btn btn--line" href="/cases/">시공사례 보기</a>
      </div>
    </div>
    <aside class="case-side">
      <div class="side-card info-card">
        <h2>부부홈올케어</h2>
        <dl>
          <div><dt>상호</dt><dd>부부홈올케어</dd></div>
          <div><dt>대표</dt><dd>강성민</dd></div>
          <div><dt>사업자등록번호</dt><dd>505-23-20271</dd></div>
          <div><dt>전화</dt><dd><a href="tel:{PHONE}">{PHONE}</a></dd></div>
          <div><dt>주소</dt><dd>경기 남양주시 진접읍 장현로 122</dd></div>
          <div><dt>상담 시간</dt><dd>08:00 - 24:00</dd></div>
        </dl>
        <a class="btn btn--primary btn--block" href="tel:{PHONE}">전화 상담 {PHONE}</a>
        <a class="btn btn--kakao btn--block" href="{KAKAO}" target="_blank" rel="noopener noreferrer">카카오톡 1:1 상담</a>
      </div>
      <div class="side-card">
        <h2>바로가기</h2>
        <ul class="side-links">
          <li><a href="/cases/">동네별 시공사례 전체</a></li>
          <li><a href="/area/">지역별 시공사례 허브</a></li>
          <li><a href="/#price-table">보일러 온라인 가격표</a></li>
          <li><a href="/#store">온라인 스토어</a></li>
          <li><a href="/#faq">자주 묻는 질문</a></li>
        </ul>
      </div>
    </aside>
  </div>
</article>
{cta_html('보일러·에어컨 설치 상담은 전화 또는 카카오톡으로. 사진 한 장이면 안내가 빨라집니다.')}'''

    graph = [
        {
            '@type': 'AboutPage',
            '@id': canonical + '#webpage',
            'url': canonical, 'name': '부부홈올케어 소개', 'description': desc,
            'inLanguage': 'ko',
            'isPartOf': {'@id': SITE + '/#website'},
            'about': {'@id': BIZ_ID},
            'mainEntity': {'@id': BIZ_ID},
        },
        breadcrumb_ld(trail),
    ]
    return page_shell(
        title=title, desc=desc, canonical=canonical, keywords=keywords,
        og_image=SITE + '/images/case-stories/about/brand-header.jpg', og_image_w=w, og_image_h=h,
        jsonld_blocks={'@context': 'https://schema.org', '@graph': graph},
        body=body,
    )


# --------------------------------------------------------------------------- #
# 11. sitemap.xml
# --------------------------------------------------------------------------- #
def build_sitemap(cases):
    urls = [(SITE + '/', '1.0', 'weekly'),
            (SITE + '/cases/', '0.9', 'weekly'),
            (SITE + '/area/', '0.8', 'monthly'),
            (SITE + '/about/', '0.5', 'monthly')]
    for a in AREAS:
        urls.append((f'{SITE}/area/{a["slug"]}/', '0.8', 'weekly'))
    for c in cases:
        urls.append((SITE + c['url'], '0.7', 'monthly'))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, prio, freq in urls:
        lines += ['  <url>',
                  f'    <loc>{html.escape(loc)}</loc>',
                  f'    <lastmod>{BUILD_DATE}</lastmod>',
                  f'    <changefreq>{freq}</changefreq>',
                  f'    <priority>{prio}</priority>',
                  '  </url>']
    lines.append('</urlset>')
    return '\n'.join(lines) + '\n', len(urls)


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main():
    global FORCE_IMAGES
    ap = argparse.ArgumentParser()
    ap.add_argument('--force-images', action='store_true')
    args = ap.parse_args()
    FORCE_IMAGES = args.force_images

    cases = load_cases()
    print(f'cases parsed: {len(cases)}')
    dims = build_images(cases)
    print('images optimized:', len(dims))

    # 안전 점검: 금지 문구
    for c in cases:
        blob = json.dumps(c, ensure_ascii=False)
        for f in FORBIDDEN:
            if f in blob:
                raise SystemExit(f'금지 문구 {f!r} 발견: {c["num"]}')

    # 개별 사례
    for c in cases:
        write(os.path.join(CASES_DIR, c['slug'], 'index.html'), build_case_page(c, dims, cases))
    # 목록·허브·소개
    write(os.path.join(CASES_DIR, 'index.html'), build_cases_index(cases, dims))
    for a in AREAS:
        grp = [c for c in cases if c['area_key'] == a['key']]
        write(os.path.join(AREA_DIR, a['slug'], 'index.html'), build_area_page(a, grp, dims, cases))
    write(os.path.join(AREA_DIR, 'index.html'), build_area_index(cases, dims))
    write(os.path.join(ABOUT_DIR, 'index.html'), build_about_page(cases, dims))

    sm, n = build_sitemap(cases)
    write(SITEMAP, sm)
    print(f'pages written: {len(cases)} cases + 1 cases index + {len(AREAS)} area hubs + 1 area index + 1 about')
    print(f'sitemap urls: {n}')


if __name__ == '__main__':
    FORCE_IMAGES = False
    main()
