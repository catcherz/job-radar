"""Browser regression smoke tests on the production template and synthetic listings."""
import json
import threading
import tempfile
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from playwright.sync_api import sync_playwright

root = Path(__file__).parent
sample = {
    "updated":"2026-12-12T12:00:00+00:00",
    "sources":[{"name":"Example","status":"OK","fetched":3,"matched":1,"review":1,"rejected":1}],
    "jobs":[{"id":"test1","company":"Example Co","title":"Customer Support Specialist","location":"Spain","geo":"Remote – Spain/EU","category":"Support","score":82,"cv":"Support EN","skills":["Jira"],"reason":"Relevant experience.","description":"Responsibilities:\n\nAnswer customer tickets.\n<img src=x onerror=alert(1)>","description_source":"Example","gap":"Confirm shifts.","source":"Example","url":"https://example.com/job1","fresh":True,"date":None}],
    "review":[{"id":"test2","workplace":"Hybrid","company":"Example Review","title":"Support Advisor","location":"Ireland","score":80,"cv":"Support EN","category":"Support","source":"Example","url":"https://example.com/job2","code":"Language verification","reason":"Language proficiency to verify","evidence":"Language proficiency to verify: German"}],
    "rejected":[{"company":"Example Rejected","title":"Full Stack Developer","location":"Spain","source":"Example","url":"https://example.com/job3","code":"Career track","reason":"Outside selected career tracks"}]
}

def main():
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)
        (path/"index.html").write_text((root/"site/index.html").read_text())
        (path/"jobs.js").write_text("window.JOB_DATA = "+json.dumps(sample)+";")
        # No network or provider requests; serve the local fixture only.
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=d))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch()
                page=browser.new_page(viewport={"width":1440,"height":900})
                errors=[]
                page.on("pageerror",lambda e: errors.append(str(e)))
                page.on("console",lambda msg: print("Browser console:",msg.text) if msg.type=="error" else None)
                page.add_init_script("window.addEventListener('unhandledrejection', e => console.error('Unhandled rejection:', e.reason?.stack || String(e.reason)))")
                page.goto(f"http://127.0.0.1:{server.server_port}/")
                assert page.locator("#cloudLogin").is_visible()
                page.click("#cloudClose")
                page.locator("#jobs .job").first.wait_for()
                order=page.evaluate("""() => groupByCompany([
                    {company:'Same Co',title:'Foreign',score:99,relocation:'required',relocation_region:'EU'},
                    {company:'Same Co',title:'Madrid',score:95,relocation:'required',relocation_region:'Spain'},
                    {company:'Same Co',title:'Local',score:85,relocation:'not_required',relocation_region:'Spain'},
                    {company:'Same Co',title:'Contract',score:75,work_model:'B2B / contractor',relocation:'not_required',relocation_region:'Spain'}
                ])[0].rows.map(j=>j.title)""")
                assert order==['Contract','Local','Madrid','Foreign'],order
                assert page.evaluate("""() => groupByCompany([
                    {company:'Jobleads',title:'A'},{company:'JobLeads',title:'B'},
                    {company:'Jobbydoo',title:'E'},{company:'Jobbydoo',title:'F'},
                    {company:'Real employer',title:'C'},{company:'real employer',title:'D'}
                ]).map(g=>g.rows.length)""")==[1,1,1,1,2]
                assert page.evaluate("""() => jobHeader({company:'Jobleads',title:'A'}).querySelector('.vacancy-company strong').textContent""")=="Employer not specified"
                labels=page.evaluate("""() => [
                    relocationLabel({relocation:'required',relocation_region:'Spain'}),
                    relocationLabel({relocation:'required',relocation_region:'EU'}),
                    relocationLabel({relocation:'possible',relocation_region:'Spain'}),
                    relocationLabel({relocation:'not_required',relocation_region:'Spain'})
                ]""")
                assert labels==['Need relocation in Spain','Need relocation','Relocation in Spain to verify',''],labels
                assert page.locator("#jobs .score").get_attribute("aria-label")=="Estimated fit 82 out of 100"
                page.locator("#statNew").click()
                assert page.locator("#fresh").is_checked()
                assert page.locator("#jobs .job").is_visible()
                page.locator("#statStrong").click()
                assert page.locator("#strongOnly").is_checked()
                assert not page.locator("#fresh").is_checked()
                page.locator("#statMatches").click()
                assert not page.locator("#strongOnly").is_checked()
                page.locator("#statApplied").click()
                assert page.locator("#applicationsPanel").is_visible()
                assert page.locator("#trackerApplied").get_attribute("aria-pressed")=="true"
                assert page.locator(".tracker-summary button").first.get_attribute("id")=="trackerApplied"
                page.locator("#tabMatched").click()
                assert page.locator("#cloudOpen").inner_text()=="Sign in"
                note=page.locator("#jobs .vacancy-note")
                note.locator("summary").click()
                note.locator("textarea").fill("Private test note")
                note.get_by_role("button",name="Add note").click()
                assert page.evaluate("Object.values(decisions)[0].notes[0].text")=="Private test note"
                assert note.locator(".note-entry strong").inner_text()=="Local user"
                note.locator("textarea").fill("Second note")
                note.get_by_role("button",name="Add note").click()
                assert note.locator(".note-entry").count()==2
                assert page.evaluate("Object.values(decisions)[0].status")=="note"
                assert page.evaluate("""() => {
                    const base={a:{n:1}},local={a:{n:2}},remote={a:{n:1},b:{n:3}};
                    const result=mergeCloud(base,local,remote);
                    return result.conflicts.length===0 && result.merged.a.n===2 && result.merged.b.n===3 && mergeCloud(base,local,{a:{n:4}}).conflicts.length===1;
                }""")
                assert page.evaluate("""() => {
                    const j={company:'Test',title:'Unknown workplace',location:'Spain',workplace:'Not specified'};
                    const r={status:'note',updated:'2026-12-12T00:00:00Z',job:j,aliases:[]};
                    const a={id:'a',text:'One',author:'First',authorId:'1',createdAt:'2026-12-12',updatedAt:''};
                    const b={id:'b',text:'Two',author:'Second',authorId:'2',createdAt:'2026-12-12',updatedAt:''};
                    const m=mergeCloud({}, {k:{...r,notes:[a]}}, {k:{...r,notes:[b],workOverride:'Hybrid'}});
                    return !m.conflicts.length && m.merged.k.notes.length===2 && m.merged.k.workOverride==='Hybrid' && noteEntries({...r,note:'Old'})[0].author.includes('Unknown');
                }""")
                page.evaluate("""() => {
                    const node=jobHeader({company:'Test',title:'Unknown work format',location:'Spain',workplace:'Not specified'});
                    node.id='workTest';document.body.append(node);
                }""")
                page.locator("#workTest").get_by_role("button",name="Edit work format").click()
                page.locator("#workEditValue").select_option("Hybrid")
                page.locator("#workEditSave").click()
                assert page.evaluate("workFormat({company:'Test',title:'Unknown work format',location:'Spain',workplace:'Not specified'})")=="Hybrid"
                page.evaluate("document.getElementById('workTest').remove()")
                assert page.locator("#jobs .new-status").inner_text()=="New"
                assert page.locator("#jobs .vacancy-company strong").inner_text()=="Example Co"
                assert page.locator("#jobs .vacancy-location").inner_text()=="Spain"
                assert page.locator("#jobs .metadata").get_by_text("Spain",exact=True).count()==0
                assert page.locator("#jobs .title-row .workplace-badge").count()==0
                assert page.locator("#jobs .vacancy-statuses").evaluate("(e) => getComputedStyle(e).flexDirection")=="column"
                assert page.evaluate("""() => {
                    const h=jobHeader({company:'Test',title:'Long vacancy title',location:'Madrid',workplace:'Hybrid',work_model:'B2B / contractor',relocation:'required',relocation_region:'Spain'});
                    return [...h.querySelectorAll('.vacancy-statuses .workplace-badge')].map(e=>e.textContent);
                }""")==["Work format: Hybrid","Need relocation in Spain","B2B / contractor"]
                track=page.locator("#jobs .career-track")
                assert track.locator(".meta").inner_text()=="Career track:"
                assert track.locator("strong").inner_text()=="Support"
                assert page.locator("#jobs .keyword-heading").get_by_text("Detected keywords").is_visible()
                assert page.locator("#jobs .tags").inner_text()=="Jira"
                page.evaluate("""() => {
                    const root=document.createElement('div');root.id='groupTest';document.body.append(root);
                    mountGroup(root,{key:'test-group',name:'Test',rows:[
                      {title:'Lower',score:70,fresh:true},{title:'Best',score:95},{title:'Middle',score:85,fresh:true}
                    ]},'matched',j=>el('article',j.title,'test-card'));
                }""")
                group=page.locator("#groupTest")
                assert group.locator(".test-card").all_inner_texts()==["Best"]
                more=group.locator(".company-more")
                assert "Show 2 more vacancies at Test" in more.inner_text() and "2 new" in more.inner_text()
                assert group.locator(".company-preview .company-preview-name").inner_text()=="Test"
                assert group.locator(".company-preview > .company-preview-footer .company-more").count()==1
                assert group.locator(".company-preview > .company-extra").count()==1
                more.click()
                assert group.locator(".test-card").all_inner_texts()==["Best","Middle","Lower"]
                assert more.get_attribute("aria-expanded")=="true"
                more.click()
                assert not group.locator(".company-extra").is_visible()
                page.evaluate("document.getElementById('groupTest').remove()")
                description=page.locator("#jobs .job-description")
                assert not description.get_attribute("open")
                description.locator("summary").click()
                assert description.locator(".description-text").get_by_text("Answer customer tickets.",exact=False).count()==1
                assert description.locator("img").count()==0
                description.locator("summary").click()
                assert not page.locator("#jobs").get_by_text("Date not available").count()
                assert page.locator("#jobs .workplace-badge.remote").inner_text()=="Work format: Remote"
                page.locator("#workplace").select_option("Hybrid")
                assert page.locator("#jobs .empty").is_visible()
                page.locator("#workplace").select_option("Remote")
                assert page.locator("#jobs .job").is_visible()
                page.locator("#workplace").select_option("")
                page.locator("#search").fill("unmatched")
                assert page.locator("#jobs .empty").is_visible()
                page.locator("#search").fill("")
                page.locator("#jobs [data-decision=dismiss]").click()
                page.locator("#dismissReason").select_option("expired")
                page.locator("#dismissComment").fill("Test reason")
                page.locator("#dismissDialog button[value=confirm]").click()
                page.locator("#dismissDialog").wait_for(state="hidden")
                page.wait_for_function("decisionFor(data.jobs[0]) === 'dismiss'",timeout=5000)
                assert not errors,errors
                assert page.evaluate("noteEntries(decisions[decisionKey(data.jobs[0])]).length")==2
                page.locator("#jobs .empty").wait_for(timeout=5000)
                assert page.locator("#jobs .job").count()==0
                page.locator("#tabDismissed").click()
                assert page.locator("#dismissedResults").get_by_text("Test reason").is_visible()
                assert page.evaluate("Object.values(decisions).some(r=>r.dismissEvents?.some(e=>e.reason==='expired'))")
                page.locator("#dismissedResults").get_by_role("button",name="Restore vacancy").click()
                page.locator("#tabMatched").click()
                assert page.locator("#jobs .job").is_visible()
                assert page.evaluate("noteEntries(decisions[decisionKey(data.jobs[0])]).length")==2
                assert page.evaluate("dismissEvents(decisions[decisionKey(data.jobs[0])]).length")==1
                page.locator("#jobs [data-decision=consider]").click()
                assert not errors,errors
                assert page.evaluate("decisionFor(data.jobs[0])")=="consider"
                assert page.evaluate("noteEntries(decisions[decisionKey(data.jobs[0])]).length")==2
                page.locator("#tabReview").click()
                assert not page.locator("#sourceBreakdown").get_attribute("open")
                page.click("#auditList [data-move=matched]")
                assert page.locator("#navReview").inner_text()=="0"
                page.reload()
                page.click("#cloudClose")
                page.check("#verifiedOnly")
                page.fill("#search","Advisor")
                assert page.locator("#jobs .job").count()==1
                page.click("#jobs [data-move=review]")
                assert page.locator("#navReview").inner_text()=="1"
                page.click("#statMatches")
                page.click("#tabReview")
                missing=page.locator("#auditList .job-description")
                missing.locator("summary").click()
                assert missing.get_by_text("No description is available",exact=False).is_visible()
                missing.locator("summary").click()
                assert page.locator("#auditList .workplace-badge.hybrid").inner_text()=="Work format: Hybrid"
                assert page.locator("#auditList .vacancy-location").inner_text()=="Ireland"
                assert page.locator("#auditList .workplace-badge.relocate").inner_text()=="Need relocation"
                page.locator("#auditWorkplace").select_option("On-site")
                assert page.locator("#auditList .empty").is_visible()
                page.locator("#auditWorkplace").select_option("")
                assert page.locator("#auditList .callout.warn").get_by_text("Check your German proficiency").is_visible()
                page.locator("#auditList [data-decision=applied]").click()
                page.locator("#tabRejected").click()
                assert page.locator("#auditList .callout.neutral").is_visible()
                assert page.locator("#auditList .score").count()==0
                assert page.locator("#auditList .workplace-badge.unknown").inner_text()=="Work format: Not specified"
                page.locator("#tabApplications").click()
                assert page.locator("#trackerConsiderCount").inner_text()=="1"
                assert page.locator("#trackerApplied").get_attribute("aria-pressed")=="true"
                page.locator("#trackerApplied").click()
                date=page.locator("#trackerResults input[type=date]")
                date.fill("2025-12-01")
                assert page.locator("#trackerResults input[type=date]").input_value()=="2025-12-01"
                page.reload()
                assert page.locator("#cloudLogin").is_visible()
                page.click("#cloudClose")
                page.locator("#tabApplications").click()
                page.locator("#trackerApplied").click()
                assert page.locator("#trackerResults input[type=date]").input_value()=="2025-12-01"
                page.get_by_role("button",name="Remove application").click()
                assert page.locator("#confirmDialog").is_visible()
                page.locator("#confirmDialog button[value=cancel]").click()
                assert page.locator("#trackerAppliedCount").inner_text()=="1"
                page.locator("#tabSettings").click()
                assert page.locator("#settingsPanel").is_visible()
                page.evaluate("""() => {
                    const j=data.jobs[0],k=decisionKey(j);
                    decisions[k].notes=[...noteEntries(decisions[k]),{id:'legacy',text:'Old note',author:'Unknown author (legacy note)',authorId:'',createdAt:'',updatedAt:''}];
                    persist();refreshView();
                }""")
                assert page.locator("#legacyCount").inner_text()=="1 legacy note"
                page.locator("#clearLegacyNotes").click()
                page.locator("#confirmDialog button[value=confirm]").click()
                page.wait_for_function("document.getElementById('legacyCount').textContent === '0 legacy notes'")
                assert page.evaluate("noteEntries(decisions[decisionKey(data.jobs[0])]).length")==2
                assert page.evaluate("decisionFor(data.jobs[0])")=="consider"
                assert page.evaluate("dismissEvents(decisions[decisionKey(data.jobs[0])]).length")==1
                page.locator("#settingsGroup").click()
                assert page.locator("#groupCompanies").is_checked()==page.locator("#settingsGroup").is_checked()
                for width in (1440,820,390,360):
                    page.set_viewport_size({"width":width,"height":900})
                    for tab in ("tabMatched","tabReview","tabRejected","tabApplications","tabDismissed","tabSettings"):
                        page.locator("#"+tab).click()
                        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1"),(width,tab)
                assert not errors,errors
                # Bulk dismissal records the reason without creating applications.
                pair=[dict(sample["jobs"][0],id=f"pair{i}",title=f"Support {i}",
                           url=f"https://example.com/pair{i}") for i in range(2)]
                (path/"jobs.js").write_text("window.JOB_DATA = "+json.dumps(dict(sample,jobs=pair))+";")
                bulk=browser.new_page()
                bulk.set_default_timeout(4000)
                bulk.goto(page.url)
                assert bulk.locator("#cloudLogin").is_visible()
                bulk.click("#cloudClose")
                bulk.evaluate("data.review[0].company=data.jobs[0].company;refreshView()")
                bulk.locator("#jobs .company-menu summary").first.click()
                bulk.get_by_text("Dismiss all current vacancies",exact=True).first.click()
                bulk.locator("#dismissReason").select_option(label="Already applied")
                bulk.locator("#dismissDialog button[value=confirm]").click()
                bulk.wait_for_function("data.jobs.every(j=>decisionFor(j)==='dismiss')")
                assert bulk.evaluate("inQueue(data.review[0]) && !decisionFor(data.review[0])")
                bulk.reload()
                assert bulk.locator("#cloudLogin").is_visible()
                bulk.click("#cloudClose")
                bulk.locator("#tabDismissed").click()
                bulk.locator("#dismissedReason").select_option(label="Already applied")
                assert bulk.locator("#dismissedResults .decision-status").all_text_contents()==["Dismissed · Already applied"]*2
                assert bulk.locator("#applied").inner_text()=="0"
                # Same employer in both tabs, including two distinct postings with identical titles.
                scoped=browser.new_page()
                scoped.set_default_timeout(6000)
                scoped.goto(page.url)
                scoped.click("#cloudClose")
                scoped.evaluate("""() => {
                    const base=data.review[0];
                    const make=i=>({...base,company:data.jobs[0].company,title:i===0?'Moved':'Same title',
                        id:'review'+i,url:'https://example.com/review'+i});
                    data.review=[make(0),make(1),make(2),base];
                    saveExtras(data.review[0],r=>r.manualMatch=postingKey(data.review[0]));
                    refreshView();
                }""")
                scoped.click("#tabReview")
                group=scoped.locator("#auditList .company-preview").filter(has_text="Same title")
                group.locator(".company-menu summary").click()
                dismiss=group.get_by_text("Dismiss all current vacancies",exact=True)
                dismiss.click()
                assert "2 vacancies" in scoped.inner_text("#dismissTarget")
                assert "Needs Human Verification only" in scoped.inner_text("#dismissTarget")
                scoped.click("#dismissDialog button[value=cancel]")
                assert scoped.inner_text("#navReview")=="3"
                dismiss.click()
                scoped.click("#dismissDialog button[value=confirm]")
                scoped.wait_for_function("document.getElementById('navReview').textContent==='1'")
                assert scoped.inner_text("#navMatched")=="3"
                assert scoped.inner_text("#navDismissed")=="2"
                assert scoped.evaluate("verified(data.review[0]) && inQueue(data.review[0]) && inQueue(data.review[3])")
                scoped.click("#tabMatched")
                scoped.check("#verifiedOnly")
                scoped.click("#jobs .company-menu summary")
                scoped.locator("#jobs").get_by_text("Dismiss all current vacancies",exact=True).click()
                assert "1 vacancy" in scoped.inner_text("#dismissTarget")
                assert "Matched Jobs only" in scoped.inner_text("#dismissTarget")
                scoped.click("#dismissDialog button[value=confirm]")
                scoped.wait_for_function("decisionFor(data.review[0])==='dismiss'")
                assert scoped.inner_text("#navMatched")=="2"
                assert scoped.inner_text("#navReview")=="1"
                scoped.close()
                # Select individual postings across companies, with one shared event per posting.
                for tab,list_selector in (("Matched","#jobs"),("Review","#auditList")):
                    multi=browser.new_page()
                    multi.set_default_timeout(6000)
                    multi.goto(page.url)
                    multi.click("#cloudClose")
                    multi.evaluate("""() => {
                        for(const key of ['jobs','review']){
                            const base=data[key][0];
                            data[key]=[1,2,3].map(i=>({...base,company:'Employer '+i,
                                id:key+i,url:'https://example.com/'+key+i}));
                        }
                        refreshView();
                    }""")
                    multi.click("#tab"+tab)
                    boxes=multi.locator(list_selector+" .vacancy-select")
                    assert boxes.count()==3
                    boxes.first.check()
                    multi.click("#tab"+("Review" if tab=="Matched" else "Matched"))
                    assert multi.is_hidden("#selectionBar")
                    multi.click("#tab"+tab)
                    assert not boxes.first.is_checked()
                    boxes.first.check()
                    multi.click("#clearSelection")
                    assert not boxes.first.is_checked()
                    boxes.first.check()
                    boxes.last.check()
                    assert multi.inner_text("#selectionCount")=="2 selected"
                    multi.click("#dismissSelected")
                    assert "2 selected vacancies" in multi.inner_text("#dismissTarget")
                    multi.click("#dismissDialog button[value=cancel]")
                    assert boxes.first.is_checked() and boxes.last.is_checked()
                    multi.click("#dismissSelected")
                    multi.select_option("#dismissReason","expired")
                    multi.fill("#dismissComment","Closed listings")
                    multi.click("#dismissDialog button[value=confirm]")
                    multi.wait_for_selector("#selectionBar",state="hidden")
                    assert boxes.count()==1
                    assert multi.inner_text("#nav"+("Review" if tab=="Matched" else "Matched"))=="3"
                    multi.reload()
                    multi.click("#cloudClose")
                    multi.click("#tabDismissed")
                    assert multi.locator("#dismissedResults .decision-status").count()==2
                    assert multi.inner_text("#dismissedResults").count("Closed listings")==2
                    assert multi.inner_text("#dismissedResults").count("Vacancy no longer available")==2
                    multi.close()
                # The first page has 30 companies, with two postings in the first group.
                pick=browser.new_page()
                pick.set_default_timeout(8000)
                pick.goto(page.url)
                pick.click("#cloudClose")
                pick.check("#matchedSelectAll")
                assert pick.inner_text("#selectionCount")=="2 selected"
                assert pick.is_hidden("#moveSelected")
                pick.click("#jobs .company-more")
                assert pick.locator("#jobs .vacancy-select:checked").count()==2
                pick.uncheck("#matchedSelectAll")
                assert pick.is_hidden("#selectionBar")
                pick.evaluate("""() => {
                    const base=data.review[0];
                    data.review=Array.from({length:32},(_,i)=>({...base,company:'Team '+Math.max(1,i),
                        id:'batch'+i,url:'https://example.com/batch'+i}));
                    refreshView();
                }""")
                pick.click("#tabReview")
                pick.check("#reviewSelectAll")
                assert pick.inner_text("#selectionCount")=="31 selected"
                assert "1 hidden vacancy" in pick.inner_text("#auditPanel .page-select")
                pick.evaluate("document.getElementById('auditNext').click()")
                assert pick.is_hidden("#selectionBar")
                pick.check("#reviewSelectAll")
                assert pick.inner_text("#selectionCount")=="1 selected"
                pick.evaluate("document.getElementById('auditPrev').click()")
                pick.check("#reviewSelectAll")
                pick.locator("#auditList .vacancy-select").nth(1).uncheck()
                assert pick.eval_on_selector("#reviewSelectAll","el=>el.indeterminate")
                pick.click("#moveSelected")
                assert "30 selected vacancies" in pick.inner_text("#confirmMessage")
                pick.click("#confirmDialog button[value=cancel]")
                assert pick.inner_text("#selectionCount")=="30 selected"
                pick.click("#moveSelected")
                pick.click("#confirmDialog button[value=confirm]")
                pick.wait_for_function("document.getElementById('navReview').textContent==='2'")
                assert pick.evaluate("verified(data.review[0]) && verified(data.review[1]) && !verified(data.review[2]) && !verified(data.review[31])")
                assert pick.inner_text("#navMatched")=="32"
                assert pick.inner_text("#navDismissed")=="0"
                assert pick.is_hidden("#selectionBar")
                pick.reload()
                pick.click("#cloudClose")
                assert pick.inner_text("#navMatched")=="32"
                pick.close()
                # Use a separate context and fake tokens. No Supabase requests leave the browser.
                ctx=browser.new_context()
                shared={"revision":1,"decisions":{}}
                def auth_response(route):
                    url=route.request.url
                    if '/token?' in url:
                        result={"access_token":"fake-access","refresh_token":"fake-refresh","expires_in":3600,
                                "user":{"id":"fixture","email":"fixture@example.com"}}
                        if 'grant_type=password' in url and route.request.post_data_json["email"]=="second@example.com":
                            result["user"]={"id":"second","email":"second@example.com"}
                    elif '/logout' in url:
                        result={}
                    else:
                        if route.request.method=="PATCH":
                            shared.update(route.request.post_data_json)
                        result=[shared]
                    route.fulfill(json=result,headers={"Access-Control-Allow-Origin":"*"})
                ctx.route("https://*.supabase.co/**",auth_response)
                auth=ctx.new_page()
                auth.goto(page.url)
                auth.fill("#cloudEmail","fixture@example.com")
                auth.fill("#cloudPassword","fixture-password")
                auth.click("#cloudLogin button")
                auth.wait_for_function("cloud && !cloudBusy && !cloudAuthBusy")
                assert not auth.locator("#cloudDialog").is_visible()
                assert "fixture-password" not in auth.evaluate("localStorage.getItem(cloudSessionKey)")
                # A different signed-in member receives the approval, then applies.
                auth.click("#tabReview")
                auth.click("#auditList .vacancy-note summary")
                auth.fill("#auditList .vacancy-note textarea","Ready to apply")
                auth.locator("#auditList").get_by_role("button",name="Add note").click()
                auth.check("#reviewSelectAll")
                auth.click("#moveSelected")
                auth.click("#confirmDialog button[value=confirm]")
                auth.wait_for_function("!cloudBusy && Object.values(cloud.base).some(r=>r.manualMatch)")
                other=browser.new_context()
                other.route("https://*.supabase.co/**",auth_response)
                teammate=other.new_page()
                teammate.goto(page.url)
                teammate.fill("#cloudEmail","second@example.com")
                teammate.fill("#cloudPassword","fixture-password")
                teammate.click("#cloudLogin button")
                teammate.wait_for_function("cloud && !cloudBusy && !cloudAuthBusy")
                # An approved role stays available when missing from later public results.
                teammate.evaluate("""() => {
                    window.intact = data;
                    data={...data,review:[],failed_queries:['soporte técnico Asturias']};
                    refreshView();
                }""")
                assert "Asturias" in teammate.inner_text("#partialSearch")
                assert "Missing from the latest search" in teammate.inner_text("#jobs")
                teammate.evaluate("data={...data,closed_urls:[window.intact.review[0].url]};refreshView()")
                assert "Support Advisor" not in teammate.inner_text("#jobs")
                teammate.evaluate("data={...window.intact,review:[]};refreshView()")
                assert not teammate.locator("#partialSearch").is_visible()
                teammate.check("#verifiedOnly")
                assert teammate.locator("#jobs .job").count()==1
                assert teammate.locator("#jobs").get_by_text("Manually verified",exact=True).is_visible()
                assert teammate.locator("#applied").inner_text()=="0"
                teammate.click("#jobs .vacancy-note summary")
                assert teammate.locator("#jobs").get_by_text("Ready to apply").is_visible()
                teammate.click("#jobs [data-decision=applied]")
                teammate.wait_for_function("!cloudBusy && Object.values(cloud.base).some(r=>r.status==='applied')")
                auth.evaluate("syncCloud()")
                assert auth.locator("#applied").inner_text()=="1"
                assert auth.locator("#navReview").inner_text()=="0"
                other.close()
                auth.evaluate("storeSession({...cloud.session,expires_at:1,refresh_token:'old'})")
                auth.close()
                reopened=ctx.new_page()
                reopened.goto(page.url)
                reopened.wait_for_function("cloud && !cloudBusy && !cloudAuthBusy")
                assert reopened.evaluate("readSession().refresh_token")== "fake-refresh"
                assert not reopened.locator("#cloudDialog").is_visible()
                reopened.click("#cloudOpen")
                reopened.click("#cloudLogout")
                reopened.wait_for_function("!cloud && !readSession()")
                reopened.reload()
                assert reopened.locator("#cloudLogin").is_visible()
                ctx.close()
                browser.close()
        finally:server.shutdown()
    print("Dashboard browser smoke tests passed")
if __name__=="__main__":main()
