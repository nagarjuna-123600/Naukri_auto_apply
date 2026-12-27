"""Run from the repository root. Preview unless explicitly enabled."""
import json, os, re, time
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime, timezone

CFG=json.loads(Path('settings.json').read_text())
HOME='https://www.naukri.com'
LIVE=os.getenv('APPLY_MODE','preview')=='apply'
CARDS=Path('cards.js').read_text()
SKILLS={
 'python':r'python|fastapi|fast api',
 'java':r'java|j2ee',
 'sql':r'sql|mysql|postgresql|ssms|t-sql',
 'backend':r'back[ -]?end|restful|rest apis?|fastapi',
 'ml':r'machine learning|deep learning|ml|scikit-learn|tf-idf',
 'nlp':r'nlp|natural language processing|text classification',
 'llm':r'llms?|generative ai|genai|prompt engineering|chatbots?',
 'rag':r'rag|langchain|faiss|hugging ?face|semantic search|retrieval augmented generation',
 'streamlit':r'streamlit'}
def has(pattern,text):
    return bool(re.search(r'\b(?:'+pattern+r')\b',text,re.I))
def key(url):
    path=urlsplit(url).path.rstrip('/')
    m=re.search(r'-(\d{9,})$',path)
    return m[1] if m else path
def trusted(url):
    u=urlsplit(url)
    return u.scheme=='https' and u.hostname in ('www.naukri.com','naukri.com')
def decide(c,desc):
    title=c['title'].lower()
    text=title+' '+desc+' '+c.get('tags','')
    skills=[k for k,v in SKILLS.items() if has(v,text)]
    if has(r'senior|sr|lead|principal|manager|architect|sales|recruiter|marketing|voice process|support executive|bpo|trainer|faculty|data entry',title):
        return 'excluded role'
    if has('frontend|front-end|mechanical|civil|electrical|non technical|field service|business development|electronics|human resources|accountant|operations executive',title): return 'excluded role'
    if not has(r'engineer|developer|programmer|analyst|software|intern|internship|trainee|scientist|python|java|sql|nlp|ai|ml|llm',title):
        return 'review role'
    if not desc.strip() or len(skills)<2 or not set(skills)&{'python','java','sql','ml','nlp','llm','rag'}:
        return 'insufficient skill evidence'
    loc=c.get('location','')
    if not (any(has(x,loc) for x in CFG['locations']) or
            (CFG['remote'] and has('remote|work from home|wfh',loc) and not has('hybrid',loc))):
        return 'review location'
    intern=has('intern|internship',title) or 'internship-listings-' in c['url']
    exp=c.get('experience','')
    desc=re.sub(r'\b0\s*(?:-|–|to)\s*\d+\+?\s*(?:years?|yrs?)','',desc,flags=re.I)
    if re.search(r'(?<![\d.])[1-9]\d*\+?\s*(?:-|–|to)\s*\d+\s*(?:years?|yrs?)|(?:minimum|min\.?|at least|requires?)\s*[1-9]\d*\+?\s*(?:years?|yrs?)|\b[1-9]\d*\+\s*(?:years?|yrs?)',desc,re.I):
        return 'experience requirement'
    if not (has('freshers?|no experience',exp+' '+desc) or re.match(r'^\s*0\b(?!\.)',exp) or (intern and not exp)):
        return 'review experience'
    if re.match(r'^\s*[1-9]',exp):
        return 'experience requirement'
    if intern:
        pay=c.get('salary','')+' '+desc
        m=re.search(r'(?:₹|INR|Rs\.?|stipend\s*[:\-]?)\s*([\d,]+)(?:\s*[-–]\s*[₹\d, ]+)?\s*(?:/\s*month|per month|monthly|p\.?m\.?)',pay,re.I)
        if not m or int(m[1].replace(',','') or 0)<CFG['minimum_monthly_stipend']:
            return 'review stipend'
    return 'match'

def searches():
    for term in CFG['searches']:
        yield f'{HOME}/{term}-jobs-in-hyderabad-secunderabad?experience=0'
        if CFG['remote']:
            yield f'{HOME}/{term}-jobs?experience=0&wfhType=remote'
    for term in CFG['internships']:
        yield f'{HOME}/internship/{term}-internship-in-hyderabad'
        yield f'{HOME}/{term}-internship-jobs?jobtype=Internship&experience=0'

def save(file,obj):
    tmp=Path(file+'.tmp')
    tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False))
    tmp.replace(file)
def read(file):
    data=json.loads(Path(file).read_text())
    if not isinstance(data,dict):
        raise ValueError('Invalid history')
    return data

class StopRun(Exception): pass
def visible(d,selector):
    return [e for e in d.find_elements('css selector',selector) if e.is_displayed()]
# Only fixed labels enter logs. Never record page text, arbitrary titles or URLs.
CHECKS = (
    ('access_denied', r'\baccess denied\b'),
    ('rate_limited', r'\btoo many requests\b'),
    ('unusual_traffic', r'\bunusual traffic\b'),
    ('otp_required', r'\benter (?:the |your )?(?:otp|one.time password)\b'),
    ('identity_check', r'\bverify your identity\b'),
    ('human_check', r'\bverify (?:that )?you are (?:a )?human\b'),
    ('captcha', r'\b(?:re)?captcha\b'),
)

def challenge(text):
    return next((label for label, pattern in CHECKS if re.search(pattern,text,re.I)),None)

def title_label(d):
    title=getattr(d,'title','') or ''
    return challenge(title) or ('login' if re.search(r'\blog[ -]?in\b',title,re.I)
                                else 'naukri' if 'naukri' in title.lower() else 'other')

def body(d):
    if not trusted(d.current_url):
        raise StopRun('unexpected_domain')
    s=d.find_element('tag name','body').text
    reason=challenge(getattr(d,'title','') or '')
    if reason:
        raise StopRun('title_'+reason)
    reason=challenge(s)
    if reason:
        raise StopRun('body_'+reason)
    if visible(d,'iframe[src*="captcha"], input[name*="captcha" i], [role="dialog"] [class*="captcha" i]'):
        raise StopRun('visible_captcha_control')
    if visible(d,'input[autocomplete="one-time-code"], input[name="otp" i]'):
        raise StopRun('visible_otp_control')
    return s

def authenticated(d):
    return bool(visible(d,'.nI-gNb-drawer__icon, .nI-gNb-drawer__bars, a[href*="/mnjuser/profile"], a[href*="/mnjuser/homepage"], .nI-gNb-drawer__icon-img'))
def login(d,wait):
    from selenium.common.exceptions import TimeoutException, WebDriverException
    stage='read_session'
    loaded=0
    diagnostic={'stage':stage,'cookies_loaded':0}
    try:
        raw=os.getenv('NAUKRI_COOKIES','').strip()
        if not raw:
            raise StopRun('missing_cookie_secret')
        cookies=json.loads(raw)
        if not isinstance(cookies,list) or not all(isinstance(c,dict) for c in cookies):
            raise StopRun('invalid_cookie_format')
        stage='open_home'
        d.get(HOME)
        if not trusted(d.current_url):
            raise StopRun('unexpected_domain')
        stage='load_session'
        for c in cookies:
            if str(c.get('domain','')).lstrip('.') not in ('','naukri.com','www.naukri.com'):
                continue
            if not isinstance(c.get('name'),str) or not isinstance(c.get('value'),str):
                raise StopRun('invalid_cookie_fields')
            if c.get('expiry') and float(c['expiry'])<=time.time():
                continue
            d.add_cookie({k:v for k,v in c.items() if k in ('name','value','path','domain','secure','httpOnly')})
            loaded+=1
        if not loaded:
            raise StopRun('no_usable_session_cookies')
        stage='verify_session'
        d.get(HOME+'/mnjuser/homepage')
        wait.until(lambda x: body(x) and '/mnjuser/' in urlsplit(x.current_url).path and authenticated(x))
        return
    except StopRun as error:
        reason=str(error)
    except TimeoutException:
        reason='page_timeout' if stage!='verify_session' else 'authenticated_marker_timeout'
    except (TypeError,ValueError,OverflowError):
        reason='invalid_cookie_format'
    except WebDriverException:
        reason='browser_error'
    diagnostic.update(stage=stage,reason=reason,cookies_loaded=loaded)
    try:
        path=urlsplit(d.current_url).path.lower()
        route='login' if 'login' in path else 'member' if '/mnjuser/' in path else 'other'
        diagnostic.update(route=route,title_category=title_label(d))
        if reason=='authenticated_marker_timeout' and (route=='login' or visible(d,'input[type=password]')):
            diagnostic['reason']='login_required_session_not_accepted'
    except WebDriverException:
        pass
    raise StopRun(diagnostic) from None

def results(d):
    s=body(d)
    cards=d.execute_script(CARDS)
    if cards: return cards
    if re.search('no jobs found|no results found|no matching jobs',s,re.I):
        return 'empty'
    return False

def details(d):
    s=body(d)
    if '/job-listings-' not in d.current_url and '/internship-listings-' not in d.current_url:
        return False
    for el in visible(d,'.job-desc, [class*="styles_JDC__"], [class*="job-description"], [itemprop="description"]'):
        if len(el.text)>60: return el.text
    m=re.search(r'(?im)^(?:job description|about the internship|roles and responsibilities)\s*\n(.{60,})',s,re.S)
    if m: return re.split(r'(?im)^(?:similar jobs|recommended jobs|about company|jobs you might be interested in)',m[1])[0]
    return False

def outcome(d):
    s=body(d)
    if re.search(r'(?im)^\s*(?:application submitted successfully|you have successfully applied(?: to this job)?|successfully applied|you have applied successfully)[!. ]*$',s):
        return 'confirmation seen'
    if visible(d,'[role=dialog] input, [role=dialog] textarea, .chatbot_Drawer, [class*="chatbot"] textarea'):
        return 'questions pending'
    return False

def main():
    from selenium import webdriver
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.common.exceptions import TimeoutException
    history=read('applied_jobs.json')
    manual=read('manual_apply_jobs.json')
    seen={key(u) for u in history}
    seen.update(key(u) for u,v in manual.items() if v.get('attempted'))
    report=dict(mode='apply' if LIVE else 'preview',searches=[],jobs=[],confirmed=0,clicks=0)
    def flush():
        save('report.json',report)
        print('Applied this session :',report['confirmed'],flush=True)
    opts=webdriver.ChromeOptions()
    opts.add_argument('--headless=new')
    opts.add_argument('--window-size=1440,1000')
    opts.page_load_strategy='eager'
    d=webdriver.Chrome(options=opts)
    wait=WebDriverWait(d,35,poll_frequency=1)
    d.set_page_load_timeout(60)
    try:
        if LIVE: login(d,wait)
        groups=[]
        for url in searches():
            group=[]
            groups.append(group)
            record={'url':url}
            report['searches'].append(record)
            try:
                d.get(url)
                cards=wait.until(results)
                record['count']=0 if cards=='empty' else len(cards)
                if cards!='empty':
                    for c in cards:
                        u=c['url'].split('?')[0]
                        if not trusted(u) or not urlsplit(u).path.startswith(('/job-listings-','/internship-listings-')) or key(u) in seen: continue
                        c['url']=u
                        seen.add(key(u))
                        group.append(c)
            except TimeoutException:
                record['error']='page or listing selectors timed out'
            record['page']=urlsplit(d.current_url).path
            print(record,flush=True)
            save('report.json',report)
            time.sleep(2)
        if not any(x.get('count') for x in report['searches']):
            raise StopRun('No listings detected. Inspect report before applying.')
        from itertools import zip_longest
        for group in groups:
            group.sort(key=lambda c: not bool(re.match(r'0\b|fresher',c['experience'],re.I)))
        candidates=[c for row in zip_longest(*groups) for c in row if c][:CFG['max_details']]
        for c in candidates:
            if report['clicks']>=CFG['max_clicks']: break
            u=c['url']
            report['jobs'].append(c)
            try:
                d.get(u)
                desc=wait.until(details)
                if key(d.current_url)!=key(u):
                    c['status']='redirected'
                    continue
                c['status']=decide(c,desc)
                if c['status']!='match' or not LIVE: continue
                if not authenticated(d): raise StopRun('Cannot verify login on job page')
                if visible(d,'[role=dialog]') or re.search(r'(?im)^\s*(already applied|applied|apply on company (site|website)|login to apply|job expired)\s*$',body(d)):
                    c['status']='review page'
                    continue
                buttons=[e for e in visible(d,'button') if e.text.strip().lower()=='apply' and e.is_enabled()]
                if len(buttons)!=1:
                    c['status']='review apply button'
                    continue
                manual[u]={'title':c['title'],'attempted':True,'reason':'submission uncertain'}
                save('manual_apply_jobs.json',manual)
                c['status']='submission uncertain'
                report['clicks']+=1
                buttons[0].click()
                result=WebDriverWait(d,15).until(outcome)
                c['status']=result
                if result=='confirmation seen':
                    history[u]=dict(title=c['title'],url=u,applied_at=datetime.now(timezone.utc).isoformat())
                    save('applied_jobs.json',history)
                    report['confirmed']+=1
                    del manual[u]
                else: manual[u]['reason']=result
                save('manual_apply_jobs.json',manual)
            except TimeoutException:
                c.setdefault('status','detail timeout')
            finally:
                save('report.json',report)
            time.sleep(2)
        if candidates and all(c.get('status')=='detail timeout' for c in candidates):
            raise StopRun('Job descriptions unavailable')
    except StopRun as error:
        report['stop']=error.args[0]
        print('Run stopped',json.dumps(report['stop']),flush=True)
        raise
    finally:
        flush()
        d.quit()
if __name__=='__main__':
    main()
