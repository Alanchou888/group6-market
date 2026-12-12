"""Package verified report materials without credentials, sessions or whole raw datasets."""

import hashlib, json, zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
handoff = root / "report/handoff"
validation = json.loads(
    (handoff / "results/validation_summary.json").read_text(encoding="utf-8")
)
assert validation["pytest"]["failed"] == 0 and validation["pytest"]["skipped"] == 0
assert validation["clean_install"]["status"] == "passed", (
    "Clean install must have actually completed"
)
assert (
    validation["playwright_fresh_restored"]["unexpected"] == 0
    and validation["playwright_fresh_restored"]["skipped"] == 0
)
assert all(not n for n in validation["quality"].values())
assert all(not n for n in validation["mongo_quality"].values())
files = [
    root / "REPORT_HANDOFF.md",
    *sorted(p for p in handoff.rglob("*") if p.is_file()),
]
files += [
    root / "report/final/final_report.tex",
    root / "report/final/final_report.pdf",
]
files += sorted((root / "report/final/figures").glob("*.png"))
files += sorted((root / "report/market_proposal/figures").glob("*.tex"))
assert all(
    p.name not in [".env", "postgresql.dump", "mongodb.archive.gz"]
    and (p.suffix != ".log" or p.is_relative_to(handoff / "results"))
    for p in files
)
manifest = {
    str(p.relative_to(root)).replace("\\", "/"): dict(
        bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest()
    )
    for p in files
}
archive = root / "report_handoff.zip"
with zipfile.ZipFile(
    archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
) as z:
    for p in files:
        z.write(p, p.relative_to(root))
    z.writestr(
        "PACKAGE_MANIFEST.json", json.dumps(manifest, ensure_ascii=False, indent=2)
    )
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for name, meta in manifest.items():
        assert hashlib.sha256(z.read(name)).hexdigest() == meta["sha256"]
print(
    json.dumps(
        dict(
            path=str(archive),
            bytes=archive.stat().st_size,
            files=len(manifest) + 1,
            sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
        ),
        ensure_ascii=False,
    )
)
