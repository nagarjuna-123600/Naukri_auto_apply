return Array.from(document.querySelectorAll(
 '.cust-job-tuple a.title, .srp-jobtuple-wrapper a.title, [data-job-id] a.title, main a[href*="/job-listings-"], main a[href*="/internship-listings-"]'
)).filter(a=>a.innerText.trim() && a.href).map(a=>{
 const c=a.closest('.cust-job-tuple,.srp-jobtuple-wrapper,[data-job-id],article');
 const field=s=>c?.querySelector(s)?.innerText.trim()||'';
 return {url:a.href,title:a.innerText.trim(),company:field('.comp-name'),
 location:field('.locWdth,.loc-wrap'),experience:field('.expwdth,.exp-wrap'),
 snippet:field('.job-desc'),tags:field('.tags-gt'),salary:field('.sal-wrap,.stipend,.salary')};
});
