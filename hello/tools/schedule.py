import json, datetime as dt, collections
A = json.load(open('/home/claude/out/aipot/bank.json', encoding='utf-8'))['questions']
S = json.load(open('/home/claude/out/sqld/bank.json', encoding='utf-8'))['questions']
HOL = {dt.date(2027,5,5): '어린이날', dt.date(2027,5,13): '부처님오신날', dt.date(2027,8,16): '광복절 대체공휴일'}
YO = '월화수목금토일'
def days(a, b):
    d = a
    while d <= b:
        if d.weekday() < 5 and d not in HOL: yield d
        d += dt.timedelta(1)
MOCK = {dt.date(2027,4,13): 'M1', dt.date(2027,4,16): 'M2', dt.date(2027,4,20): 'M3', dt.date(2027,4,23): 'R1',
        dt.date(2027,4,27): 'R2', dt.date(2027,4,29): 'R3', dt.date(2027,4,30): 'N1', dt.date(2027,5,3): 'N2',
        dt.date(2027,5,4): 'PA', dt.date(2027,5,6): 'PB'}
label = {q['set']: q['setLabel'] for q in A}
# per-subject day plan: each day = choices + 1 short from the same subject
plan = []
for c in ['C1','C2','C3','C4','C5']:
    ch = [q for q in A if q['set']==c and q['type']=='choice']; sh = [q for q in A if q['set']==c and q['type']=='short']
    sizes = [3,3,2] if c=='C1' else [2]*((len(ch)+1)//2)
    for n in sizes:
        day = [ch.pop(0)['id'] for _ in range(n) if ch]
        if sh: day.append(sh.pop(0)['id'])
        plan.append(day)
choice = [q for q in A if q['type']=='choice' and q['kind']=='lesson']
used_ids = {i for d in plan for i in d}
short = [q for q in A if q['kind']=='lesson' and q['type']=='short' and q['id'] not in used_ids]
choice = [q for q in A if q['kind']=='lesson' and q['type']=='choice' and q['id'] not in used_ids] + \
         [q for q in A if q['kind']=='practice' and q['type']=='choice' and q['level']==2 and not q['dupOf']]
rows = []; used = collections.Counter()
for d in days(dt.date(2027,3,3), dt.date(2027,5,7)):
    r = {'date': d.isoformat(), 'yo': YO[d.weekday()], 'phase': 'AI-POT', 'morning': [], 'mock': None, 'note': ''}
    if d in MOCK:
        s = MOCK[d]; n = sum(q['set'] == s for q in A)
        r['mock'] = s; r['note'] = f"수업 중 {label[s]} 40문항 풀이 (아침 AI-POT 문항 없음)"
    else:
        r['morning'] = plan.pop(0) if plan else []
        if d == dt.date(2027,5,7): r['note'] = '시험 전날: 모의고사 오답 총정리'
    rows.append(r)
while plan:
    extra = plan.pop(0); last = rows[-1]
    last['morning'] = [i for i in last['morning'] if 'C' in i and A[[q['id'] for q in A].index(i)]['type']=='choice'] + [i for i in extra if A[[q['id'] for q in A].index(i)]['type']=='choice'] + [i for i in last['morning']+extra if A[[q['id'] for q in A].index(i)]['type']=='short'][:1]
rows[-1]['note'] += ' / 다음 날 5/8(토) AI-POT 시험'
sq = [q for q in S if not q['dupOf']]
for d in days(dt.date(2027,5,10), dt.date(2027,8,31)):
    r = {'date': d.isoformat(), 'yo': YO[d.weekday()], 'phase': 'SQLD', 'morning': [sq.pop(0)['id'] for _ in range(2) if sq], 'mock': None, 'note': ''}
    if d.month == 7 and d.day in (5,6,7,8,9): r['note'] = 'AI-POT 7/10 재응시 대상: 오답 모의고사 (금요일 방과 후)' if d.day==9 else 'AI-POT 재응시 대상: 오답 문항 추가 풀이'
    rows.append(r)
left = {'choice': [q['id'] for q in choice], 'short': [q['id'] for q in short], 'sqld': [q['id'] for q in sq]}
json.dump({'meta': {'version': 1, 'aipotExam': '2027-05-08', 'aipotRetake': '2027-07-10', 'sqldExam': '2027-08 (공고 전)',
                    'holidays': {k.isoformat(): v for k, v in HOL.items()}, 'mockSets': {k.isoformat(): v for k, v in MOCK.items()}},
           'days': rows, 'unassigned': left}, open('/home/claude/out/schedule.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(rows), 'days; AI-POT days', sum(r['phase']=='AI-POT' for r in rows), 'SQLD days', sum(r['phase']=='SQLD' for r in rows))
print('plan left', len(plan)); print('unassigned', {k: len(v) for k, v in left.items()})
print('mock sets', sorted(MOCK.values()), 'all sets present:', sorted(set(q['set'] for q in A if q['kind'] in ('mock','public'))) == sorted(MOCK.values()))
sqld_end = [r for r in rows if r['phase']=='SQLD' and r['morning']][-1]['date']; print('SQLD pool ends', sqld_end)
