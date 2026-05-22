# PowerShell script to convert report.md to DOCX and PDF using Pandoc
# Requires: Pandoc installed and optional LaTeX distribution for PDF

$cwd = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $cwd

$md = "report.md"
$docx = "AI-Legal-Chatbot-Report.docx"
$pdf = "AI-Legal-Chatbot-Report.pdf"

Write-Host "Converting $md to $docx ..."
pandoc $md -o $docx --metadata title="AI-Powered Legal Aid Chatbot Report"
if ($LASTEXITCODE -ne 0) { Write-Host "Pandoc DOCX conversion failed." ; exit 1 }

Write-Host "Converting $md to $pdf ..."
pandoc $md -o $pdf --pdf-engine=pdflatex --metadata title="AI-Powered Legal Aid Chatbot Report"
if ($LASTEXITCODE -ne 0) { Write-Host "Pandoc PDF conversion failed. Check LaTeX installation." ; exit 1 }

Write-Host "Conversion complete: $docx and $pdf created in $(Get-Location)"
