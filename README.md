# Naukri job and internship screening

This build starts in preview. It uses public searches, reads descriptions and records decisions without clicking Apply. It does not edit the profile. Review the report before enabling live use. Use only where the site permits automated submissions.

## GitHub Actions

1. Use a private repository. Keep the newest applied_jobs.json and manual_apply_jobs.json if replacing an existing checkout. The included snapshot contains private historical entries and may be older than your repository. Do not treat historical records as proof of acceptance.
2. Open Actions → Naukri Auto Apply Bot → Run workflow → preview. The job runs unit tests and a local HTML fixture in Chrome, then the public searches. Download naukri-report and open report.json. Check the searches, listing URLs, job decisions and timeouts. A preview match is a shortlist entry.
3. Only after reviewing results, use a valid NAUKRI_COOKIES Actions secret (JSON list of Selenium cookie objects for your own Naukri session) for authenticated runs. Never store session values in source or chat. The old PAT, email/password and Groq secrets are unused. Allow the built-in workflow token to write repository contents for history. If persistence fails, reconcile records with your account before retrying.
4. Select apply manually for one live run. This can submit real applications immediately. For scheduled live applications set the repository Actions variable NAUKRI_MODE to apply. Remove it to return to preview. The schedule is every four hours. If checks fail or application records look wrong, disable the workflow until resolved.

## Matching and limitations

The reference profile is in profile.txt. Runtime rules are in SKILLS and decide() in naukri_auto_apply.py, not dynamically extracted from the text. Internship experience is treated as entry-level. The defaults target Hyderabad/Secunderabad and remote roles, including Java, Python, SQL, FastAPI, ML, NLP, RAG and LLM work. At least two skill categories must match. Patterns are heuristics and can miss relevant jobs or accept imperfect matches. Search routes are in searches(). Edit settings.json for terms, allowed locations, monthly stipend floor and limits. Searches sample one page per URL and interleave up to 300 detail pages. Live mode limits clicks to 100 per run.

The public job card structure was observed on Hyderabad Python search. Individual detail pages, internship layouts and logged-in controls require validation. Routes, selectors and wording can change. Login requires an authenticated indicator. Verification prompts stop processing. A missing Apply button, unclear salary for internships, ambiguous location, or unanswered screening question needs review. No personal screening answers are guessed. No third-party forms are completed.

Only explicit success text increments confirmed. Confirm against your Naukri application history. Uncertain clicks go to manual_apply_jobs.json and are excluded from automatic retries. Check report.json for skipped roles. No automatic retries on application errors. An interrupted runner may lose state before Git can save it.

## Local preview with Chrome and Python 3.11+

From the extracted folder run these commands in a fresh Python environment.

    python -m pip install -r requirements.txt
    python -m unittest -v
    python browser_check.py
    python naukri_auto_apply.py

Leave APPLY_MODE unset for preview. Chrome and a compatible driver must be available or downloadable by Selenium Manager.
