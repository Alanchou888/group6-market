"""Build a standalone report source ZIP. Does not include TeX build products or datasets."""
import hashlib,json,zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'report/review_20261211'
files=[root/name for name in ['final_report.tex','final_report.pdf','template.tex','REPORT_BODY_CHATGPT_20261211.md','body_integrated.md','README.md','CHANGES.md','VALIDATION.md','validation.json','evidence_audit.json','remote_verification.json','REVIEW_VALIDATION.md','compile.ps1','compile.sh'] if (root/name).exists()]
files+=sorted(p for p in (root/'figures').iterdir() if p.suffix in ['.tex','.pdf','.png'])
manifest={p.relative_to(root).as_posix():dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in files}
archive=root/'final_report_source.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for p in files:z.write(p,p.relative_to(root))
 z.writestr('SOURCE_MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 assert all(hashlib.sha256(z.read(name)).hexdigest()==m['sha256'] for name,m in manifest.items())
print(json.dumps(dict(bytes=archive.stat().st_size,files=len(manifest)+1,sha256=hashlib.sha256(archive.read_bytes()).hexdigest())))
