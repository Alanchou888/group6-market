#!/bin/sh
set -eu
cd "$(dirname "$0")"
xelatex -interaction=nonstopmode -halt-on-error final_report.tex
xelatex -interaction=nonstopmode -halt-on-error final_report.tex
