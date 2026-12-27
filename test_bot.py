import unittest
import naukri_auto_apply as b
class TestBot(unittest.TestCase):
    def test_fit(self):
        for title,exp,loc,desc,pay,expected in [
            ('Backend Developer','0-3 Yrs','Hyderabad','Python FastAPI SQL','',True),
            ('Graduate Engineer Trainee','0-1 Yrs','Secunderabad','Java and SQL','',True),
            ('NLP Intern','','Remote','NLP and Python','₹ 12,000/month',True),
            ('LLM Intern','','Remote','RAG and LLMs','INR 8000 per month',False),
            ('Python Developer','4-9 Yrs','Hyderabad','Python SQL','',False),
            ('SQL Developer','0-2 Yrs','Remote','Python SQL minimum 2 years','',False),
            ('Senior Python Developer','0-2 Yrs','Remote','Python SQL','',False),
            ('Software Engineer','0-1 Yrs','Mumbai Hybrid','Python SQL','',False),
            ('Software Engineer','0-1 Yrs','Hyderabad','JavaScript CSS','',False),
            ('Backend Intern','','Remote','SQL and Python','',False)]:
            with self.subTest(title=title):
                c=dict(title=title,experience=exp,location=loc,salary=pay,url='')
                self.assertEqual(b.decide(c,desc)=='match',expected)
    def test_id(self):
        self.assertEqual(b.key('/job-listings-python-211226505452?x=1'),'211226505452')
        self.assertFalse(b.trusted('https://naukri.com.other.example/'))
    def test_confirmation(self):
        class Page:
            current_url=b.HOME
            text='Apply'
            def find_element(self,*args): return self
            def find_elements(self,*args): return []
        p=Page()
        self.assertFalse(b.outcome(p))
        p.text='Application submitted successfully!'
        self.assertEqual(b.outcome(p),'confirmation seen')
