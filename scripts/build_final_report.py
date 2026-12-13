"""Compile the maintained TeX source twice, preserving the last PDF on failure."""
from pathlib import Path
import shutil
import subprocess
import tempfile

folder = Path(__file__).resolve().parents[1] / "report" / "final"


def compile_pdf(stem):
    with tempfile.TemporaryDirectory() as temp:
        shutil.copytree(folder / "figures", Path(temp) / "figures")
        shutil.copyfile(folder / (stem + ".tex"), Path(temp) / (stem + ".tex"))
        for _ in range(2):
            subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error",
                            stem + ".tex"], cwd=temp, check=True)
        shutil.copyfile(Path(temp) / (stem + ".pdf"), folder / (stem + ".pdf"))


if __name__ == "__main__":
    compile_pdf("final_report")
