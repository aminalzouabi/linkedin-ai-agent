"""
CV Parser Module
Reads and extracts text and structured details from PDF resumes.
"""

import os
from pathlib import Path
import pypdf

class CVParser:
    def __init__(self, pdf_path: str):
        self.pdf_path = Path(pdf_path)
        if not self.pdf_path.is_absolute():
            self.pdf_path = Path(__file__).parent / pdf_path
        self.raw_text = ""

    def parse(self) -> str:
        """Extracts all text from the PDF resume."""
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"Resume file not found at: {self.pdf_path}")
        
        reader = pypdf.PdfReader(str(self.pdf_path))
        extracted_pages = []
        for idx, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            extracted_pages.append(text)
        
        self.raw_text = "\n\n".join(extracted_pages).strip()
        return self.raw_text

    def get_summary(self) -> str:
        """Returns clean text ready for LLM prompts."""
        if not self.raw_text:
            self.parse()
        return self.raw_text

if __name__ == "__main__":
    parser = CVParser("resume.pdf")
    text = parser.parse()
    print(f"Extracted {len(text)} characters from resume.pdf")
    print("Preview:\n" + text[:300])
