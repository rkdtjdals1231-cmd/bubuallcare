#!/usr/bin/env python3
"""시공 사례(교체 전·후 비교샷) 갤러리 빌더.

역할
1. cases.json 에 적힌 원본 비교샷을 웹용(가로 1200px, JPEG q84)으로 줄여 images/cases/ 에 저장
2. cases.json 순서(=최신순) 그대로 index.html 의 CASES:START ~ CASES:END 사이에 <figure> 들을 생성
   - 처음 6장 뒤의 카드는 class="shot is-more"로 생성해 PC에서 접힌 상태로 시작
3. 갤러리 아래 '시공사례 더보기 (6 / N)' 버튼과 섹션 문구의 총 장수(장수·곳수)를 자동 갱신
4. 스와이프 안내 문구의 장수도 자동 갱신

매일 새 비교샷을 추가하는 법
- 비교샷 파일을 downloads/naver-place-news/{날짜}/ 에 만든 뒤
- cases.json 맨 앞(최신)에 항목을 추가하고 이 스크립트를 실행:
    python3 tools/build-cases.py
"""
import json
import os
import re
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES_JSON = os.path.join(ROOT, 'cases.json')
OUT_DIR = os.path.join(ROOT, 'images', 'cases')
INDEX = os.path.join(ROOT, 'index.html')
VERSION = '20261224-1'
MAX_W = 1200
QUALITY = 84
# PC 첫 화면에 보이는 장수(3열 x 2줄)와 '더보기'를 누를 때마다 더 펼치는 장수
INITIAL_VISIBLE = 6
MORE_STEP = 12


def norm_alt_work(work):
    """지역 뒤에 붙일 작업 이름을 자연스럽게 만든다."""
    if work == '보일러 위치 변경':
        return '보일러 위치 변경 시공'
    if work == '보일러·분배기':
        return '보일러·분배기'
    if work.endswith('보일러'):
        return work
    if work == '새 보일러':
        return work
    return work + ' 보일러'


def alt_text(region, work):
    if work == '보일러 위치 변경':
        return f'{region} 보일러 위치 변경 시공 전후 비교'
    if work == '보일러·분배기':
        return f'{region} 보일러·분배기 교체 전후 비교'
    if work == '새 보일러':
        return f'{region} 새 보일러 교체 전후 비교'
    return f'{region} {norm_alt_work(work)} 교체 전후 비교'


def caption_work(work):
    if work == '보일러 위치 변경':
        return '보일러 위치 변경 시공'
    if work == '보일러·분배기':
        return '보일러·분배기 교체'
    if work == '새 보일러':
        return '새 보일러 교체'
    if work.endswith('보일러'):
        return work + ' 교체'
    return work + ' 보일러 교체'


def optimize(src, dest):
    im = Image.open(src)
    im = im.convert('RGB')
    if im.width > MAX_W:
        h = round(im.height * MAX_W / im.width)
        im = im.resize((MAX_W, h), Image.LANCZOS)
    im.save(dest, 'JPEG', quality=QUALITY, optimize=True, progressive=True)
    return im.size


def esc(s):
    return (s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            .replace('"', '&quot;'))


def figure_html(c, idx):
    web = c['web']
    alt = esc(c.get('alt') or alt_text(c['region'], c['work']))
    label = esc(c.get('caption') or caption_work(c['work']))
    date = (' · ' + esc(c['date_label'])) if c.get('date_label') else ''
    # 처음 INITIAL_VISIBLE장 뒤의 카드는 DOM에 두되 숨겨 두고 '더보기'로 펼친다
    cls = 'shot is-more' if idx >= INITIAL_VISIBLE else 'shot'
    return (
        f'      <figure class="{cls}">\n'
        f'        <button class="shot-btn" type="button" data-full="{web}?v={VERSION}" aria-label="{esc(c["region"])} 시공 사진 크게 보기">\n'
        f'          <img src="{web}?v={VERSION}" alt="{alt}" width="1200" height="675" loading="lazy" decoding="async">\n'
        '        </button>\n'
        f'        <figcaption><strong>{esc(c["region"])}</strong><span>{label}{date}</span></figcaption>\n'
        '      </figure>'
    )


def main():
    with open(CASES_JSON, encoding='utf-8') as f:
        cases = json.load(f)['cases']

    os.makedirs(OUT_DIR, exist_ok=True)
    made = 0
    for c in cases:
        src = os.path.join(os.path.dirname(ROOT), c['source'])
        dest = os.path.join(ROOT, c['web'])
        if not os.path.exists(src):
            sys.exit(f'원본 없음: {c["source"]}')
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        w, h = optimize(src, dest)
        if (w, h) != (1200, 675):
            sys.exit(f'비율 확인 필요: {c["source"]} -> {w}x{h}')
        made += 1

    total = len(cases)
    figs = '\n'.join(figure_html(c, i) for i, c in enumerate(cases))

    # 갤러리 바로 아래 '시공사례 더보기 (6 / N)' 버튼 — 총 장수는 cases.json 장수에서 자동 계산
    more_btn = ''
    if total > INITIAL_VISIBLE:
        more_btn = (
            '    <div class="gallery-more">\n'
            '      <button class="btn btn--line gallery-more-btn" id="casesMore" type="button"'
            ' aria-controls="casesGallery" aria-expanded="false"'
            f' data-initial="{INITIAL_VISIBLE}" data-step="{MORE_STEP}">\n'
            '        <span class="gallery-more-label">시공사례 더보기</span>'
            f'<span class="gallery-more-count">({INITIAL_VISIBLE} / {total})</span>\n'
            '      </button>\n'
            '    </div>\n'
        )

    block = ('    <!-- CASES:START (tools/build-cases.py 가 cases.json 으로 생성) -->\n'
             '    <div class="gallery" id="casesGallery">\n'
             f'{figs}\n'
             '    </div>\n'
             f'{more_btn}'
             '    <!-- CASES:END -->')

    with open(INDEX, encoding='utf-8') as f:
        html = f.read()

    if '<!-- CASES:START' in html:
        html = re.sub(r'    <!-- CASES:START.*?<!-- CASES:END -->', block, html, flags=re.S)
    else:
        start = html.index('    <div class="gallery">')
        end = html.index('    </div>\n    <p class="swipe-hint">', start)
        html = html[:start] + block + html[end + len('    </div>'):]

    html = re.sub(r'옆으로 넘겨 \d+장을', f'옆으로 넘겨 {total}장을', html)
    html = re.sub(r'직접 작업한 보일러 교체 현장 \d+곳',
                  f'직접 작업한 보일러 교체 현장 {total}곳', html)

    with open(INDEX, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f'이미지 {made}장 최적화 · HTML {len(cases)}장 반영')


if __name__ == '__main__':
    main()
