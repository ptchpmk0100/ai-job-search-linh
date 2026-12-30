import json, re, os, sys, glob
T = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('SCORER_TASK_DIR')
if not T:
    raise SystemExit('usage: python3 ops/scorer_ab_compare.py <task-output-directory>')
T = os.path.abspath(T) + os.sep
ids={'S':['a3f48fb1b180634c8','a2b85e54064fb6dfb','adf251635c673141d','abe492067c61a063b'],
     'H':['a33c9a46146bd5401','ac5f8ffda571f8051','a0686feb04e44a66e','a61e25950bca932fa']}
def final(path):
    best=None
    for line in open(path,errors='replace'):
        try: d=json.loads(line)
        except: continue
        blobs=[]
        c=(d.get('message') or {}).get('content')
        if isinstance(c,list):
            for b in c:
                if isinstance(b,dict):
                    if b.get('type')=='text': blobs.append(b['text'])
                    if b.get('type')=='tool_use': blobs.extend(v for v in (b.get('input') or {}).values() if isinstance(v,str))
        elif isinstance(c,str): blobs.append(c)
        for t in blobs:
            for m in re.finditer(r'\[\s*\{', t):
                s=t[m.start():]
                for end in range(len(s),0,-1):
                    if s[end-1]==']':
                        try:
                            v=json.loads(s[:end])
                            if isinstance(v,list) and v and isinstance(v[0],dict) and 'key' in v[0]: best=v
                            break
                        except Exception: continue
    return best
def band(s):
    return 'Strong' if s>=75 else 'Good' if s>=60 else 'Moderate' if s>=45 else 'Weak' if s>=30 else 'Poor'
def overall(r):
    s=r['scores']; return round(.3*s['technical']+.25*s['experience']+.15*s['behavioral']+.3*s['career'],1)
res={}
for m in 'SH':
    res[m]={}
    for i in ids[m]:
        p=T+i+'.output'
        if not os.path.exists(p): print('missing',m,i); continue
        f=final(p)
        if f is None: print('no result yet',m,i); continue
        for r in f: res[m][r['key']]=r
print('Sonnet',len(res['S']),'Haiku',len(res['H']))
keys=[k for k in res['S'] if k in res['H']]
stat_dis=[];gate_dis=[];wr_dis=[];band_dis=[];diffs=[]
rows=[]
for k in keys:
    s,h=res['S'][k],res['H'][k]
    row=[k[:34],s['status'][:5],h['status'][:5]]
    if s['status']!=h['status']: stat_dis.append(k)
    if s['status']=='scored' and h['status']=='scored':
        os_,oh=overall(s),overall(h); diffs.append(abs(os_-oh))
        row+= [os_,oh,band(os_),band(oh)]
        if band(os_)!=band(oh): band_dis.append(k)
        for g in('location_verdict','language_gate'):
            if s[g]!=h[g]: gate_dis.append((k[:34],g,s[g],h[g]))
        ws='Work-rights FLAG' in ' '.join(s['gaps']); wh='Work-rights FLAG' in ' '.join(h['gaps'])
        if ws!=wh: wr_dis.append((k[:34],ws,wh))
    rows.append(row)
for r in rows: print(r)
print('\nstatus disagreements:',stat_dis)
print('both scored:',len(diffs),'mean|diff|',round(sum(diffs)/max(1,len(diffs)),1),'max',max(diffs) if diffs else None)
print('band disagreements:',len(band_dis),band_dis)
print('gate disagreements:',gate_dis)
print('work-rights flag disagreements:',wr_dis)
missingH=[k for k in res['S'] if k not in res['H']]; print('missing in Haiku:',missingH)
