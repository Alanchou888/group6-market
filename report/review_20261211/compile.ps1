$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
1..2 | ForEach-Object {
    & xelatex -interaction=nonstopmode -halt-on-error final_report.tex
    if ($LASTEXITCODE -ne 0) { throw "XeLaTeX compilation failed" }
}
