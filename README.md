# 🤖 LinkedIn AI Job Application Assistant

An intelligent, safety-conscious LinkedIn co-pilot that matches your CV against LinkedIn job postings and automates Easy Apply applications.

---

## 🌟 Key Features

1. **CV Relevance Matching (AI-Powered):**
   - Automatically parses your resume (`resume.pdf`).
   - Uses Gemini AI (or built-in semantic matcher) to calculate a **Match Score (0–100%)**, identifying matching skills, missing requirements, and whether the role fits a student/entry-level profile.
2. **Persistent Browser Session:**
   - Logs into your LinkedIn account once with full support for 2FA.
   - Saves cookies locally so you never have to re-enter credentials or expose passwords.
3. **Easy Apply Automation:**
   - Automatically finds Easy Apply listings matching your targeted keywords and locations.
   - Auto-fills contact information, resume attachment, and common screening questions.
4. **Safety & Rate Protection:**
   - **Review Mode (Default):** Pre-fills applications and pauses at the final review screen so you can inspect before clicking Submit.
   - **Human-like delays:** Avoids rapid automated clicking to protect your LinkedIn account.
   - **Local Database Tracker (`jobs_tracker.db`):** Remembers every job evaluated so you never re-apply or duplicate effort.

---

## 🚀 Quick Start Guide

### Step 1: Log In Once
Run the login command to open Chromium and sign into LinkedIn:
```powershell
python main.py login
```
Log in to your LinkedIn account in the browser window, then press `Enter` in the terminal to save your session.

### Step 2: Test Search & AI Scoring (Dry Run)
To see how the AI evaluates current job postings against your CV without submitting applications:
```powershell
python main.py search
```

### Step 3: Run the Application Assistant
To find jobs and apply in **Supervised Review Mode** (recommended):
```powershell
python main.py apply
```
Or for fully automated applications:
```powershell
python main.py auto
```

### Step 4: View Application Stats & History
```powershell
python main.py stats
```

---

## ⚙️ Customization (`config.json`)

You can edit `config.json` at any time to customize:
- **Search Keywords:** e.g., `"AI Intern"`, `"Junior Python Developer"`, `"Machine Learning Intern"`
- **Target Locations:** e.g., `"United Arab Emirates"`, `"Remote"`
- **Minimum Match Score:** Default is `65%`
- **Max Applications per Run:** Default is `10`
- **Screening Answers:** Years of experience, work authorization in UAE, etc.

---

## 🔑 Optional: Gemini API Key
To enable advanced LLM reasoning, copy `.env.example` to `.env` and add your Google Gemini API key:
```env
GEMINI_API_KEY=your_key_here
```
*(If no API key is provided, the agent runs using the built-in intelligent rule-based matcher).*
