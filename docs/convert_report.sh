#!/bin/bash
# Script to convert report.md to DOCX and PDF using pandoc
# Requires: pandoc and a TeX engine (pdflatex)

cd "$(dirname "$0")"

pandoc report.md -o "AI-Legal-Chatbot-Report.docx" --metadata title="AI-Powered Legal Aid Chatbot Report"
if [ $? -ne 0 ]; then
  echo "Pandoc DOCX conversion failed"
  exit 1
fi

pandoc report.md -o "AI-Legal-Chatbot-Report.pdf" --pdf-engine=pdflatex --metadata title="AI-Powered Legal Aid Chatbot Report"
if [ $? -ne 0 ]; then
  echo "Pandoc PDF conversion failed. Ensure LaTeX is installed."
  exit 1
fi

echo "Generated AI-Legal-Chatbot-Report.docx and AI-Legal-Chatbot-Report.pdf"
