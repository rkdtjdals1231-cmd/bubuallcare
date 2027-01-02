# -*- coding: utf-8 -*-
"""장부·매니저 기록 기반 시공사례(사진 유무 무관) 데이터.

- 매니저 장부(2026-09-23 ~ 2026-12-15)와 매니저 앱 예약 기록(2026-12-17 ~ 12-26) 중
  기존 블로그 원고 84건·추가 원고 4건과 겹치지 않는 실제 시공 건을 담는다.
- 고객 실명·연락처·동호수는 넣지 않는다. 건물/동네 이름만 쓴다.
- RECORD_CASES: slug, area_key, loc, hood, title, brand, model_label, work, home, date,
  detail(현장 작업 키워드 목록), no_photos(사진 없는 텍스트 기록 페이지)
- 실제 사진 파일은 PHOTO_SRC_DIR/{slug}/01.jpg ... 로 미리 준비(모자이크 처리 완료)해 둔다.
"""

import os

PHOTO_SRC_DIR = os.environ.get('RECORD_PHOTO_DIR', '/workspace/work/case_records/src')

# --------------------------------------------------------------------------- #
# 문장 뱅크(페이지마다 다른 문장이 나오도록 해시로 고른다)
# --------------------------------------------------------------------------- #
OPENERS = [
    "{date_kr} {loc} 현장에서 보일러 교체 시공을 진행했습니다. 새로 설치한 기기는 {model}입니다.",
    "{date_kr} {loc} 현장에서 기존 보일러를 내리고 {model} 보일러로 교체했습니다.",
    "{date_kr} 찾아간 {loc} 현장에서 {model} 보일러로 교체 시공했습니다.",
    "{date_kr} {loc} 보일러 교체 현장입니다. 설치한 모델은 {model}입니다.",
]

STEP_A = [
    "작업 전에 가스 밸브를 잠그고 기존 보일러와 연통, 배관 연결부의 누수·부식 흔적을 먼저 살폈습니다. 기존 보일러를 내린 뒤 벽면 수평을 다시 잡고 새 보일러를 같은 자리에 설치했습니다.",
    "먼저 기존 보일러의 가스와 전원을 차단하고 배관·연통을 분리해 철거했습니다. 새 보일러를 거는 자리의 수평과 벽면 상태를 확인한 뒤 본체를 고정했습니다.",
    "기존 보일러를 철거하고 벽면을 정돈한 뒤 새 보일러를 설치했습니다. 이전 배관은 최대한 살리되, 구경과 연결 위치가 새 기기에 맞는지 하나씩 확인했습니다.",
    "작업은 기존 보일러 철거, 새 보일러 설치, 연통·배관 연결, 시운전 순서로 진행했습니다. 철거 과정에서 흔들린 배관은 다시 잡고 고정했습니다.",
]

FLUE_PARA = [
    "상부 연통은 배기 방향에 맞춰 연결하고 벽을 지나는 구간의 틈새는 내열 실리콘으로 마감했습니다. 외부로 나가는 배기구는 빗물과 역풍이 직접 들어오지 않도록 방향을 확인했습니다.",
    "배기 연통은 기존 구멍 위치와 외벽 방향을 확인해 연결했고, 구멍 주변은 내열 실리콘으로 틈새를 막았습니다.",
    "연통 이음부는 단단히 조이고 벽면 통과 구간은 내열 실리콘으로 마감해 배기 가스가 새지 않도록 했습니다.",
]

PIPE_PARA = [
    "하부의 가스관과 난방·온수 배관은 보온재로 감싸 흔들리지 않게 고정하고, 서로 닿지 않도록 가지런히 정리했습니다.",
    "보일러 아래 배관은 보온재로 마감하고 구간마다 고정해 처지지 않게 정리했습니다. 가스관 연결부는 누설이 없도록 조였습니다.",
    "난방·온수 배관과 가스관을 정리해 고정했고, 밸브 상태도 함께 확인했습니다.",
]

CLOSERS = [
    "설치 후 난방과 온수 작동, 배기 상태, 가스 누설을 확인하고 주변 정리까지 끝낸 뒤 마무리했습니다. 시공 후에는 지역 도시가스 회사에 시공 신고를 대행해 드립니다.",
    "마무리 단계에서 난방·온수 작동과 가스 누설, 배기 상태까지 확인했습니다. 시공하자보증 1년, 3년 무상 A/S를 적용합니다.",
    "시운전으로 난방·온수 전환과 가스 누설, 배기 상태를 점검한 뒤 마쳤습니다. 기본 설치에는 기존 보일러 철거·수거와 무선 CO 경보기, 시운전이 포함됩니다.",
    "설치가 끝난 뒤 난방·온수 작동과 연통·배관 상태를 다시 한 번 확인했습니다. 도시가스 시공 신고는 부부홈올케어가 대행합니다.",
]

BRAND_POINT = {
    '귀뚜라미': [
        "귀뚜라미 보일러는 조절기와 본체의 신호를 맞춰야 합니다. 설치 후 조절기 설정과 난방·온수 전환을 직접 확인했습니다.",
        "귀뚜라미 보일러는 모델별로 연통 구경과 조절기 방식이 달라, 기존 조절기와 새 본체가 호환되는지 먼저 확인하고 시공했습니다.",
    ],
    '린나이': [
        "린나이 보일러는 콘덴싱과 일반형에 따라 배기·응축수 처리 방식이 다릅니다. 현장 배관에 맞는 방식을 확인하고 연결했습니다.",
        "린나이 보일러는 온도조절기와 본체 설정을 함께 맞춰야 합니다. 설치 후 난방·온수 전환과 조절기 설정을 확인했습니다.",
    ],
    '경동나비엔': [
        "경동나비엔 보일러는 콘덴싱 모델의 경우 응축수 배관 흐름이 중요해, 바닥 배수 방향까지 확인하고 정리했습니다.",
        "경동나비엔 보일러는 기존 배관·조절기와의 호환을 확인한 뒤 설치했습니다. 콘덴싱 모델은 응축수 호스까지 함께 점검했습니다.",
    ],
    '대성': [
        "대성 보일러는 일반형 모델 특성상 배기 연통과 가스관 연결 상태가 중요해, 연통 마감과 연결부 조임을 꼼꼼히 확인했습니다.",
        "대성 보일러는 기존 연도 구멍과 가스관 위치를 확인해 같은 자리에 설치했습니다. 설치 후 가스 누설과 배기 상태를 점검했습니다.",
    ],
}

CONDENSING_POINT = [
    "콘덴싱 보일러는 응축수가 생기기 때문에 배수 흐름을 먼저 확인하는 것이 중요합니다. 기존 배관을 살리면서 응축수 호스가 처지지 않게 정리했습니다.",
    "콘덴싱 보일러는 일반형보다 배기·배수 구조가 복잡합니다. 기존 연도 구멍과 배수 위치를 확인해 새 기기에 맞게 연결했습니다.",
]

GENERAL_POINT = [
    "일반형 보일러는 구조가 단순한 대신 연통 마감과 가스관 연결이 시공 품질을 좌우합니다. 연통 통과 구간을 내열 실리콘으로 마감하고 가스관 조임을 확인했습니다.",
    "일반형 보일러는 동파 걱정이 적고 구조가 단순해 기존 배관을 살리기 좋습니다. 연통·가스관 연결부를 중심으로 꼼꼼히 마감했습니다.",
]

UPWARD_POINT = [
    "상향식 보일러는 배기가 위로 올라가는 구조라 연도 높이와 마감이 특히 중요합니다. 기존 연도 구멍을 활용하되 틈새를 막아 배기가 새지 않도록 마무리했습니다.",
]
LPG_POINT = [
    "LPG 보일러는 가스통에서 오는 배관과 중간 밸브 상태를 먼저 확인해야 합니다. 실내외 배관을 살피고 누설이 없는지 점검했습니다.",
]
MANIFOLD_POINT = [
    "분배기 교체는 방별 난방 배관을 하나씩 확인해 표시해 두고 연결해야 헷갈리지 않습니다. 배관 연결부 누수 여부까지 확인했습니다.",
    "분배기는 난방 배관이 모이는 곳이라 밸브·소켓 상태를 함께 봐야 합니다. 기존 배관을 정리하고 분배기를 교체한 뒤 난방 순환을 확인했습니다.",
]

WORK_NOTE = {
    '분배기 교체': "난방 분배기를 교체하고 연결 배관을 정비한 현장입니다.",
}


def _pick(seq, i):
    return seq[i % len(seq)]


def _hash(s):
    h = 0
    for ch in s:
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return h


def _date_kr(d):
    y, m, dd = d.split('-')
    return f"{y}년 {int(m)}월 {int(dd)}일"


DETAIL_SENT = {
    '후렉시블 가스 배관 교체': '노후한 후렉시블 가스 배관은 새 부품으로 교체했습니다.',
    '기존 후렉시블 배관 활용': '기존 후렉시블 배관은 상태가 좋아 그대로 활용했습니다.',
    '후렉시블 가스 배관 교체·연도 연장': '후렉시블 가스 배관을 새것으로 교체하고 연도도 연장했습니다.',
    '연도 800mm 연장': '배기 연통은 800mm 연장관을 더해 외부 배기 방향에 맞췄습니다.',
    '연도 600mm 연장': '배기 연통은 600mm 연장관을 더해 외부 배기 방향에 맞췄습니다.',
    '연도 800mm·500mm 연장': '배기 연통은 800mm와 500mm 연장관을 이어 외부 배기 방향에 맞췄습니다.',
    '연도 연장': '배기 연통은 연도를 연장해 외부 배기 방향에 맞췄습니다.',
    '연장관 시공': '연통 연장관을 이어 배기구 위치에 맞게 마감했습니다.',
    '일반형 FF 연도 교체': '일반형 FF 방식에 맞는 연도로 교체해 배기 흐름을 잡았습니다.',
    '콘덴싱 연도 시공': '콘덴싱 전용 연도로 교체해 응축수와 배기 흐름을 함께 잡았습니다.',
    '콘덴싱 연도·연장관 시공': '콘덴싱 전용 연도와 연장관을 이어 외부 배기구까지 마감했습니다.',
    '감압밸브 교체': '가스 압력이 높거나 노후한 감압밸브는 새것으로 교체해 보일러가 안정적으로 작동하도록 했습니다.',
    '가스 밸브 교체': '노후한 가스 밸브는 새 밸브로 교체했습니다.',
    '배관 성형 작업': '기존 배관 길이와 각도가 맞지 않는 부분은 배관을 성형해 새 보일러에 맞췄습니다.',
    '배관 정리': '보일러 주변 배관은 가지런히 정리하고 고정했습니다.',
    '배관 정비': '연결 배관을 정비하고 누수 여부를 확인했습니다.',
    '연도 정비': '배기 연통 연결부를 다시 조이고 마감 상태를 점검했습니다.',
    '기존 보일러 철거·마감': '기존 보일러를 철거한 자리는 벽면을 정돈해 마감했습니다.',
    '일산화탄소(CO) 경보기 설치': '보일러 주변에는 무선 일산화탄소(CO) 경보기를 설치해 누출 상황을 바로 알 수 있게 했습니다.',
    'CO 경보기 설치 현장': '기설치된 일산화탄소(CO) 경보기 위치와 작동 상태를 함께 확인했습니다.',
    '린나이 IoT 온도조절기 등록': '린나이 IoT 온도조절기를 설치하고 와이파이 연결과 앱 등록까지 확인했습니다.',
    'AI 모델 업그레이드': 'AI 기능이 들어간 콘덴싱 모델로 설치해 앱 연동까지 점검했습니다.',
    '상향식 보일러 시공': '상향식 보일러는 배기가 위로 올라가는 구조에 맞춰 연도 높이와 마감을 신경 써서 시공했습니다.',
    '각방제어 분배기·실내 조절기 설치': '각방제어 분배기(8구)와 실내 조절기를 새로 설치해 방마다 난방을 따로 조절할 수 있게 했습니다.',
    'NC-88T 통신변환기로 기존 각방 제어 유지': 'NC-88T 통신변환기를 설치해 기존 각방 온도조절기와 각방 제어 시스템을 그대로 사용할 수 있게 시공했습니다.',
    '2중연도 연장·배관 보온재 재시공': '선반 아래로 길게 지나가는 2중연도를 연장 시공하고, 낡은 배관 보온재는 새것으로 다시 감았습니다.',
    '실내 온도조절기 설치': '새 보일러에 맞는 실내 온도조절기를 설치하고 사용 방법을 안내드렸습니다.',
    '외부 연도 마감': '외벽으로 나가는 연도 관통부와 배기구 마감까지 확인했습니다.',
}

CONTEXT_ONLY = {'원룸 보일러 교체', '4구 분배기 교체', '배관 작업', '분배기 교체'}


def build_sections(c):
    """레코드 사례 본문 섹션(제목, 문단 목록)을 만든다."""
    h = _hash(c['slug'])
    date_kr = _date_kr(c['date'])
    model = c['model_label']
    work = c['work']
    detail = c.get('detail', [])
    flat = detail_line_flat(detail) + ' ' + model
    extra_sents = []
    for d in detail:
        if d in CONTEXT_ONLY:
            continue
        s = DETAIL_SENT.get(d)
        if s and s not in extra_sents:
            extra_sents.append(s)

    sections = []

    # 1. 현장 개요
    p1 = _pick(OPENERS, h).format(date_kr=date_kr, loc=c['loc'], model=model)
    if work == '분배기 교체':
        p1 = f"{date_kr} {c['loc']} 현장에서 난방 분배기를 교체하고 배관을 정비했습니다."
    if c.get('home'):
        p1 += f" 주거 형태는 {c['home']}입니다."
    for s in extra_sents:
        p1 += ' ' + s
    sections.append(('현장 개요', [p1]))

    # 2. 시공 내용
    if work == '분배기 교체':
        body = [
            _pick(MANIFOLD_POINT, h),
            "작업 전에 난방수를 빼고 기존 분배기와 배관 연결 상태를 확인했습니다. 새 분배기를 같은 자리에 설치하고 방별 배관을 하나씩 연결해 밸브를 조작해 보며 순환을 확인했습니다.",
            "교체 후 보온재로 배관을 마감하고 누수 여부를 살핀 뒤 난방을 틀어 각 방으로 온수가 제대로 도는지 점검했습니다.",
        ]
    else:
        body = [_pick(STEP_A, h), _pick(FLUE_PARA, h), _pick(PIPE_PARA, h)]
    sections.append(('시공 내용', body))

    # 3. 현장 포인트
    points = []
    if work == '분배기 교체':
        points.append("분배기를 교체한 뒤에는 방마다 밸브를 열어 온수 순환과 누수 여부를 확인하는 것이 중요합니다.")
        points.append("기존 분배기의 밸브가 굳어 있던 부분은 새 분배기 설치와 함께 정비했습니다.")
    else:
        if c['brand'] in BRAND_POINT:
            points.append(_pick(BRAND_POINT[c['brand']], h))
        if '상향식' in flat:
            points.append(_pick(UPWARD_POINT, h))
        elif 'LPG' in flat.upper():
            points.append(_pick(LPG_POINT, h))
        elif '콘덴싱' in flat:
            points.append(_pick(CONDENSING_POINT, h))
        else:
            points.append(_pick(GENERAL_POINT, h))
    sections.append(('현장 포인트', points))

    # 4. 마무리
    if work == '분배기 교체':
        sections.append(('마무리 점검', ["교체 후 난방을 틀어 각 방 순환과 배관 연결부 누수 여부를 확인하고 마무리했습니다. 시공하자보증 1년, 3년 무상 A/S를 적용합니다."]))
    else:
        sections.append(('마무리 점검', [_pick(CLOSERS, h)]))
    return sections


def detail_line_flat(detail):
    return ' '.join(detail or [])


# --------------------------------------------------------------------------- #
# 레코드 시공사례 정의
#   n: 내부 관리 번호(장부 순번 또는 매니저 예약 id)
# --------------------------------------------------------------------------- #
def C(**kw):
    kw.setdefault('work', '보일러 교체')
    kw.setdefault('home', '')
    kw.setdefault('brand', '')
    kw.setdefault('detail', [])
    kw.setdefault('photos', 0)
    return kw


RECORD_CASES = [
    # ---------------- 장부·도시가스 신고 자료 기반 시공사례 (2026-10-10 ~ 12-15) ----------------
    # ※ 2026-12-27 도시가스 신고 아카이브(work/gas_archive_all) 대조로 실제 주소·사진(모자이크) 반영
    C(n='L002', slug='namyangju-jinjeop-janghyeon-ri-rinnai-22kf', area_key='namyangju', site='S001',
      loc='경기 남양주시 진접읍 장현리', hood='장현리', home='',
      title='남양주 진접 장현리 보일러 교체 | 린나이 22KF 콘덴싱', brand='린나이', model_label='린나이 22KF 콘덴싱',
      date='2026-10-10', detail=[]),
    C(n='L003', slug='yangju-goam-dong-kiturami-condensing-16k', area_key='yangju', site='S003',
      loc='경기 양주시 고암동', hood='고암동', home='',
      title='양주 고암동 보일러 교체 | 귀뚜라미 콘덴싱 16k', brand='귀뚜라미', model_label='귀뚜라미 콘덴싱 16k',
      date='2026-10-12', detail=["연도 800mm 연장"]),
    C(n='L004', slug='songpa-seokchon-dong-kyungdong-condensing-18k', area_key='songpa', site='S002',
      loc='서울 송파구 석촌동', hood='석촌동', home='',
      title='송파 석촌동 보일러 교체 | 경동나비엔 콘덴싱 18k', brand='경동나비엔', model_label='경동나비엔 콘덴싱 18k',
      date='2026-10-12', detail=["배관 성형 작업"]),
    C(n='L007', slug='seongnam-sinheung-dong-daesung-13k', area_key='seongnam', site='S005',
      loc='경기 성남시 수정구 신흥동', hood='신흥동', home='',
      title='성남 신흥동 보일러 교체 | 대성 일반 13k', brand='대성', model_label='대성 일반 13k',
      date='2026-10-14', detail=["후렉시블 가스 배관 교체"]),
    C(n='L009', slug='uijeongbu-singok-dong-kiturami-condensing-18k', area_key='uijeongbu', site='S006',
      loc='경기 의정부시 신곡동', hood='신곡동', home='',
      title='의정부 신곡동 보일러 교체 | 귀뚜라미 콘덴싱 18k', brand='귀뚜라미', model_label='귀뚜라미 콘덴싱 18k',
      date='2026-10-14', detail=["가스 밸브 교체", "후렉시블 가스 배관 교체"]),
    C(n='L010', slug='songpa-samjeon-dong-kiturami-condensing-18k', area_key='songpa', site='S009',
      loc='서울 송파구 삼전동', hood='삼전동', home='',
      title='송파 삼전동 보일러 교체 | 귀뚜라미 콘덴싱 18k', brand='귀뚜라미', model_label='귀뚜라미 콘덴싱 18k',
      date='2026-10-15', detail=["감압밸브 교체"]),
    C(n='L011', slug='uijeongbu-howon-dong-kiturami-condensing-22k', area_key='uijeongbu', site='S010',
      loc='경기 의정부시 호원동', hood='호원동', home='',
      title='의정부 호원동 보일러 교체 | 귀뚜라미 콘덴싱 22k', brand='귀뚜라미', model_label='귀뚜라미 콘덴싱 22k',
      date='2026-10-16', detail=["후렉시블 가스 배관 교체"]),
    C(n='L012', slug='gangnam-nonhyeon-dong-kiturami-20k', area_key='gangnam', site='S008',
      loc='서울 강남구 논현동', hood='논현동', home='',
      title='강남 논현동 보일러 교체 | 귀뚜라미 일반 20k', brand='귀뚜라미', model_label='귀뚜라미 일반 20k',
      date='2026-10-15', detail=[]),
    # 2026-12-27 보류 8건 대조: 정릉e편한세상(솔샘로24길 15) — 기존 블로그 사례(정릉 귀뚜라미)와 다른 현장·다른 모델
    C(n='S012', slug='seongbuk-jeongneung-epyeonhansesang-kyungdong-condensing-18k', area_key='seongbuk', site='S012',
      loc='서울 성북구 정릉동 정릉e편한세상', hood='정릉동', home='아파트',
      title='성북 정릉 e편한세상 보일러 교체 | 경동나비엔 콘덴싱 18k', brand='경동나비엔', model_label='경동나비엔 콘덴싱 18k',
      date='2026-10-18', detail=[], photos=6),
    C(n='L017', slug='songpa-songpa-dong-kiturami-20k', area_key='songpa', site='S013',
      loc='서울 송파구 송파동', hood='송파동', home='',
      title='송파 송파동 보일러 교체 | 귀뚜라미 일반 20k · CO 경보기', brand='귀뚜라미', model_label='귀뚜라미 일반 20k',
      date='2026-10-19', detail=["일산화탄소(CO) 경보기 설치"]),
    C(n='L022', slug='dobong-chang-dong-kyungdong-condensing-22k', area_key='dobong', site='S016',
      loc='서울 도봉구 창동', hood='창동', home='',
      title='도봉 창동 보일러 교체 | 경동나비엔 콘덴싱 22k', brand='경동나비엔', model_label='경동나비엔 콘덴싱 22k',
      date='2026-10-21', detail=["후렉시블 가스 배관 교체"]),
    # 2026-12-27 보류 8건 대조: 호평동 CH리베로3(호평로68번길 24) — 기존 호평 블로그 사례 3건과 다른 현장
    C(n='S017', slug='namyangju-hopyeong-dong-kiturami-l20-22h', area_key='namyangju', site='S017',
      loc='경기 남양주시 호평동', hood='호평동', home='',
      title='남양주 호평동 보일러 교체 | 귀뚜라미 L20 콘덴싱 22H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 22H',
      date='2026-10-21', detail=[], photos=6),
    C(n='L024', slug='seongbuk-jangwi-dong-kiturami-20k', area_key='seongbuk', site='S018',
      loc='서울 성북구 장위동', hood='장위동', home='',
      title='성북 장위동 보일러 교체 | 귀뚜라미 일반 20k · 연도 연장', brand='귀뚜라미', model_label='귀뚜라미 일반 20k',
      date='2026-10-22', detail=["연도 600mm 연장"]),
    C(n='L025', slug='yeongdeungpo-yeongdeungpo-dong-4ga-kiturami-condensing-16k', area_key='yeongdeungpo', site='S019',
      loc='서울 영등포구 영등포동4가', hood='영등포동4가', home='',
      title='영등포동4가 보일러 교체 | 귀뚜라미 콘덴싱 16k', brand='귀뚜라미', model_label='귀뚜라미 콘덴싱 16k',
      date='2026-10-23', detail=["연도 연장"]),
    # 2026-12-27 보류 8건 대조: 다산동 플루리움 2단지(도농로 34) — 사용자 확인. 11/09 5단지(S045=기존 블로그 사례)와 다른 현장
    C(n='S022', slug='namyangju-dasan-flurium-2danji-l20-27h', area_key='namyangju', site='S022',
      loc='경기 남양주시 다산동 플루리움 2단지 아파트', hood='다산동', home='아파트',
      title='남양주 다산동 플루리움 2단지 아파트 보일러 교체 | 귀뚜라미 L20 콘덴싱 27H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 27H',
      date='2026-10-24', detail=[], photos=6),
    C(n='L031', slug='yeongdeungpo-daerim-dong-rinnai-condensing-18k', area_key='yeongdeungpo', site='S025',
      loc='서울 영등포구 대림동', hood='대림동', home='',
      title='영등포 대림동 보일러 교체 | 린나이 콘덴싱 18k', brand='린나이', model_label='린나이 콘덴싱 18k',
      date='2026-10-27', detail=["후렉시블 가스 배관 교체", "배관 정리"]),
    C(n='L035', slug='uijeongbu-uijeongbu-dong-kiturami-condensing-18k', area_key='uijeongbu', site='S030',
      loc='경기 의정부시 의정부동', hood='의정부동', home='',
      title='의정부동 보일러 교체 | 귀뚜라미 콘덴싱 18k · 감압밸브', brand='귀뚜라미', model_label='귀뚜라미 콘덴싱 18k',
      date='2026-10-29', detail=["감압밸브 교체", "연도 연장"]),
    # 2026-12-27 도시가스 아카이브에서 추가 확인: 중랑 묵동(12/24 이권석 건과 같은 건물) 첫 시공
    C(n='S039', slug='jungnang-muk-dong-rinnai-condensing-18k', area_key='jungnang', site='S039',
      loc='서울 중랑구 묵동', hood='묵동', home='주택',
      title='중랑 묵동 보일러 교체 | 린나이 콘덴싱 18k', brand='린나이', model_label='린나이 콘덴싱 18k',
      date='2026-11-06', detail=[], photos=6),
    C(n='L044', slug='nowon-junggye-dong-kyungdong-condensing-18k', area_key='nowon', site='S043',
      loc='서울 노원구 중계동', hood='중계동', home='',
      title='노원 중계동 보일러 교체 | 경동나비엔 콘덴싱 18k', brand='경동나비엔', model_label='경동나비엔 콘덴싱 18k',
      date='2026-11-09', detail=["후렉시블 가스 배관 교체", "기존 보일러 철거·마감"]),
    C(n='L046', slug='dobong-chang-dong-kiturami-13k', area_key='dobong', site='S037',
      loc='서울 도봉구 창동', hood='창동', home='',
      title='도봉 창동 보일러 교체 | 귀뚜라미 일반 13k · CO 경보기', brand='귀뚜라미', model_label='귀뚜라미 일반 13k',
      date='2026-11-06', detail=["일산화탄소(CO) 경보기 설치"]),
    # 2026-12-27 보류 8건 대조: 와부읍 덕소 한솔강변마을(덕소로 118-27) — 기존 덕소 블로그 사례 2건과 다른 현장
    C(n='S038', slug='namyangju-wabu-deokso-hansol-gangbyeon-l20-22h', area_key='namyangju', site='S038',
      loc='경기 남양주시 와부읍 덕소 한솔강변마을', hood='덕소', home='아파트',
      title='남양주 덕소 한솔강변마을 보일러 교체 | 귀뚜라미 L20 콘덴싱 22H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 22H',
      date='2026-11-06', detail=[], photos=6),
    C(n='L056', slug='dobong-chang-dong-kiturami-20k', area_key='dobong', site='S046',
      loc='서울 도봉구 창동', hood='창동', home='',
      title='도봉 창동 보일러 교체 | 귀뚜라미 일반 20k', brand='귀뚜라미', model_label='귀뚜라미 일반 20k',
      date='2026-11-10', detail=["후렉시블 가스 배관 교체"]),
    # 2026-12-27 도시가스 아카이브에서 추가 확인: 진접 장현리 원룸 건물 1차 (11/11)
    C(n='S049', slug='namyangju-jinjeop-janghyeon-wonroom-kiturami-l11-13k', area_key='namyangju', site='S049',
      loc='경기 남양주시 진접읍 장현리', hood='장현리', home='원룸',
      title='남양주 진접읍 장현리 원룸 보일러 교체 | 귀뚜라미 트윈알파에코 L11 13k', brand='귀뚜라미', model_label='귀뚜라미 트윈알파에코 L11 13k',
      date='2026-11-11', detail=[], photos=6),
    C(n='L059', slug='yangju-deokjeong-dong-kyungdong-condensing-18k', area_key='yangju', site='S052',
      loc='경기 양주시 덕정동', hood='덕정동', home='',
      title='양주 덕정동 보일러 교체 | 경동나비엔 콘덴싱 18k', brand='경동나비엔', model_label='경동나비엔 콘덴싱 18k',
      date='2026-11-13', detail=["후렉시블 가스 배관 교체", "연도 연장"]),
    C(n='L061', slug='uijeongbu-minrak-dong-kyungdong-condensing-22k', area_key='uijeongbu', site='S055',
      loc='경기 의정부시 민락동 송산푸르지오', hood='민락동', home='',
      title='의정부 민락동 송산푸르지오 보일러 교체 | 경동나비엔 콘덴싱 22k', brand='경동나비엔', model_label='경동나비엔 콘덴싱 22k',
      date='2026-11-14', detail=["후렉시블 가스 배관 교체", "연도 연장"]),
    C(n='L076', slug='yangju-samsung-dong-kiturami-condensing-22k', area_key='yangju', site='S067',
      loc='경기 양주시 삼숭동', hood='삼숭동', home='',
      title='양주 삼숭동 보일러 교체 | 귀뚜라미 콘덴싱 22k', brand='귀뚜라미', model_label='귀뚜라미 콘덴싱 22k',
      date='2026-11-20', detail=["후렉시블 가스 배관 교체", "연도 연장"]),
    # 2026-12-27 도시가스 아카이브에서 추가 확인: 진접 장현리 원룸 건물 2차 (11/23)
    C(n='S069', slug='namyangju-jinjeop-janghyeon-wonroom-kiturami-l11-13k-2', area_key='namyangju', site='S069',
      loc='경기 남양주시 진접읍 장현리', hood='장현리', home='원룸',
      title='남양주 진접읍 장현리 원룸 보일러 교체 2차 | 귀뚜라미 트윈알파에코 L11 13k', brand='귀뚜라미', model_label='귀뚜라미 트윈알파에코 L11 13k',
      date='2026-11-23', detail=[], photos=5),
    C(n='L081', slug='dongjak-sadang-dong-kiturami-13k', area_key='dongjak', site='S072',
      loc='서울 동작구 사당동', hood='사당동', home='',
      title='동작 사당동 보일러 교체 | 귀뚜라미 일반 13k', brand='귀뚜라미', model_label='귀뚜라미 일반 13k',
      date='2026-11-25', detail=["후렉시블 가스 배관 교체"]),
    C(n='L086', slug='namyangju-hwado-mukhyeon-ri-kiturami-condensing-15k', area_key='namyangju', site='S075',
      loc='경기 남양주시 화도읍 묵현리', hood='묵현리', home='',
      title='남양주 화도 묵현리 보일러 교체 | 귀뚜라미 콘덴싱 15k', brand='귀뚜라미', model_label='귀뚜라미 콘덴싱 15k',
      date='2026-11-26', detail=["후렉시블 가스 배관 교체"]),
    C(n='L098', slug='dongjak-sangdo-dong-kiturami-13k', area_key='dongjak', site='S086',
      loc='서울 동작구 상도동', hood='상도동', home='',
      title='동작 상도동 보일러 교체 | 귀뚜라미 일반 13k', brand='귀뚜라미', model_label='귀뚜라미 일반 13k',
      date='2026-12-04', detail=[]),
    C(n='L100', slug='gangbuk-kiturami-20k', area_key='gangbuk', work='보일러 교체', loc='서울 강북구 수유동', hood='수유동', title='강북 수유동 보일러 교체 | 귀뚜라미 일반 20k', brand='귀뚜라미', model_label='귀뚜라미 일반 20k', date='2026-12-08', detail=["후렉시블 가스 배관 교체", "연도 연장"], photos=5),
    C(n='L102', slug='seongdong-wangsimni-kiturami-13k', area_key='seongdong', work='보일러 교체', loc='서울 성동구 왕십리', hood='왕십리', title='성동 왕십리 보일러 교체 | 귀뚜라미 일반 13k', brand='귀뚜라미', model_label='귀뚜라미 일반 13k', date='2026-12-08', photos=6),
    C(n='L111', slug='namyangju-jinjeop-janghyeon-kiturami-16k', area_key='namyangju', work='보일러 교체', loc='경기 남양주시 진접읍 장현리', hood='장현리', title='남양주 진접 장현 보일러 교체 | 귀뚜라미 일반 16k', brand='귀뚜라미', model_label='귀뚜라미 일반 16k', date='2026-12-15', detail=["연도 연장", "후렉시블 가스 배관 교체"], photos=4),
    C(n='rmxpysbln', slug='seongdong-geumho-dong-supok-villa-l11', area_key='seongdong', work='보일러 교체', loc='서울 성동구 금호동3가', hood='금호동', home='빌라', title='서울 성동구 금호동3가 보일러 교체 | 귀뚜라미 L11 20H', brand='귀뚜라미', model_label='귀뚜라미 L11 20H', date='2026-12-17', detail=["일반형 FF 연도 교체", "연장관 시공"], photos=5),
    C(n='rmxqtedt8', slug='pocheon-soheul-cho-gapal-ri-l20', area_key='pocheon', work='보일러 교체', loc='경기 포천시 소흘읍', hood='소흘읍', home='빌라', title='포천 소흘읍 보일러 교체 | 귀뚜라미 L20 콘덴싱 22H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 22H', date='2026-12-17', detail=["콘덴싱 연도·연장관 시공", "후렉시블 가스 배관 교체", "일산화탄소(CO) 경보기 설치"], photos=5),
    C(n='rmxqto8os', slug='gwangju-docheok-jeongnim-green-villa-l20', area_key='gwangju', work='보일러 교체', loc='경기 광주시 도척면', hood='도척면', home='빌라', title='광주 도척면 보일러 교체 | 귀뚜라미 L20 콘덴싱 18H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 18H', date='2026-12-17', detail=["콘덴싱 연도 시공", "일산화탄소(CO) 경보기 설치"], photos=5),
    C(n='rmxtzrnc0', slug='seongbuk-jongam-sk-apt-rinnai-condensing-22k', area_key='seongbuk', work='보일러 교체', loc='서울 성북구 종암동', hood='종암동', home='아파트', title='성북 종암동 보일러 교체 | 린나이 콘덴싱 22k AI', brand='린나이', model_label='린나이 콘덴싱 22k AI', date='2026-12-19', detail=["린나이 IoT 온도조절기 등록", "AI 모델 업그레이드"], photos=6),
    C(n='rmxu01el3', slug='dobong-chang-dong-bukhansan-palace-l20', area_key='dobong', work='보일러 교체', loc='서울 도봉구 창동', hood='창동', home='아파트', title='도봉 창동 보일러 교체 | 귀뚜라미 L20 콘덴싱 18H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 18H', date='2026-12-19', detail=["콘덴싱 연도·연장관 시공", "후렉시블 가스 배관 교체", "일산화탄소(CO) 경보기 설치"], photos=6),
    C(n='rmxwl5l6w', slug='gangdong-cheonho-dong-kyungdong-condensing-18k', area_key='gangdong', work='보일러 교체', loc='서울 강동구 천호동', hood='천호동', home='빌라', title='강동 천호동 보일러 교체 | 경동나비엔 콘덴싱 18k', brand='경동나비엔', model_label='경동나비엔 콘덴싱 18k', date='2026-12-22', detail=["콘덴싱 연도 시공", "후렉시블 가스 배관 교체", "일산화탄소(CO) 경보기 설치"], photos=6),
    C(n='rmxx668oq', slug='namyangju-onam-yangji-apt-l11', area_key='namyangju', work='보일러 교체', loc='경기 남양주시 오남읍', hood='오남', home='아파트', title='남양주 오남 양지아파트 보일러 교체 | 귀뚜라미 L11 16H', brand='귀뚜라미', model_label='귀뚜라미 L11 16H', date='2026-12-22', photos=5),
    C(n='rmxy6zdln', slug='guri-gyomun-dong-dorimi-hall-l11-upward', area_key='guri', work='보일러 교체', loc='경기 구리시 교문동', hood='교문동', home='마을회관', title='구리 교문동 도리미마을회관 보일러 교체 | 귀뚜라미 L11 20H 상향식', brand='귀뚜라미', model_label='귀뚜라미 L11 20H 상향식', date='2026-12-22', detail=["상향식 보일러 시공"], photos=6),
    C(n='rmxx13jkf', slug='namyangju-jinjeop-hyundai-apt-l11', area_key='namyangju', work='보일러 교체', loc='경기 남양주시 진접읍 진접현대아파트', hood='진접', home='아파트', title='남양주 진접현대아파트 보일러 교체 | 귀뚜라미 L11 16H', brand='귀뚜라미', model_label='귀뚜라미 L11 16H', date='2026-12-23', photos=6),
    C(n='rmxxym0rh', slug='namyangju-dasan-hillstate-hwanggeumsan-l20', area_key='namyangju', work='보일러 교체', loc='경기 남양주시 다산동 힐스테이트황금산', hood='다산동', home='아파트', title='남양주 다산 힐스테이트황금산 보일러 교체 | 귀뚜라미 L20 콘덴싱 27H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 27H', date='2026-12-23', photos=5),
    C(n='rmy1fix0x', slug='jungnang-muk-dong-rinnai-condensing-15k', area_key='jungnang', work='보일러 교체', loc='서울 중랑구 묵동', hood='묵동', home='주택', title='중랑 묵동 보일러 교체 | 린나이 콘덴싱 15k', brand='린나이', model_label='린나이 콘덴싱 15k', date='2026-12-24', detail=["콘덴싱 연도 시공", "CO 경보기 설치 현장"], photos=6),
    C(n='rmy1fmawi', slug='uijeongbu-songsan-prugio-l20-27h', area_key='uijeongbu', work='보일러 교체', loc='경기 의정부시 송산동 송산푸르지오', hood='송산동', home='아파트', title='의정부 송산푸르지오 보일러 교체 | 귀뚜라미 L20 콘덴싱 27H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 27H', date='2026-12-26', photos=5),
    C(n='rmxyji7hi', slug='namyangju-jinjeop-geumgok-bando-ubora-l20-22h-zonecontrol', area_key='namyangju', work='보일러 교체', loc='경기 남양주시 진접읍 금곡리 반도유보라', hood='진접', home='아파트', title='남양주 진접읍 반도유보라 보일러 교체 | 귀뚜라미 L20 콘덴싱 22H · 각방제어', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 22H', date='2026-12-27', detail=["콘덴싱 연도 시공", "각방제어 분배기·실내 조절기 설치", "일산화탄소(CO) 경보기 설치"], photos=8),
    C(n='rmy5ld0y7', slug='yeongdeungpo-singil-dong-boraeme-gyeongnam-anusville-l20-22h', area_key='yeongdeungpo', work='보일러 교체', loc='서울 영등포구 신길동 보라매 경남아너스빌', hood='신길동', home='아파트', title='영등포 신길동 보라매 경남아너스빌 보일러 교체 | 귀뚜라미 L20 콘덴싱 22H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 22H', date='2026-12-27', detail=["콘덴싱 연도·연장관 시공", "일산화탄소(CO) 경보기 설치", "외부 연도 마감"], photos=5),
    C(n='rmy1ftavn', slug='gwangju-taejeon-dong-edisville-l20-22h', area_key='gwangju', work='보일러 교체', loc='경기 광주시 태전동 에디스빌', hood='태전동', home='', title='광주 태전동 에디스빌 보일러 교체 | 귀뚜라미 L20 콘덴싱 22H · 2중연도 연장', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 22H', date='2026-12-28', detail=["콘덴싱 연도 시공", "2중연도 연장·배관 보온재 재시공", "후렉시블 가스 배관 교체", "일산화탄소(CO) 경보기 설치"], photos=7),
    C(n='rmy5l25ro', slug='seongnam-jungang-dong-hillstate-1cha-l20-33h', area_key='seongnam', work='보일러 교체', loc='경기 성남시 중원구 중앙동 힐스테이트 1차', hood='중앙동', home='아파트', title='성남 중앙동 힐스테이트 1차 보일러 교체 | 귀뚜라미 L20 콘덴싱 33H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 33H', date='2026-12-28', detail=["콘덴싱 연도 시공", "실내 온도조절기 설치"], photos=5),
    C(n='rmy5s3ibj', slug='namyangju-onam-prugio-l20-27h', area_key='namyangju', work='보일러 교체', loc='경기 남양주시 오남읍 오남푸르지오', hood='오남', home='아파트', title='남양주 오남읍 오남푸르지오 보일러 교체 | 귀뚜라미 L20 콘덴싱 27H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 27H', date='2026-12-28', detail=["콘덴싱 연도 시공"], photos=5),
    C(n='rmy8pozlr', slug='namyangju-dasan-hillstate-hwanggeumsan-l20-27h-nc88t', area_key='namyangju', work='보일러 교체', loc='경기 남양주시 다산동 힐스테이트황금산', hood='다산동', home='아파트', title='남양주 다산 힐스테이트황금산 보일러 교체 | 귀뚜라미 L20 콘덴싱 27H · NC-88T 통신변환기', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 27H', date='2026-12-30', detail=["콘덴싱 연도·연장관 시공", "NC-88T 통신변환기로 기존 각방 제어 유지", "일산화탄소(CO) 경보기 설치", "외부 연도 마감"], photos=8),
    C(n='rmy9hwpcq', slug='yangcheon-mok-dong-hyosung-parkville-l20-22h', area_key='yangcheon', work='보일러 교체', loc='서울 양천구 목동 효성파크빌', hood='목동', home='', title='양천 목동 효성파크빌 보일러 교체 | 귀뚜라미 L20 콘덴싱 22H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 22H', date='2026-12-30', detail=["콘덴싱 연도·연장관 시공", "후렉시블 가스 배관 교체", "가스 밸브 교체", "일산화탄소(CO) 경보기 설치", "외부 연도 마감"], photos=7),
    C(n='rmy9mlyo2', slug='guri-gyomun-dong-achasan-ulim-l20-22h-nc88t', area_key='guri', work='보일러 교체', loc='경기 구리시 교문동 아차산어울림', hood='교문동', home='아파트', title='구리 교문동 아차산어울림 보일러 교체 | 귀뚜라미 L20 콘덴싱 22H · NC-88T 통신변환기', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 22H', date='2026-12-31', detail=["콘덴싱 연도·연장관 시공", "NC-88T 통신변환기로 기존 각방 제어 유지", "일산화탄소(CO) 경보기 설치", "외부 연도 마감"], photos=11),
    C(n='rmy9syf0n', slug='namyangju-onam-yangji-epyeonhansesang-l20-22h-nc88t', area_key='namyangju', work='보일러 교체', loc='경기 남양주시 오남읍 양지리 e편한세상 1단지', hood='오남읍', home='아파트', title='남양주 오남읍 양지리 e편한세상 보일러 교체 | 귀뚜라미 L20 콘덴싱 22H · NC-88T 통신변환기', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 22H', date='2026-12-31', detail=["콘덴싱 연도·연장관 시공", "NC-88T 통신변환기로 기존 각방 제어 유지", "일산화탄소(CO) 경보기 설치", "외부 연도 마감"], photos=5),
    C(n='rmya78vgi', slug='namyangju-hwado-nokchon-hwado-central-uwang-l20-22h', area_key='namyangju', work='보일러 교체', loc='경기 남양주시 화도읍 녹촌리 화도센트럴 우방아이유쉘', hood='화도읍', home='아파트', title='남양주 화도읍 화도센트럴 우방아이유쉘 보일러 교체 | 귀뚜라미 L20 콘덴싱 22H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 22H', date='2026-12-31', detail=["콘덴싱 연도 시공", "NC-88T 통신변환기 연결 확인", "실내 온도조절기 동작 확인"], photos=8),
    C(n='rmycw14jo', slug='seocho-dong-kyungdong-ncb354-22kq-flue-hose', area_key='seocho', work='보일러 교체', loc='서울 서초구 서초동', hood='서초동', home='', title='서초동 보일러 교체 | 경동나비엔 NCB354-22KQ · 연통·후렉시블 교체', brand='경동나비엔', model_label='경동나비엔 NCB354-22KQ', date='2027-01-02', detail=["콘덴싱 연도·연장관 시공", "후렉시블 가스 배관 교체", "일산화탄소(CO) 경보기 설치", "실내 온도조절기 설치"], photos=10),
    C(n='rmycyw1p1', slug='uijeongbu-minrak-dong-cheonggu-1cha-l20-18hfn', area_key='uijeongbu', work='보일러 교체', loc='경기 의정부시 민락동 민락청구1차', hood='민락동', home='아파트', title='의정부 민락동 민락청구1차 보일러 교체 | 귀뚜라미 L20 콘덴싱 18H', brand='귀뚜라미', model_label='귀뚜라미 L20 콘덴싱 18H', date='2027-01-02', detail=["콘덴싱 연도·연장관 시공", "일산화탄소(CO) 경보기 설치"], photos=6),
    C(n='rmycczk88', slug='namyangju-pyeongnae-dong-wisehill-l11-20hfn', area_key='namyangju', work='보일러 교체', loc='경기 남양주시 평내동 와이즈힐', hood='평내동', home='아파트', title='남양주 평내동 와이즈힐 보일러 교체 | 귀뚜라미 L11 콘덴싱 20H · 후렉시블 교체', brand='귀뚜라미', model_label='귀뚜라미 L11 콘덴싱 20H', date='2027-01-02', detail=["콘덴싱 연도·연장관 시공", "후렉시블 가스 배관 교체", "일산화탄소(CO) 경보기 설치", "실내 온도조절기 설치"], photos=8),

]


def photo_dir(slug):
    """사례별 사진 원본 디렉터리(없으면 None)."""
    d = os.path.join(PHOTO_SRC_DIR, slug)
    if os.path.isdir(d):
        files = sorted(f for f in os.listdir(d) if f.lower().endswith(('.jpg', '.jpeg', '.png')))
        if files:
            return d, files
    return None


for _c in RECORD_CASES:
    _c['sections'] = build_sections(_c)
