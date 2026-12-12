import datetime as dt, hashlib, html, json, re, sys, os
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse, urlencode
from urllib.error import HTTPError
ROOT=Path(__file__).parent
UTC=dt.timezone.utc
def fetch(url):
    with urlopen(Request(url,headers={'User-Agent':'PersonalJobRadar/1.0','Accept':'application/json'}),timeout=30) as r:
        return json.load(r)
def plain(s): return re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',html.unescape(str(s or '')))).strip()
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
def jobicy():
    for r in fetch('https://jobicy.com/api/v2/remote-jobs?count=100')['jobs']:
        salary=' '.join(str(x) for x in [r.get('salaryMin'),r.get('salaryMax'),r.get('salaryCurrency'),r.get('salaryPeriod')] if x)
        yield dict(title=r.get('jobTitle'),company=r.get('companyName'),location=r.get('jobGeo'),remote=True,url=r.get('url'),date=r.get('pubDate'),description=r.get('jobDescription'),salary=salary,source='Jobicy',level=r.get('jobLevel'))
def greenhouse(board,company):
    for r in fetch(f'https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true')['jobs']:
        loc=(r.get('location') or {}).get('name','')
        loc='; '.join(dict.fromkeys([loc]+[o.get('name','') for o in r.get('offices',[]) if o.get('name')]))
        desc=plain(r.get('content'))
        yield dict(title=r.get('title'),company=company,location=loc,remote=match(r'\b(remote|work from anywhere|fully distributed)\b',loc+' '+plain(r.get('title'))),url=r.get('absolute_url'),date=r.get('first_published'),description=desc,salary='',source='Greenhouse',active_board=True)
def lever(board,company):
    for r in fetch(f'https://api.lever.co/v0/postings/{board}?mode=json'):
        c=r.get('categories') or {}
        loc='; '.join(dict.fromkeys([str(c.get('location') or ''),*[str(x) for x in (c.get('allLocations') or [])]]))
        desc=' '.join([r.get('descriptionPlain') or '',*(plain(x.get('content')) for x in r.get('lists',[]))])
        yield dict(title=r.get('text'),company=company,location=loc,remote=r.get('workplaceType')=='remote' or match(r'\bremote\b',loc),url=r.get('hostedUrl'),date=None,description=desc,salary='',source='Lever',active_board=True)
def ashby(board,company):
    for r in fetch(f'https://api.ashbyhq.com/posting-api/job-board/{board}')['jobs']:
        if r.get('isListed') is False: continue
        loc='; '.join(dict.fromkeys([r.get('location') or '',*[x.get('location','') for x in r.get('secondaryLocations',[]) if isinstance(x,dict)]]))
        yield dict(title=r.get('title'),company=company,location=loc,remote=r.get('isRemote') is True or r.get('workplaceType')=='Remote' or match(r'\bremote\b',loc),url=r.get('jobUrl'),date=r.get('publishedAt'),description=r.get('descriptionPlain') or r.get('descriptionHtml'),salary='',source='Ashby',active_board=True)
SEARCH_QUERIES = [
    'technical support',
    'customer support remote',
    'QA tester junior',
    'junior Java developer',
    'soporte técnico Asturias',
    'soporte técnico teletrabajo',
]
def job_portal(url):
    host=(urlparse(url).hostname or '').lower()
    for domain,label in [('linkedin.com','LinkedIn'),('indeed.com','Indeed'),('infojobs.net','InfoJobs')]:
        if host==domain or host.endswith('.'+domain): return label
    return None
def indexed_date(value, now):
    m=re.fullmatch(r'(\d+)\+?\s*(hour|day|week|month)s?\s+ago',plain(value),re.I)
    if not m: return now.isoformat() if plain(value).lower()=='today' else None
    n=int(m[1]); unit=m[2].lower()
    return (now-dt.timedelta(hours=n if unit=='hour' else n*24*{'day':1,'week':7,'month':30}[unit])).isoformat()
def provider_error(message,key):
    # Provider errors can contain request URLs or credentials; never log those.
    msg=str(message or 'Unknown provider error').replace(key,'[redacted]') if key else str(message)
    msg=re.sub(r'https?://\S+','[url removed]',msg)
    msg=re.sub(r'(?i)(api[_ -]?key\s*[:=]\s*)\S+',r'\1[redacted]',msg)
    return plain(msg)[:350]
def indexed_jobs():
    key=os.environ.get('SERPAPI_KEY','').strip()
    if not key: return
    now=dt.datetime.now(UTC)
    completed=0
    for query in SEARCH_QUERIES:
        print(f'Google Jobs query: {query!r}',flush=True)
        try:
            response=fetch('https://serpapi.com/search.json?'+urlencode({'engine':'google_jobs','q':query,'gl':'es','hl':'en','location':'Spain','api_key':key}))
        except HTTPError as e:
            try: detail=json.loads(e.read()).get('error','')
            except (ValueError,OSError): detail=''
            print(f'Google Jobs HTTP {e.code}: {provider_error(detail,key)}',file=sys.stderr)
            if e.code in (401,403,429): break
            continue
        except Exception as e:
            print('Google Jobs request failed:',type(e).__name__,file=sys.stderr)
            continue
        if response.get('error'):
            detail=provider_error(response['error'],key)
            print(f'Google Jobs provider error for {query!r}: {detail}',file=sys.stderr)
            if match(r'\b(invalid api key|unauthorized|quota|out of searches|run out of searches|monthly limit|account.*disabled)\b',detail): break
            continue
        completed+=1
        print(f'Google Jobs query {query!r}: {len(response.get("jobs_results",[]))} indexed results',flush=True)
        for r in response.get('jobs_results',[]):
            ext=r.get('detected_extensions') or {}
            options=[]
            for opt in r.get('apply_options') or []:
                u=opt.get('link') or ''
                name=job_portal(u)
                if name and urlparse(u).scheme=='https' and name not in [x['name'] for x in options]:
                    options.append({'name':name,'url':u})
            if not options: continue
            loc=plain(r.get('location'))
            remote=ext.get('work_from_home') is True or match(r'\b(remote|teletrabajo|work from home|en remoto)\b',loc+' '+plain(r.get('title')))
            # Never infer Spain eligibility from the query itself.
            yield dict(title=r.get('title'),company=r.get('company_name'),location=loc,remote=remote,url=options[0]['url'],date=indexed_date(ext.get('posted_at'),now),description=r.get('description'),salary=ext.get('salary',''),source=options[0]['name']+' via Google Jobs',portal_links=options,indexed=True)
    if not completed: raise RuntimeError('No Google Jobs requests succeeded')
    print(f'Google Jobs queries completed: {completed}/{len(SEARCH_QUERIES)}')
def source_list():
    yield 'Remotive',remotive
    yield 'Arbeitnow',arbeitnow
    yield 'Jobicy',jobicy
    if os.environ.get('SERPAPI_KEY','').strip(): yield 'Google Jobs (LinkedIn / Indeed / InfoJobs)',indexed_jobs
    for board,company in [('scopely','Scopely'),('aircallioinc','Aircall'),('nuitee','Nuitée'),('infinniinnovationssa','Infinni'),('globalizationpartners','G-P'),('talkdesk2','Talkdesk'),('extrahopnetworks','ExtraHop'),('bidmachine','BidMachine')]:
        yield company,lambda b=board,c=company:greenhouse(b,c)
    for board,company in [('jobgether','Jobgether'),('veeva','Veeva Systems')]:
        yield company,lambda b=board,c=company:lever(b,c)
    for board,company in [('wetravel','WeTravel'),('roompricegenie','RoomPriceGenie'),('ashby','Ashby'),('nivoda','Nivoda'),('labhouse','LABHOUSE'),('camunda','Camunda')]:
        yield company,lambda b=board,c=company:ashby(b,c)
def qa_experience(description):
    """Return reject/review/entry and evidence; only explicit entry-level eligibility matches."""
    desc=plain(description)
    number=r'\d+(?:[.,]\d+)?|zero|one|two|three|four|five|six|un[oa]?|dos|tres|cuatro|cinco|seis'
    unit=r'years?|yrs?\.?|months?|mos?\.?|a[nñ]os?|mes(?:es)?'
    pattern=rf'(?<![\w.,])(?P<lower>{number})\s*(?:\+|[-–—]\s*(?:{number})|\s+(?:to|a)\s+(?:{number}))?\s*[- ]?\s*(?P<unit>{unit})\b'
    words={'zero':0,'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'un':1,'uno':1,'una':1,'dos':2,'tres':3,'cuatro':4,'cinco':5,'seis':6}
    signals=[]
    for m in re.finditer(pattern,desc,re.I):
        # Limit the context to the surrounding clause so unrelated benefits or requirements do not count.
        left=re.split(r'[.;!?•]\s*',desc[max(0,m.start()-105):m.start()])[-1]
        right=re.split(r'[.;!?•]\s*',desc[m.end():m.end()+115])[0]
        context=left+m.group(0)+right
        if not match(r'\b(experience|experiencia|testing|tester|quality assurance|qa|test automation|pruebas)\b',context):continue
        if match(r'\b(?:company|founded|established|operating|anniversary|vacation|holiday|leave|warranty|contrato|contract duration|internship duration)\b',context) and not match(r'\b(?:experience|experiencia)\b',left[-40:] + ' '+right[:45]):continue
        # A clearly different experience domain should not be confused with formal QA experience.
        if match(r'^\s*(?:of\s+|de\s+)?(?:(?:professional|commercial)\s+)?(?:experience|experiencia)\s+(?:in\s+|with\s+|en\s+|de\s+)?(?:customer (?:service|support)|technical support|help desk|sales|atenci[oó]n al cliente|soporte t[eé]cnico)\b',right):continue
        token=m.group('lower').lower()
        n=words[token] if token in words else float(token.replace(',','.'))
        months=n if match(r'^(?:mo|mes)',m.group('unit')) else n*12
        if match(r'(?:more than|over|m[aá]s de|superior a)\s*
    t=plain(j['title']); desc=plain(j['description']); loc=plain(j['location']); url=j.get('url') or ''
    def reject(code,reason,evidence='',review=False):
        if rejected is not None:
            d=date(j.get('date'))
            rejected.append(dict(title=t or '(Untitled)',company=plain(j.get('company')),location=loc or 'Not specified',source=feed or j.get('source','Unknown'),url=url if urlparse(url).scheme=='https' else '',date=d.isoformat() if d else None,code=code,reason=reason,evidence=plain(evidence)[:180],review=review))
        return None
    if urlparse(url).scheme!='https' or not j.get('company') or not t: return reject('Incomplete listing','Missing title, company or valid HTTPS link')
    if match(r'\b(senior|sr\.?|lead|principal|staff|manager|director|head of|l[34]|level[ -]?(?:3|iii|4|iv)|tier[ -]?(?:3|iii|4|iv)|support (?:engineer|specialist) (?:iii|iv)|supervisor|team lead|head|qa automation|sdet|automation tester|automation engineer|test automation)\b',t) or match(r'\b(senior|lead|director|executive)\b',plain(j.get('level'))): return reject('Seniority / specialization','Title or level indicates senior, leadership, advanced support or automation role',t+' '+plain(j.get('level')))
    if match(r'\b(qa|quality assurance|software test\w*|game test\w*|localization test\w*|localisation test\w*|test analyst|manual test\w*|tester|pruebas de software)\b',t): cat,base='QA',68
    elif match(r'\b(technical support|it support|help\s?desk|service desk|customer support|customer service|customer care|customer experience (?:agent|specialist|representative)|client support|client service|player support|game master|customer success (?:associate|specialist|representative)|game support|product support|application support|support engineer|support specialist|support agent|soporte|atenci[oó]n al cliente)\b',t): cat,base='Support',74
    elif match(r'\b(full[ -]?stack|front[ -]?end|wordpress|embedded|firmware|devops|site reliability|data engineer|machine learning engineer|mobile developer|android developer|ios developer)\b',t):
        return reject('Developer specialization','Development specialization outside the targeted junior Java/backend track',t)
    elif match(r'\b(java|backend|back[ -]?end|software develop\w*|software engineer\w*|developer|desarrollador\w*|programador\w*)\b',t):
        entry=match(r'\b(junior|jr\.?|trainee|intern(?:ship)?|graduate|entry[ -]?level|becari[oa]|pr[aá]cticas|aprendiz)\b',t+' '+plain(j.get('level')))
        if not entry:
            return reject('Developer seniority','No junior, trainee, graduate or internship indicator in developer title or stated level',t+' '+plain(j.get('level')))
        if not match(r'\b(java|backend|back[ -]?end)\b',t) and not match(r'\bjava\b',desc):
            return reject('Developer specialization','Entry-level development role without an explicit Java or backend connection',t)
        if match(r'\b(?:[3-9]|[1-9][0-9])\+?\s*(?:years|años)\s+(?:of\s+)?(?:professional\s+|commercial\s+)?(?:software development|qa automation|test automation|java development)\b',desc):
            return reject('Experience requirement','Development role mentions 3+ years in commercial development or automation',t)
        cat,base='Developer',50
    else:
        adjacent=match(r'\b(customer experience associate|customer experience advisor|customer service advisor|customer advisor|customer success consultant|support analyst|support technician|technical service (?:representative|agent|specialist)|it technician|application specialist|service desk technician|customer operations (?:associate|specialist)|t[eé]cnico inform[aá]tico|t[eé]cnico de sistemas|agente de atenci[oó]n)\b',t)
        return reject('Career track','Title does not match configured support, QA or junior developer patterns',t,review=adjacent)
    qa_review=''
    if cat=='QA':
        qa_decision,qa_evidence=qa_experience(desc)
        if qa_decision=='reject':
            return reject('QA experience requirement','Required experience exceeds one year',qa_evidence)
        if qa_decision=='review':qa_review=qa_evidence
    local=match(r'\b(oviedo|asturias|gij[oó]n|av[ií]l[eé]s)\b',loc)
    spain=match(r'\b(spain|españa|madrid|barcelona|valencia|m[aá]laga|sevilla|alicante|bilbao|zaragoza|granada|santander|vigo|galicia)\b',loc)
    broad=match(r'\b(europe|european union|eu|emea|worldwide|anywhere|global|european economic area|eea|western europe)\b',loc)
    eu=match(r'\b(portugal|lisbon|porto|ireland|dublin|malta|greece|athens|netherlands|amsterdam|germany|berlin|france|paris|poland|warsaw|czechia|prague|italy|milan|romania|bucharest|bulgaria|sofia|croatia|belgium|brussels|austria|vienna|denmark|sweden|finland|luxembourg|cyprus|estonia|latvia|lithuania|hungary|budapest|slovakia|slovenia)\b',loc)
    remote=bool(j.get('remote'))
    restricted=match(r'\b(uk only|us only|usa only|germany only|france only|poland only|portugal only|united states only|must be based in (the )?(uk|united kingdom|united states|germany|france|poland|portugal))\b',loc+' '+desc)
    if remote and (local or spain or broad) and not restricted: geo='Remote – Spain/EU'
    elif local: geo='Asturias'
    elif spain and not restricted: geo='Spain – relocation'
    elif eu and (remote or match(r'\b(spanish|español|portuguese|português|relocation)\b',t+' '+desc)): geo='EU – relocation'
    else:return reject('Location / eligibility','Location or work arrangement does not satisfy configured Spain/EU rules',loc+'; remote flag: '+str(remote),review=not restricted and (eu or not loc or (remote and not match(r'\b(united states|usa|canada|india|australia|united kingdom|uk|asia|latin america|brazil|mexico|philippines|africa)\b',loc))))
    d=date(j['date'])
    if d and not j.get('active_board') and (now-d).total_seconds()>21*86400:return reject('Posting age','Aggregator listing older than 21 days',d.isoformat())
    if match(r'\b(?:talent pool|talent community|future opportunities|general application|open application|speculative application)\b',t):return reject('Not a specific opening','General application or talent pool',t)
    if match(r'\b(?:[3-9]|[1-9][0-9])\+?\s*(?:years|años)\s+(?:of\s+)?(?:professional\s+|commercial\s+)?(?:software development|qa automation|test automation|java development)\b',desc):return reject('Experience requirement','Description matches rule for 3+ years in development or automation',re.search(r'\b(?:[3-9]|[1-9][0-9])\+?\s*(?:years|años)\s+(?:of\s+)?(?:professional\s+|commercial\s+)?(?:software development|qa automation|test automation|java development)\b',desc,re.I).group(0),review=True)
    terms={'Zendesk':'zendesk','Jira':'jira','Confluence':'confluence','Troubleshooting':'troubleshoot|diagnostic','Bug reproduction':'bug|defect|reproduc','Windows':'windows','CRM':'crm|salesforce|hubspot|dynamics 365|pipedrive','Gaming':'gaming|video games|player support','Spanish':'spanish|español','Portuguese':'portuguese|português','English':'english|inglés','Java (training)':r'\bjava\b','API (training)':'rest api|api testing','SQL (training)':r'\bsql\b'}
    skills=[k for k,p in terms.items() if match(p,t+' '+desc)]
    score=min(96,base+min(18,3*len(skills))+(3 if match(r'\b(junior|l1|first.line|entry.level)\b',t) else 0))
    gaps=[]
    review_gaps=[]
    tool_gaps=[]
    # These are signals for review, not proof of mandatory requirements.
    # A language name on its own in the description can refer to an office or market.
    languages=r'german|deutsch|alem[aá]n|french|fran[cç]ais|franc[eé]s|dutch|nederlands|neerland[eé]s|polish|polski|polaco|swedish|norwegian|danish|finnish|czech|greek|turkish|arabic|russian|japanese|korean|mandarin|chinese'
    language_pattern=rf'\b(?:{languages})\s+(?:(?:language|language skills|language level)\s+)?(?:proficiency|skills|fluency|speaking|speaker|native|fluent|c1|c2|b1|b2|required|mandatory)\b|\b(?:fluent|fluency|native|proficiency|proficient|c1|c2|b1|b2|knowledge)\s+(?:in\s+|of\s+|level\s+)?(?:{languages})\b|\b(?:{languages})[- ]speaking\b'
    lang_matches=[m.group(0) for m in re.finditer(language_pattern,t+' '+desc,re.I)]
    lang_matches.extend(m.group(0) for m in re.finditer(rf'\b(?:{languages})\b',t,re.I))
    lang_matches.extend(m.group(0) for m in re.finditer(r'\b(?:italian|italiano)\s+(?:b1|b2|c1|c2|fluent|native|proficiency)|\b(?:b1|b2|c1|c2|fluent|native)\s+(?:in\s+)?(?:italian|italiano)\b|\b(?:portuguese|portugu[eê]s)\s+(?:c1|c2|native)|\b(?:english|ingl[eé]s)\s+(?:c2|native)\b',t+' '+desc,re.I))
    if lang_matches:
        review_gaps.append('Language proficiency to verify: '+', '.join(dict.fromkeys(x.strip() for x in lang_matches))[:180])
        score-=4
    for name,p in [
        ('Automation frameworks',r'\b(?:selenium|playwright|cypress|appium|robot framework|test automation|automated testing)\b'),
        ('IT infrastructure / administration',r'\b(?:active directory|entra id|linux administration|windows server|intune|microsoft 365 administration|office 365 administration|azure administration|network administration|system administration|powershell|jamf|servicenow|itil|ccna)\b'),
        ('Spring Boot / commercial Java framework experience',r'\b(?:spring boot|spring framework|hibernate|microservices)\b'),
        ('Formal testing practices or tools',r'\b(?:regression testing|test cases|test plans|test case design|test execution|postman|test management|testrail|xray|zephyr|istqb)\b'),
        ('Cloud / deployment tools',r'\b(?:aws|amazon web services|azure|google cloud|gcp|kubernetes|docker|terraform|ci/cd|jenkins)\b'),
        ('Programming or scripting beyond confirmed practical level',r'\b(?:python|typescript|javascript|bash|c#|\.net|node\.js|react|angular|golang|ruby|php)\b'),
        ('Data analysis or database tools',r'\b(?:advanced sql|sql server|postgresql|mysql|oracle database|database administration|power bi|tableau)\b'),
        ('Other professional tools or qualifications',r'\b(?:sap|workday|intercom|freshdesk|freshservice|salesforce administration|comptia|security\+|iso 27001)\b'),
    ]:
        found=list(dict.fromkeys(m.group(0).lower() for m in re.finditer(p,desc,re.I)))
        if found:
            tool_gaps.append(name+' — '+', '.join(found))
    # Tools are transferable and may only be mentioned, not required. Limit their total impact.
    score-=min(4,len(tool_gaps))
    gaps.extend(review_gaps)
    gaps.extend(tool_gaps)
    if cat=='Developer':gaps.insert(0,'Commercial development experience not established')
    if cat=='QA':gaps.insert(0,'Formal commercial QA experience not established')
    if qa_review:gaps.insert(0,'QA experience to verify: '+qa_review)
    if geo.startswith('Remote'):gaps.append('Confirm Spain hiring eligibility')
    if j.get('indexed'): gaps.append('Search-index listing: confirm it is still open on the original site')
    if 'relocation' in geo: gaps.append('Relocation or local work required; verify with employer');score-=4

    reason={'Support':'Relevant commercial technical/customer support experience.','QA':'Transferable commercial bug reproduction and defect escalation experience.','Developer':'Relevant academic Java/API project and technical support background.'}[cat]
    cv={'Support':'Support ES' if match('soporte|atenci[oó]n',t) else 'Support EN','QA':'QA EN','Developer':'Developer EN'}[cat]
    key=hashlib.sha256((plain(j['company'])+'|'+t+'|'+loc).casefold().encode()).hexdigest()[:20]
    return dict(id=key,title=t,company=plain(j['company']),location=loc,geo=geo,category=cat,date=d.isoformat() if d else None,url=url,salary=plain(j.get('salary')),source=j['source'],score=max(0,score),skills=skills,reason=reason,gap='; '.join(gaps) or 'Review full mandatory requirements.',cv=cv,portal_links=j.get('portal_links',[]),indexed=bool(j.get('indexed')),needs_review=bool(qa_review) or bool(review_gaps) or (not spain and not local and geo.startswith('Remote')) or score<60,review_gaps=review_gaps,tool_gaps=tool_gaps,qa_review=qa_review)
def main():
    now=dt.datetime.now(UTC); state=ROOT/'state.json'
    try:old=json.loads(state.read_text())
    except (OSError,ValueError):old={}
    results={};statuses=[];success=0;rejected=[]
    if not os.environ.get('SERPAPI_KEY','').strip(): statuses.append({'name':'Google Jobs (LinkedIn / Indeed / InfoJobs)','status':'Not configured — SERPAPI_KEY required'})
    for name,fn in source_list():
        try:
            items=list(fn());success+=1;matched=0;review_count=0;before=len(rejected)
            for item in items:
                j=classify(item,now,rejected,name)
                if j:
                    if j.pop('needs_review',False):
                        requirement_gaps=j.get('review_gaps',[])
                        qa_gap=j.get('qa_review','')
                        j.update(source=name,code='QA experience verification' if qa_gap else 'Language verification' if requirement_gaps else 'Fit / eligibility uncertain',reason='Verify whether applicants without formal QA experience are eligible' if qa_gap else 'Potentially relevant role with language proficiency to verify' if requirement_gaps else 'Potentially relevant role; review eligibility or requirements before shortlisting',evidence='; '.join(([qa_gap] if qa_gap else [])+requirement_gaps) or j['gap'],review=True)
                        rejected.append(j);continue
                    matched+=1
                    existing=results.setdefault(j['id'],j)
                    links={x['name']:x for x in existing.get('portal_links',[])+j.get('portal_links',[])}
                    existing['portal_links']=list(links.values())
            counts={};review_reasons={}
            for row in rejected[before:]:
                target=review_reasons if row.get('review') else counts
                target[row['code']]=target.get(row['code'],0)+1
            review_count=sum(review_reasons.values());rejected_count=sum(counts.values())
            statuses.append({'name':name,'status':f'{len(items)} fetched / {matched} matched / {review_count} review / {rejected_count} rejected','fetched':len(items),'matched':matched,'rejected':rejected_count,'review':review_count,'reasons':counts,'review_reasons':review_reasons})
            print(f'{name}: {len(items)} fetched / {matched} matched')
        except Exception as e:
            print(name,type(e).__name__,file=sys.stderr);statuses.append({'name':name,'status':'unavailable'})
    if not success: raise SystemExit('All feeds unavailable. Preserve existing published data.')
    cutoff=(now-dt.timedelta(days=45)).isoformat()
    seen={k:v for k,v in old.get('seen',{}).items() if v>=cutoff}
    for j in results.values():j['fresh']=j['id'] not in seen;seen[j['id']]=now.isoformat()
    jobs=sorted(results.values(),key=lambda j:(j['score'],j['date'] or ''),reverse=True)[:100]
    data={'updated':dt.datetime.now(UTC).isoformat(),'search_started_at':now.isoformat(),'sources':statuses,'jobs':jobs,'rejected':[j for j in rejected if not j.get('review')],'review':[j for j in rejected if j.get('review')]}
    (ROOT/'site'/'jobs.js').write_text('window.JOB_DATA = '+json.dumps(data,ensure_ascii=True).replace('<','\\u003c')+';\n',encoding='utf-8')
    state.write_text(json.dumps({'seen':seen},indent=2),encoding='utf-8')
    print(f'{len(jobs)} matched listings')
if __name__=='__main__':main()
,left):months+=0.01
        optional=match(r'\b(?:preferred|desirable|nice to have|a plus|advantage|not required|not essential|optional|deseable|valorable|no imprescindible|no obligatorio|no se requiere)\b',context)
        evidence=plain(context)[:220]
        if months>12 and not optional:return 'reject',evidence
        if months>0:signals.append(evidence)
    explicit_entry=match(r'\b(?:no (?:prior |previous |professional |commercial |work |qa |testing )*experience (?:is )?(?:required|necessary|needed)|no experience|without (?:prior |previous |professional |commercial )*experience|zero experience|0\s*(?:[-–]\s*\d+\s*)?(?:years?|months?)\s+(?:of\s+)?experience|fresh graduates (?:are )?welcome|graduates with no experience|sin experiencia|no se requiere experiencia|no es necesaria experiencia|no hace falta experiencia|experiencia no (?:requerida|necesaria|imprescindible)|se aceptan candidatos sin experiencia)\b',desc)
    if explicit_entry and not signals:return 'entry','Explicitly accepts applicants without prior experience'
    if signals:return 'review',signals[0]
    return 'review','No explicit confirmation that applicants without prior QA experience are accepted'

def classify(j,now,rejected=None,feed=None):
    t=plain(j['title']); desc=plain(j['description']); loc=plain(j['location']); url=j.get('url') or ''
    def reject(code,reason,evidence='',review=False):
        if rejected is not None:
            d=date(j.get('date'))
            rejected.append(dict(title=t or '(Untitled)',company=plain(j.get('company')),location=loc or 'Not specified',source=feed or j.get('source','Unknown'),url=url if urlparse(url).scheme=='https' else '',date=d.isoformat() if d else None,code=code,reason=reason,evidence=plain(evidence)[:180],review=review))
        return None
    if urlparse(url).scheme!='https' or not j.get('company') or not t: return reject('Incomplete listing','Missing title, company or valid HTTPS link')
    if match(r'\b(senior|sr\.?|lead|principal|staff|manager|director|head of|l[34]|level[ -]?(?:3|iii|4|iv)|tier[ -]?(?:3|iii|4|iv)|support (?:engineer|specialist) (?:iii|iv)|supervisor|team lead|head|qa automation|sdet|automation tester|automation engineer|test automation)\b',t) or match(r'\b(senior|lead|director|executive)\b',plain(j.get('level'))): return reject('Seniority / specialization','Title or level indicates senior, leadership, advanced support or automation role',t+' '+plain(j.get('level')))
    if match(r'\b(qa|quality assurance|software test\w*|game test\w*|localization test\w*|localisation test\w*|test analyst|manual test\w*|tester|pruebas de software)\b',t): cat,base='QA',68
    elif match(r'\b(technical support|it support|help\s?desk|service desk|customer support|customer service|customer care|customer experience (?:agent|specialist|representative)|client support|client service|player support|game master|customer success (?:associate|specialist|representative)|game support|product support|application support|support engineer|support specialist|support agent|soporte|atenci[oó]n al cliente)\b',t): cat,base='Support',74
    elif match(r'\b(full[ -]?stack|front[ -]?end|wordpress|embedded|firmware|devops|site reliability|data engineer|machine learning engineer|mobile developer|android developer|ios developer)\b',t):
        return reject('Developer specialization','Development specialization outside the targeted junior Java/backend track',t)
    elif match(r'\b(java|backend|back[ -]?end|software develop\w*|software engineer\w*|developer|desarrollador\w*|programador\w*)\b',t):
        entry=match(r'\b(junior|jr\.?|trainee|intern(?:ship)?|graduate|entry[ -]?level|becari[oa]|pr[aá]cticas|aprendiz)\b',t+' '+plain(j.get('level')))
        if not entry:
            return reject('Developer seniority','No junior, trainee, graduate or internship indicator in developer title or stated level',t+' '+plain(j.get('level')))
        if not match(r'\b(java|backend|back[ -]?end)\b',t) and not match(r'\bjava\b',desc):
            return reject('Developer specialization','Entry-level development role without an explicit Java or backend connection',t)
        if match(r'\b(?:[3-9]|[1-9][0-9])\+?\s*(?:years|años)\s+(?:of\s+)?(?:professional\s+|commercial\s+)?(?:software development|qa automation|test automation|java development)\b',desc):
            return reject('Experience requirement','Development role mentions 3+ years in commercial development or automation',t)
        cat,base='Developer',50
    else:
        adjacent=match(r'\b(customer experience associate|customer experience advisor|customer service advisor|customer advisor|customer success consultant|support analyst|support technician|technical service (?:representative|agent|specialist)|it technician|application specialist|service desk technician|customer operations (?:associate|specialist)|t[eé]cnico inform[aá]tico|t[eé]cnico de sistemas|agente de atenci[oó]n)\b',t)
        return reject('Career track','Title does not match configured support, QA or junior developer patterns',t,review=adjacent)
    local=match(r'\b(oviedo|asturias|gij[oó]n|av[ií]l[eé]s)\b',loc)
    spain=match(r'\b(spain|españa|madrid|barcelona|valencia|m[aá]laga|sevilla|alicante|bilbao|zaragoza|granada|santander|vigo|galicia)\b',loc)
    broad=match(r'\b(europe|european union|eu|emea|worldwide|anywhere|global|european economic area|eea|western europe)\b',loc)
    eu=match(r'\b(portugal|lisbon|porto|ireland|dublin|malta|greece|athens|netherlands|amsterdam|germany|berlin|france|paris|poland|warsaw|czechia|prague|italy|milan|romania|bucharest|bulgaria|sofia|croatia|belgium|brussels|austria|vienna|denmark|sweden|finland|luxembourg|cyprus|estonia|latvia|lithuania|hungary|budapest|slovakia|slovenia)\b',loc)
    remote=bool(j.get('remote'))
    restricted=match(r'\b(uk only|us only|usa only|germany only|france only|poland only|portugal only|united states only|must be based in (the )?(uk|united kingdom|united states|germany|france|poland|portugal))\b',loc+' '+desc)
    if remote and (local or spain or broad) and not restricted: geo='Remote – Spain/EU'
    elif local: geo='Asturias'
    elif spain and not restricted: geo='Spain – relocation'
    elif eu and (remote or match(r'\b(spanish|español|portuguese|português|relocation)\b',t+' '+desc)): geo='EU – relocation'
    else:return reject('Location / eligibility','Location or work arrangement does not satisfy configured Spain/EU rules',loc+'; remote flag: '+str(remote),review=not restricted and (eu or not loc or (remote and not match(r'\b(united states|usa|canada|india|australia|united kingdom|uk|asia|latin america|brazil|mexico|philippines|africa)\b',loc))))
    d=date(j['date'])
    if d and not j.get('active_board') and (now-d).total_seconds()>21*86400:return reject('Posting age','Aggregator listing older than 21 days',d.isoformat())
    if match(r'\b(?:talent pool|talent community|future opportunities|general application|open application|speculative application)\b',t):return reject('Not a specific opening','General application or talent pool',t)
    if match(r'\b(?:[3-9]|[1-9][0-9])\+?\s*(?:years|años)\s+(?:of\s+)?(?:professional\s+|commercial\s+)?(?:software development|qa automation|test automation|java development)\b',desc):return reject('Experience requirement','Description matches rule for 3+ years in development or automation',re.search(r'\b(?:[3-9]|[1-9][0-9])\+?\s*(?:years|años)\s+(?:of\s+)?(?:professional\s+|commercial\s+)?(?:software development|qa automation|test automation|java development)\b',desc,re.I).group(0),review=True)
    terms={'Zendesk':'zendesk','Jira':'jira','Confluence':'confluence','Troubleshooting':'troubleshoot|diagnostic','Bug reproduction':'bug|defect|reproduc','Windows':'windows','CRM':'crm|salesforce|hubspot|dynamics 365|pipedrive','Gaming':'gaming|video games|player support','Spanish':'spanish|español','Portuguese':'portuguese|português','English':'english|inglés','Java (training)':r'\bjava\b','API (training)':'rest api|api testing','SQL (training)':r'\bsql\b'}
    skills=[k for k,p in terms.items() if match(p,t+' '+desc)]
    score=min(96,base+min(18,3*len(skills))+(3 if match(r'\b(junior|l1|first.line|entry.level)\b',t) else 0))
    gaps=[]
    review_gaps=[]
    tool_gaps=[]
    # These are signals for review, not proof of mandatory requirements.
    # A language name on its own in the description can refer to an office or market.
    languages=r'german|deutsch|alem[aá]n|french|fran[cç]ais|franc[eé]s|dutch|nederlands|neerland[eé]s|polish|polski|polaco|swedish|norwegian|danish|finnish|czech|greek|turkish|arabic|russian|japanese|korean|mandarin|chinese'
    language_pattern=rf'\b(?:{languages})\s+(?:(?:language|language skills|language level)\s+)?(?:proficiency|skills|fluency|speaking|speaker|native|fluent|c1|c2|b1|b2|required|mandatory)\b|\b(?:fluent|fluency|native|proficiency|proficient|c1|c2|b1|b2|knowledge)\s+(?:in\s+|of\s+|level\s+)?(?:{languages})\b|\b(?:{languages})[- ]speaking\b'
    lang_matches=[m.group(0) for m in re.finditer(language_pattern,t+' '+desc,re.I)]
    lang_matches.extend(m.group(0) for m in re.finditer(rf'\b(?:{languages})\b',t,re.I))
    lang_matches.extend(m.group(0) for m in re.finditer(r'\b(?:italian|italiano)\s+(?:b1|b2|c1|c2|fluent|native|proficiency)|\b(?:b1|b2|c1|c2|fluent|native)\s+(?:in\s+)?(?:italian|italiano)\b|\b(?:portuguese|portugu[eê]s)\s+(?:c1|c2|native)|\b(?:english|ingl[eé]s)\s+(?:c2|native)\b',t+' '+desc,re.I))
    if lang_matches:
        review_gaps.append('Language proficiency to verify: '+', '.join(dict.fromkeys(x.strip() for x in lang_matches))[:180])
        score-=4
    for name,p in [
        ('Automation frameworks',r'\b(?:selenium|playwright|cypress|appium|robot framework|test automation|automated testing)\b'),
        ('IT infrastructure / administration',r'\b(?:active directory|entra id|linux administration|windows server|intune|microsoft 365 administration|office 365 administration|azure administration|network administration|system administration|powershell|jamf|servicenow|itil|ccna)\b'),
        ('Spring Boot / commercial Java framework experience',r'\b(?:spring boot|spring framework|hibernate|microservices)\b'),
        ('Formal testing practices or tools',r'\b(?:regression testing|test cases|test plans|test case design|test execution|postman|test management|testrail|xray|zephyr|istqb)\b'),
        ('Cloud / deployment tools',r'\b(?:aws|amazon web services|azure|google cloud|gcp|kubernetes|docker|terraform|ci/cd|jenkins)\b'),
        ('Programming or scripting beyond confirmed practical level',r'\b(?:python|typescript|javascript|bash|c#|\.net|node\.js|react|angular|golang|ruby|php)\b'),
        ('Data analysis or database tools',r'\b(?:advanced sql|sql server|postgresql|mysql|oracle database|database administration|power bi|tableau)\b'),
        ('Other professional tools or qualifications',r'\b(?:sap|workday|intercom|freshdesk|freshservice|salesforce administration|comptia|security\+|iso 27001)\b'),
    ]:
        found=list(dict.fromkeys(m.group(0).lower() for m in re.finditer(p,desc,re.I)))
        if found:
            tool_gaps.append(name+' — '+', '.join(found))
    # Tools are transferable and may only be mentioned, not required. Limit their total impact.
    score-=min(4,len(tool_gaps))
    gaps.extend(review_gaps)
    gaps.extend(tool_gaps)
    if cat=='Developer':gaps.insert(0,'Commercial development experience not established')
    if cat=='QA':gaps.insert(0,'Formal commercial QA experience not established')
    if geo.startswith('Remote'):gaps.append('Confirm Spain hiring eligibility')
    if j.get('indexed'): gaps.append('Search-index listing: confirm it is still open on the original site')
    if 'relocation' in geo: gaps.append('Relocation or local work required; verify with employer');score-=4

    reason={'Support':'Relevant commercial technical/customer support experience.','QA':'Transferable commercial bug reproduction and defect escalation experience.','Developer':'Relevant academic Java/API project and technical support background.'}[cat]
    cv={'Support':'Support ES' if match('soporte|atenci[oó]n',t) else 'Support EN','QA':'QA EN','Developer':'Developer EN'}[cat]
    key=hashlib.sha256((plain(j['company'])+'|'+t+'|'+loc).casefold().encode()).hexdigest()[:20]
    return dict(id=key,title=t,company=plain(j['company']),location=loc,geo=geo,category=cat,date=d.isoformat() if d else None,url=url,salary=plain(j.get('salary')),source=j['source'],score=max(0,score),skills=skills,reason=reason,gap='; '.join(gaps) or 'Review full mandatory requirements.',cv=cv,portal_links=j.get('portal_links',[]),indexed=bool(j.get('indexed')),needs_review=bool(review_gaps) or (not spain and not local and geo.startswith('Remote')) or score<60,review_gaps=review_gaps,tool_gaps=tool_gaps)
def main():
    now=dt.datetime.now(UTC); state=ROOT/'state.json'
    try:old=json.loads(state.read_text())
    except (OSError,ValueError):old={}
    results={};statuses=[];success=0;rejected=[]
    if not os.environ.get('SERPAPI_KEY','').strip(): statuses.append({'name':'Google Jobs (LinkedIn / Indeed / InfoJobs)','status':'Not configured — SERPAPI_KEY required'})
    for name,fn in source_list():
        try:
            items=list(fn());success+=1;matched=0;review_count=0;before=len(rejected)
            for item in items:
                j=classify(item,now,rejected,name)
                if j:
                    if j.pop('needs_review',False):
                        requirement_gaps=j.get('review_gaps',[])
                        j.update(source=name,code='Language verification' if requirement_gaps else 'Fit / eligibility uncertain',reason='Potentially relevant role with language proficiency to verify' if requirement_gaps else 'Potentially relevant role; review eligibility or requirements before shortlisting',evidence='; '.join(requirement_gaps) if requirement_gaps else j['gap'],review=True)
                        rejected.append(j);continue
                    matched+=1
                    existing=results.setdefault(j['id'],j)
                    links={x['name']:x for x in existing.get('portal_links',[])+j.get('portal_links',[])}
                    existing['portal_links']=list(links.values())
            counts={};review_reasons={}
            for row in rejected[before:]:
                target=review_reasons if row.get('review') else counts
                target[row['code']]=target.get(row['code'],0)+1
            review_count=sum(review_reasons.values());rejected_count=sum(counts.values())
            statuses.append({'name':name,'status':f'{len(items)} fetched / {matched} matched / {review_count} review / {rejected_count} rejected','fetched':len(items),'matched':matched,'rejected':rejected_count,'review':review_count,'reasons':counts,'review_reasons':review_reasons})
            print(f'{name}: {len(items)} fetched / {matched} matched')
        except Exception as e:
            print(name,type(e).__name__,file=sys.stderr);statuses.append({'name':name,'status':'unavailable'})
    if not success: raise SystemExit('All feeds unavailable. Preserve existing published data.')
    cutoff=(now-dt.timedelta(days=45)).isoformat()
    seen={k:v for k,v in old.get('seen',{}).items() if v>=cutoff}
    for j in results.values():j['fresh']=j['id'] not in seen;seen[j['id']]=now.isoformat()
    jobs=sorted(results.values(),key=lambda j:(j['score'],j['date'] or ''),reverse=True)[:100]
    data={'updated':dt.datetime.now(UTC).isoformat(),'search_started_at':now.isoformat(),'sources':statuses,'jobs':jobs,'rejected':[j for j in rejected if not j.get('review')],'review':[j for j in rejected if j.get('review')]}
    (ROOT/'site'/'jobs.js').write_text('window.JOB_DATA = '+json.dumps(data,ensure_ascii=True).replace('<','\\u003c')+';\n',encoding='utf-8')
    state.write_text(json.dumps({'seen':seen},indent=2),encoding='utf-8')
    print(f'{len(jobs)} matched listings')
if __name__=='__main__':main()
