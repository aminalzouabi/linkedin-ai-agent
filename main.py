"""Local job application assistant. Never accesses job platforms."""
import argparse
import hashlib
import json
from pathlib import Path
from ai_matcher import AIMatcher
from tracker import ApplicationTracker

ROOT = Path(__file__).resolve().parent

def job_id(title, company, reference=""):
    value = reference.strip() or f"{company.strip().casefold()}|{title.strip().casefold()}"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=str(ROOT / "jobs_tracker.db"))
    sub = parser.add_subparsers(dest="command", required=True)
    evaluate = sub.add_parser("evaluate", help="Compare a manually supplied job description to your CV")
    evaluate.add_argument("--cv", required=True, help="PDF or UTF-8 text CV")
    evaluate.add_argument("--description", required=True, help="Local UTF-8 job description file")
    evaluate.add_argument("--title", required=True)
    evaluate.add_argument("--company", required=True)
    evaluate.add_argument("--reference", default="", help="Optional manually entered stable job identifier or URL; never fetched")
    evaluate.add_argument("--gemini", action="store_true", help="Opt in to sending CV and job text to Google Gemini")
    evaluate.add_argument("--model", default="gemini-2.5-flash")
    status = sub.add_parser("status", help="Manually update an existing record")
    status.add_argument("id")
    status.add_argument("status", choices=["REVIEWED", "APPLIED", "INTERVIEW", "REJECTED", "OFFER", "WITHDRAWN"])
    sub.add_parser("stats", help="Show local records and counts")
    args = parser.parse_args(argv)
    tracker = ApplicationTracker(args.db)
    if args.command == "evaluate":
        path = Path(args.cv).resolve()
        if path.suffix.lower() == ".pdf":
            from cv_parser import CVParser
            cv = CVParser(str(path)).parse()
        else:
            cv = path.read_text(encoding="utf-8")
        description = Path(args.description).read_text(encoding="utf-8")
        if not cv.strip() or not description.strip():
            parser.error("CV and description must contain readable text.")
        key = job_id(args.title, args.company, args.reference)
        result = AIMatcher(cv, model_name=args.model, use_gemini=args.gemini).evaluate_job(args.title, args.company, description)
        result["job_id"] = key
        if not tracker.is_processed(key):
            tracker.record_job(key, args.title, args.company, url=args.reference, match_score=result["match_score"], status="REVIEWED", notes=result["reason"])
        else:
            result["note"] = "Already tracked; existing application status was preserved."
        print(json.dumps(result, indent=2, ensure_ascii=True))
    elif args.command == "status":
        with tracker._get_connection() as conn:
            cursor = conn.execute("UPDATE jobs SET status = ? WHERE job_id = ?", (args.status, args.id))
            if cursor.rowcount != 1:
                parser.error("Unknown job ID; evaluate the job first.")
        print("Status updated. No application was submitted by this program.")
    else:
        print(json.dumps({"counts": tracker.get_stats(), "recent": tracker.get_recent()}, indent=2, ensure_ascii=True))

if __name__ == "__main__":
    main()
