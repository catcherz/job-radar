import datetime as dt
import unittest
from collect import classify, UTC, indexed_date, job_portal, google_job_links, search_queries, workplace_format, relocation_info, description_fields, DESCRIPTION_LIMIT, jooble_url_state, quality_exclusion, apply_quality_gate, apply_snapshot_quality, JoobleChecker, trabajo_url_state

NOW=dt.datetime(2026,12,12,tzinfo=UTC)
def job(**kw):
    return dict(title='Technical Support Specialist',company='Example',location='Spain',remote=True,url='https://example.com/job',date=NOW.isoformat(),description='Zendesk and troubleshooting',salary='',source='Test',**{}) | kw

class MatchingTests(unittest.TestCase):
    def test_tier_three(self):
        for title in ['Tier III Service Desk Engineer','Tier 3 Service Desk Engineer','L3 Technical Support','Senior QA Engineer']:
            self.assertIsNone(classify(job(title=title),NOW))
    def test_remote_spain(self):
        self.assertEqual(classify(job(),NOW)['geo'],'Remote – Spain/EU')
    def test_relocation(self):
        self.assertEqual(classify(job(location='Barcelona, Spain',remote=False),NOW)['geo'],'Spain – relocation')
    def test_local(self):
        self.assertEqual(classify(job(location='Oviedo',remote=False),NOW)['geo'],'Asturias')
    def test_us_only(self):
        self.assertIsNone(classify(job(location='United States'),NOW))
    def test_remote_other_country(self):
        self.assertEqual(classify(job(location='Germany',remote=True),NOW)['geo'],'EU – relocation')
    def test_old_board_listing(self):
        self.assertIsNotNone(classify(job(date='2026-10-01',active_board=True),NOW))
        self.assertIsNone(classify(job(date='2026-10-01'),NOW))
    def test_required_language(self):
        for desc in ['Fluent German is required','German language proficiency','French speaking','Native Dutch']:
            with self.subTest(desc=desc):
                result=classify(job(description=desc),NOW)
                self.assertIsNotNone(result)
                self.assertTrue(result['needs_review'])
                self.assertTrue(result['review_gaps'])
    def test_explicit_specialist_requirements(self):
        technician = 'Bilingual Level 2 IT Technician'
        developer = 'Power Automate Developer & Integration Support Specialist'
        cases = [
            (technician, 'Customer-oriented Level 2 IT Technician fluent in both French and English.', 'Language requirement'),
            (technician, 'Professional fluency in both French and English.', 'Language requirement'),
            ('Support Agent', 'Fluent in English and German required.', 'Language requirement'),
            ('Soporte técnico', 'Se requiere fluidez en inglés y francés.', 'Language requirement'),
            (developer, 'At least 5 years of experience in software development, business automation or application support.', 'Experience requirement'),
            ('Developer & Support Specialist', '3+ years of professional experience in Java development.', 'Experience requirement'),
            ('Desarrollador y soporte', 'Mínimo de 4 años de experiencia en desarrollo de software.', 'Experience requirement'),
        ]
        for title, description, code in cases:
            with self.subTest(description=description):
                item = job(title=title, description=description)
                rejected = []
                self.assertIsNone(classify(item, NOW, rejected))
                self.assertEqual(rejected[0]['code'], code)
                self.assertFalse(rejected[0]['review'])
                self.assertIn(rejected[0]['evidence'], description)
                for bucket in ['jobs', 'review']:
                    result = apply_snapshot_quality({bucket: [item]})
                    self.assertEqual(result['rejected'][0]['code'], code)
                    self.assertEqual(result, apply_snapshot_quality(result))

    def test_compatible_and_optional_requirements(self):
        for title, desc in [
            ('AI Agent Tester', 'Approximately 2–3 years of professional experience.'),
            ('Technical Support Specialist', 'Fluent in both English and Spanish.'),
            ('Support Agent', 'Fluent in both French and English preferred.'),
            ('Support Agent', 'Fluency in both English and French is not required.'),
            ('Support Agent', 'Fluent in English and French or Spanish.'),
            ('Developer & Support Specialist', 'At least 5 years of experience in software development preferred.'),
            ('Developer & Support Specialist', 'At least 3 years of experience in customer support.'),
            ('Developer & Support Specialist', 'Minimum 1.5 years of experience in software development.'),
            ('Technical Support Specialist', 'At least 5 years of experience in application support.'),
        ]:
            with self.subTest(desc=desc):
                item = job(title=title,description=desc)
                self.assertIsNone(apply_quality_gate(item))
                result = classify(item,NOW)
                self.assertIsNotNone(result)
                if 'or Spanish' in desc:
                    self.assertTrue(result['needs_review'])
                else:
                    self.assertFalse(result['needs_review'])

    def test_language_in_title(self):
        result=classify(job(title='Technical Support Specialist - German'),NOW)
        self.assertTrue(result['needs_review'])
    def test_tool_gaps_do_not_force_review(self):
        for desc in ['Experience with Active Directory','Spring Boot is a plus','Knowledge of Selenium','Familiarity with AWS','Intercom','Postman and AWS']:
            with self.subTest(desc=desc):
                result=classify(job(description=desc),NOW)
                self.assertFalse(result['needs_review'])
                self.assertFalse(result['review_gaps'])
                self.assertTrue(result['tool_gaps'])
                self.assertGreaterEqual(result['score'],60)
    def test_many_tools_have_capped_penalty(self):
        baseline=classify(job(description=''),NOW)
        result=classify(job(description='Active Directory, Selenium, Spring Boot, Postman, AWS, Python, advanced SQL, Intercom'),NOW)
        self.assertGreaterEqual(result['score'],baseline['score']-4)
        self.assertFalse(result['needs_review'])
    def test_language_still_reviewed_with_tools(self):
        result=classify(job(description='German language proficiency and Intercom'),NOW)
        self.assertTrue(result['needs_review'])
        self.assertTrue(result['tool_gaps'])
    def test_qa_with_tools_retained(self):
        result=classify(job(title='Junior QA Tester',description='No previous experience required. Postman and Selenium',location='Madrid, Spain',remote=False),NOW)
        self.assertGreaterEqual(result['score'],60)
        self.assertFalse(result['needs_review'])
    def test_relocation_support_with_tools_retained(self):
        result=classify(job(title='Product Support Engineer',description='Spanish, Postman and AWS',location='Budapest, Hungary',remote=False),NOW)
        self.assertGreaterEqual(result['score'],60)
        self.assertFalse(result['needs_review'])
    def test_confirmed_skills_not_reviewed(self):
        result=classify(job(description='English, Spanish, Portuguese; Zendesk, Jira, Confluence and troubleshooting'),NOW)
        self.assertFalse(result['needs_review'])
    def test_unrelated_role_stays_rejected(self):
        rows=[]
        self.assertIsNone(classify(job(title='Full-Stack Developer',description='German language proficiency'),NOW,rows))
        self.assertFalse(rows[0]['review'])
    def test_pool(self):
        self.assertIsNone(classify(job(title='Talent Pool: Customer Care Specialist'),NOW))

    def test_portal_domains(self):
        self.assertEqual(job_portal('https://es.linkedin.com/jobs/view/123'),'LinkedIn')
        self.assertEqual(job_portal('https://es.indeed.com/viewjob?jk=123'),'Indeed')
        self.assertEqual(job_portal('https://www.infojobs.net/oferta/of-i123'),'InfoJobs')
        self.assertIsNone(job_portal('https://linkedin.com.example.org/'))
    def test_index_date(self):
        self.assertEqual(indexed_date('2 days ago',NOW),'2026-12-10T00:00:00+00:00')
        self.assertIsNone(indexed_date('unknown',NOW))
    def test_indexed_link(self):
        r=classify(job(indexed=True,portal_links=[{'name':'Indeed','url':'https://es.indeed.com/viewjob?jk=123'}]),NOW)
        self.assertIn('confirm it is still open',r['gap'])
        self.assertEqual(r['portal_links'][0]['name'],'Indeed')

    def test_audit_clear_rejection(self):
        rows=[]
        self.assertIsNone(classify(job(title='Tier III Service Desk Engineer'),NOW,rows,'Test board'))
        self.assertEqual(rows[0]['code'],'Seniority / specialization')
        self.assertEqual(rows[0]['source'],'Test board')
        self.assertFalse(rows[0]['review'])
    def test_audit_ambiguous_location(self):
        rows=[]
        self.assertIsNone(classify(job(location='Remote'),NOW,rows,'Test board'))
        self.assertEqual(rows[0]['code'],'Location / eligibility')
        self.assertTrue(rows[0]['review'])
    def test_audit_ambiguous_role(self):
        rows=[]
        self.assertIsNone(classify(job(title='Customer Experience Associate'),NOW,rows))
        self.assertTrue(rows[0]['review'])
    def test_broad_remote_review(self):
        self.assertTrue(classify(job(location='Worldwide'),NOW)['needs_review'])
        self.assertFalse(classify(job(),NOW)['needs_review'])

    def test_irrelevant_developer_titles_rejected_not_review(self):
        for title in ['Full-Stack Developer','Full Stack Developer','Junior Full-Stack Developer','Developer','Software Engineer','Backend Developer','Java Developer','WordPress Theme & Plugin Developer','Front End Developer','Embedded Software Engineer','Technical Recruiter','Client Strategy, Commercial (EMEA)','Software Consultant','Business Developer']:
            with self.subTest(title=title):
                rows=[]
                self.assertIsNone(classify(job(title=title),NOW,rows))
                self.assertEqual(len(rows),1)
                self.assertFalse(rows[0]['review'])

    def test_entry_java_backend_retained(self):
        for title in ['Junior Java Developer','Java Developer Trainee','Junior Backend Developer','Java Developer Intern']:
            with self.subTest(title=title):
                result=classify(job(title=title),NOW)
                self.assertIsNotNone(result)
                self.assertEqual(result['category'],'Developer')

    def test_generic_junior_requires_java_connection(self):
        rows=[]
        self.assertIsNone(classify(job(title='Junior Software Developer',description='React and TypeScript'),NOW,rows))
        self.assertFalse(rows[0]['review'])
        self.assertEqual(classify(job(title='Junior Software Developer',description='Java and REST API'),NOW)['category'],'Developer')

    def test_developer_support_role_preserved(self):
        self.assertEqual(classify(job(title='Developer Support Engineer'),NOW)['category'],'Support')

    def test_developer_experience_mismatch_not_review(self):
        rows=[]
        self.assertIsNone(classify(job(title='Junior Java Developer',description='3 years of commercial software development'),NOW,rows))
        self.assertFalse(rows[0]['review'])

    def test_qa_experience_entry(self):
        for desc in ['No prior QA experience required','No previous experience required','Sin experiencia','0 years of experience','Fresh graduates welcome']:
            with self.subTest(desc=desc):
                result=classify(job(title='QA Engineer',description=desc),NOW)
                self.assertIsNotNone(result)
                self.assertFalse(result['needs_review'])

    def test_qa_experience_review(self):
        for desc in ['', 'Knowledge of Postman and Selenium', '1 year of QA experience required', '6 months of testing experience', '1-3 years of QA experience', '2 years of QA experience preferred', 'Experiencia de un año en QA']:
            with self.subTest(desc=desc):
                result=classify(job(title='QA Engineer',description=desc),NOW)
                self.assertIsNotNone(result)
                self.assertTrue(result['needs_review'])
                self.assertTrue(result['qa_review'])

    def test_qa_experience_rejection(self):
        for desc in ['2+ years of QA experience required','Minimum 3 years of experience in software testing','18 months of testing experience','More than 1 year of QA experience','2-4 years of QA experience','Mínimo 2 años de experiencia en QA','1.5 years of testing experience']:
            with self.subTest(desc=desc):
                rows=[]
                self.assertIsNone(classify(job(title='Junior QA Engineer',description=desc),NOW,rows))
                self.assertEqual(rows[0]['code'],'QA experience requirement')
                self.assertFalse(rows[0]['review'])

    def test_qa_experience_not_support_experience(self):
        result=classify(job(title='QA Engineer',description='No QA experience required. 3 years of experience in customer support'),NOW)
        self.assertIsNotNone(result)
        self.assertFalse(result['needs_review'])

    def test_qa_transferable_or_optional_experience(self):
        for desc in ['2+ years of professional experience','3 years of experience in IT','Previous experience in Technical Support','Experience with bug reporting and Jira','QA experience is a plus','2 years of QA or technical support experience','3 years of experience in customer service']:
            with self.subTest(desc=desc):
                result=classify(job(title='QA Engineer',description=desc),NOW)
                self.assertIsNotNone(result)
                self.assertFalse(result['needs_review'])

    def test_qa_ambiguous_duration_not_rejected(self):
        result=classify(job(title='QA Engineer',description='2 years of experience required'),NOW)
        self.assertIsNotNone(result)
        self.assertTrue(result['needs_review'])

    def test_qa_professional_experience_rejected(self):
        for desc in ['2+ years of commercial QA experience required','3+ years as a QA Engineer','2+ years of test automation experience required','QA experience: minimum 2 years','3 years of professional experience as a software tester','2 años de experiencia profesional en pruebas de software']:
            with self.subTest(desc=desc):
                rows=[]
                self.assertIsNone(classify(job(title='Junior QA Engineer',description=desc),NOW,rows))
                self.assertEqual(rows[0]['code'],'QA experience requirement')
                self.assertFalse(rows[0]['review'])

    def test_qa_optional_automation_experience_not_rejected(self):
        result=classify(job(title='QA Engineer',description='3 years of test automation experience preferred'),NOW)
        self.assertIsNotNone(result)
        self.assertTrue(result['needs_review'])

    def test_google_jobs_direct_links(self):
        links=google_job_links({'apply_options':[{'link':'https://jobs.example.com/123'},{'link':'https://es.linkedin.com/jobs/view/123'},{'link':'http://example.com/insecure'},{'link':'https://jobs.example.com/123'}]})
        self.assertEqual(len(links),2)
        self.assertEqual(links[0]['name'],'LinkedIn')
        self.assertEqual(links[1]['name'],'jobs.example.com')
        self.assertFalse(links[1]['portal'])
    def test_spanish_index_dates(self):
        self.assertEqual(indexed_date('Hace 2 días',NOW),'2026-12-10T00:00:00+00:00')
        self.assertEqual(indexed_date('Hace 1 mes',NOW),'2026-11-12T00:00:00+00:00')
        self.assertEqual(indexed_date('Ayer',NOW),'2026-12-11T00:00:00+00:00')

    def test_customer_support_search_priority(self):
        for offset in range(10):
            queries=[q for q,location in search_queries(NOW.date()+dt.timedelta(days=offset))]
            self.assertEqual(len(queries),6)
            self.assertEqual(len(set(queries)),6)
            self.assertGreaterEqual(sum(q.startswith('atención al cliente') for q in queries),2)
            self.assertTrue(any(q in queries for q in ('atención al cliente inglés','atención al cliente portugués','atención al cliente freelance remoto','soporte técnico autónomo remoto')))
            self.assertIn('soporte técnico Asturias',queries)
        self.assertNotEqual(search_queries(NOW.date())[-1],search_queries(NOW.date()+dt.timedelta(days=1))[-1])

    def test_spanish_customer_support_titles(self):
        for title in ['Teleoperador Atención al Cliente','Teleoperadora','Agente de servicio al cliente','Gestora de clientes','Auxiliar Administrativo/a de Atención al Cliente']:
            with self.subTest(title=title):
                result=classify(job(title=title,description=''),NOW)
                self.assertIsNotNone(result)
                self.assertEqual(result['category'],'Support')
                self.assertEqual(result['cv'],'Support ES')
                self.assertFalse(result['needs_review'])

    def test_customer_support_prioritized_over_technical(self):
        customer=classify(job(title='Customer Support Agent',description=''),NOW)
        technical=classify(job(title='Technical Support Specialist',description=''),NOW)
        self.assertGreater(customer['score'],technical['score'])

    def test_service_desk_compound_title(self):
        self.assertEqual(classify(job(title='Técnico de ServiceDesk N1'),NOW)['category'],'Support')

    def test_outbound_sales_not_customer_support(self):
        rows=[]
        self.assertIsNone(classify(job(title='Teleoperador de televenta'),NOW,rows))
        self.assertFalse(rows[0]['review'])

    def test_b2b_spain_remote(self):
        result=classify(job(description='Independent contractor. Work from Spain.'),NOW)
        self.assertEqual(result['work_model'],'B2B / contractor')
        self.assertFalse(result['needs_review'])

    def test_b2b_worldwide_remote(self):
        result=classify(job(location='Worldwide',description='Independent contractor. Work from anywhere.'),NOW)
        self.assertEqual(result['geo'],'Remote – Spain/EU')
        self.assertFalse(result['needs_review'])

    def test_b2b_europe_review(self):
        result=classify(job(location='Europe',description='B2B contract'),NOW)
        self.assertEqual(result['work_model'],'B2B / contractor')
        self.assertTrue(result['needs_review'])

    def test_b2b_customers_not_contract(self):
        result=classify(job(description='Provide support for B2B customers and clients.'),NOW)
        self.assertEqual(result['work_model'],'Not specified')

    def test_b2b_us_only_excluded(self):
        rows=[]
        self.assertIsNone(classify(job(location='United States',description='Independent contractor. US only.'),NOW,rows))
        self.assertFalse(rows[0]['review'])

    def test_workplace_format(self):
        for fields,expected in [
            ({'location':'Madrid','remote':False,'description':''},'Not specified'),
            ({'location':'Madrid','workplace_type':'Hybrid'},'Hybrid'),
            ({'location':'Madrid','workplace_type':'OnSite'},'On-site'),
            ({'location':'Madrid','workplace_type':'Remote'},'Remote'),
            ({'title':'Support Specialist (híbrido)','remote':False},'Hybrid'),
            ({'title':'Support Specialist (presencial)','remote':False},'On-site'),
            ({'title':'Support Specialist (100% teletrabajo)'},'Remote'),
            ({'remote':False,'description':'Provide remote troubleshooting for customers'},'Not specified'),
            ({'remote':False,'description':'This is a fully remote role'},'Remote'),
            ({'remote':False,'description':'Remote work is not allowed'},'Not specified'),
        ]:
            with self.subTest(fields=fields):
                self.assertEqual(workplace_format(job(**fields))[0],expected)
    def test_workplace_in_rejected_and_matched(self):
        self.assertEqual(classify(job(workplace_type='Hybrid'),NOW)['workplace'],'Hybrid')
        rows=[]
        classify(job(title='Senior QA Engineer',workplace_type='OnSite'),NOW,rows)
        self.assertEqual(rows[0]['workplace'],'On-site')

    def test_relocation_and_contract_score_preferences(self):
        base=classify(job(location='Oviedo, Spain',remote=False,workplace_type='OnSite',description=''),NOW)
        madrid=classify(job(location='Madrid, Spain',remote=False,workplace_type='Hybrid',description=''),NOW)
        foreign=classify(job(location='Budapest, Hungary',remote=False,workplace_type='OnSite',description='Spanish'),NOW)
        local_same_skills=classify(job(location='Oviedo, Spain',remote=False,workplace_type='OnSite',description='Spanish'),NOW)
        contractor=classify(job(location='Oviedo, Spain',remote=False,workplace_type='OnSite',description='Independent contractor'),NOW)
        self.assertEqual(madrid['relocation'],'required')
        self.assertEqual(madrid['score'],base['score']-6)
        self.assertEqual(foreign['relocation'],'required')
        self.assertEqual(foreign['score'],local_same_skills['score']-12)
        self.assertEqual(contractor['score'],base['score']+10)
        self.assertEqual(contractor['b2b_bonus'],10)
        self.assertFalse(madrid['needs_review'])

    def test_relocation_uncertain_and_remote(self):
        self.assertEqual(relocation_info('Madrid, Spain','Not specified','Spain – relocation'),('possible','Spain'))
        self.assertEqual(relocation_info('Madrid, Spain','Remote','Remote – Spain/EU'),('not_required','Spain'))
        self.assertEqual(relocation_info('Madrid, Spain','Hybrid','Remote – Spain/EU'),('required','Spain'))
        self.assertEqual(relocation_info('Oviedo','Hybrid','Asturias'),('not_required','Spain'))

    def test_description_text_and_safety(self):
        fields=description_fields({'description':'<p>About the role</p><ul><li>Answer tickets &amp; calls</li><li>Use Jira</li></ul><script>alert(1)</script><style>body{color:red}</style>','source':'Example'})
        self.assertIn('About the role',fields['description'])
        self.assertIn('• Answer tickets & calls',fields['description'])
        self.assertIn('• Use Jira',fields['description'])
        self.assertNotIn('alert(1)',fields['description'])
        self.assertNotIn('color:red',fields['description'])
        self.assertEqual(fields['description_source'],'Example')
        self.assertFalse(fields['description_truncated'])
        self.assertEqual(description_fields({'description':'&lt;p&gt;Hello&lt;/p&gt;'})['description'],'Hello')

    def test_description_saved_for_all_screening_results(self):
        text='First paragraph.\n\nSecond paragraph.'
        self.assertEqual(classify(job(description=text),NOW)['description'],text)
        rows=[]
        classify(job(title='Senior QA Engineer',description=text),NOW,rows)
        self.assertEqual(rows[0]['description'],text)

    def test_description_limit_and_empty(self):
        fields=description_fields({'description':'word '*4000})
        self.assertTrue(fields['description_truncated'])
        self.assertLessEqual(len(fields['description']),DESCRIPTION_LIMIT)
        self.assertEqual(description_fields({'description':None})['description'],'')

    def test_explicit_galician_requirement(self):
        rows=[]
        self.assertIsNone(classify(job(title='TELEOPERADOR (H/M/X) DE ATENCION AL CLIENTE CON GALLEGO TURNO NOCTURNO TELETRABAJO'),NOW,rows))
        self.assertEqual(rows[0]['code'],'Language requirement')
        self.assertFalse(rows[0]['review'])
        self.assertIsNotNone(quality_exclusion('Customer Support','Se exige nivel alto de gallego.'))
        self.assertIsNone(quality_exclusion('Customer Support','Gallego valorable, no obligatorio.'))
        self.assertIsNone(quality_exclusion('Customer Support','Office in Galicia.'))

    def test_logistics_operations_excluded_not_technical_support(self):
        rows=[]
        self.assertIsNone(classify(job(title='Gestor/A de Atención al Cliente | Sector Logístico'),NOW,rows))
        self.assertEqual(rows[0]['code'],'Industry mismatch')
        self.assertIsNone(quality_exclusion('Technical Support for Logistics Software','Troubleshoot the SaaS platform.'))

    def test_hotel_operations_excluded_not_software_support(self):
        title='Auxiliar de Operaciones / Mantenimiento y Atención al Cliente'
        desc='En nuestro grupo hotelero buscamos una persona polivalente y resolutiva para apoyar en el funcionamiento diario de nuestros apartamentos turísticos y hoteles.'
        rows=[]
        self.assertIsNone(classify(job(title=title,description=desc),NOW,rows))
        self.assertEqual(rows[0]['code'],'Industry mismatch')
        self.assertFalse(rows[0]['review'])
        self.assertEqual(quality_exclusion('Hotel Receptionist','Guest check-in and check-out.')[0],'Industry mismatch')
        self.assertEqual(quality_exclusion('Customer Service and Operations Assistant','Daily operations of tourist apartments and hotels.')[0],'Industry mismatch')
        for title,desc in [
            ('Technical Support for Hotels','Help hotels troubleshoot their booking software.'),
            ('Soporte de software hotelero','Atención al cliente, hoteles y operaciones.'),
            ('Customer Support Specialist','Support clients in the hospitality industry.'),
            ('Customer Operations Specialist','Support a SaaS platform.'),
        ]:
            with self.subTest(title=title):
                self.assertIsNone(quality_exclusion(title,desc))
        snapshot=apply_snapshot_quality({'jobs':[{'title':'Auxiliar de Operaciones / Mantenimiento y Atención al Cliente','description':'Funcionamiento diario de hoteles.'}]})
        self.assertEqual(snapshot['jobs'],[])
        self.assertEqual(snapshot['rejected'][0]['code'],'Industry mismatch')

    def test_administrative_industry_mismatch(self):
        title='Administrativo/a de Atención al Cliente y Contratación | Tavernes de la Valldigna y Xeraco'
        desc='Gestión y tramitación de contratos, incluyendo altas, bajas, modificaciones, cambios de titularidad. Tramitación de solicitudes relacionadas con acometidas, obras y otros servicios. Gestión de cobros y seguimiento de facturación.'
        rows=[]
        self.assertIsNone(classify(job(title=title,description=desc),NOW,rows))
        self.assertEqual(rows[0]['code'],'Industry mismatch')
        self.assertFalse(rows[0]['review'])
        snapshot=apply_snapshot_quality({'jobs':[{'title':title,'description':desc}]})
        self.assertEqual(snapshot['jobs'],[])
        self.assertEqual(snapshot['rejected'][0]['code'],'Industry mismatch')
        self.assertEqual(quality_exclusion('Administrativo/a de Atención al Cliente','Gestión de reservas de habitaciones de hoteles.')[0],'Industry mismatch')
        for title,desc in [
            ('Administrativo/a de Atención al Cliente','Customer onboarding and support for a SaaS platform.'),
            ('Customer Support Specialist','Resolve billing questions and customer contracts.'),
            ('Administrativo/a de Atención al Cliente','Manage customer documents and contracts.'),
            ('Technical Support for Utilities','Troubleshoot software for water connections and billing.'),
        ]:
            with self.subTest(title=title):
                self.assertIsNone(quality_exclusion(title,desc))

    def test_spanish_support_duties_live_and_snapshot(self):
        title='Atención al Cliente'
        admin='Auxiliar Administrativo/a de Atención al Cliente'
        tasks='Tramitación de contratos, gestión de cobros y archivo de expedientes.'
        cases=[
            (title, tasks, 'rejected'),
            (admin, 'Cambios de titularidad y emisión de facturas.', 'rejected'),
            ('Atencion al cliente', 'Gestion de contratos y gestion de cobros.', 'review'),
            (admin, 'Seguimiento de incidencias y gestión de documentación digital.', 'review'),
            (admin+' y Contratación', '', 'review'),
            (title, 'Trabajo cara al público para promocionar productos.', 'review'),
            ('Teleoperador '+title, 'Resolución de dudas por teléfono. Abrir incidencia y realizar seguimiento.', 'jobs'),
            (title, 'Resolver dudas sobre contratos y facturas.', 'jobs'),
            (title, 'Soporte de software para empresas. '+tasks, 'jobs'),
            (title, 'Gestión documental. Gestión documental.', 'jobs'),
        ]
        for name,desc,bucket in cases:
            with self.subTest(name=name,desc=desc):
                item=job(title=name,description=desc)
                rows=[]
                result=classify(item,NOW,rows)
                if bucket=='jobs':
                    self.assertFalse(result['needs_review'])
                else:
                    self.assertIsNone(result)
                    self.assertEqual(rows[0]['review'],bucket=='review')
                    self.assertTrue(rows[0]['evidence'])
                snapshot=apply_snapshot_quality({'jobs':[item]})
                self.assertEqual(len(snapshot[bucket]),1)
                self.assertEqual(snapshot,apply_snapshot_quality(snapshot))

    def test_removed_jobleads_never_switches_to_unrelated_alternative(self):
        url='https://www.jobleads.com/es/job/asesor--spain--e02f9aa51a2725270131faaeb762d0dfa?utm_source=google_jobs_apply'
        row=job(title='Asesor de Atención al Cliente Remoto con Incentivos',url=url,
                application_links=[{'url':'https://example.com/another-role'}])
        snapshot=apply_snapshot_quality({'jobs':[row]})
        self.assertFalse(snapshot['jobs'])
        self.assertEqual(snapshot['rejected'][0]['code'],'Vacancy unavailable')
        self.assertEqual(snapshot['rejected'][0]['url'],url)
        self.assertEqual(apply_quality_gate(row,JoobleChecker())[0],'Vacancy unavailable')

    def test_public_listing_responses(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        url='https://www.jobleads.com/es/job/role--spain--abc'
        checker=JoobleChecker()
        with patch.object(checker.opener,'open') as get:
            reply=get.return_value.__enter__.return_value
            reply.status=200
            for i,(html,code) in enumerate([
                ('<h1>Support</h1>Lamentablemente, han <b>retirado</b> esta vacante','Vacancy unavailable'),
                ('<h1>Support</h1><script>Han retirado esta vacante</script>',None),
                ('<h1>Unrelated</h1>Support','Availability verification'),
                ('<p>Sign in</p>','Availability verification'),
            ]):
                link=url+str(i)
                reply.geturl.return_value=link
                reply.read.return_value=html.encode()
                row=job(title='Support',url=link,indexed=True)
                decision=apply_quality_gate(row,checker)
                self.assertEqual(decision and decision[0],code)
                self.assertEqual(apply_quality_gate(row),decision)
            get.side_effect=HTTPError(url,410,'Gone',{},None)
            self.assertEqual(apply_quality_gate(job(url=url),checker)[0],'Vacancy unavailable')
            get.side_effect=HTTPError(url,403,'Forbidden',{},None)
            self.assertTrue(apply_quality_gate(job(url=url+'blocked'),checker)[3])
            self.assertTrue(apply_quality_gate(job(url=url+'again'),checker)[3])
            self.assertTrue(apply_quality_gate(job(url='https://www.jobleads.com.example.org/',indexed=True),checker)[3])
            self.assertEqual(get.call_count,6)
            self.assertTrue(apply_quality_gate(job(url=url),JoobleChecker(limit=0))[3])

    def test_partial_timeout_retry_is_bounded(self):
        import collect
        from unittest.mock import patch
        from urllib.error import URLError
        queries=[('soporte técnico Asturias','Spain'),('QA','Spain'),('Java','Spain')]
        with patch.dict(collect.os.environ,{'SERPAPI_KEY':'fixture'}), patch.object(collect,'search_queries',return_value=queries):
            with patch.object(collect,'fetch',side_effect=[TimeoutError(),{},URLError(TimeoutError()),{}]) as fetch:
                failed=[]
                list(collect.indexed_jobs(failed))
                self.assertEqual(fetch.call_count,4)
                self.assertEqual(failed,['QA'])
            with patch.object(collect,'fetch',side_effect=[TimeoutError(),TimeoutError(),{},{}]):
                failed=[]
                list(collect.indexed_jobs(failed))
                self.assertEqual(failed,['soporte técnico Asturias'])

    def test_rolling_retention(self):
        import collect
        def snapshot(days):
            return dict(updated=(NOW+dt.timedelta(days=days)).isoformat(),jobs=[],review=[],rejected=[])
        old=snapshot(0)
        old['jobs']=[job(title='Help Desk',location='Gijón',fresh=True,
                         url='https://www.jobijoba.es/example?utm_source=abc',link_status=collect.TITLE_MATCH)]
        old['review']=[job(title='Soporte',location='Oviedo',url='https://example.com/2',code='Language verification',review=True)]
        first=collect.retain_missing(snapshot(1),old)
        self.assertFalse(first['jobs'][0]['fresh'])
        self.assertEqual(first['review'][0]['code'],'Language verification')
        next_day=collect.retain_missing(snapshot(13),first)
        self.assertEqual(next_day['jobs'][0]['last_seen'],old['updated'])
        expired=collect.retain_missing(snapshot(14),next_day)
        self.assertFalse(expired['jobs'] or expired['review'])
        again=snapshot(2)
        again['jobs']=[job(url='https://www.jobijoba.es/example?utm_source=new')]
        again['rejected']=[job(url='https://example.com/2',code='Vacancy unavailable')]
        collect.retain_missing(again,first)
        self.assertEqual(len(again['jobs']),1)
        self.assertFalse(again['review'])
        self.assertEqual(again['closed_urls'],['https://example.com/2'])
        self.assertEqual(collect.retain_missing(snapshot(3),again)['closed_urls'],again['closed_urls'])

    def test_retention_rechecks_links_and_preserves_partial_warning(self):
        import collect
        from unittest.mock import patch
        old=dict(updated=NOW.isoformat(),jobs=[job(indexed=True,url='https://www.jobleads.com/es/job/test')])
        for status,bucket in [('closed','rejected'),('unverified','review'),(collect.TITLE_MATCH,'jobs')]:
            new=dict(updated=(NOW+dt.timedelta(days=1)).isoformat(),jobs=[],review=[],rejected=[],failed_queries=['Asturias'])
            with patch.object(collect,'check_listing',return_value=status):
                result=apply_snapshot_quality(collect.retain_missing(new,old,JoobleChecker()))
            self.assertEqual(len(result[bucket]),1)
            self.assertEqual(result['failed_queries'],['Asturias'])

    def test_jooble_link_quality(self):
        closed='https://es.jooble.org/SearchResult?closedJob=True&loc=4'
        known='https://es.jooble.org/jdp/-3492522069121888560'
        active='https://es.jooble.org/jdp/123456'
        self.assertEqual(jooble_url_state(closed),'closed')
        self.assertEqual(jooble_url_state(known),'closed')
        self.assertEqual(jooble_url_state(active),'unchecked')
        self.assertEqual(jooble_url_state('https://es.jooble.org/SearchResult?ukw=support'),'not a vacancy link')
        self.assertEqual(jooble_url_state('https://jooble.org.evil.example/jdp/123'),'')
        links=google_job_links({'apply_options':[{'link':active},{'link':'https://jobs.example.com/123'},{'link':closed}]})
        self.assertEqual([x['url'] for x in links],['https://jobs.example.com/123',active])
        row={'title':'Support Specialist','url':active}
        self.assertTrue(apply_quality_gate(row)[3])
        self.assertFalse(apply_quality_gate({'url':known})[3])
        row={'url':active,'application_links':[{'url':'https://jobs.example.com/123'}]}
        self.assertIsNone(apply_quality_gate(row))
        self.assertEqual(row['url'],'https://jobs.example.com/123')

    def test_jooble_checker_closed_redirect_and_block(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        url='https://es.jooble.org/jdp/123'
        checker=JoobleChecker()
        with patch.object(checker.opener,'open',side_effect=HTTPError(url,302,'Moved',{'Location':'/SearchResult?closedJob=True'},None)):
            self.assertEqual(checker.check(url),'closed')
        with patch.object(checker.opener,'open',side_effect=HTTPError(url,403,'Forbidden',{},None)):
            self.assertEqual(checker.check('https://es.jooble.org/jdp/456'),'unverified')
            self.assertTrue(checker.blocked)
        self.assertEqual(checker.check('https://es.jooble.org/jdp/789'),'unverified')

    def test_trabajo_availability(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        reported='https://es.trabajo.org/oferta-5647-88b8b6becb222c2085c4c24dfe16b85a?utm_source=google_jobs_apply'
        other='https://es.trabajo.org/oferta-5136-88b8b6becb222c2085c4c24dfe16b85a'
        self.assertEqual(trabajo_url_state(reported),'reported unavailable')
        self.assertEqual(trabajo_url_state(other),'unchecked')
        self.assertEqual(trabajo_url_state('https://trabajo.org.evil.example/oferta-1-abcd'),'')
        self.assertEqual(apply_quality_gate({'url':reported})[0],'Vacancy unavailable')
        self.assertTrue(apply_quality_gate({'url':other})[3])
        checker=JoobleChecker(limit=1)
        with patch.object(checker.opener,'open',side_effect=HTTPError(other,404,'Not Found',{},None)):
            self.assertEqual(apply_quality_gate({'url':other},checker)[0],'Vacancy unavailable')
        self.assertEqual(checker.requests,1)
        self.assertEqual(checker.check('https://es.jooble.org/jdp/123'),'unverified')
        data=apply_snapshot_quality({'jobs':[{'url':reported},{'url':other}]})
        self.assertEqual(data['jobs'],[])
        self.assertEqual(data['rejected'][0]['code'],'Vacancy unavailable')
        self.assertEqual(data['review'][0]['code'],'Availability verification')

    def test_offline_snapshot_gate(self):
        source={'updated':'original','jobs':[{'title':'Customer Support con gallego','url':'https://example.com/job'},{'title':'Support Specialist','url':'https://es.jooble.org/jdp/123'},{'title':'Customer Support','url':'https://example.com/job2'}],'review':[],'rejected':[]}
        result=apply_snapshot_quality(source)
        self.assertEqual(result['updated'],'original')
        self.assertEqual(len(result['jobs']),1)
        self.assertEqual(result['review'][0]['code'],'Availability verification')
        self.assertEqual(result['rejected'][0]['code'],'Language requirement')


    def test_hardware_infrastructure_exclusion(self):
        rows=[]
        desc='Soporte IT/HelpDesk on-site y remoto. Formación ASIR o equivalente (mínimo). servidores redes seguridad software aplicaciones sistemas de videoconferencia hardware diverso.'
        self.assertIsNone(classify(job(title='Tecnico de soporte',company='La Casa del PC',description=desc),NOW,rows))
        self.assertEqual(rows[0]['code'],'Hardware / infrastructure mismatch')
        self.assertFalse(rows[0]['review'])
        self.assertIn('ASIR',rows[0]['evidence'])
        for title,description in [
            ('Técnico de hardware',''),('Network Support Technician',''),
            ('Técnico de soporte','Reparación de ordenadores e impresoras.'),
            ('IT Support Specialist','Maintenance of servers, networks and hardware.'),
        ]:
            with self.subTest(title=title,description=description):
                self.assertEqual(quality_exclusion(title,description)[0],'Hardware / infrastructure mismatch')
        for title,description in [
            ('Technical Support Specialist','Hardware knowledge is a plus. Troubleshoot software issues.'),
            ('Technical Support Specialist','ASIR o equivalente. Gestión de tickets y resolución de incidencias de software.'),
            ('Application Support Specialist','ASIR; software, servers, networks and hardware knowledge desirable.'),
            ('Soporte de aplicaciones','Conocimientos de redes, servidores y hardware.'),
            ('IT Support Specialist','Install software and troubleshoot login issues.'),
            ('Customer Support','Help users set up hardware and software.'),
            ('Technical Support for Logistics Software','Troubleshoot the SaaS platform.'),
        ]:
            with self.subTest(title=title,description=description):
                self.assertIsNone(quality_exclusion(title,description))
        snapshot={'updated':'unchanged','jobs':[job(title='Tecnico de soporte',company='La Casa del PC',description=desc),job(title='Application Support Specialist',description='ASIR and hardware knowledge')],'review':[],'rejected':[]}
        result=apply_snapshot_quality(snapshot)
        self.assertEqual(result['updated'],'unchanged')
        self.assertEqual(len(result['jobs']),1)
        self.assertEqual(result['rejected'][0]['code'],'Hardware / infrastructure mismatch')

if __name__=='__main__': unittest.main()
