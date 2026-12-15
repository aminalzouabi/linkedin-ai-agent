import unittest
import tempfile
import json
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from ai_matcher import AIMatcher
from main import main, job_id

class LocalTests(unittest.TestCase):
    def test_only_cv_skills_are_matched(self):
        result = AIMatcher("Python").evaluate_job("Developer", "Example", "Python and Docker")
        self.assertEqual(result["match_score"], 50)
        self.assertEqual(result["matched_skills"], ["python"])
        self.assertEqual(result["missing_skills"], ["docker"])

    def test_no_known_skills_requires_review(self):
        self.assertEqual(AIMatcher("Python").evaluate_job("Clerk", "Example", "Filing")["decision"], "REVIEW")

    def test_local_workflow_and_status_preservation(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "cv.txt").write_text("Python", encoding="utf-8")
            (root / "job.txt").write_text("Python and Docker", encoding="utf-8")
            args = ["--db", str(root / "jobs.db")]
            command = args + ["evaluate", "--cv", str(root / "cv.txt"), "--description",
                             str(root / "job.txt"), "--title", "Developer", "--company", "Example",
                             "--reference", "https://example.invalid/job"]
            with patch("socket.socket", side_effect=AssertionError("Unexpected network access")):
                with redirect_stdout(StringIO()):
                    main(command)
                    main(args + ["status", job_id("Developer", "Example", "https://example.invalid/job"), "APPLIED"])
                    main(command)
                output = StringIO()
                with redirect_stdout(output):
                    main(args + ["stats"])
                counts = json.loads(output.getvalue())["counts"]
                self.assertEqual(counts, {"APPLIED": 1, "TOTAL": 1})

    def test_old_commands_are_disabled(self):
        for command in ("login", "search", "apply", "auto"):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main([command])

if __name__ == "__main__":
    unittest.main()
