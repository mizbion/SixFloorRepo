import re, json5, sys
NAMES=r'(QUESTIONS|Q1|Q2|QS|questions|PROBLEMS|DATA|quizData|QUIZ\w*)'
def find_arrays(s):
    out=[]
    for m in re.finditer(r'(?:const|let|var)\s+'+NAMES+r'\s*=\s*\[',s):
        i=m.end()-1; d=0; j=i; st=None; n=len(s)
        while j<n:
            c=s[j]
            if st:
                if c=='\\': j+=2; continue
                if c==st: st=None
            elif c in '"\'`': st=c
            elif c=='/' and s[j+1:j+2]=='/':
                j=s.find('\n',j); continue
            elif c=='/' and s[j+1:j+2]=='*':
                j=s.find('*/',j)+2; continue
            elif c=='[': d+=1
            elif c==']':
                d-=1
                if d==0: break
            j+=1
        txt=s[i:j+1]
        import json as _j
        txt=re.sub(r'`([^`$]*)`', lambda mm: _j.dumps(mm.group(1)), txt)
        try: arr=json5.loads(txt)
        except Exception as e: arr=None; print('PARSE FAIL',m.group(1),str(e)[:120],file=sys.stderr)
        out.append((m.group(1),arr,'`' in txt))
    return out
