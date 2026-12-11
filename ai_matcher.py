"""
AI Job Matcher Module
Evaluates job descriptions against the candidate's CV using Gemini LLM (or smart fallback heuristic).
"""

import os
import json
import re
from typing import Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()

class AIMatcher:
    def __init__(self, cv_text: str, model_name: str = "gemini-2.5-flash"):
        self.cv_text = cv_text
        self.model_name = model_name
        self.api_key = os.getenv("GEMINI_API_KEY")
        self.client = None

        if self.api_key:
            try:
                from google import genai
                self.client = genai.Client(api_key=self.api_key)
            except Exception as e:
                print(f"[AIMatcher] Notice: Could not initialize Gemini client: {e}. Using fallback heuristic matcher.")

    def evaluate_job(self, title: str, company: str, description: str) -> Dict[str, Any]:
        """
        Evaluates the fit between the candidate's CV and the job listing.
        Returns a dictionary with match_score (0-100), decision, matched_skills, missing_skills, and reason.
        """
        if self.client:
            try:
                return self._evaluate_with_gemini(title, company, description)
            except Exception as e:
                print(f"[AIMatcher] Gemini API error ({e}). Falling back to heuristic matcher.")
                return self._evaluate_with_heuristic(title, company, description)
        else:
            return self._evaluate_with_heuristic(title, company, description)

    def _evaluate_with_gemini(self, title: str, company: str, description: str) -> Dict[str, Any]:
        prompt = f"""
You are an expert AI Career Coach and Recruiter. Evaluate whether the following candidate is a good match for this job posting.

Candidate Profile & CV:
\"\"\"
{self.cv_text}
\"\"\"

Job Posting:
Title: {title}
Company: {company}
Description:
\"\"\"
{description[:3500]}
\"\"\"

Instructions:
1. Provide a match score from 0 to 100 based on realistic requirements:
   - For an AI/Tech student/intern, internships and junior/entry-level developer/data/AI roles are great matches.
   - Positions requiring 4+ years of professional experience, Senior, or Lead roles should receive lower scores (<50).
2. Recommend one of: "APPLY", "REVIEW", or "SKIP".
3. Extract matching skills and missing skills.
4. Provide a brief explanation.

Return ONLY a valid JSON object with this exact structure:
{{
  "match_score": 85,
  "decision": "APPLY",
  "matched_skills": ["Python", "AI", "Problem Solving"],
  "missing_skills": ["AWS", "Docker"],
  "reason": "Concise 1-2 sentence explanation of why this job is or isn't a fit."
}}
"""
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=prompt,
        )
        response_text = response.text.strip()
        
        # Clean any markdown code blocks
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0].strip()
        elif "```" in response_text:
            response_text = response_text.split("```")[1].split("```")[0].strip()

        return json.loads(response_text)

    def _evaluate_with_heuristic(self, title: str, company: str, description: str) -> Dict[str, Any]:
        """
        Intelligent rule-based evaluator that checks title seniority, education fit, and technical keywords.
        """
        title_lower = title.lower()
        desc_lower = description.lower()
        combined = f"{title_lower} {desc_lower}"

        score = 50
        matched_skills = []
        missing_skills = []

        # Seniority penalty
        senior_keywords = ["senior", "lead", "principal", "manager", "director", "head of", "architect"]
        if any(w in title_lower for w in senior_keywords):
            score -= 35
            reason = "Role is senior/lead level; candidate is a student/junior."
            return {
                "match_score": max(15, score),
                "decision": "SKIP",
                "matched_skills": [],
                "missing_skills": ["5+ years senior leadership experience"],
                "reason": reason
            }

        # Junior/Intern bonus
        junior_keywords = ["intern", "internship", "junior", "trainee", "entry level", "student", "graduate", "fresher"]
        if any(w in title_lower for w in junior_keywords) or any(w in desc_lower[:300] for w in junior_keywords):
            score += 20

        # Skill checks
        key_skills = {
            "python": 12,
            "c++": 8,
            "artificial intelligence": 15,
            "machine learning": 12,
            "data analysis": 10,
            "sql": 5,
            "deep learning": 8,
            "problem solving": 5,
            "mathematics": 5,
            "arabic": 5,
            "english": 5
        }

        for skill, weight in key_skills.items():
            if skill in combined:
                matched_skills.append(skill.title())
                score += weight

        # Missing skills identification
        other_tech = ["docker", "kubernetes", "aws", "azure", "react", "java", "tensorflow", "pytorch"]
        for tech in other_tech:
            if tech in desc_lower and tech not in self.cv_text.lower():
                missing_skills.append(tech.title())

        # Cap score between 10 and 98
        score = min(98, max(15, score))

        if score >= 65:
            decision = "APPLY"
            reason = f"Good match for student profile with relevant skills in {', '.join(matched_skills[:3])}."
        elif score >= 50:
            decision = "REVIEW"
            reason = "Moderate match; some requirements may exceed current academic level."
        else:
            decision = "SKIP"
            reason = "Low relevance or too high experience requirements."

        return {
            "match_score": score,
            "decision": decision,
            "matched_skills": matched_skills,
            "missing_skills": missing_skills[:4],
            "reason": reason
        }

if __name__ == "__main__":
    cv_sample = "Sample applicant. Computer science student. Skills: Python, C++, and linear algebra."
    matcher = AIMatcher(cv_sample)
    test_result = matcher.evaluate_job(
        title="AI Engineering Intern",
        company="TechCorp UAE",
        description="We are seeking an enthusiastic AI Intern with Python knowledge and passion for machine learning."
    )
    print("Test Matcher Result:")
    print(json.dumps(test_result, indent=2))
