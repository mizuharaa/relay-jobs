"""Public job feeds only. No account credentials, browser control, or submissions."""
import csv
import hashlib
import html
import io
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

DATA = Path(os.environ.get('JOBRIGHT_DATA', Path.home() / '.codex' / 'jobright-daily'))
PRIORITY = {'asml','uber','tesla','waymo','nvidia','apple','google','amazon','microsoft','meta','amd','intel','qualcomm','skydio'}
FEEDS = {
    'waymo-intern': 'https://boards-api.greenhouse.io/v1/boards/waymo/jobs',
    'skydio-intern': 'https://api.ashbyhq.com/posting-api/job-board/skydio',
    'simplify-intern': 'https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/dev/.github/scripts/listings.json',
    'simplify-newgrad': 'https://raw.githubusercontent.com/SimplifyJobs/New-Grad-Positions/dev/.github/scripts/listings.json',
    'jobright-swe-intern': 'https://raw.githubusercontent.com/jobright-ai/2026-Software-Engineer-Internship/master/README.md',
    'jobright-engineer-intern': 'https://raw.githubusercontent.com/jobright-ai/2026-Engineer-Internship/master/README.md',
    'jobright-swe-newgrad': 'https://raw.githubusercontent.com/jobright-ai/2026-Software-Engineer-New-Grad/master/README.md',
}
INSTAGRAM = 'https://www.instagram.com/zero2sudo/'
US_STATES = set('AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split())


def fetch(url):
    with urlopen(Request(url, headers={'User-Agent': 'jobright-daily/1.0 public-job-feed-reader'}), timeout=30) as response:
        body = response.read(30_000_001)
        if len(body) > 30_000_000:
            raise ValueError('Feed exceeds 30 MB limit')
        return body.decode('utf-8')


def canonical(url):
    parts = urlsplit(html.unescape(url))
    if parts.scheme not in ('https', 'http') or not parts.hostname or parts.username or parts.password:
        raise ValueError('Invalid job URL')
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in ('fbclid', 'gclid')]
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, urlencode(query), ''))


def parse_jobright(body):
    jobs, company = [], ''
    for line in body.splitlines():
        if not line.startswith('|'):
            continue
        cells = [v.strip() for v in line.strip('|').split('|')]
        if len(cells) != 5:
            continue
        match = re.search(r'\[([^\]]+)\]\((https://jobright\.ai/jobs/info/[^)]+)\)', cells[1])
        if not match:
            continue
        named = re.search(r'\[([^\]]+)\]', cells[0])
        if named:
            company = named[1]
        elif '↳' not in cells[0]:
            company = cells[0].strip('* ')
        if not company:
            raise ValueError('Continuation row without company')
        jobs.append({'company_name': company, 'title': match[1], 'url': match[2],
                     'locations': [cells[2]], 'work_model': cells[3], 'posted_label': cells[4],
                     'active': True, 'terms': [], 'degrees': []})
    if not jobs:
        raise ValueError('No job rows parsed; source format may have changed')
    return jobs


def parse_feed(source, body):
    if source.startswith('jobright'):
        return parse_jobright(body)
    data = json.loads(body)
    if source.startswith('simplify'):
        return data
    rows = []
    for job in data['jobs']:
        title = job['title']
        if not re.search(r'\b(?:intern(?:ship)?|co-op)\b', title, re.I):
            continue
        if re.search(r'\b(?:Ph\.?D|MS|masters?)\b', title, re.I) and not re.search(r'\b(?:BS|bachelors?)\b', title, re.I):
            continue
        if source == 'waymo-intern':
            url, location = job['absolute_url'], job['location']['name']
        else:
            if job['isListed'] is not True:
                continue
            url, location = job['jobUrl'], job['location']
        rows.append(dict(company_name=source.split('-')[0].title(), title=title,
                         locations=[location], url=url, active=True))
    return rows


def classify(job, source):
    title = job.get('title', '')
    if not isinstance(title, str) or job.get('active') is not True or job.get('is_visible') is False:
        return None
    if re.search(r'\b(senior|sr\.?|staff|principal|manager|director|lead)\b', title, re.I):
        return None
    degrees = job.get('degrees', [])
    if degrees and all(re.search(r'master|ph\.?d|doctor', str(d), re.I) for d in degrees):
        return None
    robotics = bool(re.search(r'robot|robotic|autonom|mechatronic|embodied|motion planning|controls? engineer|perception', title, re.I))
    swe = bool(re.search(r'software|firmware|embedded|backend|back.end|frontend|front.end|full.stack|developer|devops|site reliability|platform engineer|machine learning|AI engineer|python engineer', title, re.I))
    # shortcut: title matching is a lead filter, upgrade to JD screening before any submission.
    hardware = bool(re.search(r'\b(?:hardware|firmware|embedded|electrical|electronics?|fpga|asic|rtl|soc|silicon|semiconductor|pcb|digital design|computer architecture|test bench automation|design verification)\b', title, re.I))
    swe = swe or bool(re.search(r'\b(?:SWE|SDE|operational efficiency engineer|data engineer|test automation|systems software|infrastructure engineer)\b', title, re.I))
    if not (robotics or swe or hardware):
        return None
    intern = 'intern' in source or bool(re.search(r'intern|co.op', title, re.I))
    if robotics and not intern and not (swe or hardware):
        return None
    terms = job.get('terms', [])
    if not isinstance(terms, list):
        raise ValueError('Invalid terms schema')
    season_text = ' '.join(str(x) for x in terms) + ' ' + title
    correct_term = bool(re.search(r'(?:spring|summer|winter)[^\d]{0,15}2027|2027.{0,20}(?:spring|summer|winter)', season_text, re.I))
    if intern and not correct_term:
        years = set(re.findall(r'20\d{2}', season_text))
        if (years and '2027' not in years) or (years and re.search(r'fall|autumn', season_text, re.I)):
            return None
    if robotics and intern:
        return 'robotics'
    return 'hardware' if hardware else 'swe'


def location_status(locations):
    if not isinstance(locations, list) or not all(isinstance(v, str) for v in locations):
        raise ValueError('Invalid locations schema')
    for location in locations:
        if re.search(r'\b(?:United States|USA|U\.S\.|US)\b', location):
            return 'US'
        if any(code in US_STATES for code in re.findall(r',\s*([A-Z]{2})(?:\s|,|$)', location)):
            return 'US'
    outside = r'Canada|Switzerland|United Kingdom|Germany|France|India|China|Singapore|Australia|Netherlands|Portugal|Poland|Israel|Ireland|Japan|Sweden|Spain|Italy|Brazil|Vietnam|(?:,\s*(?:ON|BC|QC|AB|GB|UK|PT|DE|FR|CA))$'
    if locations and all(re.search(outside, loc, re.I) for loc in locations):
        return 'outside_US'
    return 'review_location'


def atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as handle:
        handle.write(text)
        temp = Path(handle.name)
    temp.replace(path)


def run():
    DATA.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    status = {'checked_at': now, 'sources': {}, 'account_sync': 'not configured', 'submitted': 0}
    previous = json.loads((DATA / 'jobs.json').read_text('utf-8')) if (DATA / 'jobs.json').exists() else []
    old = {j['id']: j for j in previous}
    found = {}
    for source, url in FEEDS.items():
        try:
            body = fetch(url)
            jobs = parse_feed(source, body)
            if not isinstance(jobs, list) or not jobs or not all(isinstance(j, dict) for j in jobs):
                raise ValueError('Expected nonempty list of job objects')
            selected = []
            for job in jobs:
                lane = classify(job, source)
                location = location_status(job.get('locations', []))
                if not lane or location == 'outside_US':
                    continue
                url_job = canonical(job['url'])
                if re.fullmatch(r'https://jobs\.ashbyhq\.com/skydio/[\da-f-]{36}/application(?:\?embed=true)?', url_job):
                    url_job = url_job.split('/application')[0]
                key = hashlib.sha256(url_job.encode()).hexdigest()[:24]
                selected.append(key)
                if key in found:
                    found[key]['sources'].append(source)
                    continue
                found[key] = {'id': key, 'company': job.get('company_name', ''), 'title': job['title'],
                              'url': url_job, 'locations': job.get('locations', []), 'lane': lane,
                              'terms': job.get('terms', []), 'sources': [source],
                              'location_check': location,
                              'first_seen': old.get(key, {}).get('first_seen', now), 'last_seen': now,
                              'review': 'Verify employer JD, US location, term, eligibility and prior applications',
                              'status': 'lead_only'}
            status['sources'][source] = {'state': 'ok', 'rows': len(jobs), 'selected': len(selected), 'url': url}
        except Exception as error:
            status['sources'][source] = {'state': 'error', 'error': str(error), 'url': url}
    for key, job in old.items():
        if key not in found:
            job['status'] = 'stale_recheck_required'
            found[key] = job
    try:
        body = fetch(INSTAGRAM)
        posts = sorted(set(re.findall(r'/(?:p|reel)/[A-Za-z0-9_-]+/', body)))
        status['sources']['instagram-zero2sudo'] = {
            'state': 'public_post_links_only' if posts else 'blocked_no_public_posts',
            'url': INSTAGRAM, 'posts': ['https://www.instagram.com' + p for p in posts],
            'note': 'Profile HTML is not a complete post feed. No login or browser session accessed.'}
    except Exception as error:
        status['sources']['instagram-zero2sudo'] = {'state': 'error', 'error': str(error)}
    rows = sorted(found.values(), key=lambda j: (j['last_seen'], j['first_seen']), reverse=True)
    status.update(new_leads=sum(j['id'] not in old for j in rows), total_leads=len(rows),
                  current_leads=sum(j['status'] == 'lead_only' for j in rows))
    atomic(DATA / 'jobs.json', json.dumps(rows, indent=2, ensure_ascii=False))
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(['Company', 'Title', 'Lane', 'Location', 'URL', 'Status'])
    shortlist = io.StringIO(newline='')
    summary = csv.writer(shortlist)
    summary.writerow(['Company', 'Title', 'Lane', 'Location', 'URL', 'Status', 'First seen UTC', 'Resume candidate'])
    for job in rows:
        cells = [job['company'], job['title'], job['lane'], '; '.join(job['locations']), job['url'], job['status']]
        clean = ["'" + str(v) if str(v).lstrip().startswith(('=', '+', '-', '@')) else v for v in cells]
        writer.writerow(clean)
        if (job['status'] == 'lead_only' and job['location_check'] == 'US'
                and job['company'].strip().lower() in PRIORITY and any('intern' in s for s in job['sources'])):
            summary.writerow(clean + [job['first_seen'], 'SWE' if job['lane'] == 'swe' else 'Robotics'])
    atomic(DATA / 'priority.csv', shortlist.getvalue())
    atomic(DATA / 'jobs.csv', output.getvalue())
    atomic(DATA / 'status.json', json.dumps(status, indent=2))
    return status


def self_test():
    role = dict(title='BS/MS Software Intern', location='Seattle, WA', jobUrl='https://example.org/job', isListed=True)
    sample = json.dumps({'jobs': [role, dict(role, isListed=False), dict(role, title='PhD AI Intern')]})
    assert len(parse_feed('skydio-intern', sample)) == 1
    base = {'title': 'Robotics Intern Summer 2027', 'active': True, 'terms': [], 'degrees': ["Bachelor's"]}
    assert classify(base, 'simplify-intern') == 'robotics'
    for title in ('Electrical Engineer Intern', 'FPGA Design Intern', 'Test Bench Automation Intern'):
        assert classify(dict(base, title=title), 'simplify-intern') == 'hardware'
    assert classify(dict(base, title='Operational Efficiency Engineer Intern'), 'intern') == 'swe'
    assert classify(dict(base, title='Senior ASIC Engineer'), 'newgrad') is None
    assert classify(dict(base, title='Senior Software Engineer'), 'newgrad') is None
    assert classify(dict(base, degrees=['PhD']), 'intern') is None
    assert classify(dict(base, title='Robotics Internship Summer 2026'), 'intern') is None
    assert classify(dict(base, active=False), 'intern') is None
    assert classify(dict(base, title='Software Engineer'), 'newgrad') == 'swe'
    assert classify(dict(base, title='Software Internship 2027'), 'intern') == 'swe'
    assert classify(dict(base, title='Robotics Internship Fall 2027'), 'intern') is None
    assert location_status(['Zurich, Switzerland']) == 'outside_US'
    assert location_status(['Boston, MA']) == 'US'
    assert location_status(['Toronto, ON, Canada']) == 'outside_US'
    assert location_status(['Remote']) == 'review_location'
    assert location_status(['London, United Kingdom', 'Boston, MA']) == 'US'
    assert canonical('https://x.test/job?id=17&utm_source=git#top') == 'https://x.test/job?id=17'
    body = '| **[Acme](https://acme.test)** | **[Software Intern](https://jobright.ai/jobs/info/abc?utm_source=git)** | US | Remote | Dec 11 |\n| ↳ | **[Robotics Intern](https://jobright.ai/jobs/info/def)** | US | On Site | Dec 11 |'
    assert [j['company_name'] for j in parse_jobright(body)] == ['Acme', 'Acme']
    try:
        parse_jobright('Login required')
        raise AssertionError('Bad source must fail')
    except ValueError:
        pass
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'test.json'
        atomic(path, 'first')
        atomic(path, 'second')
        assert path.read_text() == 'second'
    print('Self-check passed')


if __name__ == '__main__':
    if '--self-test' in sys.argv:
        self_test()
    else:
        try:
            result = run()
            if sys.stdout:
                print(json.dumps(result, indent=2))
            sys.exit(0 if all(result['sources'][s]['state'] == 'ok' for s in FEEDS) else 1)
        except Exception as error:
            atomic(DATA / 'last-error.txt', datetime.now(timezone.utc).isoformat() + '\n' + str(error))
            raise
