"""
Naukri Auto-Apply Bot  v2.0  —  Clean Rewrite
===============================================
Sections:
  Section 0  — Newly arrived jobs & internships (last 24 hrs, Hyderabad + WFH)
  Section 1  — Hyderabad jobs        (last 24 hrs)
  Section 2  — Hyderabad internships (last 24 hrs)
  Section 3  — Remote / WFH jobs     (last 24 hrs)
  Section 4  — Remote / WFH internships (last 24 hrs)

Features:
  Cookie-based login (fast + reliable)
  Location check on actual job page (Hyderabad or WFH only)
  Full-page skill match before applying
  Non-IT job filter
  Multi-step form filler (CTC, notice period, cover letter)
  Save to Naukri Saved Jobs when job redirects externally
  Duplicate prevention via applied_jobs.json
  Daily name alternation to keep profile "recently updated"
  Runs every 4 hrs via GitHub Actions
"""

from urllib.parse import urlsplit
from selenium.common.exceptions import WebDriverException
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException,
    ElementClickInterceptedException, StaleElementReferenceException
)
from webdriver_manager.chrome import ChromeDriverManager
import re, time, logging, json, os, schedule
from datetime import datetime, date
try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False
    log_placeholder = None


# ═══════════════════════════════════════════════════════════════
#  CONFIG
# ═══════════════════════════════════════════════════════════════
CONFIG = {
    # ── Login ────────────────────────────────────────────────────
    "email":    os.getenv("NAUKRI_EMAIL",    "pulabalanagarjuna07@gmail.com"),
    "password": os.getenv("NAUKRI_PASSWORD", "your_password"),

    # ── Search ───────────────────────────────────────────────────
    "location": "Hyderabad",

    "search_keywords": [
        "Java Developer",
        "Python Developer",
        "SQL Developer",
        "Software Engineer",
        "Associate Software Engineer",
        "Data Analyst",
        "AI ML Engineer",
        "Machine Learning Engineer",
    ],

    "internship_keywords": [
        "Java Intern",
        "Python Intern",
        "SQL Intern",
        "AIML Intern",
        "Data Analyst Intern",
        "Software Engineer Intern",
    ],

    # ── Skill filter ─────────────────────────────────────────────
    "required_skills": [
        "java", "python", "sql", "mysql", "postgresql",
        "software engineer", "associate software engineer",
        "software developer", "java developer", "python developer",
        "sql developer", "junior developer",
        "langchain", "rag", "huggingface", "faiss", "streamlit",
        "machine learning", "deep learning",
        "artificial intelligence", "natural language processing", "nlp",
        "data analyst", "data science",
        "it fresher", "software fresher", "tech fresher",
        "it trainee", "software trainee", "developer trainee",
        "it intern", "software intern", "developer intern",
        "computer science", "information technology",
    ],

    # ── Exclude keywords ─────────────────────────────────────────
    "exclude_keywords": [
        "senior", "lead", "manager", "architect", "principal",
        "web developer", "frontend developer", "front-end developer",
        "backend developer", "back-end developer",
        "full stack developer", "fullstack developer", "full stack engineer", "fullstack engineer",
        "sales", "marketing", "hr ", "human resource", "recruiter",
        "accountant", "accounting", "finance", "financial",
        "content writer", "content writing", "copywriter",
        "digital marketing", "seo", "social media",
        "customer support", "customer care", "customer service",
        "telecaller", "telesales", "bpo", "voice process",
        "data entry", "back office", "back-office",
        "field sales", "field executive", "field officer",
        "civil engineer", "mechanical engineer", "electrical engineer",
        "hardware engineer", "network engineer", "field engineer",
        "site engineer", "site supervisor",
        "electronics engineer", "embedded engineer",
        "production engineer", "manufacturing engineer",
        "automobile engineer", "aeronautical engineer",
        "teacher", "trainer", "faculty", "professor", "lecturer",
        "doctor", "nurse", "pharmacist", "medical",
        "legal", "lawyer", "advocate", "compliance",
        "logistics", "supply chain", "warehouse", "delivery",
        "chef", "cook", "hospitality", "hotel",
        "graphic designer", "ui designer", "ux designer",
        "interior designer", "fashion designer",
        "business development", "bd executive",
        "relationship manager", "bank", "banking",
        "insurance", "loan", "investment",
        "operations executive", "operations manager",
        "chemical engineer", "biotech", "biotechnology",
        "automobile", "automotive", "instrumentation",
        "mechanical", "electrical maintenance", "plumber",
        "welding", "fitter", "quality control",
        "embedded", "vlsi", "iot engineer",
        "dotnet developer", ".net developer", "react developer",
        "angular developer", "vue developer", "node developer",
    ],

    # ── Non-IT signals (checked on full job page) ─────────────────
    "non_it_signals": [
        "mechanical engineer", "electrical engineer", "electronics engineer",
        "civil engineer", "chemical engineer", "automobile engineer",
        "production engineer", "manufacturing engineer", "instrumentation",
        "electrical maintenance", "plumber", "fitter", "welding",
    ],

    # ── Form answers ─────────────────────────────────────────────
    "current_ctc":        "3",
    "expected_ctc":       "3",
    "notice_period_days": 15,
    "cover_letter":       None,

    # ── Internship ───────────────────────────────────────────────
    "min_stipend": 10000,

    # ── Limits ───────────────────────────────────────────────────
    "max_apply_per_search": 10,
    "action_delay":          2,

    # ── Files ────────────────────────────────────────────────────
    "applied_log":          "applied_jobs.json",
    "manual_log":           "manual_apply_jobs.json",
    "profile_flag":         "profile_updated_date.txt",

    # ── Groq AI ──────────────────────────────────────────────────
    "groq_api_key":         os.getenv("GROQ_API_KEY", ""),
    "groq_model":           "openai/gpt-oss-20b",
    "ai_match_threshold":   7,   # Score out of 10 — apply if >= this
}


# ═══════════════════════════════════════════════════════════════
#  Logging
# ═══════════════════════════════════════════════════════════════
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("naukri_bot.log"),
    ],
)
log = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════
#  JSON helpers
# ═══════════════════════════════════════════════════════════════
def load_json(path):
    if os.path.exists(path):
        try:
            content = open(path).read().strip()
            return json.loads(content) if content else {}
        except (json.JSONDecodeError, ValueError):
            log.warning(f"  {path} was corrupt — starting fresh")
    return {}

def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)




# ═══════════════════════════════════════════════════════════════
#  Groq AI — Smart job matching + custom cover letter
# ═══════════════════════════════════════════════════════════════

CANDIDATE_PROFILE = """
Name         : Nagarjuna Pulabala
Degree       : B.Tech CSE (AI & ML) — BVRIT Hyderabad, 2026
Experience   : Fresher (0 years)
Location     : Hyderabad
Core Skills  : Python, Java, SQL, MySQL, PostgreSQL
AI/ML Skills : Machine Learning, Deep Learning, NLP, LangChain,
               RAG, HuggingFace, FAISS, Streamlit
Roles Seeking: Python Developer, Java Developer, Data Analyst,
               AI/ML Engineer, Software Engineer, SQL Developer
"""

_groq_client = None

def get_groq_client():
    global _groq_client
    if _groq_client is None and GROQ_AVAILABLE and CONFIG["groq_api_key"]:
        _groq_client = Groq(api_key=CONFIG["groq_api_key"])
    return _groq_client


def ai_job_match(job_title, job_description):
    """
    Uses Groq LLM to evaluate if the job is a good fit.
    Returns (score: int, reason: str)
    Score 1-10: >= threshold means apply, < threshold means skip.
    Falls back to True (apply) if Groq is unavailable.
    """
    client = get_groq_client()
    if not client:
        raise StopRun("Groq unavailable. Check GROQ_API_KEY.")

    prompt = f"""You are a job matching assistant. Evaluate if the job below is a good fit for this candidate.

CANDIDATE PROFILE:
{CANDIDATE_PROFILE}

JOB TITLE: {job_title}

JOB DESCRIPTION:
{job_description[:2000]}

Rate the match from 1-10 where:
10 = Perfect match
7-9 = Good match, apply
4-6 = Partial match, borderline
1-3 = Poor match, skip

Rules:
- Score >= 7 means the bot should apply
- Score < 7 means the bot should skip
- If job requires senior/lead/manager experience, score 1
- If job is non-IT (mechanical, sales, HR, etc.), score 1
- If job matches candidate skills well, score 7-10

Respond in EXACTLY this format (no other text):
SCORE: <number>
REASON: <one line reason>"""

    try:
        response = client.chat.completions.create(
            model=CONFIG["groq_model"],
            messages=[{"role": "user", "content": prompt}],
            max_completion_tokens=2048, reasoning_effort="low",
            temperature=0.1,
        )
        if response.choices[0].finish_reason != "stop":
            raise ValueError("Incomplete score")
        text = response.choices[0].message.content.strip()
        lines = text.splitlines()
        score_line  = next((l for l in lines if l.startswith("SCORE:")),  "SCORE: 5")
        reason_line = next((l for l in lines if l.startswith("REASON:")), "REASON: No reason")
        score = int(re.fullmatch(r"SCORE:\s*(10|[0-9])(?:/10)?", score_line.strip()).group(1))
        reason = reason_line.replace("REASON:", "").strip()
        return score, reason
    except Exception as e:
        raise StopRun("Groq matching failed: " + type(e).__name__) from None


def ai_cover_letter(job_title, job_description):
    """
    Uses Groq to generate a custom cover letter for the job.
    Returns cover letter string or None if unavailable.
    """
    client = get_groq_client()
    if not client:
        return None

    prompt = f"""Write a short, professional cover letter for this job application.

CANDIDATE PROFILE:
{CANDIDATE_PROFILE}

JOB TITLE: {job_title}

JOB DESCRIPTION:
{job_description[:1500]}

Instructions:
- Keep it under 100 words
- Mention 2-3 relevant skills from candidate profile that match the job
- Sound enthusiastic but professional
- Do NOT include subject line or date
- Start directly with "I am..."
- End with "Thank you for your consideration."

Write ONLY the cover letter, nothing else."""

    try:
        response = client.chat.completions.create(
            model=CONFIG["groq_model"],
            messages=[{"role": "user", "content": prompt}],
            max_completion_tokens=2048, reasoning_effort="low",
            temperature=0.4,
        )
        return response.choices[0].message.content.strip() if response.choices[0].finish_reason == "stop" else None
    except Exception as e:
        log.warning(f"  [AI] Cover letter error: {e}")
        return None

# ═══════════════════════════════════════════════════════════════
#  Browser setup
# ═══════════════════════════════════════════════════════════════
def create_driver():
    options = webdriver.ChromeOptions()
    is_ci = os.getenv("GITHUB_ACTIONS") == "true" or os.getenv("CI") == "true"

    if is_ci:
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-software-rasterizer")
        log.info("  [driver] Headless mode (GitHub Actions)")
    else:
        options.add_argument("--start-maximized")
        log.info("  [driver] Visible mode (local)")

    options.add_argument("--disable-notifications")
    driver = webdriver.Chrome(options=options)
    driver.search_errors = driver.readable_searches = 0
    driver.diagnostic_seen = set()
    driver.set_page_load_timeout(30)
    driver.implicitly_wait(0)
    return driver


# ═══════════════════════════════════════════════════════════════
#  Login — cookie first, fallback to email/password
# ═══════════════════════════════════════════════════════════════
HOME = "https://www.naukri.com"
ENTRY_URL = HOME
CARDS = """return Array.from(document.querySelectorAll(
 '.cust-job-tuple a.title, .srp-jobtuple-wrapper a.title, [data-job-id] a.title, main a[href*="/job-listings-"], main a[href*="/internship-listings-"]'
)).filter(a=>a.innerText.trim() && a.href).map(a=>{
 const c=a.closest('.cust-job-tuple,.srp-jobtuple-wrapper,[data-job-id],article');
 const field=s=>c?.querySelector(s)?.innerText.trim()||'';
 return {url:a.href,title:a.innerText.trim(),company:field('.comp-name'),
 location:field('.locWdth,.loc-wrap'),experience:field('.expwdth,.exp-wrap'),
 snippet:field('.job-desc'),tags:field('.tags-gt'),salary:field('.sal-wrap,.stipend,.salary')};
});
"""
def key(url):
    path = urlsplit(url).path.rstrip("/")
    m = re.search(r"-(\d{9,})$", path)
    return m[1] if m else path


def trusted(url):
    u = urlsplit(url)
    return (
        u.scheme == "https"
        and u.username is None
        and u.port in (None, 443)
        and u.hostname in ("www.naukri.com", "naukri.com")
    )


class StopRun(Exception):
    pass


def visible(d, selector):
    return [e for e in d.find_elements("css selector", selector) if e.is_displayed()]


# Only fixed labels enter logs. Never record page text, arbitrary titles or URLs.
CHECKS = (
    ("access_denied", r"\baccess denied\b"),
    ("rate_limited", r"\btoo many requests\b"),
    ("unusual_traffic", r"\bunusual traffic\b"),
    ("otp_required", r"\benter (?:the |your )?(?:otp|one.time password)\b"),
    ("identity_check", r"\bverify your identity\b"),
    ("human_check", r"\bverify (?:that )?you are (?:a )?human\b"),
    ("captcha", r"\b(?:re)?captcha\b"),
)


def challenge(text):
    return next(
        (label for label, pattern in CHECKS if re.search(pattern, text, re.I)), None
    )


def title_label(d):
    title = getattr(d, "title", "") or ""
    return challenge(title) or (
        "login"
        if re.search(r"\blog[ -]?in\b", title, re.I)
        else "naukri" if "naukri" in title.lower() else "other"
    )


def body(d):
    if not trusted(d.current_url):
        raise StopRun("unexpected_domain")
    s = d.find_element("tag name", "body").text
    reason = challenge(getattr(d, "title", "") or "")
    if reason:
        raise StopRun("title_" + reason)
    reason = challenge(s)
    if reason:
        raise StopRun("body_" + reason)
    if visible(
        d,
        'iframe[src*="captcha"], input[name*="captcha" i], [role="dialog"] [class*="captcha" i]',
    ):
        raise StopRun("visible_captcha_control")
    if visible(d, 'input[autocomplete="one-time-code"], input[name="otp" i]'):
        raise StopRun("visible_otp_control")
    return s


def authenticated(d):
    if visible(d, "input[type=password]"):
        return False
    return bool(
        visible(
            d,
            '.nI-gNb-drawer__icon-img, a[href*="/mnjuser/profile"], .nI-gNb-drawer__icon, a[href*="/logout"], [data-testid="profile-avatar"]',
        )
    )


def credentials_page(d):
    body(d)
    u = urlsplit(d.current_url)
    if (
        u.hostname != "www.naukri.com"
        or u.port not in (443, None)
        or u.path.rstrip("/") not in ("/nlogin/login", "/login", "")
    ):
        raise StopRun("Unexpected login destination. No credentials entered.")
    user = visible(
        d,
        '#usernameField, input[autocomplete=username], input[type=email], input[placeholder*="Email" i]',
    )
    password = visible(d, "#passwordField, input[type=password]")
    if (
        len(user) == len(password) == 1
        and user[0].is_enabled()
        and password[0].is_enabled()
    ):
        return user[0], password[0]
    return False


def signed_in(d):
    text = body(d)
    if re.search(
        r"(?i)(?:incorrect|invalid|wrong) (?:email|username|password|credentials|login)|password is incorrect|account (?:is )?locked|too many (?:failed )?attempts",
        text,
    ):
        raise StopRun("Credentials rejected or account locked. Check GitHub secrets.")
    return authenticated(d)


def session_cookies():
    raw = os.getenv("NAUKRI_COOKIES", "").strip()
    if not raw:
        return
    try:
        cookies = json.loads(raw)
    except ValueError:
        log.warning("Invalid NAUKRI_COOKIES JSON")
        return
    if not isinstance(cookies, list):
        return
    for item in cookies:
        if not isinstance(item, dict):
            continue
        domain = item.get("domain", "")
        if domain not in ("", "naukri.com", ".naukri.com", "www.naukri.com", ".www.naukri.com"):
            continue
        if not all(isinstance(item.get(k), str) and item[k] for k in ("name", "value")):
            continue
        cookie = {k: item[k] for k in ("name", "value", "path", "secure", "httpOnly") if k in item}
        if domain:
            cookie["domain"] = domain
        expiry = item.get("expiry", item.get("expirationDate"))
        if expiry is not None:
            try:
                cookie["expiry"] = int(float(expiry))
            except (ValueError, TypeError, OverflowError):
                continue
            if cookie["expiry"] <= time.time():
                continue
        if item.get("sameSite") in ("Strict", "Lax", "None"):
            cookie["sameSite"] = item["sameSite"]
        yield cookie


def cookie_login(d, wait):
    cookies = list(session_cookies())
    if not cookies:
        return False
    loaded = 0
    for cookie in cookies:
        if not trusted(d.current_url):
            raise StopRun("unexpected_domain")
        try:
            d.add_cookie(cookie)
            loaded += 1
        except (WebDriverException, ValueError, TypeError, AssertionError):
            continue
    log.info("Session cookies loaded: %d", loaded)
    if not loaded:
        return False
    navigate(d, HOME + "/mnjuser/homepage", "session")

    def session_state(browser):
        body(browser)
        path = urlsplit(browser.current_url).path
        if "/login" in path or visible(browser, "input[type=password]"):
            return "signed_out"
        if path.startswith("/mnjuser/") and authenticated(browser):
            return "verified"
        return False

    try:
        verified = wait.until(session_state) == "verified"
    except TimeoutException:
        body(d)
        verified = False
    if not verified:
        d.delete_all_cookies()
    return verified


def open_entry(d, wait):
    try:
        navigate(d, ENTRY_URL, 'entry')
        wait.until(lambda browser: trusted(browser.current_url))
    except TimeoutException:
        raise StopRun("Naukri login page timed out. Login stopped.") from None
    body(d)


def login(d):
    wait = WebDriverWait(d,30,ignored_exceptions=(StaleElementReferenceException,))
    if os.getenv("NAUKRI_COOKIES"):
        open_entry(d, wait)
    if cookie_login(d, wait):
        log.info("Cookie login verified")
        return
    log.info("No verified cookie session. Trying email and password.")

    email = os.getenv("NAUKRI_EMAIL", "").strip()
    password = os.getenv("NAUKRI_PASSWORD", "")
    if not email or not password or password == "your_password":
        raise StopRun("Set NAUKRI_EMAIL and NAUKRI_PASSWORD in Actions secrets.")
    stage = "opening login form"
    try:
        navigate(d, HOME + "/nlogin/login", "login")
        username, pw = wait.until(credentials_page)
        form = pw.find_elements("xpath", "ancestor::form[1]")
        scope = form[0] if form else d
        if form and not trusted(scope.get_attribute("action") or d.current_url):
            raise StopRun("Unexpected form destination")
        username.clear()
        username.send_keys(email)
        pw.clear()
        pw.send_keys(password)
        stage = "locating Login button"

        def submit_button(browser):
            if not credentials_page(browser):
                return False
            controls = visible(scope, "button,input[type=submit]")
            buttons = [
                b
                for b in controls
                if b.is_enabled()
                and (b.text or b.get_attribute("value") or "").strip().lower()
                in ("login", "log in", "sign in")
            ]
            return buttons[0] if len(buttons) == 1 else False

        button = wait.until(submit_button)
        target = button.get_attribute("formaction")
        if target and not trusted(target):
            raise StopRun("Unexpected login target")
        stage = "verifying authenticated account controls"
        button.click()
        wait.until(signed_in)
        log.info("Credential login verified")
    except TimeoutException:
        raise StopRun(
            "Timed out " + stage + " (title category " + title_label(d) + ")"
        ) from None
    except WebDriverException as exc:
        raise StopRun(stage + ": " + type(exc).__name__) from None


def results(d):
    s = body(d)
    if "/nlogin/login" in d.current_url or visible(d,"input[type=password]"):
        raise StopRun("Session expired during search")
    if re.search(r"(?im)^\s*(?:no jobs found|no results found|no matching jobs)\b", s):
        return "empty"
    cards = d.execute_script(CARDS)
    if cards:
        return cards
    return False


def outcome(d):
    s = body(d)
    if re.search(
        r"(?im)^\s*(?:application submitted successfully|you have successfully applied(?: to this job)?|successfully applied|you have applied successfully)[!. ]*$",
        s,
    ):
        return "confirmation seen"
    if visible(
        d,
        '[role=dialog] input, [role=dialog] textarea, .chatbot_Drawer, [class*="chatbot"] textarea',
    ):
        return "questions pending"
    return False


def dismiss_popups(driver):
    XPATHS = [
        "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'skip')]",
        "//a[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'skip')]",
        "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'maybe later')]",
        "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'not now')]",
        "//button[normalize-space(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'))='later']",
        "//*[contains(@class,'close-btn') or contains(@class,'closeBtn') or contains(@class,'crossIcon')]",
        "//*[contains(@class,'modal-close') or contains(@class,'modalClose') or contains(@class,'overlayClose')]",
        "//button[@aria-label='Close' or @aria-label='close' or @aria-label='Dismiss']",
        "//*[@data-testid='modal-close'] | //*[@data-testid='close-button']",
        "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'accept')]",
        "//button[normalize-space(text())='×' or normalize-space(text())='✕']",
    ]
    dismissed = 0
    for _ in range(3):
        found = False
        for xpath in XPATHS:
            try:
                for el in driver.find_elements(By.XPATH, xpath):
                    if el.is_displayed() and el.is_enabled():
                        driver.execute_script("arguments[0].click();", el)
                        time.sleep(0.5)
                        dismissed += 1
                        found = True
                        break
                if found:
                    break
            except Exception:
                continue
        if not found:
            break
    try:
        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
    except Exception:
        pass
    return dismissed


# ═══════════════════════════════════════════════════════════════
#  Filters
# ═══════════════════════════════════════════════════════════════
def is_valid_location(driver):
    """Returns True only if job page shows Hyderabad or WFH/Remote."""
    ALLOWED = ["hyderabad", "work from home", "remote", "hybrid", "wfh", "telangana"]
    try:
        for sel in [
            "//*[contains(@class,'location')]",
            "//*[contains(@class,'loc')]",
            "//*[@data-qa='job-location']",
        ]:
            for el in driver.find_elements(By.XPATH, sel):
                txt = el.text.strip().lower()
                if not txt or len(txt) < 3:
                    continue
                if any(a in txt for a in ALLOWED):
                    log.info(f"  [location] ✅ {el.text.strip()}")
                    return True
                log.info(f"  [location] ❌ Wrong: {el.text.strip()} — skip")
                return False
    except Exception:
        pass
    return True  # allow if can't read location


def is_matching_job(title, page_text=""):
    """Checks required skills and exclude keywords."""
    tl = title.lower()
    pt = page_text.lower()

    # Exclude check on title
    for ex in CONFIG["exclude_keywords"]:
        if ex.lower() in tl:
            log.info(f"  [filter] Excluded '{ex}': {title}")
            return False

    # Non-IT signal on full page
    for sig in CONFIG["non_it_signals"]:
        if sig in pt:
            log.info(f"  [filter] Non-IT signal '{sig}': {title}")
            return False

    # Required skill check on title + full page
    for skill in CONFIG["required_skills"]:
        if skill.lower() in tl or skill.lower() in pt:
            return True

    log.info(f"  [filter] No skill match: {title}")
    return False


def extract_stipend(text):
    if not text:
        return 0
    t = text.lower().replace(",", "").replace("₹", "").replace("inr", "")
    if "unpaid" in t:
        return 0
    m = re.search(r"(\d+(?:\.\d+)?)\s*k", t)
    if m:
        return int(float(m.group(1)) * 1000)
    nums = re.findall(r"\d+", t)
    return int(nums[0]) if nums else 0


# ═══════════════════════════════════════════════════════════════
#  Application form handler
# ═══════════════════════════════════════════════════════════════
def _fill_text(driver, el, value):
    try:
        driver.execute_script("arguments[0].scrollIntoView(true);", el)
        el.click()
        el.send_keys(Keys.CONTROL + "a")
        el.send_keys(Keys.DELETE)
        el.clear()
        el.send_keys(str(value))
        time.sleep(0.3)
        return True
    except Exception:
        return False


def handle_form(driver):
    CTC_CUR  = ["current ctc", "current salary", "current package", "present ctc"]
    CTC_EXP  = ["expected ctc", "expected salary", "expected package", "desired ctc"]
    NOTICE   = ["notice period", "notice", "joining period", "available to join"]
    COVER    = ["cover letter", "cover note", "message to recruiter", "write something"]
    COVER_TXT = "No cover letter available at this time."

    form_found = False
    for _ in range(6):
        if outcome(driver) == "confirmation seen":
            break
        time.sleep(0.8)

        if not driver.find_elements(By.XPATH,
            "//form | //div[contains(@class,'modal')] | //div[contains(@class,'apply')]"
        ):
            break

        for el in driver.find_elements(By.XPATH,
            "//input[not(@type='hidden') and not(@type='submit') "
            "and not(@type='checkbox') and not(@type='radio') and not(@type='file')] "
            "| //textarea | //select"
        ):
            try:
                if not el.is_displayed() or not el.is_enabled():
                    continue
                tag = el.tag_name.lower()
                lbl = ""
                fid = el.get_attribute("id") or ""
                if fid:
                    try:
                        lbl = driver.find_element(By.XPATH, f"//label[@for='{fid}']").text.strip().lower()
                    except Exception:
                        pass
                if not lbl:
                    lbl = (el.get_attribute("placeholder") or "").lower()
                if not lbl:
                    lbl = (el.get_attribute("aria-label") or "").lower()

                if any(k in lbl for k in CTC_CUR) and tag == "input":
                    if _fill_text(driver, el, CONFIG["current_ctc"]):
                        form_found = True
                elif any(k in lbl for k in CTC_EXP) and tag == "input":
                    if _fill_text(driver, el, CONFIG["expected_ctc"]):
                        form_found = True
                elif any(k in lbl for k in NOTICE) and tag == "select":
                    sel = Select(el)
                    parsed = []
                    for opt in sel.options:
                        t = opt.text.strip().lower()
                        if not t or t in ("select", "choose", "--"):
                            continue
                        n = 0 if "immediate" in t else (
                            int(re.search(r"\d+", t).group()) if re.search(r"\d+", t) else None
                        )
                        if n is not None:
                            parsed.append((n, opt.text.strip()))
                    if parsed:
                        best = min(
                            [p for p in parsed if p[0] <= CONFIG["notice_period_days"]] or parsed,
                            key=lambda x: x[0]
                        )
                        Select(el).select_by_visible_text(best[1])
                        form_found = True
                elif any(k in lbl for k in COVER) and tag == "textarea":
                    _fill_text(driver, el, CONFIG["cover_letter"] or COVER_TXT)
                    form_found = True
            except StaleElementReferenceException:
                continue
            except Exception:
                continue

        # Only use an unambiguous form action; never click Apply twice.
        if outcome(driver) == "confirmation seen":
            break
        controls = [e for e in visible(driver, '[role="dialog"] button, form button, .chatbot_Drawer button')
                    if e.is_enabled() and e.text.strip().lower() in ('next','continue','submit application')]
        if len(controls)!=1:
            break
        controls[0].click()
        time.sleep(1.5)
    return form_found


# ═══════════════════════════════════════════════════════════════
#  Save to Naukri Saved Jobs (for redirected jobs)
# ═══════════════════════════════════════════════════════════════
def save_to_manual_log(job_url, job_title, reason):
    manual = load_json(CONFIG["manual_log"])
    if job_url not in manual:
        manual[job_url] = {
            "title":    job_title,
            "reason":   reason,
            "saved_at": datetime.now().isoformat(),
        }
        save_json(CONFIG["manual_log"], manual)
        log.info(f"  📌 Saved to manual log ({reason}): {job_title}")


def click_naukri_save(driver, job_url, job_title):
    """Click the Save button on Naukri job page."""
    original = driver.current_window_handle
    try:
        driver.switch_to.new_window("tab")
        navigate(driver, job_url, "listing")
        driver.switch_to.window(driver.window_handles[-1])
        time.sleep(3)
        dismiss_popups(driver)

        for sel in [
            "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'save')]",
            "//span[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'save')]",
            "//*[contains(@class,'save-job') or contains(@class,'saveJob')]",
            "//*[@title='Save Job' or @title='Save job']",
        ]:
            try:
                btn = WebDriverWait(driver, 4).until(EC.element_to_be_clickable((By.XPATH, sel)))
                driver.execute_script("arguments[0].click();", btn)
                log.info(f"  💾 Saved on Naukri: {job_title}")
                time.sleep(1)
                break
            except TimeoutException:
                continue
    except StopRun:
        raise
    except Exception as e:
        log.warning(f"  Could not save on Naukri: {e}")
    finally:
        try:
            driver.close()
            driver.switch_to.window(original)
        except Exception:
            pass


# ═══════════════════════════════════════════════════════════════
#  Apply to a single job
# ═══════════════════════════════════════════════════════════════
def apply_to_job(driver, job_url, job_title, applied_log, save_if_redirected=False):
    if any(key(u)==key(job_url) for u in applied_log) or any(
        key(u)==key(job_url) for u in load_json(CONFIG["manual_log"])
    ):
        log.info(f"  Previously recorded or awaiting review: {job_title}")
        return False

    original = driver.current_window_handle
    driver.switch_to.new_window("tab")
    navigate(driver, job_url, "listing")
    time.sleep(CONFIG["action_delay"])
    wait = WebDriverWait(driver, 10)

    try:
        dismiss_popups(driver)

        # ── Location check ────────────────────────────────────────
        if key(driver.current_url)!=key(job_url) or not is_valid_location(driver):
            log.info(f"  Skipping (wrong location): {job_title}")
            driver.close()
            driver.switch_to.window(original)
            return False

        body(driver)
        # ── Full page skill check ─────────────────────────────────
        try:
            page_text = driver.find_element(By.TAG_NAME, "body").text
        except Exception:
            page_text = job_title

        if not is_matching_job(job_title, page_text):
            driver.close()
            driver.switch_to.window(original)
            return False

        # ── Groq AI match check ───────────────────────────────────
        sections = visible(driver, '.job-desc, [class*="styles_JDC__"], [class*="job-description"], [itemprop="description"]')
        description = next((e.text for e in sections if len(e.text)>60), "")
        if not description:
            match = re.search(r"(?ims)^(?:job description|about the internship|roles and responsibilities)\s*\n(.{60,})", page_text)
            if match:
                description = re.split(r"(?im)^(?:similar jobs|recommended jobs|about company|jobs you might be interested in)",match[1])[0]
        if not description:
            log.warning("No readable job description. Skipping AI decision.")
            driver.close()
            driver.switch_to.window(original)
            return False
        ai_score, ai_reason = ai_job_match(job_title, description)
        log.info(f"  [AI] Score: {ai_score}/10 — {ai_reason}")
        if not CONFIG["ai_match_threshold"] <= ai_score <= 10:
            log.info(f"  [AI] Skipping (score {ai_score} < {CONFIG['ai_match_threshold']}): {job_title}")
            driver.close()
            driver.switch_to.window(original)
            return False
        log.info(f"  [AI] ✅ Good match (score {ai_score}) — proceeding to apply")

        # ── Generate AI cover letter ──────────────────────────────
        CONFIG["cover_letter"] = None
        ai_cl = ai_cover_letter(job_title, description)
        if ai_cl:
            CONFIG["cover_letter"] = ai_cl
            log.info(f"  [AI] Cover letter generated ({len(ai_cl)} chars)")

        # ── Find Apply button ─────────────────────────────────────
        if outcome(driver) or not authenticated(driver):
            save_to_manual_log(job_url,job_title,"unverified account or preexisting status")
            driver.close()
            driver.switch_to.window(original)
            return False
        buttons = [el for el in visible(driver,"button") if el.text.strip().lower()=="apply" and el.is_enabled()]
        apply_btn = buttons[0] if len(buttons)==1 else None
        if not apply_btn:
            log.info(f"  Skipping (no Apply button): {job_title}")
            driver.close()
            driver.switch_to.window(original)
            return False

        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", apply_btn)
        time.sleep(0.8)
        dismiss_popups(driver)
        save_to_manual_log(job_url,job_title,"submission pending verification")
        apply_btn.click()
        log.info(f"  Clicked Apply: {job_title}")
        time.sleep(1.5)

        # ── Check for external redirect ───────────────────────────
        page_src = driver.find_element(By.TAG_NAME,"body").text.lower()
        cur_url  = driver.current_url.lower()
        EXTERNAL = [
            "apply on company website", "apply via company",
            "apply via email", "send your resume", "email your cv",
            "apply via whatsapp", "whatsapp to apply",
        ]
        is_external = any(k in page_src for k in EXTERNAL)
        if not is_external and not trusted(cur_url):
            is_external = True

        if is_external:
            log.info(f"  External redirect: {job_title}")
            if save_if_redirected:
                save_to_manual_log(job_url, job_title, "external_redirect")
                driver.close()
                driver.switch_to.window(original)
                click_naukri_save(driver, job_url, job_title)
            else:
                log.info(f"  Skipping (WFH external redirect): {job_title}")
                driver.close()
                driver.switch_to.window(original)
            return False

        if key(driver.current_url) != key(job_url) or not trusted(driver.current_url):
            driver.close()
            driver.switch_to.window(original)
            return False
        if outcome(driver) != "confirmation seen":
            handle_form(driver)
        try:
            WebDriverWait(driver,15).until(lambda d: trusted(d.current_url) and key(d.current_url)==key(job_url)
                                         and outcome(d)=="confirmation seen")
        except TimeoutException:
            log.warning("Application unconfirmed. Kept for manual review.")
            driver.close()
            driver.switch_to.window(original)
            return False
        manual=load_json(CONFIG["manual_log"])
        manual.pop(job_url,None)
        save_json(CONFIG["manual_log"],manual)
        log.info(f"  ✅ Applied: {job_title}")
        applied_log[job_url] = {
            "title":      job_title,
            "applied_at": datetime.now().isoformat(),
            "url":        job_url,
        }
        driver.close()
        driver.switch_to.window(original)
        return True

    except StopRun:
        raise
    except ElementClickInterceptedException:
        log.info(f"  Skipping (click blocked): {job_title}")
    except Exception as e:
        log.warning(f"  Error on {job_title}: {str(e)[:80]}")
    try:
        driver.close()
        driver.switch_to.window(original)
    except Exception:
        pass
    return False


# ═══════════════════════════════════════════════════════════════
#  Job card extractor
# ═══════════════════════════════════════════════════════════════
def diagnostic(driver, result):
    """Export only fixed labels and element geometry, never user-visible pixels."""
    if result in driver.diagnostic_seen:
        return
    driver.diagnostic_seen.add(result)
    try:
        image = driver.execute_script("""
          const c=document.createElement('canvas'), ctx=c.getContext('2d');
          c.width=480; c.height=300;
          ctx.fillStyle='white'; ctx.fillRect(0,0,480,300);
          ctx.fillStyle='#173450'; ctx.font='14px sans-serif';
          ctx.fillText(arguments[0],10,20);
          const sx=480/innerWidth, sy=265/innerHeight;
          for (const el of document.querySelectorAll('main,article,h1,h2,form,button,input,.cust-job-tuple')) {
              const r=el.getBoundingClientRect();
              if(r.width<1 || r.height<1 || r.bottom<0 || r.top>innerHeight) continue;
              ctx.strokeStyle=el.matches('button,input')?'#168267':'#74879c';
              ctx.strokeRect(r.left*sx,35+Math.max(0,r.top)*sy,r.width*sx,r.height*sy);
          }
          return c.toDataURL('image/png');
        """, result + " / " + title_label(driver))
        if isinstance(image, str) and image.startswith("data:image/png;base64,"):
            log.info("Redacted page layout: %s", image)
    except WebDriverException:
        log.warning("Diagnostic layout unavailable")


def status_code(driver):
    try:
        status = driver.execute_script("return performance.getEntriesByType('navigation')[0]?.responseStatus || null")
        return status if isinstance(status, int) and status else 'unknown'
    except WebDriverException:
        return 'unknown'


def navigate(driver, url, stage):
    try:
        driver.get(url)
    except TimeoutException:
        diagnostic(driver, 'navigation-timeout')
        raise StopRun(stage + ' navigation timeout') from None
    code = status_code(driver)
    log.info("[%s] HTTP=%s title_category=%s", stage, code, title_label(driver))
    if code in (401,403,429):
        raise StopRun(f"{stage} HTTP {code}")
    body(driver)
    return code


def get_cards(driver, url):
    log.info("Searching %s", url)
    code = navigate(driver, url, 'search')
    if isinstance(code, int) and code >= 400:
        diagnostic(driver, 'http-error')
        log.warning("Search request failed, listing count unknown")
        return None
    try:
        cards = WebDriverWait(driver, 30, poll_frequency=1,
                              ignored_exceptions=(StaleElementReferenceException,)).until(results)
    except TimeoutException:
        diagnostic(driver, 'unrecognized-results')
        log.warning("No recognizable results after 30s. Count unknown, title_category=%s",title_label(driver))
        driver.search_errors += 1
        if driver.search_errors >= 3:
            raise StopRun("Three consecutive unreadable search pages")
        return None
    driver.search_errors = 0
    driver.readable_searches += 1
    if cards == 'empty':
        diagnostic(driver, 'empty-results')
        log.info("Search explicitly reported no matches")
        return []
    unique = {}
    for card in cards:
        link=card["url"].split('?')[0].split('#')[0]
        if trusted(link) and urlsplit(link).path.startswith(('/job-listings-', '/internship-listings-')):
            card["url"]=link
            unique.setdefault(key(link),card)
    if not unique:
        diagnostic(driver, 'unrecognized-links')
        raise StopRun("Result links did not match job or internship URLs")
    log.info("Found %d unique listings",len(unique))
    return list(unique.values())


def process_cards(driver, cards, applied_log, is_internship=False,
                  save_if_redirected=False, section_label=""):
    count = 0
    for card in cards:
        if count >= CONFIG["max_apply_per_search"]:
            break
        try:
            job_title = card["title"]
            job_url = card["url"]
            if not job_title or not job_url:
                continue

            log.info(f"  [{section_label}] Checking: {job_title}")

            # Quick title filter before opening page
            if not is_matching_job(job_title, card.get("snippet","")+" "+card.get("tags","")):
                continue

            # Internship stipend check (from card)
            if is_internship:
                stipend_text = card.get("salary","")
                stipend = extract_stipend(stipend_text)
                if stipend and stipend < CONFIG["min_stipend"]:
                    log.info(f"  [{section_label}] Low stipend ₹{stipend:,}: {job_title}")
                    continue

            success = apply_to_job(
                driver, job_url, job_title, applied_log,
                save_if_redirected=save_if_redirected
            )
            if success:
                count += 1
                save_json(CONFIG["applied_log"], applied_log)
                time.sleep(CONFIG["action_delay"])

        except StopRun:
            raise
        except StaleElementReferenceException:
            continue
        except Exception as e:
            log.warning(f"  Card error: {e}")
            continue
    return count


# ═══════════════════════════════════════════════════════════════
#  Daily profile name update
# ═══════════════════════════════════════════════════════════════
def update_profile_name(driver):
    today_str = str(date.today())
    flag_file = CONFIG["profile_flag"]

    # Run only once per day
    if os.path.exists(flag_file):
        if open(flag_file).read().strip() == today_str:
            log.info("  Profile already updated today — skipping")
            return

    log.info("\n" + "─" * 55)
    log.info("  DAILY PROFILE UPDATE — Alternating Resume Headline")
    log.info("─" * 55)

    is_odd = date.today().toordinal() % 2 == 1
    headline_odd  = "Python Developer | Java | SQL | AI ML Engineer | Data Analyst | Fresher | B.Tech CSE AI&ML"
    headline_even = "AI ML Engineer | Python Developer | Data Analyst | Java | SQL | Fresher | B.Tech CSE AIML"
    headline_today = headline_odd if is_odd else headline_even
    log.info(f"  Today's headline ({'odd' if is_odd else 'even'} day): {headline_today}")

    try:
        navigate(driver, HOME + "/mnjuser/profile?id=&altresid", "profile")
        time.sleep(8)
        body(driver)
        dismiss_popups(driver)
        time.sleep(2)

        # Log all potential edit elements for debugging
        edit_info = driver.execute_script("""
            var res = [];
            var els = document.querySelectorAll('*');
            for(var i=0; i<els.length; i++){
                var el = els[i];
                var cls   = el.getAttribute('class') || '';
                var title = el.getAttribute('title') || '';
                var aria  = el.getAttribute('aria-label') || '';
                var dga   = el.getAttribute('data-ga-track') || '';
                var rect  = el.getBoundingClientRect();
                if(rect.width>0 && rect.height>0 && (
                    title.toLowerCase().includes('edit') ||
                    aria.toLowerCase().includes('edit')  ||
                    dga.toLowerCase().includes('edit')   ||
                    cls.includes('pencil') || cls.includes('naukicon')
                )){
                    res.push(el.tagName+'|'+cls+'|'+title+'|'+aria+'|'+dga);
                }
            }
            return res.slice(0,10);
        """)
        log.info(f"  Edit elements found: {edit_info}")

        # Force all edit elements visible
        driver.execute_script("""
            var els = document.querySelectorAll(
                '[class*="edit"],[class*="Edit"],[title*="Edit"],[title*="edit"]'
            );
            for(var i=0;i<els.length;i++){
                els[i].style.display    = 'block';
                els[i].style.visibility = 'visible';
                els[i].style.opacity    = '1';
                els[i].style.pointerEvents = 'auto';
            }
        """)
        time.sleep(0.5)

        # ── CONFIRMED: Naukri uses class 'new-pencil' for edit buttons ──
        # Found from debug log: 'SPAN|new-pencil|||'

        # First scroll to headline section
        try:
            headline_section = driver.find_element(By.XPATH,
                "//*[contains(@class,'resumeHeadline')] | "
                "//*[contains(@class,'headline')] | "
                "//*[contains(text(),'Resume Headline')]/ancestor::div[1]"
            )
            driver.execute_script("arguments[0].scrollIntoView(true);", headline_section)
            time.sleep(1)
        except Exception:
            pass

        EDIT_SELECTORS = [
            # CONFIRMED class from debug log
            "//span[contains(@class,'new-pencil')]",
            "//*[contains(@class,'new-pencil')]",
            # Headline section specific
            "//*[contains(@class,'resumeHeadline')]//span[contains(@class,'new-pencil')]",
            "//*[contains(@class,'resumeHeadline')]//*[contains(@class,'new-pencil')]",
            # Try second pencil (first might be for name/photo)
            "(//span[contains(@class,'new-pencil')])[2]",
            "(//span[contains(@class,'new-pencil')])[1]",
            # Fallbacks
            "//*[@title='Edit']",
            "//*[contains(@aria-label,'headline') or contains(@aria-label,'Headline')]",
        ]

        name_clicked = False
        for sel in EDIT_SELECTORS:
            try:
                els = driver.find_elements(By.XPATH, sel)
                log.info(f"  [headline] Trying: {sel[:60]} — found {len(els)} elements")
                for el in els[:5]:
                    try:
                        if not el.is_displayed():
                            driver.execute_script(
                                "arguments[0].style.display='block';"
                                "arguments[0].style.visibility='visible';", el
                            )
                        driver.execute_script("arguments[0].scrollIntoView(true);", el)
                        time.sleep(0.3)
                        driver.execute_script("arguments[0].click();", el)
                        time.sleep(2)
                        # Check if headline input appeared
                        inputs = driver.find_elements(By.XPATH,
                            "//input[contains(translate(@placeholder,"
                            "'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'headline')"
                            " or @name='resumeHeadline' or @id='resumeHeadline']"
                            " | //textarea[contains(translate(@placeholder,"
                            "'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'headline')]"
                            " | //input[@type='text'] | //textarea"
                        )
                        if inputs:
                            name_clicked = True
                            log.info(f"  ✅ Headline editor opened via: {sel[:60]}")
                            break
                        dismiss_popups(driver)
                    except Exception:
                        continue
                if name_clicked:
                    break
            except Exception:
                continue

        if name_clicked:
            time.sleep(3)
            headline_filled = False

            # Method 1: Use active element (focused input after modal opens)
            try:
                active_el = driver.switch_to.active_element
                tag = active_el.tag_name.lower()
                if tag in ("input", "textarea") and active_el.is_displayed():
                    driver.execute_script("arguments[0].scrollIntoView(true);", active_el)
                    active_el.click()
                    active_el.send_keys(Keys.CONTROL + "a")
                    active_el.send_keys(Keys.DELETE)
                    active_el.clear()
                    time.sleep(0.3)
                    active_el.send_keys(headline_today)
                    time.sleep(0.5)
                    log.info(f"  [Method 1] Headline entered via active element: {headline_today[:40]}")
                    headline_filled = True
            except Exception as e:
                log.info(f"  [Method 1] Active element failed: {e}")

            # Method 2: JS — set value directly on all visible inputs/textareas
            if not headline_filled:
                try:
                    result = driver.execute_script("""
                        var inputs = document.querySelectorAll('input[type="text"], textarea');
                        var filled = [];
                        for(var i=0; i<inputs.length; i++){
                            var el = inputs[i];
                            var rect = el.getBoundingClientRect();
                            if(rect.width > 0 && rect.height > 0){
                                var nativeInputValueSetter = Object.getOwnPropertyDescriptor(
                                    window.HTMLInputElement.prototype, 'value') ||
                                    Object.getOwnPropertyDescriptor(
                                    window.HTMLTextAreaElement.prototype, 'value');
                                if(nativeInputValueSetter && nativeInputValueSetter.set){
                                    nativeInputValueSetter.set.call(el, arguments[0]);
                                } else {
                                    el.value = arguments[0];
                                }
                                el.dispatchEvent(new Event('input', { bubbles: true }));
                                el.dispatchEvent(new Event('change', { bubbles: true }));
                                filled.push(el.tagName + '|' + (el.placeholder||'') + '|' + (el.name||''));
                            }
                        }
                        return filled;
                    """, headline_today)
                    if result:
                        log.info(f"  [Method 2] JS filled {len(result)} inputs: {result[:3]}")
                        headline_filled = True
                    else:
                        log.warning("  [Method 2] No visible inputs found")
                except Exception as e:
                    log.warning(f"  [Method 2] JS method failed: {e}")

            # Method 3: Try all visible inputs/textareas with send_keys
            if not headline_filled:
                try:
                    all_inputs = driver.find_elements(By.XPATH, "//input[@type='text'] | //textarea")
                    log.info(f"  [Method 3] Found {len(all_inputs)} text inputs/textareas")
                    for el in all_inputs:
                        try:
                            if el.is_displayed() and el.is_enabled():
                                driver.execute_script("arguments[0].scrollIntoView(true);", el)
                                el.click()
                                time.sleep(0.3)
                                el.send_keys(Keys.CONTROL + "a")
                                el.send_keys(Keys.DELETE)
                                el.clear()
                                time.sleep(0.3)
                                el.send_keys(headline_today)
                                time.sleep(0.3)
                                log.info(f"  [Method 3] Typed into: {el.tag_name} placeholder={el.get_attribute('placeholder')}")
                                headline_filled = True
                                break
                        except Exception:
                            continue
                except Exception as e:
                    log.warning(f"  [Method 3] Failed: {e}")

            # Save
            if headline_filled:
                saved = False
                for save_sel in [
                    "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'save')]",
                    "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'update')]",
                    "//button[@type='submit']",
                    "//input[@type='submit']",
                ]:
                    try:
                        btn = WebDriverWait(driver, 5).until(
                            EC.element_to_be_clickable((By.XPATH, save_sel))
                        )
                        driver.execute_script("arguments[0].click();", btn)
                        time.sleep(3)
                        driver.refresh()
                        try:
                            WebDriverWait(driver, 15).until(lambda d: headline_today in body(d))
                        except TimeoutException:
                            log.warning("Headline change could not be confirmed")
                            return
                        log.info("Headline verified after refresh")
                        with open(flag_file, "w") as f:
                            f.write(today_str)
                        saved = True
                        break
                    except TimeoutException:
                        continue
                if not saved:
                    log.warning("  Could not find Save button after filling headline")
            else:
                log.warning("  All 3 methods failed to fill headline input")
        else:
            log.warning(f"  Could not find headline edit button. Elements: {edit_info}")

    except StopRun:
        raise
    except Exception as e:
        log.warning(f"  Profile update failed (non-critical): {e}")


# ═══════════════════════════════════════════════════════════════
#  Main agent
# ═══════════════════════════════════════════════════════════════
def run_agent():
    log.info("\n" + "=" * 55)
    log.info(f"  Run started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log.info("=" * 55)

    applied_log = load_json(CONFIG["applied_log"])
    log.info(f"Previously applied: {len(applied_log)} jobs")

    initial = len(applied_log)
    driver = create_driver()
    total  = 0

    try:
        login(driver)

        loc = CONFIG["location"].lower()   # hyderabad

        # ── Daily profile name update ──────────────────────────────
        update_profile_name(driver)

        # ── SECTION 0: Newly arrived (last 24 hrs) ─────────────────
        log.info("\n" + "█" * 55)
        log.info("  SECTION 0 — Newly Arrived Jobs & Internships (24 hrs)")
        log.info("█" * 55)

        for kw in CONFIG["search_keywords"] + CONFIG["internship_keywords"]:
            slug = kw.lower().replace(" ", "-")
            for url, label, is_intern, save_redir in [
                (f"https://www.naukri.com/{slug}-jobs-in-{loc}?jobAge=1&experience=0",
                 "S0-HYD", False, True),
                (f"https://www.naukri.com/{slug}-jobs?jobAge=1&experience=0&wfhType=remote,hybrid",
                 "S0-WFH", False, False),
            ]:
                cards = get_cards(driver, url)
                if cards is None:
                    continue
                log.info(f"  [{label}] {kw}: {len(cards)} listings")
                total += process_cards(driver, cards, applied_log,
                                       is_internship=is_intern or kw in CONFIG["internship_keywords"],
                                       save_if_redirected=save_redir,
                                       section_label=label)

        # ── SECTION 1: Hyderabad jobs ──────────────────────────────
        log.info("\n" + "█" * 55)
        log.info("  SECTION 1 — Hyderabad Jobs (last 24 hrs)")
        log.info("█" * 55)

        for kw in CONFIG["search_keywords"]:
            slug = kw.lower().replace(" ", "-")
            url  = f"https://www.naukri.com/{slug}-jobs-in-{loc}?jobAge=2&experience=0"
            cards = get_cards(driver, url)
            if cards is None:
                continue
            log.info(f"  [S1] {kw}: {len(cards)} listings")
            total += process_cards(driver, cards, applied_log,
                                   save_if_redirected=True, section_label="S1")

        # ── SECTION 2: Hyderabad internships ───────────────────────
        log.info("\n" + "█" * 55)
        log.info(f"  SECTION 2 — Hyderabad Internships (stipend ≥ ₹{CONFIG['min_stipend']:,}/mo)")
        log.info("█" * 55)

        for kw in CONFIG["internship_keywords"]:
            slug     = kw.lower().replace(" ", "-")
            loc_slug = loc.replace(" ", "-")
            for url in [
                f"https://www.naukri.com/internship/{slug}-internship-in-{loc_slug}?jobAge=2",
                f"https://www.naukri.com/{slug}-internship-jobs-in-{loc_slug}?jobtype=Internship&jobAge=2",
            ]:
                cards = get_cards(driver, url)
                if cards is None:
                    continue
                if cards:
                    log.info(f"  [S2] {kw}: {len(cards)} listings")
                    total += process_cards(driver, cards, applied_log,
                                           is_internship=True, save_if_redirected=True,
                                           section_label="S2")
                    break

        # ── SECTION 3: Remote / WFH jobs ───────────────────────────
        log.info("\n" + "█" * 55)
        log.info("  SECTION 3 — Remote / WFH Jobs (last 24 hrs)")
        log.info("█" * 55)

        for kw in CONFIG["search_keywords"]:
            slug = kw.lower().replace(" ", "-")
            url  = f"https://www.naukri.com/{slug}-jobs?jobAge=2&experience=0&wfhType=remote,hybrid"
            cards = get_cards(driver, url)
            if cards is None:
                continue
            log.info(f"  [S3] {kw}: {len(cards)} listings")
            total += process_cards(driver, cards, applied_log,
                                   save_if_redirected=False, section_label="S3")

        # ── SECTION 4: Remote / WFH internships ────────────────────
        log.info("\n" + "█" * 55)
        log.info("  SECTION 4 — Remote / WFH Internships (last 24 hrs)")
        log.info("█" * 55)

        for kw in CONFIG["internship_keywords"]:
            slug = kw.lower().replace(" ", "-")
            for url in [
                f"https://www.naukri.com/internship/{slug}-internship?wfhType=remote,hybrid&jobAge=2",
                f"https://www.naukri.com/{slug}-internship-jobs?jobtype=Internship&wfhType=remote,hybrid&jobAge=2",
            ]:
                cards = get_cards(driver, url)
                if cards is None:
                    continue
                if cards:
                    log.info(f"  [S4] {kw}: {len(cards)} listings")
                    total += process_cards(driver, cards, applied_log,
                                           is_internship=True, save_if_redirected=False,
                                           section_label="S4")
                    break

        if not driver.readable_searches:
            raise StopRun("No readable searches")
    except StopRun as exc:
        diagnostic(driver,"stopped")
        log.error("Stopped: %s | Applied this session : %d",exc,len(applied_log)-initial)
        raise
    finally:
        try:
            driver.quit()
        except Exception:
            pass

    log.info("\n" + "=" * 55)
    log.info(f"  Run complete — Applied this session : {total}")
    log.info(f"  Total ever applied                  : {len(load_json(CONFIG['applied_log']))}")
    log.info("=" * 55)


# ═══════════════════════════════════════════════════════════════
#  Entry point
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    is_ci = os.getenv("GITHUB_ACTIONS") == "true" or os.getenv("CI") == "true"
    if is_ci:
        log.info("GitHub Actions — single run mode")
        run_agent()
    else:
        log.info("Local mode — running now then scheduling every 4 hrs")
        run_agent()
        schedule.every(4).hours.do(run_agent)
        while True:
            schedule.run_pending()
            time.sleep(30)
