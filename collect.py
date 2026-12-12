import datetime as dt, hashlib, html, json, re, sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
ROOT=Path(__file__).parent
UTC=dt.timezone.utc
def fetch(url):
    with urlopen(Request(url,headers={'User-Agent':'PersonalJobRadar/1.0','Accept':'application/json'}),timeout=30) as r:
        return json.load(r)
def plain(s): return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',str(s or '')))).strip()
def match(p,s): return bool(re.search(p,s,re.I))
def date(s):
    try:
        d=dt.datetime.fromtimestamp(s,UTC) if isinstance(s,(int,float)) else dt.datetime.fromisoformat(str(s).replace('Z','+00:00'))
        return (d if d.tzinfo else d.replace(tzinfo=UTC)).astimezone(UTC)
    except (ValueError,TypeError,OverflowError,OSError): return None
def remotive():
    for r in fetch('https://remotive.com/api/remote-jobs')['jobs']:
        yield dict(title=r.get('title'),company=r.get('company_name'),location=r.get('candidate_required_location'),remote=True,url=r.get('url'),date=r.get('publication_date'),description=r.get('description'),salary=r.get('salary'),source='Remotive')
def arbeitnow():
    for p in range(1,4):
        r=fetch(f'https://www.arbeitnow.com/api/job-board-api?page={p}')
        for j in r['data']:
            yield dict(title=j.get('title'),company=j.get('company_name'),location=j.get('location'),remote=j.get('remote'),url=j.get('url'),date=j.get('created_at'),description=j.get('description'),salary='',source='Arbeitnow')
        if not r.get('links',{}).get('next'): break
def classify(j,now):
    t=plain(j['title']); desc=plain(j['description']); loc=plain(j['location']); url=j.get('url') or ''
    if urlparse(url).scheme!='https' or not j.get('company') or not t: return
    if match(r'\b(senior|sr\.?|lead|principal|staff|manager|director|head of|l3|level 3|tier 3|qa automation|sdet|automation tester|automation engineer|test automation)\b',t): return
    if match(r'\b(qa|quality assurance|software test\w*|game test\w*|manual test\w*|tester|pruebas de software)\b',t): cat,base='QA',65
    elif match(r'\b(technical support|it support|help\s?desk|service desk|customer support|customer service|player support|game support|product support|application support|support engineer|support specialist|support agent|soporte|atenci[oó]n al cliente)\b',t): cat,base='Support',74
    elif match(r'\b(java|backend|back.end|software developer|software engineer|desarrollador)\b',t) and match(r'\b(junior|trainee|intern\w*|graduate|entry.level|becario|pr[aá]cticas)\b',t): cat,base='Developer',50
    else:return
    if match(r'\b(oviedo|asturias|gij[oó]n|av[ií]l[eé]s)\b',loc):geo='Asturias'
    elif j.get('remote') and match(r'\b(spain|españa|europe|eu|emea|worldwide|anywhere|global)\b',loc):geo='Remote – Spain/EU'
    else:return
    if geo.startswith('Remote') and match(r'\b(uk only|us only|usa only|germany only|france only|poland only|portugal only|united states only|must be based in (the )?(uk|united kingdom|united states|germany|france|poland|portugal))\b',loc+' '+desc):return
    d=date(j['date'])
    if d and (now-d).total_seconds()>7*86400:return
    if match(r'\b(?:[3-9]|[1-9][0-9])\+?\s*(?:years|años)\s+(?:of\s+)?(?:professional\s+|commercial\s+)?(?:software development|qa automation|test automation|java development)\b',desc):return
    terms={'Zendesk':'zendesk','Jira':'jira','Confluence':'confluence','Troubleshooting':'troubleshoot|diagnostic','Bug reproduction':'bug|defect|reproduc','Windows':'windows','CRM':'crm|salesforce|hubspot|dynamics 365|pipedrive','Gaming':'gaming|video games|player support','Spanish':'spanish|español','Portuguese':'portuguese|português','English':'english|inglés','Java (training)':'\\bjava\\b','API (training)':'rest api|api testing','SQL (training)':'\\bsql\\b'}
    skills=[k for k,p in terms.items() if match(p,t+' '+desc)]
    score=min(96,base+min(18,3*len(skills))+(3 if match(r'\b(junior|l1|first.line|entry.level)\b',t) else 0))
    gaps=[]
    for name,p in [('automation frameworks','selenium|playwright|cypress|appium'),('infrastructure skills','active directory|entra id|linux administration|intune'),('Spring Boot','spring boot'),('German language','german|deutsch'),('formal testing experience','regression testing|test cases|test plans')]:
        if match(p,desc):gaps.append(name);score-=4
    if cat=='Developer':gaps.insert(0,'Commercial development experience not established')
    if cat=='QA':gaps.insert(0,'Formal commercial QA experience not established')
    if geo.startswith('Remote'):gaps.append('Confirm Spain hiring eligibility')
    reason={'Support':'Relevant commercial technical/customer support experience.','QA':'Transferable commercial bug reproduction and defect escalation experience.','Developer':'Relevant academic Java/API project and technical support background.'}[cat]
    cv={'Support':'Support ES' if match('soporte|atenci[oó]n',t) else 'Support EN','QA':'QA EN','Developer':'Developer EN'}[cat]
    key=hashlib.sha256((plain(j['company'])+'|'+t+'|'+loc).casefold().encode()).hexdigest()[:20]
    return dict(id=key,title=t,company=plain(j['company']),location=loc,geo=geo,category=cat,date=d.isoformat() if d else None,url=url,salary=plain(j.get('salary')),source=j['source'],score=max(0,score),skills=skills,reason=reason,gap='; '.join(gaps) or 'Review full mandatory requirements.',cv=cv)
def main():
    now=dt.datetime.now(UTC); state=ROOT/'state.json'
    try:old=json.loads(state.read_text())
    except (OSError,ValueError):old={}
    results={};statuses=[];success=0
    for name,fn in [('Remotive',remotive),('Arbeitnow',arbeitnow)]:
        try:
            items=list(fn());success+=1;statuses.append({'name':name,'status':f'{len(items)} listings fetched'})
            for item in items:
                j=classify(item,now)
                if j:results.setdefault(j['id'],j)
        except Exception as e:
            print(name,type(e).__name__,file=sys.stderr);statuses.append({'name':name,'status':'unavailable'})
    if not success: raise SystemExit('Both feeds unavailable. Preserve existing published data.')
    cutoff=(now-dt.timedelta(days=45)).isoformat()
    seen={k:v for k,v in old.get('seen',{}).items() if v>=cutoff}
    for j in results.values():j['fresh']=j['id'] not in seen;seen[j['id']]=now.isoformat()
    jobs=sorted(results.values(),key=lambda j:(j['score'],j['date'] or ''),reverse=True)[:60]
    data={'updated':now.isoformat(),'sources':statuses,'jobs':jobs}
    (ROOT/'site'/'jobs.js').write_text('window.JOB_DATA = '+json.dumps(data,ensure_ascii=True).replace('<','\\u003c')+';\n',encoding='utf-8')
    state.write_text(json.dumps({'seen':seen},indent=2),encoding='utf-8')
    print(f'{len(jobs)} matched listings')
if __name__=='__main__':main()
