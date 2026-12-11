"""
LinkedIn AI Job Agent - Main Runner
Entry point for managing login, job search, AI matching, and applications.
"""

import sys
import json
from pathlib import Path

# Fix Windows console UTF-8 encoding for emojis
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from playwright.sync_api import sync_playwright

from easy_apply_bot import LinkedInEasyApplyBot
from tracker import ApplicationTracker

CONFIG_PATH = Path(__file__).parent / "config.json"

def load_config():
    if not CONFIG_PATH.exists():
        print(f"Error: {CONFIG_PATH} not found.")
        sys.exit(1)
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def run_login():
    """Opens a browser window for the user to log in and save session cookies."""
    print("\n" + "="*60)
    print("🌐 LINKEDIN LOGIN SESSION SETUP")
    print("="*60)
    print("1. A browser window will open.")
    print("2. Log in to your LinkedIn account normally (including 2FA if prompted).")
    print("3. Check the 'Remember me' box if available.")
    print("4. Once you see your LinkedIn Feed, come back here and press Enter.")
    print("="*60)

    cfg = load_config()
    bot = LinkedInEasyApplyBot(cfg)

    with sync_playwright() as playwright:
        context = bot.launch_browser(playwright)
        page = context.new_page()
        page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")
        
        input("\n👉 Press [ENTER] in this terminal AFTER you have logged in... ")
        print("✅ Session cookies saved successfully in ./browser_data! You won't need to log in again.")
        context.close()

def run_search_only():
    """Searches for jobs and calculates AI match scores without applying."""
    cfg = load_config()
    print("\n" + "="*60)
    print("🔍 AI MATCH REPORT (DRY RUN - NO APPLICATIONS SUBMITTED)")
    print("="*60)
    bot = LinkedInEasyApplyBot(cfg)
    bot.run(dry_run=True)

def run_apply(auto: bool = False):
    """Runs the AI job application assistant."""
    cfg = load_config()
    if auto:
        cfg["application_settings"]["mode"] = "auto"
    else:
        cfg["application_settings"]["mode"] = "review"

    mode_label = "FULLY AUTOMATED" if auto else "SUPERVISED REVIEW (Recommended)"
    print("\n" + "="*60)
    print(f"🚀 STARTING AI APPLICATION ASSISTANT ({mode_label})")
    print("="*60)
    bot = LinkedInEasyApplyBot(cfg)
    bot.run(dry_run=False)

def show_stats():
    """Displays tracking database stats."""
    tracker = ApplicationTracker(str(Path(__file__).parent / "jobs_tracker.db"))
    stats = tracker.get_stats()
    print("\n" + "="*60)
    print("📊 APPLICATION STATISTICS & HISTORY")
    print("="*60)
    for status, count in stats.items():
        print(f"  • {status:20}: {count}")

    recent = tracker.get_recent(10)
    if recent:
        print("\nRecent Applications / Evaluations:")
        print("-" * 60)
        for job in recent:
            print(f"[{job['status']:12}] Score: {job['match_score']:2}% | {job['title']} @ {job['company']}")
            if job['notes']:
                print(f"              Note: {job['notes']}")
    print("="*60)

def interactive_menu():
    while True:
        print("\n" + "="*50)
        print("🤖 LINKEDIN AI JOB APPLICATION AGENT")
        print("="*50)
        print("1. Log in to LinkedIn (First-time setup / refresh session)")
        print("2. Search & Score matching jobs (Dry Run / Test)")
        print("3. Run AI Job Application (Supervised Review Mode - Recommended)")
        print("4. Run AI Job Application (Fully Automatic Mode)")
        print("5. View Application Stats & History")
        print("6. Exit")
        print("="*50)

        choice = input("Select an option (1-6): ").strip()
        if choice == "1":
            run_login()
        elif choice == "2":
            run_search_only()
        elif choice == "3":
            run_apply(auto=False)
        elif choice == "4":
            run_apply(auto=True)
        elif choice == "5":
            show_stats()
        elif choice == "6":
            print("Goodbye!")
            break
        else:
            print("Invalid selection. Please choose 1-6.")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        cmd = sys.argv[1].lower()
        if cmd == "login":
            run_login()
        elif cmd == "search":
            run_search_only()
        elif cmd == "apply":
            run_apply(auto=False)
        elif cmd == "auto":
            run_apply(auto=True)
        elif cmd == "stats":
            show_stats()
        else:
            print(f"Unknown command: {cmd}")
            print("Usage: python main.py [login|search|apply|auto|stats]")
    else:
        interactive_menu()
