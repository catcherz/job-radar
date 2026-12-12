import datetime as dt
import unittest
from collect import classify, UTC, indexed_date, job_portal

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
        self.assertIsNone(classify(job(description='Fluent German is required'),NOW))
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

if __name__=='__main__': unittest.main()
