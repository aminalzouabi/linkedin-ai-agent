"""
Easy Apply LinkedIn Automation Bot
Utilizes Playwright with persistent session to search, match, and apply to LinkedIn Easy Apply jobs.
"""

import os
import sys
import time
import random
import urllib.parse
from pathlib import Path

# Fix Windows console UTF-8 encoding
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from typing import Dict, Any, List, Optional
from playwright.sync_api import sync_playwright, Page, BrowserContext

from cv_parser import CVParser
from ai_matcher import AIMatcher
from tracker import ApplicationTracker

class LinkedInEasyApplyBot:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.base_dir = Path(__file__).parent
        self.user_data_dir = self.base_dir / "browser_data"
        self.tracker = ApplicationTracker(str(self.base_dir / "jobs_tracker.db"))
        
        # Load CV and initialize AI Matcher
        resume_file = self.config["user_profile"].get("resume_path", "resume.pdf")
        self.resume_path = (self.base_dir / resume_file).resolve()
        
        print("[Bot] Parsing CV...")
        self.cv_parser = CVParser(str(self.resume_path))
        self.cv_text = self.cv_parser.parse()
        
        self.matcher = AIMatcher(
            cv_text=self.cv_text,
            model_name=self.config.get("ai_settings", {}).get("model", "gemini-2.5-flash")
        )
        
        self.mode = self.config.get("application_settings", {}).get("mode", "review")
        self.min_match_score = self.config.get("application_settings", {}).get("min_match_score", 65)
        self.max_apps = self.config.get("application_settings", {}).get("max_applications_per_run", 10)
        self.apps_submitted = 0

    def _sleep_human(self, min_s: float = 2.0, max_s: float = 4.5):
        """Randomized pause to emulate human behavior."""
        delay = random.uniform(min_s, max_s)
        time.sleep(delay)

    def launch_browser(self, playwright) -> BrowserContext:
        """Launches persistent Chromium session."""
        self.user_data_dir.mkdir(exist_ok=True)
        context = playwright.chromium.launch_persistent_context(
            user_data_dir=str(self.user_data_dir),
            headless=False,
            viewport={"width": 1280, "height": 800},
            args=[
                "--start-maximized",
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox"
            ]
        )
        return context

    def ensure_logged_in(self, page: Page):
        """Checks if user is logged in to LinkedIn, or prompts manual login."""
        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
        self._sleep_human(2, 3)

        if "login" in page.url or "checkpoint" in page.url or page.locator("a[href*='/login']").count() > 0:
            print("\n" + "="*60)
            print("🔑 ACTION REQUIRED: Please log in to LinkedIn in the opened browser window.")
            print("   Complete any 2FA or security checks as needed.")
            print("   Your session will be saved automatically for future runs.")
            print("="*60)
            input("Press [ENTER] in this terminal once you have successfully logged in... ")
            print("✅ Continuing with saved session...")

    def search_jobs(self, page: Page, keyword: str, location: str) -> bool:
        """Navigates to LinkedIn job search with Easy Apply filter and checks for results."""
        date_pref = self.config.get("search_settings", {}).get("date_posted", "past_month")
        tpr_code = "r2592000" if date_pref == "past_month" else "r604800"

        params = {
            "keywords": keyword,
            "location": location,
            "f_AL": "true",       # Easy Apply only
            "f_TPR": tpr_code,    # Date posted
            "sortBy": "R"
        }
        query_string = urllib.parse.urlencode(params)
        search_url = f"https://www.linkedin.com/jobs/search/?{query_string}"
        
        print(f"\n🔍 Searching: '{keyword}' in '{location}' (Easy Apply, {date_pref.replace('_', ' ')})")
        page.goto(search_url, wait_until="domcontentloaded")
        self._sleep_human(3, 5)

        # Check if LinkedIn shows "No matching jobs found"
        no_results_indicators = [
            ".jobs-search-no-results-banner",
            "div:has-text('No matching jobs found')",
            "div:has-text('No jobs found')",
            ".jobs-search-two-pane__no-results-banner"
        ]
        
        for sel in no_results_indicators:
            if page.locator(sel).count() > 0:
                print(f"   ⚠️ No matching jobs found for '{keyword}' in '{location}'.")
                return False

        # Check if any cards exist
        card_count = page.locator("li[data-occludable-job-id], .jobs-search-results__list-item").count()
        if card_count == 0:
            print(f"   ⚠️ 0 job cards found on page for '{keyword}'.")
            return False

        return True

    def extract_job_details(self, page: Page) -> Dict[str, Any]:
        """Extracts job title, company name, location, and description from details pane."""
        title = ""
        company = ""
        location = ""
        description = ""

        # Title
        for sel in [".job-details-jobs-unified-top-card__job-title", "h1.t-24", ".jobs-unified-top-card__job-title"]:
            if page.locator(sel).count() > 0:
                title = page.locator(sel).first.inner_text().strip()
                break

        # Company
        for sel in [".job-details-jobs-unified-top-card__company-name", ".jobs-unified-top-card__company-name", ".job-details-jobs-unified-top-card__primary-description a"]:
            if page.locator(sel).count() > 0:
                company = page.locator(sel).first.inner_text().strip()
                break

        # Location
        for sel in [".job-details-jobs-unified-top-card__primary-description-container", ".jobs-unified-top-card__bullet"]:
            if page.locator(sel).count() > 0:
                location = page.locator(sel).first.inner_text().strip()
                break

        # Full Description
        for sel in ["#job-details", ".jobs-description__content", ".jobs-box__html-content"]:
            if page.locator(sel).count() > 0:
                description = page.locator(sel).first.inner_text().strip()
                break

        return {
            "title": title or "Unknown Title",
            "company": company or "Unknown Company",
            "location": location,
            "description": description
        }

    def fill_screening_questions(self, page: Page):
        """Attempts to answer common screening questions inside Easy Apply modal."""
        profile = self.config["user_profile"]
        screening = profile.get("screening_answers", {})
        years_dict = screening.get("years_of_experience", {})

        # Handle numeric inputs (e.g. Years of experience)
        num_inputs = page.locator(".jobs-easy-apply-modal input[type='text'], .jobs-easy-apply-modal input[type='number']").all()
        for inp in num_inputs:
            try:
                label_elem = inp.locator("xpath=preceding-sibling::label | ancestor::div[contains(@class,'fb-dash-form-element')]//label").first
                label_text = label_elem.inner_text().lower() if label_elem.count() > 0 else ""
                
                # Check for experience keywords
                matched_val = None
                for skill_key, yrs in years_dict.items():
                    if skill_key in label_text:
                        matched_val = str(yrs)
                        break
                
                if matched_val is None and ("years" in label_text or "experience" in label_text):
                    matched_val = str(years_dict.get("default", 1))

                if matched_val and not inp.input_value():
                    inp.fill(matched_val)
                    self._sleep_human(0.5, 1.0)
            except Exception:
                pass

        # Handle Radio Buttons (Yes/No authorization, sponsorship, etc.)
        radio_groups = page.locator(".jobs-easy-apply-modal fieldset").all()
        for fs in radio_groups:
            try:
                fs_text = fs.inner_text().lower()
                # Work authorization: "Are you authorized to work...?" -> Yes
                if "authorized" in fs_text or "legally" in fs_text:
                    yes_radio = fs.locator("input[type='radio'][value='Yes'], label:has-text('Yes')").first
                    if yes_radio.count() > 0:
                        yes_radio.check()
                # Sponsorship: "Will you now or in the future require sponsorship...?" -> No (if config says false)
                elif "sponsorship" in fs_text or "sponsor" in fs_text:
                    no_radio = fs.locator("input[type='radio'][value='No'], label:has-text('No')").first
                    if no_radio.count() > 0:
                        no_radio.check()
                # Relocation: "Are you willing to relocate...?" -> Yes
                elif "relocate" in fs_text or "relocation" in fs_text:
                    yes_radio = fs.locator("input[type='radio'][value='Yes'], label:has-text('Yes')").first
                    if yes_radio.count() > 0:
                        yes_radio.check()
            except Exception:
                pass

    def handle_easy_apply_modal(self, page: Page, job_info: Dict[str, Any], match_result: Dict[str, Any]) -> bool:
        """Navigates through the Easy Apply modal dialog steps."""
        max_steps = 8
        step = 0

        while step < max_steps:
            step += 1
            self._sleep_human(1.5, 2.5)

            # Check if modal is still open
            modal = page.locator(".jobs-easy-apply-modal")
            if modal.count() == 0:
                print("   [Modal closed]")
                return False

            # Check for file upload (Resume) if required
            upload_input = page.locator(".jobs-easy-apply-modal input[type='file']")
            if upload_input.count() > 0 and self.resume_path.exists():
                try:
                    upload_input.first.set_input_files(str(self.resume_path))
                    self._sleep_human(1, 2)
                except Exception:
                    pass

            # Answer common screening questions
            self.fill_screening_questions(page)

            # Check for Submit button (Review or final step)
            submit_btn = page.locator("button[aria-label='Submit application'], button:has-text('Submit application')").first
            if submit_btn.count() > 0 and submit_btn.is_visible():
                print("\n" + "="*50)
                print(f"🎯 READY TO SUBMIT: {job_info['title']} at {job_info['company']}")
                print(f"   Match Score: {match_result['match_score']}% | Decision: {match_result['decision']}")
                print(f"   Reason: {match_result['reason']}")
                print("="*50)

                if self.mode == "review":
                    choice = input("👉 Submit application? [Enter = YES, 's' + Enter = SKIP]: ").strip().lower()
                    if choice == "s":
                        print("   Skipped by user.")
                        # Dismiss modal
                        page.keyboard.press("Escape")
                        self._sleep_human(1, 1.5)
                        dismiss_btn = page.locator("button[data-control-name='discard_application_confirm_btn']").first
                        if dismiss_btn.count() > 0:
                            dismiss_btn.click()
                        return False
                
                # Click Submit
                submit_btn.click()
                self._sleep_human(3, 4)
                print(f"✅ Application successfully submitted for {job_info['title']} at {job_info['company']}!")
                self.apps_submitted += 1

                # Close post-submit dialog if any
                done_btn = page.locator("button[aria-label='Dismiss'], button:has-text('Done')").first
                if done_btn.count() > 0:
                    done_btn.click()
                return True

            # Check for Next / Review button
            next_btn = page.locator("button[aria-label='Continue to next step'], button[aria-label='Review your application'], button:has-text('Next'), button:has-text('Review')").first
            if next_btn.count() > 0 and next_btn.is_visible():
                next_btn.click()
                continue
            else:
                # No clear button found, could be stuck on a required question
                break

        print("   Notice: Multi-step form requires additional manual input. Leaving open or skipping.")
        return False

    def process_job_cards(self, page: Page):
        """Iterates over job cards found in the search results."""
        # Scroll job list to trigger dynamic loading
        job_cards_container = page.locator(".jobs-search-results-list, .scaffold-layout__list").first
        if job_cards_container.count() > 0:
            for _ in range(4):
                job_cards_container.evaluate("e => e.scrollTop += 600")
                self._sleep_human(0.8, 1.5)

        cards = page.locator("li[data-occludable-job-id], .jobs-search-results__list-item").all()
        print(f"   Found {len(cards)} job listings on this page.")

        for idx, card in enumerate(cards):
            if self.apps_submitted >= self.max_apps:
                print(f"🛑 Reached target application limit ({self.max_apps}) for this run.")
                return

            try:
                # Scroll card into view and click
                card.scroll_into_view_if_needed()
                self._sleep_human(0.5, 1.0)
                card.click()
                self._sleep_human(1.5, 2.5)

                # Extract ID and details
                job_id = card.get_attribute("data-occludable-job-id") or f"card-{idx}"
                if self.tracker.is_processed(job_id):
                    continue

                details = self.extract_job_details(page)
                if not details["title"] or not details["description"]:
                    continue

                print(f"\n[{idx+1}/{len(cards)}] Assessing: {details['title']} @ {details['company']}")
                
                # AI Matching
                match_result = self.matcher.evaluate_job(
                    title=details["title"],
                    company=details["company"],
                    description=details["description"]
                )

                score = match_result.get("match_score", 0)
                decision = match_result.get("decision", "SKIP")
                reason = match_result.get("reason", "")
                print(f"   Score: {score}% | Recommendation: {decision} | {reason}")

                if score < self.min_match_score:
                    self.tracker.record_job(
                        job_id=job_id,
                        title=details["title"],
                        company=details["company"],
                        location=details["location"],
                        match_score=score,
                        status="REJECTED_LOW_SCORE",
                        notes=reason
                    )
                    continue

                # Check for Easy Apply button
                apply_btn = page.locator(".jobs-apply-button--top-card button, button.jobs-apply-button").first
                if apply_btn.count() == 0:
                    print("   (Not an Easy Apply posting or already applied)")
                    self.tracker.record_job(
                        job_id=job_id,
                        title=details["title"],
                        company=details["company"],
                        location=details["location"],
                        match_score=score,
                        status="SKIPPED",
                        notes="No Easy Apply button"
                    )
                    continue

                # Click Easy Apply and walk through the modal
                apply_btn.click()
                self._sleep_human(1.5, 2.5)

                applied = self.handle_easy_apply_modal(page, details, match_result)
                status = "APPLIED" if applied else "SKIPPED"
                self.tracker.record_job(
                    job_id=job_id,
                    title=details["title"],
                    company=details["company"],
                    location=details["location"],
                    match_score=score,
                    status=status,
                    notes=reason
                )

                # Pause between applications
                self._sleep_human(3.0, 6.0)

            except Exception as e:
                print(f"   Error processing job card: {e}")
                continue

    def run(self, dry_run: bool = False):
        """Main execution loop with adaptive query broadening."""
        with sync_playwright() as playwright:
            context = self.launch_browser(playwright)
            page = context.new_page()

            try:
                self.ensure_logged_in(page)

                keywords = self.config["search_settings"].get("keywords", ["AI Intern"])
                locations = self.config["search_settings"].get("locations", ["United Arab Emirates"])
                
                # Adaptive query broadening map
                fallback_mapping = {
                    "ai intern": ["AI", "Artificial Intelligence", "Junior AI"],
                    "artificial intelligence intern": ["Artificial Intelligence", "AI", "Machine Learning"],
                    "python intern": ["Python", "Junior Python", "Python Developer"],
                    "junior python developer": ["Python", "Software Engineer"],
                    "it intern": ["IT Support", "IT Assistant", "IT Trainee"],
                    "it support intern": ["IT Support", "Helpdesk", "IT"],
                    "machine learning intern": ["Machine Learning", "Data", "AI"],
                    "data analyst intern": ["Data Analyst", "Data Analysis"]
                }

                for loc in locations:
                    for kw in keywords:
                        if self.apps_submitted >= self.max_apps:
                            print(f"🛑 Reached daily application target ({self.max_apps}).")
                            return

                        has_results = self.search_jobs(page, kw, loc)

                        # If initial search had 0 results, adaptively try broader terms
                        if not has_results:
                            broader_terms = fallback_mapping.get(kw.lower(), [kw.split()[0]])
                            for broader in broader_terms:
                                if broader.lower() != kw.lower():
                                    print(f"   🔄 Adaptively broadening search: '{kw}' ➡️ '{broader}' in '{loc}'...")
                                    has_results = self.search_jobs(page, broader, loc)
                                    if has_results:
                                        break

                        if has_results:
                            if dry_run:
                                print("   [Dry Run Mode: Scoring jobs without applying]")
                            self.process_job_cards(page)

            finally:
                print("\n📊 Run complete. Current stats:")
                print(self.tracker.get_stats())
                context.close()

if __name__ == "__main__":
    import json
    with open(Path(__file__).parent / "config.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)
    bot = LinkedInEasyApplyBot(cfg)
    print("Bot initialized successfully.")
