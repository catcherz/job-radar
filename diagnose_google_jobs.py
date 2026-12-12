"""Inspect a single Google Jobs search without collecting or publishing jobs."""
import datetime as dt
import json
import os
import sys
from urllib.error import HTTPError
from urllib.parse import urlencode, urlparse
from collect import fetch, provider_error, plain, job_portal, classify, indexed_date, match, UTC

def main():
    key=os.environ.get('SERPAPI_KEY','').strip()
    if not key:
        print('SERPAPI_KEY is not configured',file=sys.stderr)
        return 2
    params={
        'engine':'google_jobs',
        'q':os.environ.get('DIAG_QUERY','technical support').strip(),
        'location':os.environ.get('DIAG_LOCATION','Spain').strip(),
        'gl':'es',
        'hl':os.environ.get('DIAG_LANGUAGE','en'),
        'google_domain':'google.com',
    }
    if params['hl'] not in ('en','es') or not params['q'] or not params['location']:
        print('Invalid diagnostic inputs',file=sys.stderr)
        return 2
    if os.environ.get('DIAG_NO_CACHE','false').lower()=='true':params['no_cache']='true'
    print('Request parameters (without key):',json.dumps(params,ensure_ascii=False),flush=True)
    try:
        response=fetch('https://serpapi.com/search.json?'+urlencode({**params,'api_key':key}))
    except HTTPError as e:
        try: detail=json.loads(e.read()).get('error','')
        except (ValueError,OSError):detail=''
        print(f'HTTP {e.code}: {provider_error(detail,key)}')
        return 1
    except Exception as e:
        print('Request failed:',type(e).__name__)
        return 1
    meta=response.get('search_metadata') or {}
    print('Search ID:',provider_error(meta.get('id','not available'),key))
    print('Provider status:',provider_error(meta.get('status','not available'),key))
    if response.get('error'):
        print('Provider error:',provider_error(response['error'],key))
        return 1
    results=response.get('jobs_results') or []
    counts={'results':len(results),'with_target_portal':0,'other_or_missing_links':0,'matched':0,'human_review':0,'rejected':0}
    now=dt.datetime.now(UTC)
    for i,r in enumerate(results,1):
        links=r.get('apply_options') or []
        portals=[]
        for opt in links:
            url=opt.get('link') or ''
            portal=job_portal(url)
            if portal and urlparse(url).scheme=='https':portals.append((portal,url))
        title=plain(r.get('title'));company=plain(r.get('company_name'));loc=plain(r.get('location'))
        ext=r.get('detected_extensions') or {}
        hosts=sorted({urlparse(x.get('link') or '').hostname or '(unknown)' for x in links})
        print(f'{i}. {title} | {company} | {loc}')
        print('   via:',plain(r.get('via')) or '(not supplied)','| application hosts:',', '.join(hosts) or '(none)')
        if not portals:
            counts['other_or_missing_links']+=1
            print('   Collector decision: skipped before screening (no target portal URL)')
            continue
        counts['with_target_portal']+=1
        remote=ext.get('work_from_home') is True or match(r'\b(remote|teletrabajo|work from home|en remoto)\b',loc+' '+title)
        rejected=[]
        job=dict(title=title,company=company,location=loc,remote=remote,url=portals[0][1],date=indexed_date(ext.get('posted_at'),now),description=r.get('description'),salary=ext.get('salary',''),source=portals[0][0]+' via Google Jobs',indexed=True)
        result=classify(job,now,rejected,'Diagnostic')
        if result is None:
            decision='human_review' if rejected and rejected[0].get('review') else 'rejected'
            reason=rejected[0]['reason'] if rejected else 'Unknown screening rule'
        else:
            decision='human_review' if result.get('needs_review') else 'matched'
            reason=result.get('gap') or result.get('reason')
        counts[decision]+=1
        print('   Screening:',decision,'|',reason)
    print('Summary:',json.dumps(counts))
    return 0
if __name__=='__main__':sys.exit(main())
