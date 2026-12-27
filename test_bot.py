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

class LoginTests(unittest.TestCase):
    def test_challenge_labels(self):
        for phrase,label in [('Access denied','access_denied'),('Too many requests','rate_limited'),
                             ('Enter your OTP','otp_required'),('Verify your identity','identity_check'),
                             ('Unusual traffic','unusual_traffic'),('Verify you are human','human_check'),
                             ('CAPTCHA','captcha')]:
            self.assertEqual(b.challenge(phrase),label)
        self.assertIsNone(b.challenge('Python developer'))

    def test_session_diagnostics(self):
        from unittest.mock import patch,MagicMock
        from selenium.common.exceptions import TimeoutException
        driver=MagicMock()
        driver.current_url=b.HOME+'/mnjuser/homepage?token=PRIVATE'
        driver.title='PRIVATE account | Naukri'
        driver.find_elements.return_value=[]
        driver.find_element.return_value.text='Access denied PRIVATE'
        wait=MagicMock()
        wait.until.side_effect=lambda f:f(driver)
        def check(raw,reason):
            with patch.dict(b.os.environ,{'NAUKRI_COOKIES':raw}):
                with self.assertRaises(b.StopRun) as e:
                    b.login(driver,wait)
                self.assertEqual(e.exception.args[0]['reason'],reason)
                self.assertNotIn('PRIVATE',str(e.exception))
        check('','missing_cookie_secret')
        check('PRIVATE','invalid_cookie_format')
        check('[]','no_usable_session_cookies')
        raw='[{"name":"session","value":"PRIVATE"}]'
        check(raw,'body_access_denied')
        driver.title='Verify your identity'
        check(raw,'title_identity_check')
        wait.until.side_effect=TimeoutException()
        driver.current_url=b.HOME+'/login?token=PRIVATE'
        check(raw,'login_required_session_not_accepted')
        driver.current_url=b.HOME+'/mnjuser/homepage'
        check(raw,'authenticated_marker_timeout')
