"""서버 종료 후 새53단계 산출물의 최종 해시를 기록한다."""
import csv,hashlib,json
from pathlib import Path
R=Path(__file__).resolve().parents[2];OUT=R/'data/processed_v4/web_stage_53'
portable=json.loads((OUT/'portable_reuse_validation_53.json').read_text(encoding='utf-8'));assert portable['passed'] and portable['source']=='portable_v2'
p=OUT/'web_implementation_report_53.md';s=p.read_text(encoding='utf-8');s=s.replace('기존 API OpenAPI와 Swagger/ReDoc는 유지했다.','신규 전체 예측 portable v2를 기존 load_saved_forecast로 불러와 farm1890/product189/weekly27행을 예측 재실행 없이 재사용하는 검증도 통과했다. 기존 API OpenAPI와 Swagger/ReDoc는 유지했다.');p.write_text(s,encoding='utf-8')
p=OUT/'progress_53.md';p.write_text(p.read_text(encoding='utf-8').replace('검증용 서버 종료 예정.','검증용 서버 종료 완료.'),encoding='utf-8')
with (OUT/'output_manifest_53.csv').open(encoding='utf-8-sig',newline='') as f:paths={Path(r['path']) for r in csv.DictReader(f)}
paths|=set((R/'tests/stage53').glob('*.py'))|{p for p in OUT.rglob('*') if p.is_file() and p.name!='output_manifest_53.csv'}
with (OUT/'output_manifest_53.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);w.writeheader()
    for p in sorted(paths):w.writerow(dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
with (OUT/'output_manifest_53.csv').open(encoding='utf-8-sig',newline='') as f:
    rows=list(csv.DictReader(f));assert all(hashlib.sha256(Path(r['path']).read_bytes()).hexdigest()==r['sha256'] for r in rows)
print('최종 manifest SHA256 확인:',len(rows),'파일')
