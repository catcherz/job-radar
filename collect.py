import datetime as dt, hashlib, html, json, re, sys, os
from pathlib import Path
from html.parser import HTMLParser
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from urllib.parse import urlparse, urlencode, parse_qs, parse_qsl, urljoin
from urllib.error import HTTPError, URLError
from http.client import HTTPException
ROOT=Path(__file__).parent
UTC=dt.timezone.utc
def fetch(url):
    with urlopen(Request(url,headers={'User-Agent':'PersonalJobRadar/1.0','Accept':'application/json'}),timeout=30) as r:
        return json.load(r)
def plain(s): return re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',html.unescape(str(s or '')))).strip()
DESCRIPTION_LIMIT=12000
class DescriptionText(HTMLParser):
    """Plain text with paragraph and list breaks; never publish executable source markup."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]
        self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','template'):
            self.skip+=1
        if self.skip:return
        if tag=='li':self.parts.append('\n• ')
        elif tag in ('p','div','section','article','h1','h2','h3','h4','h5','h6','ul','ol','blockquote'):self.parts.append('\n\n')
        elif tag=='br':self.parts.append('\n')
        elif tag in ('td','th'):self.parts.append(' ')
    def handle_endtag(self,tag):
        if tag in ('script','style','template'):
            self.skip=max(0,self.skip-1)
        if self.skip:return
        if tag in ('p','div','section','article','h1','h2','h3','h4','h5','h6','ul','ol','blockquote'):self.parts.append('\n\n')
        elif tag=='li':self.parts.append('\n')
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)
def description_fields(j):
    raw=str(j.get('display_description') or j.get('description') or '')
    # Some feeds return escaped HTML. Decode one layer only when markup is present.
    if re.search(r'&lt;/?(?:p|div|br|li|ul|ol|h[1-6]|script|style|template)\b',raw,re.I):
        raw=html.unescape(raw)
    if re.search(r'</?[a-zA-Z][^>]*>',raw):
        parser=DescriptionText()
        parser.feed(raw);parser.close()
        raw=''.join(parser.parts)
    else:
        raw=html.unescape(raw)
    raw=raw.replace('\r\n','\n').replace('\r','\n')
    raw=re.sub(r'[^\S\n]+',' ',raw)
    raw=re.sub(r' *\n *','\n',raw)
    raw=re.sub(r'\n{3,}','\n\n',raw).strip()
    clipped=len(raw)>DESCRIPTION_LIMIT
    if clipped:
        limit=raw.rfind('\n',0,DESCRIPTION_LIMIT)
        if limit<DESCRIPTION_LIMIT*0.8:limit=raw.rfind(' ',0,DESCRIPTION_LIMIT)
        if limit<DESCRIPTION_LIMIT*0.8:limit=DESCRIPTION_LIMIT
        raw=raw[:limit].rstrip()
    return dict(description=raw,description_truncated=clipped,description_source=plain(j.get('source')) if raw else '')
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
        yield dict(title=r.get('title'),company=company,location=loc,remote=match(r'\b(remote|work from anywhere|fully distributed)\b',loc+' '+plain(r.get('title'))),url=r.get('absolute_url'),date=r.get('first_published'),description=desc,display_description=r.get('content'),salary='',source='Greenhouse',active_board=True)
def lever(board,company):
    for r in fetch(f'https://api.lever.co/v0/postings/{board}?mode=json'):
        c=r.get('categories') or {}
        loc='; '.join(dict.fromkeys([str(c.get('location') or ''),*[str(x) for x in (c.get('allLocations') or [])]]))
        desc=' '.join([r.get('descriptionPlain') or '',*(plain(x.get('content')) for x in r.get('lists',[]))])
        display='\n\n'.join(str(x) for x in [r.get('descriptionPlain') or r.get('description'),*['\n'.join(str(y) for y in (x.get('text'),x.get('content')) if y) for x in r.get('lists',[])],r.get('additionalPlain') or r.get('additional')] if x)
        yield dict(title=r.get('text'),company=company,location=loc,remote=r.get('workplaceType')=='remote' or match(r'\bremote\b',loc),url=r.get('hostedUrl'),date=None,description=desc,display_description=display,salary='',source='Lever',active_board=True,workplace_type=r.get('workplaceType'))
def ashby(board,company):
    for r in fetch(f'https://api.ashbyhq.com/posting-api/job-board/{board}')['jobs']:
        if r.get('isListed') is False: continue
        loc='; '.join(dict.fromkeys([r.get('location') or '',*[x.get('location','') for x in r.get('secondaryLocations',[]) if isinstance(x,dict)]]))
        yield dict(title=r.get('title'),company=company,location=loc,remote=r.get('isRemote') is True or r.get('workplaceType')=='Remote' or match(r'\bremote\b',loc),url=r.get('jobUrl'),date=r.get('publishedAt'),description=r.get('descriptionPlain') or r.get('descriptionHtml'),salary='',source='Ashby',active_board=True,workplace_type=r.get('workplaceType'))
def search_queries(day):
    """Six requests per run; prioritize customer support and keep secondary tracks."""
    n=day.toordinal()
    language_queries=('atención al cliente inglés','atención al cliente freelance remoto','atención al cliente portugués','soporte técnico autónomo remoto')
    technical_queries=('help desk','service desk','soporte informático','soporte técnico teletrabajo','soporte técnico')
    secondary_queries=('tester QA junior','programador Java junior')
    return [(q,'Spain') for q in (
        'atención al cliente teletrabajo',
        'atención al cliente',
        language_queries[n%len(language_queries)],
        'soporte técnico Asturias',
        technical_queries[n%len(technical_queries)],
        secondary_queries[n%len(secondary_queries)],
    )]
def job_portal(url):
    host=(urlparse(url).hostname or '').lower()
    for domain,label in [('linkedin.com','LinkedIn'),('indeed.com','Indeed'),('infojobs.net','InfoJobs')]:
        if host==domain or host.endswith('.'+domain): return label
    return None
def is_jooble(url):
    try:
        p=urlparse(str(url or ''))
        host=(p.hostname or '').lower()
        return p.scheme=='https' and not p.username and not p.password and p.port in (None,443) and (host=='jooble.org' or host.endswith('.jooble.org'))
    except ValueError:return False

# The exact original listing was reported closed by the workspace user.
KNOWN_CLOSED_JOOBLE_IDS={'-3492522069121888560'}
def jooble_url_state(url):
    if not is_jooble(url):return ''
    p=urlparse(url)
    if any(v.lower() in ('true','1','yes') for k,values in parse_qs(p.query).items() if k.lower()=='closedjob' for v in values):return 'closed'
    m=re.fullmatch(r'/jdp/(-?\d+)/?',p.path,re.I)
    if m and m[1] in KNOWN_CLOSED_JOOBLE_IDS:return 'closed'
    if not m:return 'not a vacancy link'
    return 'unchecked'

def is_trabajo(url):
    try:
        p=urlparse(str(url or ''))
        host=(p.hostname or '').lower()
        return p.scheme=='https' and not p.username and not p.password and p.port in (None,443) and (host=='trabajo.org' or host.endswith('.trabajo.org'))
    except ValueError:return False

# Exact original URL reported unavailable; do not infer that other URLs for the role are closed.
KNOWN_UNAVAILABLE_TRABAJO_PATHS={'/oferta-5647-88b8b6becb222c2085c4c24dfe16b85a'}
def trabajo_url_state(url):
    if not is_trabajo(url):return ''
    path=urlparse(url).path.rstrip('/').lower()
    if path in KNOWN_UNAVAILABLE_TRABAJO_PATHS:return 'reported unavailable'
    if not re.fullmatch(r'/oferta-\d+-[a-f0-9]+',path):return 'not a vacancy link'
    return 'unchecked'

def checked_provider(url):
    if is_jooble(url):return 'Jooble'
    if is_trabajo(url):return 'Trabajo.org'
    return ''

def checked_url_state(url):
    return jooble_url_state(url) or trabajo_url_state(url)

class NoExternalRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None

class JoobleChecker:
    """Bounded, best-effort public URL checks. A 200 response is not proof of an open job."""
    def __init__(self,limit=20):
        self.limit=limit
        self.cache={}
        self.opener=build_opener(NoExternalRedirect())
        self.requests=0
        self.blocked=False
        self.blocked_hosts=set()
    def check(self,url):
        initial=checked_url_state(url)
        if initial!='unchecked':return initial
        p=urlparse(url)
        provider=checked_provider(url)
        key=p.netloc.lower()+p.path
        if key in self.cache:return self.cache[key]
        if self.blocked or self.requests>=self.limit:return 'unverified'
        state='unverified'
        current=p._replace(query='',fragment='').geturl()
        for _ in range(3):
            if self.requests>=self.limit or checked_provider(current)!=provider:break
            self.requests+=1
            try:
                req=Request(current,headers={'User-Agent':'PersonalJobRadar/1.0','Accept':'text/html'})
                with self.opener.open(req,timeout=6) as response:
                    final=response.geturl()
                    marker=checked_url_state(final) if checked_provider(final)==provider else ''
                    if marker in ('closed','reported unavailable'):state=marker
                    elif marker=='not a vacancy link':state='not a vacancy link'
                    elif response.status==200 and marker=='unchecked':state='page reachable'
                break
            except HTTPError as e:
                try:
                    if e.code in (404,410):state='closed';break
                    if e.code in (401,403,429):self.blocked=True;break
                    if e.code in (301,302,303,307,308):
                        target=urljoin(current,e.headers.get('Location',''))
                        if checked_provider(target)!=provider:break
                        marker=checked_url_state(target)
                        if marker in ('closed','not a vacancy link','reported unavailable'):state=marker;break
                        if target==current:break
                        current=target
                        continue
                    break
                finally:e.close()
            except (OSError,ValueError):break
        self.cache[key]=state
        return state

# Only contact known public job hosts. Never follow arbitrary aggregator redirects.
LISTING_HOSTS = {'www.jobleads.com', 'jobleads.com', 'www.spainjobs.io', 'es.talent.com',
                 'www.jobijoba.es', 'talento.beigar.com', 'www.experis.es', 'www.kitempleo.es'}
REMOVED_JOBLEADS = {'e02f9aa51a2725270131faaeb762d0dfa'}
TITLE_MATCH = 'page reachable, matching job title'


def listing_host(url):
    try:
        p = urlparse(url)
        if (p.scheme == 'https' and p.hostname in LISTING_HOSTS and p.port in (None, 443)
                and p.username is None and p.password is None):
            return p.hostname
    except ValueError:
        pass
    return ''


class ListingText(DescriptionText):
    def __init__(self):
        super().__init__()
        self.heading = []
        self.in_heading = False

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if tag == 'h1' and not self.skip:
            self.in_heading = True

    def handle_endtag(self, tag):
        if tag == 'h1':
            self.in_heading = False
        super().handle_endtag(tag)

    def handle_data(self, data):
        if self.in_heading and not self.skip:
            self.heading.append(data)
        super().handle_data(data)


def listing_state(body, title):
    parser = ListingText()
    parser.feed(body)
    parser.close()
    visible = ' '.join(' '.join(parser.parts).split())
    removed = (r'\b(?:han retirado esta (?:vacante|oferta)|esta (?:vacante|oferta(?: de empleo)?) '
               r'(?:ya no est[aá] disponible|ha (?:caducado|sido retirada))|'
               r'this (?:job|position|vacancy|job posting) (?:is no longer available|has (?:expired|been removed)))\b')
    if match(removed, visible):
        return 'closed'
    # Match the role in the heading, not a recommendation elsewhere on the page.
    heading = ' '.join(parser.heading)
    def words(value):
        return ' '.join(re.findall(r'\w+', plain(value).casefold()))
    if heading and words(title) and words(title) == words(heading):
        return TITLE_MATCH
    return 'title not confirmed'


def check_listing(checker, url, title):
    host = listing_host(url)
    key = (url, title)
    if key in checker.cache:
        return checker.cache[key]
    if not host or host in checker.blocked_hosts or checker.requests >= checker.limit:
        return 'unverified'
    checker.requests += 1
    state = 'unverified'
    try:
        request = Request(url, headers={'User-Agent':'PersonalJobRadar/1.0','Accept':'text/html'})
        with checker.opener.open(request, timeout=6) as response:
            if response.status == 200 and response.geturl() == url:
                state = listing_state(response.read(512*1024).decode('utf-8','replace'), title)
    except HTTPError as error:
        with error:
            if error.code in (404,410):
                state = 'closed'
            elif error.code in (401,403,429):
                checker.blocked_hosts.add(host)
    except (OSError,ValueError,HTTPException,AssertionError):
        pass
    checker.cache[key] = state
    return state


def indexed_availability(row, checker):
    url = row.get('url') or ''
    host = listing_host(url)
    if host in ('www.jobleads.com','jobleads.com') and urlparse(url).path.rstrip('/').split('--')[-1].lower() in REMOVED_JOBLEADS:
        state = 'reported unavailable'
    elif checker:
        state = check_listing(checker,url,row.get('title',''))
    else:
        state = row.get('link_status') or 'unverified'
    row['link_status'] = state
    if state in ('closed','reported unavailable'):
        return ('Vacancy unavailable','The original listing was removed or closed',state,False)
    if state != TITLE_MATCH:
        return ('Availability verification','Verify the original listing and job title before applying',state,True)
    return None

def infrastructure_exclusion(title,description):
    """Reject explicit hardware/infrastructure roles, not incidental technology mentions."""
    t=plain(title); desc=plain(description)
    direct=r'\b(?:hardware (?:support|technician|repair technician)|(?:desktop|field service|network|infrastructure) (?:support )?technician|(?:network|systems?|infrastructure) administrator|t[eé]cnic[oa]s?\s+(?:de\s+)?(?:hardware|redes|microinform[aá]tica|infraestructura)|soporte\s+(?:de\s+)?(?:hardware|microinform[aá]tica|infraestructura)|administrador(?:a)? de (?:sistemas|redes))\b'
    if match(direct,t):
        return ('Hardware / infrastructure mismatch','Role is explicitly focused on physical IT equipment or infrastructure administration rather than software/product support',t)
    support=r'\b(?:support|help\s?desk|service\s?desk|soporte|t[eé]cnic[oa]s? (?:inform[aá]tic[oa]|de sistemas)|it technician)\b'
    software_focus=r'\b(?:application support|software support|product support|soporte (?:de |a |para )?(?:software|plataforma|producto)|saas support|api support|soporte (?:t[eé]cnico )?(?:de |a |para )?(?:aplicaciones|software|producto|saas|api))\b'
    if not match(support,t) or match(software_focus,t):return None
    hardware=r'\b(?:hardware|equipos inform[aá]ticos|ordenadores|impresoras|perif[eé]ricos|workstations?|desktops?|laptops?|printers?|physical equipment|pc repair|microinform[aá]tica)\b'
    server=r'\b(?:servidores|servers?|windows server)\b'
    network=r'\b(?:redes|networks?|networking|routers?|switches|cableado)\b'
    av=r'\b(?:videoconferencia|video conferencing|audiovisual equipment)\b'
    qualification=r'\b(?:asir|administraci[oó]n de sistemas inform[aá]ticos en red)\b'
    physical_task=r'\b(?:reparaci[oó]n|reparar|sustituci[oó]n|sustituir|montaje|montar|cableado|repair(?:ing)?|replace(?:ment|ing)?|rack(?:ing)?|physical installation)\b'
    maintenance=r'\b(?:instalaci[oó]n|instalar|mantenimiento|installation|install(?:ing)?|maintain(?:ing)?|maintenance|administraci[oó]n|administration|administer(?:ing)?)\b'
    hits=[m.group(0) for pattern in (hardware,server,network,av) if (m:=re.search(pattern,desc,re.I))]
    # A physical task must refer to equipment, not software repair or installation.
    repair=re.search(rf'(?:{physical_task}.{{0,45}}{hardware}|{hardware}.{{0,45}}{physical_task})',desc,re.I)
    infra_task=re.search(rf'(?:{maintenance}.{{0,45}}(?:{hardware}|{server}|{network})|(?:{hardware}|{server}|{network}).{{0,45}}{maintenance})',desc,re.I)
    # A generic qualification, a lone hardware keyword or a lone tool is insufficient.
    asir=re.search(qualification,desc,re.I)
    if repair or (asir and len(hits)>=2 and match(rf'{hardware}|{server}|{network}',desc)) or (infra_task and len(hits)>=3):
        evidence='; '.join(dict.fromkeys(([asir.group(0)] if asir else [])+hits+([repair.group(0)] if repair else [infra_task.group(0)] if infra_task else [])))
        return ('Hardware / infrastructure mismatch','Support duties or qualifications indicate physical IT equipment, networks or server infrastructure rather than the target software/product support track',evidence)
    return None

def spanish_support_screen(title, description):
    """Use distinct duty groups, not repeated mentions of a single keyword."""
    t, desc = plain(title), plain(description)
    if not match(r'\b(?:atenci[oó]n al cliente|servicio al cliente|teleoperador(?:a)?|gestor(?:a)? de clientes|soporte al cliente)\b', t):
        return None
    if match(r'\b(?:soporte (?:t[eé]cnico|inform[aá]tico|de aplicaciones)|help\s?desk|service desk|software support|product support|soporte (?:de |a |para )?(?:software|plataforma|producto)|saas)\b', t+' '+desc):
        return None
    admin = match(r'\b(?:administrativ[oa]s?|back[ -]?office|gesti[oó]n contractual)\b', t)
    contracts = re.search(r'\b(?:(?:gesti[oó]n|tramitaci[oó]n|formalizaci[oó]n|gestionar|tramitar)(?: de)? (?:los )?contratos?|cambios? de titularidad|altas y bajas de suministros?)\b', desc, re.I)
    payments = re.search(r'\b(?:(?:gesti[oó]n|tramitaci[oó]n) de (?:cobros|impagos)|recobro de deudas|seguimiento de facturaci[oó]n|acuerdos? de pago|emisi[oó]n de facturas)\b', desc, re.I)
    records = re.search(r'\b(?:(?:archivo|gesti[oó]n|organizaci[oó]n) de (?:documentaci[oó]n|expedientes)|gesti[oó]n documental|informes administrativos|tramitaci[oó]n de expedientes)\b', desc, re.I)
    evidence = '; '.join(m.group() for m in (contracts, payments, records) if m)
    if contracts and payments and (admin or records):
        return ('Industry mismatch', 'Contract processing and billing combined with administrative duties', evidence, False)
    public = re.search(r'\b(?:cara al p[uú]blico|a pie de calle|en stands?)\b', desc, re.I)
    promo = re.search(r'\b(?:promoci[oó]n de productos|promocionar productos|captaci[oó]n de clientes|venta directa)\b', desc, re.I)
    if public and promo:
        return ('Role verification', 'Check whether the main duty is promotion or customer support', public.group()+'; '+promo.group(), True)
    if (admin and (evidence or match(r'\bcontrataci[oó]n\b', t))) or (contracts and (payments or records)):
        return ('Role verification', 'Check whether the main duty is administration or customer support', evidence or t, True)
    return None

LANGUAGE_NAMES = r'german|deutsch|alem[aá]n|french|fran[cç]ais|franc[eé]s|dutch|nederlands|neerland[eé]s|polish|polski|polaco|swedish|norwegian|danish|finnish|czech|greek|turkish|arabic|russian|japanese|korean|mandarin|chinese'
PAIR_LANGUAGE = rf'(?:{LANGUAGE_NAMES}|italian|italiano|english|ingl[eé]s|spanish|espa[nñ]ol|portuguese|portugu[eê]s)'
LANGUAGE_PAIR = re.compile(
    rf'\b(?:fluent in|fluency in|proficient in|proficiency in|bilingual in|fluidez en|dominio de|biling[uü]e en) '
    rf'(?:both )?({PAIR_LANGUAGE})\s*(?:and|&|y|e)\s*({PAIR_LANGUAGE})\b', re.I)
DEV_EXPERIENCE = re.compile(
    r'\b(?P<minimum>at least |minimum (?:of )?|m[ií]nimo (?:de )?)?'
    r'(?<![\d.–-])(?:[3-9]|[1-9]\d+)(?P<plus>\+)? (?:years?|a[nñ]os) '
    r'(?:(?:of|de) )?(?:(?:professional|commercial) )?'
    r'(?:(?:experience (?:in|with)|experiencia (?:profesional )?en) )?'
    r'(?:software development|java development|desarrollo de software|desarrollo java)\b', re.I)
OPTIONAL = re.compile(
    r'\b(?:preferred|preferably|optional|a plus|an advantage|nice[- ]to[- ]have|desirable|bonus|'
    r'not (?:required|mandatory|necessary|essential|a requirement)|no need|do not require|not have to|need not|not fluent|'
    r'valorable|opcional|deseable|no (?:es )?(?:obligatorio|imprescindible)|no se requiere)\b', re.I)


def specialist_exclusion(title, description):
    """Check explicit prerequisites before scoring, including on saved snapshots."""
    developer = match(r'\b(?:developer|desarrollador(?:a)?|software engineer|programador(?:a)?)\b', title)
    for clause in re.split(r'(?<!\d)\.|\.(?!\d)|[;!?\n•]', title+'\n'+description):
        if OPTIONAL.search(clause):
            continue
        for pair in LANGUAGE_PAIR.finditer(clause):
            if match(r'\b(?:or|o|either|cualquiera)\b', clause):
                continue
            if match(rf'\b(?:{LANGUAGE_NAMES}|italian|italiano)\b', pair.group()):
                return ('Language requirement', 'Joint fluency requires a language outside the confirmed profile', pair.group())
        if developer and not match(r'\b(?:up to|less than|hasta|menos de)\b', clause):
            years = DEV_EXPERIENCE.search(clause)
            if years and (years['minimum'] or years['plus'] or match(r'\b(?:required|mandatory|must have|imprescindible)\b', clause)):
                return ('Experience requirement', 'Developer role requires at least three years of specialized experience', years.group())
    return None


def quality_exclusion(title,description):
    """Exclude explicit unsupported-language and non-target support roles."""
    t=plain(title); desc=plain(description)
    specialist=specialist_exclusion(t,desc)
    if specialist:return specialist
    gal=r'(?:gallego|galego|galician)'
    title_lang=rf'\b(?:(?:con|idioma|nivel|dominio de|en|with|fluent in)\s+{gal}|{gal}[- ]speaking|{gal}\s+(?:native|speaker|required|obligatorio|imprescindible))\b'
    mandatory=rf'\b(?:nivel\s+(?:alto|avanzado|nativo|fluido|[bc][12])\s+de\s+{gal}|(?:dominio|fluidez|conocimiento)\s+(?:alto\s+|avanzado\s+)?(?:de|en)\s+{gal}|(?:se exige|se requiere|requisito imprescindible|imprescindible|obligatorio|required|mandatory|fluent in|native in|proficiency in)\s+(?:el\s+)?{gal}|{gal}\s+(?:es\s+)?(?:imprescindible|obligatorio|required|mandatory|fluent|native))\b'
    optional=r'\b(?:valorable|deseable|opcional|no imprescindible|no obligatorio|no se requiere|preferred|desirable|optional|not required|a plus|nice to have)\b'
    if match(title_lang,t) and not match(optional,t):return ('Language requirement','Galician is explicitly requested and is not among the candidate’s confirmed languages',t)
    for m in re.finditer(mandatory,desc,re.I):
        context=desc[max(0,m.start()-45):m.end()+45]
        if not match(optional,context):return ('Language requirement','Galician is explicitly required and is not among the candidate’s confirmed languages',m.group(0))
    customer=match(r'\b(?:customer (?:support|service|care)|atenci[oó]n al cliente|servicio al cliente|teleoperador(?:a)?|gestor(?:a)? de clientes)\b',t)
    tech=match(r'\b(?:technical support|it support|soporte t[eé]cnico|soporte inform[aá]tico|help\s?desk|service desk|software|saas|application support|product support|plataforma tecnol[oó]gica)\b',t)
    logistics=match(r'\b(?:sector log[ií]stic[oa]|logistics (?:sector|customer service|customer support)|(?:customer (?:service|support)|atenci[oó]n al cliente)\s*[-|:/]?\s*(?:in |en )?(?:logistics|log[ií]stica|transporte|paqueter[ií]a|shipping)|paqueter[ií]a|gesti[oó]n de env[ií]os|parcel delivery)\b',t)
    if customer and logistics and not tech:return ('Industry mismatch','Operational logistics, parcel delivery or shipment support is outside the selected career focus',t)
    # Hospitality is not itself a mismatch: distinguish property operations from software/product support.
    hospitality=r'\b(?:hoteles?|hotelero[sas]*|hotels?|hospitality|alojamientos? tur[ií]sticos?|apartamentos? tur[ií]sticos?|resorts?|hostales?)\b'
    property_ops=r'\b(?:mantenimiento|maintenance|operaciones|operations|funcionamiento diario|day.to.day operations|recepci[oó]n|front desk|housekeeping|limpieza|check[ -]?in|check[ -]?out|atenci[oó]n a hu[eé]spedes|guest services?)\b'
    software_support=r'\b(?:soporte (?:t[eé]cnico )?(?:de |a |para )?(?:software|aplicaciones|producto|plataforma|saas)|(?:software|application|product|saas|technical|it) support|help\s?desk|service desk)\b'
    explicit_property_title=match(r'\b(?:recepcionista (?:de |en )?hotel|hotel receptionist|hotel front desk|hotel maintenance|hotel operations|mantenimiento hotelero|guest services agent)\b',t)
    operational_title=match(property_ops,t)
    if not match(software_support,t) and (explicit_property_title or (operational_title and match(hospitality,t+' '+desc) and (customer or match(hospitality,t) or match(property_ops,desc)))):
        return ('Industry mismatch','Hotel or tourist accommodation operations, property maintenance or on-site guest services are outside the selected career focus',t)
    # Administrative customer-facing roles are not necessarily software/customer support.
    admin_title=r'\b(?:administrativ[oa]s?|administrative (?:assistant|clerk|officer)|administration assistant|gesti[oó]n contractual|contract administration)\b'
    utility_work=r'\b(?:acometidas?|water connections?|utility connections?|suministros? de agua|abastecimiento de agua|water supply|conexiones? de suministro)\b'
    contract_work=r'\b(?:cambios? de titularidad|gesti[oó]n (?:y tramitaci[oó]n )?de contratos|gesti[oó]n contractual|contract administration|contract processing|altas,? bajas,? modificaciones)\b'
    billing_work=r'\b(?:gesti[oó]n de cobros|seguimiento de facturaci[oó]n|acuerdos? de pago|payment agreements|debt collection)\b'
    product_context=r'\b(?:saas|software|application support|product support|soporte (?:t[eé]cnico )?(?:de |a |para )?(?:software|aplicaciones|producto|plataforma))\b'
    admin=match(admin_title,t)
    if admin and not tech and not match(product_context,t+' '+desc):
        if match(utility_work,desc) and (match(contract_work,desc) or match(billing_work,desc)):
            return ('Industry mismatch','Administrative customer service focused on utility connections, contracts or billing rather than target support roles',t+'; '+(re.search(utility_work,desc,re.I).group(0)))
        if match(hospitality,t+' '+desc) and (match(property_ops,t+' '+desc) or match(r'\b(?:reservas? de habitaciones|hotel reservations?|guest bookings?|gesti[oó]n de alojamientos?|contrataci[oó]n de alojamiento)\b',desc)):
            return ('Industry mismatch','Administrative hotel or accommodation operations rather than target support roles',t)
    return infrastructure_exclusion(t,desc)

def google_job_links(result):
    """Keep legitimate HTTPS application links, preferring recognized portals."""
    links=[]
    seen=set()
    for opt in result.get('apply_options') or []:
        u=opt.get('link') or ''
        try:p=urlparse(u)
        except ValueError:continue
        if p.scheme!='https' or not p.hostname or p.username or p.password or u in seen:continue
        if is_jooble(u) and jooble_url_state(u) in ('closed','not a vacancy link'):continue
        seen.add(u)
        links.append({'name':job_portal(u) or p.hostname,'url':u,'portal':bool(job_portal(u))})
    links.sort(key=lambda x:(bool(checked_provider(x['url'])),not x['portal']))
    return links

def indexed_date(value, now):
    value=plain(value).lower()
    m=re.fullmatch(r'(\d+)\+?\s*(hour|day|week|month)s?\s+ago',value,re.I)
    if not m:
        es=re.fullmatch(r'hace\s+(\d+|un|una)\+?\s*(hora|d[ií]a|semana|mes)(?:s|es)?',value,re.I)
        if es:
            n=int(es[1]) if es[1].isdigit() else 1
            unit={'hora':'hour','día':'day','dia':'day','semana':'week','mes':'month'}[es[2].lower()]
        elif value in ('today','hoy'):return now.isoformat()
        elif value in ('yesterday','ayer'):return (now-dt.timedelta(days=1)).isoformat()
        else:return None
    else:n=int(m[1]); unit=m[2].lower()
    return (now-dt.timedelta(hours=n if unit=='hour' else n*24*{'day':1,'week':7,'month':30}[unit])).isoformat()
def provider_error(message,key):
    # Provider errors can contain request URLs or credentials; never log those.
    msg=str(message or 'Unknown provider error').replace(key,'[redacted]') if key else str(message)
    msg=re.sub(r'https?://\S+','[url removed]',msg)
    msg=re.sub(r'(?i)(api[_ -]?key\s*[:=]\s*)\S+',r'\1[redacted]',msg)
    return plain(msg)[:350]
def indexed_jobs(failed=None):
    key=os.environ.get('SERPAPI_KEY','').strip()
    if not key: return
    now=dt.datetime.now(UTC)
    completed=0
    queries=search_queries(now.date())
    pending = failed if failed is not None else []
    pending.extend(query for query,_ in queries)
    retry_available = True
    for query,location in queries:
        print(f'Google Jobs query: {query!r}',flush=True)
        try:
            endpoint='https://serpapi.com/search.json?'+urlencode({'engine':'google_jobs','q':query,'gl':'es','hl':'es','google_domain':'google.es','location':location,'api_key':key})
            try:
                response=fetch(endpoint)
            except (TimeoutError,URLError) as exc:
                if not retry_available or not isinstance(getattr(exc,'reason',exc),TimeoutError):
                    raise
                retry_available=False
                print(f'Retrying timed out Google Jobs query: {query!r}',flush=True)
                response=fetch(endpoint)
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
            if response.get('search_information',{}).get('jobs_results_state')=='Fully empty' or "hasn't returned any results" in detail:
                pending.remove(query)
                completed+=1
                print(f'Google Jobs query {query!r}: 0 results (valid empty response)',flush=True)
                continue
            print(f'Google Jobs provider error for {query!r}: {detail}',file=sys.stderr)
            if match(r'\b(invalid api key|unauthorized|quota|out of searches|run out of searches|monthly limit|account.*disabled)\b',detail): break
            continue
        pending.remove(query)
        completed+=1
        print(f'Google Jobs query {query!r}: {len(response.get("jobs_results",[]))} indexed results',flush=True)
        for r in response.get('jobs_results',[]):
            ext=r.get('detected_extensions') or {}
            options=google_job_links(r)
            if not options:
                print(f'Google Jobs: no usable application URL for {plain(r.get("title"))!r}',flush=True)
                continue
            loc=plain(r.get('location'))
            remote=ext.get('work_from_home') is True or match(r'\b(remote|teletrabajo|work from home|remot[oa])\b',loc+' '+plain(r.get('title')))
            # Never infer Spain eligibility from the query itself.
            yield dict(title=r.get('title'),company=r.get('company_name'),location=loc,remote=remote,url=options[0]['url'],date=indexed_date(ext.get('posted_at'),now),description=r.get('description'),salary=ext.get('salary',''),source=options[0]['name']+' via Google Jobs',portal_links=[{'name':x['name'],'url':x['url']} for x in options if x['portal']],application_links=[{'name':x['name'],'url':x['url']} for x in options if not is_jooble(x['url'])],indexed=True,workplace_type='Remote' if ext.get('work_from_home') is True else None)
    if not completed: raise RuntimeError('No Google Jobs requests succeeded')
    print(f'Google Jobs queries completed: {completed}/{len(queries)}')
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
    """Distinguish professional QA experience from transferable experience."""
    desc=plain(description)
    number=r'\d+(?:[.,]\d+)?|zero|one|two|three|four|five|six|seven|eight|nine|ten|un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez'
    unit=r'years?|yrs?\.?|months?|mos?\.?|a[nñ]os?|mes(?:es)?'
    duration=rf'(?<![\w.,])(?P<lower>{number})\s*(?:\+|[-–—]\s*(?:{number})|\s+(?:to|a)\s+(?:{number}))?\s*[- ]?\s*(?P<unit>{unit})\b'
    qa=r'(?:qa(?: engineer| analyst| tester| specialist)?|quality assurance|(?:software |manual |functional |game |api |automated |regression |automation )?testing|test automation|(?:software |game |manual )?tester|test engineer|test analyst|pruebas(?: de software)?|aseguramiento de (?:la )?calidad)\b'
    other=r'(?:customer (?:support|service)|technical support|it support|help desk|service desk|sales|information technology|it|tech(?:nology)?|software development|customer-facing|atenci[oó]n al cliente|soporte(?: t[eé]cnico)?|inform[aá]tica|tecnolog[ií]a|ventas)\b'
    qualifier=r'(?:(?:professional|commercial|hands-on|practical|relevant|prior|previous|work|laboral|profesional|comercial)\s+)*'
    exp=rf'{qualifier}(?:experience|experiencia)\b'
    optional=r'\b(?:preferred|desirable|nice to have|a plus|an advantage|not required|not essential|optional|deseable|valorable|no imprescindible|no obligatorio|no se requiere)\b'
    words=dict(zip('zero one two three four five six seven eight nine ten'.split(),range(11)))
    words.update({'un':1,'uno':1,'una':1,'dos':2,'tres':3,'cuatro':4,'cinco':5,'seis':6,'siete':7,'ocho':8,'nueve':9,'diez':10})
    signals=[]
    transferable=False
    for m in re.finditer(duration,desc,re.I):
        left=re.split(r'[;!?•]|\.(?!\d)',desc[max(0,m.start()-110):m.start()])[-1]
        right=re.split(r'[;!?•]|\.(?!\d)',desc[m.end():m.end()+130])[0]
        right=re.split(r',\s*(?=(?:at least|minimum|at most|more than|over|m[ií]nimo|al menos|\d)\b)|\s+(?:and|y)\s+(?=(?:at least|minimum|m[ií]nimo|\d)\b)',right,1,flags=re.I)[0]
        context=left+m.group(0)+right
        after=r'^\s*(?:(?:of|de)\s+)?'
        role=r'(?:(?:a|an|un|una)\s+)?'
        link=r'(?:(?:in|as|with|en|de|como)\s+)?'
        tail=r'\s*(?:(?:of|de|minimum|at least|m[ií]nimo|al menos|more than|over|m[aá]s de)\s*|:\s*)*$'
        qa_after=match(rf'{after}{qualifier}(?:{qa}(?:\s+{exp})?|{exp}\s+{qualifier}{link}{role}{qa}|(?:as|como)\s+{role}{qa})',right)
        qa_before=match(rf'{qa}\s+{exp}{tail}|{exp}\s+{qualifier}{link}{role}{qa}{tail}',left)
        other_after=match(rf'{after}(?:{exp}\s+{qualifier}{link})?{role}{other}',right)
        other_before=match(rf'{other}\s+{exp}{tail}|{exp}\s+{qualifier}{link}{role}{other}{tail}',left)
        alternative=match(rf'{after}{qualifier}{qa}\s+(?:or|o)\s+{other}|{after}{exp}\s+{link}{qa}\s+(?:or|o)\s+{other}',right)
        if other_after or other_before or alternative:
            transferable=True
            continue
        token=m.group('lower').lower()
        n=words[token] if token in words else float(token.replace(',','.'))
        months=n if match(r'^(?:mo|mes)',m.group('unit')) else n*12
        if match(r'(?:more than|over|m[aá]s de|superior a)\s*$',left):months+=0.01
        if not (qa_after or qa_before):
            if months>0 and (match(rf'{after}{exp}',right) or match(rf'{exp}{tail}',left)):
                if match(r'\b(?:overall|total|general|professional|work|any field|any industry|laboral|profesional|cualquier sector)\b',left[-45:]+' '+right[:75]):
                    transferable=True
                else:signals.append('Experience domain unclear: '+plain(context)[:180])
            continue
        evidence=plain(context)[:220]
        if months>12 and not match(optional,context):return 'reject',evidence
        if months>0:signals.append(evidence)
    explicit_entry=match(r'\b(?:no (?:prior |previous |professional |commercial |work |qa |testing )*experience (?:is )?(?:required|necessary|needed)|no experience|without (?:prior |previous |professional |commercial )*experience|zero experience|0\s*(?:[-–]\s*\d+\s*)?(?:years?|months?)\s+(?:of\s+)?experience|fresh graduates (?:are )?welcome|graduates with no experience|sin experiencia|no se requiere experiencia|no es necesaria experiencia|no hace falta experiencia|experiencia no (?:requerida|necesaria|imprescindible)|se aceptan candidatos sin experiencia)\b',desc)
    optional_qa=match(rf'{qa}\s+(?:experience|experiencia)\s+(?:is\s+)?(?:a plus|preferred|desirable|optional|not required|not essential)|(?:experience|experiencia)\s+(?:in|en|de)\s+{qa}\s+(?:is\s+)?(?:a plus|preferred|desirable|optional|not required|deseable|valorable)',desc)
    transferable=transferable or match(rf'\b(?:experience|experiencia)\s+(?:in|with|en|de)\s+{other}|\b(?:experience|experiencia)\s+(?:with|in|en|con)\s+(?:bug reporting|bug reproduction|defect reporting|jira)\b',desc)
    if signals:return 'review',signals[0]
    if explicit_entry or optional_qa or transferable:return 'entry','Entry-level or transferable experience accepted'
    return 'review','No explicit confirmation that applicants without prior QA experience are accepted'

def contract_signal(title,description):
    """Distinguish contractor engagement from supporting B2B customers."""
    text=title+' '+description
    pattern=r'\b(?:independent contractor|freelance(?:r)?|self[- ]employed|contractor agreement|contractor role|contractor position|contractor basis|hire (?:as|via) (?:an? )?contractor|work as (?:an? )?contractor|b2b (?:contract|agreement|engagement|cooperation)|(?:contract|agreement|engagement) (?:on (?:a )?|via )?b2b|contrato (?:mercantil|b2b|de prestaci[oó]n de servicios)|(?:como|en r[eé]gimen de) aut[oó]nom[oa]|prestaci[oó]n de servicios como aut[oó]nom[oa]|1099 contractor)\b'
    for m in re.finditer(pattern,text,re.I):
        before=text[max(0,m.start()-45):m.start()]
        after=text[m.end():m.end()+40]
        if match(r'\b(?:no|not|cannot hire|do not hire|not accepting|no se aceptan|no contratamos)\s*(?:as\s+)?$',before) or match(r'^\s+(?:not accepted|not permitted|not supported|not eligible)',after):continue
        if match(r'^\s+(?:customers|clients|users|community|platform|marketplace)',after):continue
        return m.group(0)
    return ''

def workplace_format(j):
    """Display-only work arrangement. A city or remote=False is not proof of office work."""
    raw=plain(j.get('workplace_type')).lower().replace('_',' ').replace('-',' ')
    structured={'remote':'Remote','hybrid':'Hybrid','on site':'On-site','onsite':'On-site','office':'On-site','in office':'On-site'}
    if raw in structured:return structured[raw], 'Provider workplace type: '+raw
    titleloc=plain(j.get('title'))+' '+plain(j.get('location'))
    desc=plain(j.get('description'))
    hybrid=r'\b(?:hybrid|h[ií]brid[oa]|[12-4]\s+(?:days?|d[ií]as)\s+(?:per week\s+|a la semana\s+)?(?:in the office|in office|on[- ]site|en (?:la )?oficina))\b'
    onsite=r'\b(?:on[- ]?site|office[- ]based|in[- ]office|presencial|in[- ]person)\b'
    remote=r'\b(?:remote|remot[oa]|teletrabajo|work from home|work from anywhere|fully distributed)\b'
    negative=r'\b(?:not remote|no remote(?: work)?|remote work (?:is )?not (?:available|allowed)|no teletrabajo|sin teletrabajo|no se permite teletrabajo)\b'
    def detect(text, broad=False):
        if match(hybrid,text):return 'Hybrid'
        text=re.sub(negative,'',text,flags=re.I)
        # In descriptions use explicit work-arrangement phrases, not remote troubleshooting.
        rp=remote if broad else r'\b(?:fully remote|100\s*%\s*(?:remote|teletrabajo|en remoto)|remote[- ]first|remote (?:role|position|job|work|working)|work (?:fully )?remotely|work from (?:home|anywhere)|modalidad remota|trabajo remoto|trabajo en remoto|teletrabajo (?:total|100\s*%))\b'
        op=onsite if broad else r'\b(?:fully on[- ]?site|100\s*%\s*presencial|on[- ]?site (?:role|position|job|work|working)|office[- ]based|modalidad presencial|trabajo presencial|in[- ]office (?:role|position|work)|(?:required|expected) to work (?:on[- ]?site|in the office))\b'
        r,o=match(rp,text),match(op,text)
        if r and o:return 'Not specified'
        return 'Remote' if r else 'On-site' if o else ''
    result=detect(titleloc,True)
    if result:return result,'Title or location explicitly describes work arrangement'
    result=detect(desc)
    if result:return result,'Description mentions work arrangement'
    if j.get('remote') is True and not match(negative,desc):return 'Remote','Provider remote flag'
    return 'Not specified','No explicit workplace information'

def relocation_info(location, workplace, geo=''):
    """Relocation preference relative to Asturias, not a new eligibility filter."""
    local=match(r'\b(?:oviedo|asturias|gij[oó]n|av[ií]l[eé]s)\b',location)
    spanish_city=match(r'\b(?:madrid|barcelona|valencia|m[aá]laga|sevilla|alicante|bilbao|zaragoza|granada|santander|vigo|galicia)\b',location)
    spain=spanish_city or match(r'\b(?:spain|españa)\b',location)
    foreign=match(r'\b(?:portugal|lisbon|porto|ireland|dublin|malta|greece|athens|netherlands|amsterdam|germany|berlin|france|paris|poland|warsaw|czechia|prague|italy|milan|romania|bucharest|bulgaria|sofia|croatia|belgium|brussels|austria|vienna|denmark|sweden|finland|luxembourg|cyprus|estonia|latvia|lithuania|hungary|budapest|slovakia|slovenia|united kingdom|london|united states|canada|australia)\b',location)
    if local:return 'not_required','Spain'
    if workplace in ('Hybrid','On-site'):
        if spanish_city:return 'required','Spain'
        if spain:return 'possible','Spain'
        if foreign:return 'required','EU' if geo=='EU – relocation' or not match(r'\b(?:united kingdom|london|united states|canada|australia)\b',location) else 'Other'
    if geo=='Remote – Spain/EU':return 'not_required','Spain'
    if workplace=='Remote' and spain:return 'not_required','Spain'
    if geo=='Spain – relocation':return ('possible' if workplace=='Not specified' or not spanish_city else 'required'),'Spain'
    if geo=='EU – relocation':return ('possible' if workplace=='Not specified' else 'required'),'EU'
    if spain:return 'possible','Spain'
    if foreign:return 'possible','EU' if not match(r'\b(?:united kingdom|london|united states|canada|australia)\b',location) else 'Other'
    return 'unknown','Unknown'

def classify(j,now,rejected=None,feed=None):
    t=plain(j['title']); desc=plain(j['description']); loc=plain(j['location']); url=j.get('url') or ''
    workplace,workplace_evidence=workplace_format(j)
    relocation,relocation_region=relocation_info(loc,workplace)
    b2b_signal=contract_signal(t,desc)
    work_model='B2B / contractor' if b2b_signal else 'Not specified'
    def reject(code,reason,evidence='',review=False):
        if rejected is not None:
            d=date(j.get('date'))
            rejected.append(dict(title=t or '(Untitled)',company=plain(j.get('company')),location=loc or 'Not specified',source=feed or j.get('source','Unknown'),url=url if urlparse(url).scheme=='https' else '',date=d.isoformat() if d else None,code=code,reason=reason,evidence=plain(evidence)[:180],review=review,work_model=work_model,contract_evidence=b2b_signal,workplace=workplace,workplace_evidence=workplace_evidence,relocation=relocation,relocation_region=relocation_region,application_links=j.get('application_links',[]),portal_links=j.get('portal_links',[]),**description_fields(j)))
        return None
    if urlparse(url).scheme!='https' or not j.get('company') or not t: return reject('Incomplete listing','Missing title, company or valid HTTPS link')
    quality=quality_exclusion(t,desc)
    if quality:return reject(*quality)
    duties=spanish_support_screen(t,desc)
    if duties and not duties[3]:return reject(*duties)
    if jooble_url_state(url) in ('closed','not a vacancy link'):return reject('Vacancy unavailable','Jooble link is closed or is not a specific vacancy',url)
    if match(r'\b(senior|sr\.?|lead|principal|staff|manager|director|head of|l[34]|level[ -]?(?:3|iii|4|iv)|tier[ -]?(?:3|iii|4|iv)|support (?:engineer|specialist) (?:iii|iv)|supervisor|team lead|head|qa automation|sdet|automation tester|automation engineer|test automation)\b',t) or match(r'\b(senior|lead|director|executive)\b',plain(j.get('level'))): return reject('Seniority / specialization','Title or level indicates senior, leadership, advanced support or automation role',t+' '+plain(j.get('level')))
    if match(r'\b(qa|quality assurance|software test\w*|game test\w*|localization test\w*|localisation test\w*|test analyst|manual test\w*|tester|pruebas de software)\b',t): cat,base='QA',68
    elif match(r'\b(customer support|customer service|customer care|customer experience (?:agent|specialist|representative)|client support|client service|player support|customer success (?:associate|specialist|representative)|atenci[oó]n al cliente|servicio al cliente|servicio de atenci[oó]n|soporte al cliente|teleoperador(?:a|es|as)?|agente de atenci[oó]n|operador(?:a)? de atenci[oó]n|gestor(?:a)? de clientes|asesor(?:a)? de atenci[oó]n|customer service advisor|customer advisor)\b',t):
        cat,base='Support',82
    elif match(r'\b(technical support|it support|help\s?desk|service\s?desk|game master|game support|product support|application support|support engineer|support specialist|support agent|soporte|t[eé]cnico inform[aá]tico|t[eé]cnico de sistemas|support analyst|support technician|it technician)\b',t): cat,base='Support',74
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
    if cat=='Support' and match(r'\b(?:televenta|venta telef[oó]nica|captaci[oó]n comercial|cold calling|outbound sales|sales development representative)\b',t):
        return reject('Career track','Title indicates outbound sales rather than customer or technical support',t)
    qa_review=''
    if cat=='QA':
        qa_decision,qa_evidence=qa_experience(desc)
        if qa_decision=='reject':
            return reject('QA experience requirement','Required professional QA/testing experience exceeds one year',qa_evidence)
        if qa_decision=='review':qa_review=qa_evidence
    local=match(r'\b(oviedo|asturias|gij[oó]n|av[ií]l[eé]s)\b',loc)
    spain=match(r'\b(spain|españa|madrid|barcelona|valencia|m[aá]laga|sevilla|alicante|bilbao|zaragoza|granada|santander|vigo|galicia)\b',loc)
    broad=match(r'\b(europe|european union|eu|emea|worldwide|anywhere|global|european economic area|eea|western europe)\b',loc)
    eu=match(r'\b(portugal|lisbon|porto|ireland|dublin|malta|greece|athens|netherlands|amsterdam|germany|berlin|france|paris|poland|warsaw|czechia|prague|italy|milan|romania|bucharest|bulgaria|sofia|croatia|belgium|brussels|austria|vienna|denmark|sweden|finland|luxembourg|cyprus|estonia|latvia|lithuania|hungary|budapest|slovakia|slovenia)\b',loc)
    remote=bool(j.get('remote')) or match(r'\b(?:fully remote|100% remote|work from anywhere|100% teletrabajo|totalmente en remoto)\b',t+' '+loc+' '+desc)
    restricted=match(r'\b(uk only|us only|usa only|germany only|france only|poland only|portugal only|united states only|must be based in (the )?(uk|united kingdom|united states|germany|france|poland|portugal))\b',loc+' '+desc)
    # Geography from the actual posting, never from a search query.
    explicit_spain=match(r'\b(?:based in|located in|reside in|residing in|work from|hiring in|candidates (?:from|in)|eligible (?:countries|locations)[: ]+|desde|residentes en)\s+(?:spain|españa)\b',desc)
    international=match(r'\b(?:work from anywhere(?: in the world)?|worldwide remote|remote worldwide|remote globally|globally remote|any country|remote across (?:the )?eu|remote anywhere in europe|worldwide applicants|desde cualquier pa[ií]s)\b',t+' '+loc+' '+desc)
    foreign_only=match(r'\b(?:only (?:in|from|within)|based (?:only )?in|reside in|located in)\s+(?:the )?(?:united states|usa|us|canada|uk|united kingdom|india|australia|germany|france|poland|portugal)\b',desc)
    b2b_remote=bool(b2b_signal and remote and not restricted and not foreign_only and (local or spain or explicit_spain or broad or international))
    if b2b_remote: geo='Remote – Spain/EU'
    elif remote and (local or spain or broad) and not restricted: geo='Remote – Spain/EU'
    elif local: geo='Asturias'
    elif spain and not restricted: geo='Spain – relocation'
    elif eu and (remote or match(r'\b(spanish|español|portuguese|português|relocation)\b',t+' '+desc)): geo='EU – relocation'
    elif b2b_signal and remote and not restricted and not foreign_only and not match(r'\b(?:us|usa|united states|canada|uk|united kingdom|india|australia|latin america|asia|africa)\b',loc):return reject('B2B eligibility','Contractor engagement detected; verify whether working from Spain is allowed',loc+'; '+b2b_signal,review=True)
    else:return reject('Location / eligibility','Location or work arrangement does not satisfy configured Spain/EU rules',loc+'; remote flag: '+str(remote),review=not restricted and (eu or not loc or (remote and not match(r'\b(united states|usa|canada|india|australia|united kingdom|uk|asia|latin america|brazil|mexico|philippines|africa)\b',loc))))
    relocation,relocation_region=relocation_info(loc,workplace,geo)
    d=date(j['date'])
    if d and not j.get('active_board') and (now-d).total_seconds()>21*86400:return reject('Posting age','Aggregator listing older than 21 days',d.isoformat())
    if match(r'\b(?:talent pool|talent community|future opportunities|general application|open application|speculative application)\b',t):return reject('Not a specific opening','General application or talent pool',t)
    if cat!='QA' and match(r'\b(?:[3-9]|[1-9][0-9])\+?\s*(?:years|años)\s+(?:of\s+)?(?:professional\s+|commercial\s+)?(?:software development|qa automation|test automation|java development)\b',desc):return reject('Experience requirement','Description matches rule for 3+ years in development or automation',re.search(r'\b(?:[3-9]|[1-9][0-9])\+?\s*(?:years|años)\s+(?:of\s+)?(?:professional\s+|commercial\s+)?(?:software development|qa automation|test automation|java development)\b',desc,re.I).group(0),review=True)
    terms={'Zendesk':'zendesk','Jira':'jira','Confluence':'confluence','Troubleshooting':'troubleshoot|diagnostic','Bug reproduction':'bug|defect|reproduc','Windows':'windows','CRM':'crm|salesforce|hubspot|dynamics 365|pipedrive','Gaming':'gaming|video games|player support','Spanish':'spanish|español','Portuguese':'portuguese|português','English':'english|inglés','Java (training)':r'\bjava\b','API (training)':'rest api|api testing','SQL (training)':r'\bsql\b'}
    skills=[k for k,p in terms.items() if match(p,t+' '+desc)]
    score=min(96,base+min(18,3*len(skills))+(3 if match(r'\b(junior|l1|first.line|entry.level)\b',t) else 0))
    gaps=[]
    review_gaps=[]
    if b2b_signal:
        gaps.append('Contractor signal: '+b2b_signal+'. Confirm Spain-based invoicing, contract and eligibility.')

    tool_gaps=[]
    # These are signals for review, not proof of mandatory requirements.
    # A language name on its own in the description can refer to an office or market.
    languages=LANGUAGE_NAMES
    language_pattern=rf'\b(?:{languages})\s+(?:(?:language|language skills|language level)\s+)?(?:proficiency|skills|fluency|speaking|speaker|native|fluent|c1|c2|b1|b2|required|mandatory)\b|\b(?:fluent|fluency|native|proficiency|proficient|c1|c2|b1|b2|knowledge)\s+(?:in\s+|of\s+|level\s+)?(?:{languages})\b|\b(?:{languages})[- ]speaking\b'
    lang_matches=[m.group(0) for m in re.finditer(language_pattern,t+' '+desc,re.I)]
    # Ambiguous alternatives should be reviewed even if the second language comes last.
    for clause in re.split(r'[.;!?•]', t+'. '+desc):
        if not OPTIONAL.search(clause):
            lang_matches.extend(pair.group() for pair in LANGUAGE_PAIR.finditer(clause)
                                if match(rf'\b(?:{LANGUAGE_NAMES}|italian|italiano)\b', pair.group()))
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
    # Preferences alter ranking, not the underlying experience/skills assessment.
    # Preserve the existing review threshold using the previous preference weights.
    screening_score=score+(4 if b2b_remote else 0)-(4 if 'relocation' in geo else 0)
    b2b_bonus=10 if b2b_signal else 0
    relocation_penalty=(6 if relocation_region=='Spain' else 12) if relocation=='required' else (3 if relocation_region=='Spain' else 6) if relocation=='possible' else 0
    if relocation=='required':gaps.append('Need relocation or residence outside Asturias; confirm the location requirement.')
    elif relocation=='possible':gaps.append('Relocation to verify: work location or residence requirements are not fully established.')
    score=min(100,max(0,score+b2b_bonus-relocation_penalty))

    reason={'Support':'Relevant commercial technical/customer support experience.','QA':'Transferable commercial bug reproduction and defect escalation experience.','Developer':'Relevant academic Java/API project and technical support background.'}[cat]
    cv={'Support':'Support ES' if match('soporte|atenci[oó]n|servicio al cliente|teleoperador|gestor[a]? de clientes|t[eé]cnico',t) else 'Support EN','QA':'QA EN','Developer':'Developer EN'}[cat]
    key=hashlib.sha256((plain(j['company'])+'|'+t+'|'+loc).casefold().encode()).hexdigest()[:20]
    if duties:return reject(*duties)
    return dict(id=key,title=t,company=plain(j['company']),location=loc,geo=geo,category=cat,date=d.isoformat() if d else None,url=url,salary=plain(j.get('salary')),source=j['source'],score=max(0,score),skills=skills,reason=reason,gap='; '.join(gaps) or 'Review full mandatory requirements.',cv=cv,portal_links=j.get('portal_links',[]),application_links=j.get('application_links',[]),indexed=bool(j.get('indexed')),needs_review=bool(qa_review) or bool(review_gaps) or (not spain and not local and not (b2b_remote and (explicit_spain or international or match(r'\b(?:worldwide|anywhere|global)\b',loc))) and geo.startswith('Remote')) or screening_score<60,work_model=work_model,contract_evidence=b2b_signal,workplace=workplace,workplace_evidence=workplace_evidence,relocation=relocation,relocation_region=relocation_region,b2b_bonus=b2b_bonus,relocation_penalty=relocation_penalty,review_gaps=review_gaps,tool_gaps=tool_gaps,qa_review=qa_review,**description_fields(j))
def apply_quality_gate(row,checker=None):
    """Return a screening decision for existing or newly collected listings."""
    quality=quality_exclusion(row.get('title'),row.get('description'))
    if quality:return (*quality,False)
    url=row.get('url') or ''
    provider=checked_provider(url)
    duties=spanish_support_screen(row.get('title'),row.get('description'))
    if duties and not duties[3]:return duties
    if not provider:
        if listing_host(url) or row.get('indexed'):
            return indexed_availability(row,checker) or duties
        return duties
    alternatives=[]
    for link in (row.get('application_links') or [])+(row.get('portal_links') or []):
        target=link.get('url','')
        try:p=urlparse(target)
        except ValueError:continue
        if p.scheme=='https' and p.hostname and not p.username and not p.password and not checked_provider(target):alternatives.append(link)
    if alternatives:
        row['url']=alternatives[0]['url']
        if listing_host(row['url']) or row.get('indexed'):
            return indexed_availability(row,checker) or duties
        row['link_status']='alternative link'
        return duties
    state=checked_url_state(url)
    if state=='unchecked':
        if checker:state=checker.check(url)
        else:state=row.get('link_status') or 'unverified'
    row['link_status']=state
    if state in ('closed','not a vacancy link','reported unavailable'):
        return ('Vacancy unavailable',provider+' link is closed, reported unavailable or not a specific vacancy',state,False)
    return ('Availability verification',provider+' is the application source. Confirm that the vacancy is still open before applying',state,True)

def posting_url(url):
    """Keep actual posting identifiers and ignore campaign changes."""
    try:
        p = urlparse(url or '')
        if p.scheme != 'https' or not p.hostname:
            return ''
        params = sorted((k,v) for k,v in parse_qsl(p.query,keep_blank_values=True)
                        if not re.match(r'^(utm_|(?:ref|referrer|source|trackingId|trk|fbclid|gclid)$)',k,re.I))
        return p._replace(netloc=p.netloc.lower(),path=p.path.rstrip('/') or '/',
                          query=urlencode(params),fragment='').geturl()
    except ValueError:
        return ''


def retain_missing(current, previous, checker=None):
    """Keep a rolling window anchored to the last actual sighting, never to a retry."""
    now = date(current['updated'])
    cutoff = now - dt.timedelta(days=14)
    seen = set()
    closed = set(previous.get('closed_urls', []))
    for bucket in ('rejected','review','jobs'):
        for row in current[bucket]:
            key = posting_url(row.get('url'))
            if not key:
                continue
            seen.add(key)
            if row.get('code') == 'Vacancy unavailable':
                closed.add(key)
            elif bucket == 'jobs' and row.get('link_status') == TITLE_MATCH:
                closed.discard(key)
    for bucket in ('jobs','review'):
        for original in previous.get(bucket,[]):
            key = posting_url(original.get('url'))
            last = date(original.get('last_seen') or previous.get('updated'))
            if not key or key in seen or key in closed or not last or not cutoff < last <= now:
                continue
            seen.add(key)
            row = dict(original, last_seen=last.isoformat(), retained=True, fresh=False)
            decision = apply_quality_gate(row,checker)
            if decision and not decision[3]:
                code,reason,evidence,_ = decision
                row.update(code=code,reason=reason,evidence=evidence,review=False)
                current['rejected'].append(row)
                if code == 'Vacancy unavailable':
                    closed.add(key)
                continue
            if bucket == 'jobs' and (decision or row.get('link_status') != TITLE_MATCH):
                row.update(code='Availability verification',review=True,
                           reason='Missing from the latest results. Check the original listing.',
                           evidence=row.get('link_status') or 'Not returned by the source')
                current['review'].append(row)
            else:
                current[bucket].append(row)
    current['closed_urls'] = sorted(closed)
    return current


def restore_partial(data):
    # The 14 December collection predates retention. Only repair that specific snapshot.
    if data.get('updated') == '2026-12-14T21:30:37.770031+00:00':
        data['failed_queries'] = ['soporte técnico Asturias']
        retain_missing(data,json.loads((ROOT/'recovery.json').read_text(encoding='utf-8')))
    return data


def apply_snapshot_quality(data):
    """Offline gate for legacy published snapshots. Does not spend API quota or alter timestamps."""
    data = restore_partial(dict(data, **{k:list(data.get(k,[])) for k in ('jobs','review','rejected')}))
    # One-time audit of the snapshot preceding live listing checks. Never reuse on later searches.
    audit_file = ROOT/'link_audit.json'
    audit = json.loads(audit_file.read_text(encoding='utf-8')) if audit_file.exists() else {}
    results = audit.get('results',{}) if audit.get('updated') == data.get('updated') else {}
    jobs=[];review=[];rejected=list(data.get('rejected',[]))
    for original,was_review in [(x,False) for x in data.get('jobs',[])]+[(x,True) for x in data.get('review',[])]:
        row=dict(original)
        if not was_review and row.get('url') in results:
            row.setdefault('link_status',results[row['url']])
        decision=apply_quality_gate(row)
        if decision:
            code,reason,evidence,needs_review=decision
            if was_review and needs_review:
                # Preserve earlier eligibility concerns without repeating availability evidence.
                prior=row.get('evidence') or ''
                if row.get('code')==code:
                    evidence=prior or evidence
                else:
                    evidence='; '.join(x for x in [evidence,row.get('code'),prior] if x)
            row.update(code=code,reason=reason,evidence=evidence,review=needs_review)
            (review if needs_review else rejected).append(row)
        else:(review if was_review else jobs).append(row)
    return {**data,'jobs':jobs,'review':review,'rejected':rejected}

def main():
    now=dt.datetime.now(UTC); state=ROOT/'state.json'
    try:old=json.loads(state.read_text())
    except (OSError,ValueError):old={}
    results={};statuses=[];success=0;rejected=[];jooble_checker=JoobleChecker()
    if not os.environ.get('SERPAPI_KEY','').strip(): statuses.append({'name':'Google Jobs (LinkedIn / Indeed / InfoJobs)','status':'Not configured — SERPAPI_KEY required'})
    failed_queries=[]
    for name,fn in source_list():
        try:
            items=list(fn(failed_queries) if fn is indexed_jobs else fn());success+=1;matched=0;review_count=0;before=len(rejected)
            for item in items:
                j=classify(item,now,rejected,name)
                if j:
                    decision=apply_quality_gate(j,jooble_checker)
                    if decision:
                        code,reason,evidence,needs_review=decision
                        extra=j.get('review_gaps',[])+([j['qa_review']] if j.get('qa_review') else [])
                        if extra and needs_review:evidence='; '.join([evidence]+extra)
                        j.update(source=name,code=code,reason=reason,evidence=evidence,review=needs_review)
                        j.pop('needs_review',None)
                        rejected.append(j);continue
                    if j.pop('needs_review',False):
                        requirement_gaps=j.get('review_gaps',[])
                        qa_gap=j.get('qa_review','')
                        j.update(source=name,code='QA experience verification' if qa_gap else 'Language verification' if requirement_gaps else 'Fit / eligibility uncertain',reason='Verify whether applicants without formal QA experience are eligible' if qa_gap else 'Potentially relevant role with language proficiency to verify' if requirement_gaps else 'Potentially relevant role; review eligibility or requirements before shortlisting',evidence='; '.join(([qa_gap] if qa_gap else [])+requirement_gaps) or j['gap'],review=True)
                        rejected.append(j);continue
                    matched+=1
                    existing=results.setdefault(j['id'],j)
                    links={x['name']:x for x in existing.get('portal_links',[])+j.get('portal_links',[])}
                    existing['portal_links']=list(links.values())
                    existing['application_links']=list({x['url']:x for x in existing.get('application_links',[])+j.get('application_links',[])}.values())
                    # Keep the more complete available description for an exact matched duplicate.
                    if len(j.get('description',''))>len(existing.get('description','')):
                        for field in ('description','description_truncated','description_source'):
                            existing[field]=j[field]
            # Also check Jooble URLs on otherwise potentially relevant early-review rows.
            for row in rejected[before:]:
                if row.get('review') and row.get('code')!='Availability verification' and checked_provider(row.get('url')):
                    decision=apply_quality_gate(row,jooble_checker)
                    if decision:
                        code,reason,evidence,needs_review=decision
                        if needs_review:evidence='; '.join(x for x in [evidence,row.get('code'),row.get('evidence')] if x)
                        row.update(code=code,reason=reason,evidence=evidence,review=needs_review)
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
    data['failed_queries']=failed_queries
    path = ROOT/'site'/'jobs.js'
    previous = {}
    if path.exists():
        raw = path.read_text(encoding='utf-8').strip()
        previous = apply_snapshot_quality(json.loads(raw.removeprefix('window.JOB_DATA = ').removesuffix(';')))
    retain_missing(data,previous,jooble_checker)
    path.write_text('window.JOB_DATA = '+json.dumps(data,ensure_ascii=True).replace('<','\\u003c')+';\n',encoding='utf-8')
    state.write_text(json.dumps({'seen':seen},indent=2),encoding='utf-8')
    print(f'Public listing availability checks: {jooble_checker.requests} HTTP requests (limit {jooble_checker.limit})')
    print(f'{len(jobs)} matched listings')
if __name__=='__main__':main()
