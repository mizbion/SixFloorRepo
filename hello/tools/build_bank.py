import re, json, json5, base64, io, os, sys, glob, hashlib, html
from bs4 import BeautifulSoup
from PIL import Image
sys.path.insert(0, '/home/claude/tools')
from arrays import find_arrays
REPO, OUT = sys.argv[1], sys.argv[2]
os.makedirs(f'{OUT}/aipot/img', exist_ok=True); os.makedirs(f'{OUT}/sqld', exist_ok=True)

def read(p): return open(os.path.join(REPO, p), encoding='utf-8').read()

def fix_numeric_keys(s):
    # why:{0:'..',2:'..'} -> quoted keys, only inside why:{...}
    return re.sub(r'why\s*:\s*\{[^{}]*\}', lambda m: re.sub(r'([{,]\s*)(\d+)\s*:', r'\1"\2":', m.group(0)), s)

def inline_consts(s):
    consts = {}
    for m in re.finditer(r'const\s+([A-Z][A-Z0-9_]+)\s*=\s*`([^`$]*)`\s*;', s):
        consts[m.group(1)] = m.group(2)
    for m in re.finditer(r"const\s+([A-Z][A-Z0-9_]+)\s*=\s*'((?:[^'\\]|\\.)*)'\s*;", s):
        consts.setdefault(m.group(1), m.group(2))
    def rep(m):
        n = m.group(2)
        return m.group(1) + json.dumps(consts[n]) if n in consts else m.group(0)
    return re.sub(r'(\b\w+\s*:\s*)([A-Z][A-Z0-9_]+)\b(?=\s*[,}])', rep, s)

def arrays_of(p):
    s = fix_numeric_keys(inline_consts(read(p)))
    return {n: a for n, a, _ in find_arrays(s) if a is not None}

def text(h):
    if isinstance(h, (list, tuple)): h = ' '.join(map(str, h))
    if h is not None and not isinstance(h, str): h = str(h)
    return re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', html.unescape(h or '')))

imgcount = {}
IMGDIR = 'aipot/img'
def extract_images(h, qid):
    if not isinstance(h, str) or 'data:image' not in h: return h, 0
    n = 0
    def rep(m):
        nonlocal n
        raw = base64.b64decode(m.group(2))
        im = Image.open(io.BytesIO(raw)); im.load()
        if im.mode not in ('RGB', 'RGBA'): im = im.convert('RGBA' if 'A' in im.mode or 'transparency' in im.info else 'RGB')
        if im.width > 1400: im = im.resize((1400, round(im.height * 1400 / im.width)), Image.LANCZOS)
        n += 1; k = imgcount.get(qid, 0) + 1; imgcount[qid] = k
        name = f'{qid}_{k}.webp'
        os.makedirs(f'{OUT}/{IMGDIR}', exist_ok=True); im.save(f'{OUT}/{IMGDIR}/{name}', 'WEBP', quality=85, method=4)
        return f'src="img/{name}"'
    h2 = re.sub(r'src=["\']data:image/([a-zA-Z+]+);base64,([A-Za-z0-9+/=\s]+)["\']', rep, h)
    return h2, n

def media_of(item):
    blob = ' '.join(str(item.get(k) or '') for k in ('q', 'scene', 'bogi', 'fig', 'opts'))
    if '<img' in blob: return 'image'
    if '<svg' in blob or item.get('fig'): return 'figure'
    if '<table' in blob: return 'table'
    return 'none'

AIPOT_SETS = [  # (code, file, label, kind)
    ('PA', 'aipot/AIPOT_공개문제_A형.html', '시행처 공개문제 A형', 'public'),
    ('PB', 'aipot/AIPOT_공개문제_B형.html', '시행처 공개문제 B형', 'public'),
    ('R1', 'aipot/AIPOT_실전모의고사_01회.html', '실전 모의고사 01회', 'mock'),
    ('R2', 'aipot/AIPOT_실전모의고사_02회.html', '실전 모의고사 02회', 'mock'),
    ('R3', 'aipot/AIPOT_실전모의고사_03회.html', '실전 모의고사 03회', 'mock'),
    ('N1', 'aipot/AIPOT_new실전모의고사_01회.html', 'new 실전 모의고사 01회', 'mock'),
    ('N2', 'aipot/AIPOT_new실전모의고사_02회.html', 'new 실전 모의고사 02회', 'mock'),
    ('M1', 'aipot/모의고사_1회 .html', '모의고사 1회', 'mock'),
    ('M2', 'aipot/모의고사_2회.html', '모의고사 2회', 'mock'),
    ('M3', 'aipot/모의고사_3회.html', '모의고사 3회', 'mock'),
]
EXAMS = [('E0', 'aipot/AIPOT_exam_00.html', '예상문제 · 인공지능 기초 이론', 'AI 기초 이론'),
         ('E2', 'aipot/AIPOT_exam_02.html', '예상문제 · 생성형 AI 기초 이론', '생성형 AI 기초')]
CERTS = [('C1', 'aipot/01_cert_aipot_ai_basics.html', 'AI 기초 이론'),
         ('C2', 'aipot/02_cert_aipot_genai_basics.html', '생성형 AI 기초'),
         ('C3', 'aipot/03_cert_aipot_prompt_basics.html', '프롬프트 엔지니어링 기초'),
         ('C4', 'aipot/04_cert_aipot_prompt_applied.html', '프롬프트 엔지니어링 활용'),
         ('C5', 'aipot/05_cert_aipot_ethics.html', '업무활용·윤리')]

def norm_item(code, no, src, label, kind, raw, part=None, level=2, qid=None):
    qid = qid or f'{code}-{no:02d}'
    it = {'id': qid, 'set': code, 'setLabel': label, 'kind': kind, 'no': no, 'source': src, 'level': level}
    subj = raw.get('type') == 'subj'
    it['type'] = 'short' if subj else 'choice'
    it['part'] = part or raw.get('partLabel') or None
    imgs = 0
    for k in ('q', 'scene', 'bogi', 'fig'):
        v = raw.get(k)
        if v is None: continue
        v, n = extract_images(v, qid); imgs += n; it[k] = v
    if not subj and 'opts' not in raw and raw.get('tableOpts'):
        raw['opts'] = [' / '.join(f'({chr(97+i)}) {x}' for i, x in enumerate(o['labels'])) for o in raw['tableOpts']]
    if not subj:
        it['opts'] = raw['opts']
        a = raw.get('ans', raw.get('answer'))
        it['answer'] = int(a)
    else:
        it['answer'] = raw.get('ans', raw.get('answer'))
        it['accept'] = [str(it['answer'])]
    it['expl'], _n = extract_images(raw.get('expl', ''), qid)
    if isinstance(it.get('opts'), list): it['opts'] = [extract_images(o, qid)[0] for o in it['opts']]
    if raw.get('why'): it['why'] = {str(k): v for k, v in raw['why'].items()}
    it['media'] = media_of(it)
    return it

items = []
for code, f, label, kind in AIPOT_SETS:
    arr = arrays_of(f)['QUESTIONS']
    for i, r in enumerate(arr, 1): items.append(norm_item(code, i, f, label, kind, r))
for code, f, label, part in EXAMS:
    a = arrays_of(f)
    for i, r in enumerate(a['Q2'], 1): items.append(norm_item(code, i, f, label + ' (2급)', 'practice', r, part, 2))
    for i, r in enumerate(a['Q1'], 1): items.append(norm_item(code, 100 + i, f, label + ' (1급)', 'practice', r, part, 1))
for code, f, part in CERTS:
    soup = BeautifulSoup(read(f), 'html.parser')
    label = soup.title.get_text(strip=True)
    for card in soup.select('div.qcard'):
        no = int(card['data-q']); qid = f'{code}-{no:02d}'
        body = card.select_one('.qbody').decode_contents().strip()
        exp = card.select_one('.explain')
        blocks = {b.select_one('.exp-label').get_text(strip=True): b.select_one('div').decode_contents().strip() for b in exp.select('.exp-block')}
        concept = blocks.get('개념 복습', ''); tip = blocks.get('암기 팁', '')
        ans_label = next((k for k in blocks if k.startswith('정답')), '정답')
        expl = concept + (f'<br><b>암기 팁</b> {tip}' if tip else '')
        it = {'id': qid, 'set': code, 'setLabel': label, 'kind': 'lesson', 'no': no, 'source': f, 'level': 2, 'part': part}
        it['q'] = body
        lis = card.select('ul.choices li')
        if lis:
            it['type'] = 'choice'
            it['opts'] = [re.sub(r'^[①②③④⑤]\s*', '', li.decode_contents().strip()) for li in lis]
            it['answer'] = int(card['data-answer']) - 1
        else:
            it['type'] = 'short'
            a = card['data-answer']; shown = BeautifulSoup(blocks.get(ans_label, ''), 'html.parser').get_text(' ', strip=True)
            acc = [a] + [x.strip() for x in re.findall(r'\(([^)]+)\)', shown)]
            it['answer'] = a; it['accept'] = list(dict.fromkeys(acc))
        it['expl'] = expl
        fig = card.select_one('svg, img, table, .scene, pre')
        if fig and fig not in (card.select('ul.choices') or []): it['scene'] = None
        it.pop('scene', None)
        it['media'] = 'figure' if card.select_one('svg') else 'table' if card.select_one('.qbody table') else 'image' if card.select_one('img') else 'none'
        items.append(it)

# duplicate detection (first in list order = canonical)
def key(it):
    o = '|'.join(text(x) for x in it.get('opts', [])) if it['type'] == 'choice' else text(str(it['answer']))
    return text(it.get('q')) + '#' + text(it.get('scene'))[:300] + '#' + o
seen = {}
for it in items:
    k = key(it)
    it['dupOf'] = seen.get(k)
    if k not in seen: seen[k] = it['id']

meta = {'exam': 'AI-POT', 'version': 1, 'answerIndex': '0-based (choice)', 'count': len(items),
        'sets': [{'code': c, 'label': l, 'kind': k, 'source': f} for c, f, l, k in AIPOT_SETS]
                + [{'code': c, 'label': l, 'kind': 'practice', 'source': f} for c, f, l, _ in EXAMS]
                + [{'code': c, 'label': p, 'kind': 'lesson', 'source': f} for c, f, p in CERTS]}
json.dump({'meta': meta, 'questions': items}, open(f'{OUT}/aipot/bank.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# SQLD
IMGDIR = 'sqld/img'
sq = []
for code, f, part in [('S1', 'sqld/SQLD_과목1_데이터모델링의이해_50제.html', '과목1 데이터 모델링의 이해'),
                      ('S2', 'sqld/SQLD_과목2_SQL기본및활용_126제_.html', '과목2 SQL 기본 및 활용')]:
    for i, r in enumerate(arrays_of(f)['QUESTIONS'], 1):
        it = norm_item(code, i, f, part, 'practice', r, part, qid=f'{code}-{i:03d}')
        it['id'] = f'{code}-{i:03d}'
        sq.append(it)
seen = {}
for it in sq:
    k = key(it); it['dupOf'] = seen.get(k); seen.setdefault(k, it['id'])
json.dump({'meta': {'exam': 'SQLD', 'version': 1, 'answerIndex': '0-based', 'count': len(sq)}, 'questions': sq},
          open(f'{OUT}/sqld/bank.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('AIPOT', len(items), 'SQLD', len(sq))
