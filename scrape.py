import requests
import pandas as pd
import sys
import re
import time
from urllib.parse import urlparse
from datetime import date

def get_workday_config(url):
    parsed = urlparse(url)
    host = parsed.netloc
    path_parts = parsed.path.strip('/').split('/')
    
    tenant = host.split('.')[0]
    site = path_parts[-1]
    
    api_base = f"https://{host}/wday/cxs/{tenant}/{site}"
    return api_base, tenant, site

def fetch_jobs(api_base, max_jobs=None):
    print(f"Fetching jobs from {api_base}/jobs...")
    jobs_url = f"{api_base}/jobs"
    all_jobs = []
    offset = 0
    limit = 20
    global_total = None
    
    while True:
        payload = {
            "appliedFacets": {},
            "limit": limit,
            "offset": offset,
            "searchText": ""
        }
        
        try:
            resp = requests.post(jobs_url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            
            jobs = data.get('jobPostings', [])
            current_total = data.get('total', 0)
            
            if global_total is None:
                global_total = current_total
                print(f"Total jobs found: {global_total}")
            
            if not jobs:
                break
                
            all_jobs.extend(jobs)
            print(f"Fetched {len(all_jobs)} / {global_total} jobs (Offset: {offset})...")
            
            if len(all_jobs) >= global_total:
                break
            
            if max_jobs and len(all_jobs) >= max_jobs:
                print(f"Stopping fetch at {len(all_jobs)} jobs due to limit.")
                break
                
            offset += limit
            time.sleep(0.5) 
            
        except Exception as e:
            print(f"Error fetching jobs: {e}")
            break
            
    return all_jobs

def fetch_job_details(api_base, job_slug):
    if not job_slug:
        return None
    url = f"{api_base}/job/{job_slug}"
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        info = data.get('jobPostingInfo', {})
        description = info.get('jobDescription')
        city = info.get('location')
        country = info.get('country', {}).get('descriptor')
        
        return {
            "description": description,
            "city": city,
            "country": country
        }
    except Exception as e:
        # print(f"Failed to fetch details for {job_slug} (URL: {url}): {e}")
        return None

def main():
    # check if wd_list.txt exists
    import os
    if os.path.exists("wd_list.txt"):
        with open("wd_list.txt", "r") as f:
            urls = [line.strip() for line in f if line.strip()]
    elif len(sys.argv) > 1:
        urls = [sys.argv[1]]
    else:
        print("Usage: python3 scrape.py <url> OR create wd_list.txt")
        sys.exit(1)
    
    all_results = []
    output_file = "jobs.csv"
    today_str = date.today().strftime("%Y-%m-%d")

    for start_url in urls:
        start_url = start_url.split('?')[0]
        print(f"Analyzing {start_url}...")
        
        try:
            api_base, tenant, site = get_workday_config(start_url)
            print(f"Detected - Tenant: {tenant}, Site: {site}")
            company_name = tenant.capitalize()
            
            # Fetch all jobs
            jobs = fetch_jobs(api_base)
            
            print(f"Found {len(jobs)} jobs. Fetching details...")
            
            for i, job in enumerate(jobs):
                external_path = job.get('externalPath', '')
                parts = external_path.strip('/').split('/')
                job_slug = parts[-1] if parts else None
                
                details = fetch_job_details(api_base, job_slug) or {}
                
                all_results.append({
                    "Company": company_name,
                    "Job Title": job.get('title'),
                    "City": details.get('city', ''),
                    "Country": details.get('country', ''),
                    "Job Description": details.get('description', ''),
                    "Date": today_str
                })
                
                if (i + 1) % 5 == 0:
                    print(f"Processed {i + 1}/{len(jobs)} jobs for {company_name}...", end='\r', flush=True)
                
                if (i + 1) % 50 == 0:
                    pd.DataFrame(all_results).to_csv(output_file, index=False, sep=';')
                
                time.sleep(0.05)
            
            print(f"\nFinished {company_name}. Saving results...")
            pd.DataFrame(all_results).to_csv(output_file, index=False, sep=';')
            print(f"Saved {len(all_results)} jobs so far to {output_file}")
            
        except Exception as e:
            print(f"Error processing {start_url}: {e}")
            continue

    print(f"Done! Total jobs saved: {len(all_results)}")

if __name__ == "__main__":
    main()
