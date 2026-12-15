# AI Job Application Assistant

An independent, local-first tool for students and job seekers to compare their CV against manually supplied job descriptions and track applications. Not affiliated with or endorsed by LinkedIn or any other job platform.

## Features

- PDF or text CV input.
- Local skill-keyword matching with an advisory score and missing skills.
- Optional Gemini-assisted analysis with explicit opt-in.
- Local SQLite history and manually updated application statuses.
- Duplicate detection using a user-supplied job reference or company/title.

## Platform boundaries

The current version does not log in to LinkedIn, store browser sessions, scrape listings, open or modify job websites, fill forms, or submit applications. Find jobs and apply yourself using the platform's permitted features. Use only descriptions you are authorized to process. The optional AI request goes to Google Gemini, not a job platform.

See [LinkedIn's automated activity policy](https://www.linkedin.com/help/linkedin/answer/a1341543). This project is not an official integration or a guarantee of compliance with every platform's terms.

## Setup

Requires Python 3.10 or later. Install PDF support:

```sh
python -m pip install -r requirements.txt
```

Save a job description you are permitted to use as a local UTF-8 text file, and keep your CV locally. Then run:

```sh
python main.py evaluate --cv resume.pdf --description job.txt --title "AI Intern" --company "Example Company" --reference "example-001"
python main.py stats
python main.py status YOUR_JOB_ID APPLIED
```

Use a text CV instead if desired. Copy the job ID printed by evaluate or stats. Only mark a job APPLIED after submitting it yourself. For multiple openings with the same title and company, enter distinct stable references. References are never fetched.

## Optional Gemini analysis

Local matching is the default and does not transmit your CV. For optional cloud analysis:

```sh
python -m pip install -r requirements-ai.txt
```

Copy .env.example to .env, set your own key, and add --gemini to the evaluate command. This explicitly sends CV and job text to Google. Review Google's terms and remove unnecessary personal information first; charges may apply. Scores are estimates and must not be treated as hiring decisions.

## Tests

```sh
python -m unittest discover -s tests
```

## Migration

Older browser-automation commands (login, search, apply, auto) and browser bot have been removed. Do not run older versions. Existing local browser_data can contain session cookies: delete it locally if no longer needed. Existing jobs_tracker.db can be retained; it may include older job records. This change does not alter other repositories or clones.

MIT-licensed; see LICENSE.
