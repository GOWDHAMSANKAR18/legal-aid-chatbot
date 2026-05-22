AI-Powered Legal Aid Chatbot — Documentation and Export Instructions

Contents:
- diagrams/: SVG diagrams (architecture, ER, sequence)
- report.md: Full project report in Markdown ready for conversion
- test_matrix.csv: Detailed test matrix (120 test cases)

Converting the Markdown report to PDF or Word (requires Pandoc + TeX for PDF):

Windows (PowerShell):
1. Install Pandoc: https://pandoc.org/installing.html
2. (Optional) Install MikTeX or TeX Live for PDF generation.

Run:
```powershell
cd legal_aid_chatbot-main/docs
pandoc report.md -o "AI-Legal-Chatbot-Report.docx" --metadata title="AI-Powered Legal Aid Chatbot Report"
pandoc report.md -o "AI-Legal-Chatbot-Report.pdf" --pdf-engine=pdflatex --metadata title="AI-Powered Legal Aid Chatbot Report"
```

Linux / macOS (bash):
```bash
cd legal_aid_chatbot-main/docs
pandoc report.md -o "AI-Legal-Chatbot-Report.docx"
pandoc report.md -o "AI-Legal-Chatbot-Report.pdf" --pdf-engine=pdflatex
```

Notes:
- Pandoc will convert Markdown to DOCX/PDF but for advanced styling you can provide a custom reference DOCX or LaTeX template.
- The SVG diagrams will be embedded in the PDF/DOCX if pandoc recognizes them; if not, convert SVGs to PNGs using an external tool (e.g., Inkscape) and reference PNGs in the Markdown.

If you want, I can:
- Attempt to generate DOCX/PDF here (requires Pandoc installed in the environment). I can create a script that converts SVGs to PNG using Inkscape if available.
- Generate a styled DOCX using a reference template.

