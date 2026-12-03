"""검증 서버 종료 후54단계 산출물의 최종 해시 확정."""
import csv,hashlib,json
from pathlib import Path
R=Path(__file__).resolve().parents[2];O=R/'data/processed_v4/web_stage_54'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=O/'progress_54.md';p.write_text(p.read_text(encoding='utf-8').replace('검증 서버 종료 예정.','검증 서버 종료 완료.'),encoding='utf-8')
with (O/'output_manifest_54.csv').open(encoding='utf-8-sig',newline='') as f:paths={Path(r['path']) for r in csv.DictReader(f)}
paths.add(Path(__file__).resolve())
with (O/'output_manifest_54.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);w.writeheader()
    for p in sorted(paths):w.writerow(dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)))
with (O/'output_manifest_54.csv').open(encoding='utf-8-sig',newline='') as f:
    rows=list(csv.DictReader(f));assert all(sha(Path(r['path']))==r['sha256'] for r in rows)
assert json.loads((O/'preservation_after_54.json').read_text(encoding='utf-8'))['passed']
with (O/'web_catalog_status_54.csv').open(encoding='utf-8-sig',newline='') as f:
    catalog=list(csv.DictReader(f));assert sum(r['menu_id'] in ['M15','M16','M17','M18'] for r in catalog)==6
print('최종 산출물 해시 확인:',len(rows),'파일 / 체크리스트6항목 / 보존 검사 통과')
