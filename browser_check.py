"""Offline browser test. No account or external navigation."""
from urllib.parse import quote
from selenium import webdriver
from naukri_auto_apply import CARDS
html = """
<main><div class="cust-job-tuple layout-wrapper lay-2 sjw__tuple">
<h2><a class="title " href="https://www.naukri.com/job-listings-test-211226505452">Python Developer</a></h2>
<span class="expwdth">0-3 Yrs</span><span class="locWdth">Hyderabad</span>
</div><a href="https://www.naukri.com/job-listings-second-211226505454">Java Developer</a></main>
"""
opts = webdriver.ChromeOptions()
opts.add_argument('--headless=new')
with webdriver.Chrome(options=opts) as driver:
    driver.get('data:text/html;charset=utf-8,'+quote(html))
    rows=driver.execute_script(CARDS)
    assert len(rows)==2 and rows[0]['location']=='Hyderabad'
    assert rows[0]['experience']=='0-3 Yrs' and rows[1]['title']=='Java Developer'
    print('Card extraction and fallback passed')
