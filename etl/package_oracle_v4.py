"""모든 V4 검증 PASS 후에만 팀원 공유 ZIP 생성 및 실제 해제 검증."""
from pathlib import Path
import hashlib,json,zipfile,tempfile,csv
from v4_common import *

def main():
    for name in ['validation_summary.json','ai_validation_summary.json','reproducibility.json']:
        state=json.loads((REPORT/name).read_text(encoding='utf-8'));assert state['status']=='PASS',name
    assert protected()==json.loads((REPORT/'protected_hashes.json').read_text(encoding='utf-8'))
    expected=set(SCHEMA);core=list(OUT.glob('*.csv'));assert {p.stem for p in core}==expected and len(core)==22
    for p in core:
        with p.open(encoding='utf-8-sig',newline='') as handle:assert next(csv.reader(handle))==list(SCHEMA[p.stem]['columns'])
    repro=json.loads((REPORT/'reproducibility.json').read_text(encoding='utf-8'))
    assert {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in core}==repro['hashes']
    # 필수 설명서와 실행한 검증 결과의 존재를 확인한다.
    required=['README.md','README_KR.txt','product_catalog.md','allocation_policy.md','v3_v4_changes.md','reports/oracle_load_order.md','reports/validation_report.md','reports/product_id_mapping.csv']
    assert all((OUT/p).is_file() for p in required)
    for p in OUT.rglob('*'):
        if p.is_file() and p.suffix in ['.csv','.md','.txt','.json']:
            text=p.read_text(encoding='utf-8-sig');assert '\ufffd' not in text,str(p)
    assert '육성기' in (OUT/'README_KR.txt').read_text(encoding='utf-8-sig') and '비육 후기용' in (OUT/'product_catalog.md').read_text(encoding='utf-8')
    # 출력 목록의 자기 해시는 순환하므로 제외한다. ZIP 검증 결과는 ZIP 밖에 기록한다.
    paths=sorted(p for p in OUT.rglob('*') if p.is_file() and p.name!='output_manifest.csv')
    assert not any(p.suffix.lower() in ['.py','.pyc','.pkl','.joblib','.hwp','.xlsx'] for p in paths)
    manifest=[]
    for p in paths:manifest.append(dict(path=p.relative_to(OUT).as_posix(),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    save(pd.DataFrame(manifest),REPORT/'output_manifest.csv')
    paths=sorted(p for p in OUT.rglob('*') if p.is_file())
    zip_path=ROOT/'Hanwoo_Oracle_Data_V4.zip';v3_hash=hashlib.sha256((ROOT/'Hanwoo_Oracle_Data_V3.zip').read_bytes()).hexdigest()
    assert not zip_path.exists(),'기존 V4 ZIP이 있어 덮어쓰지 않음'
    with zipfile.ZipFile(zip_path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for p in paths:archive.write(p,'oracle_v4/'+p.relative_to(OUT).as_posix())
    with zipfile.ZipFile(zip_path) as archive:
        assert archive.testzip() is None,'ZIP CRC 실패'
        names=archive.namelist();assert len(names)==len(set(names))==len(paths)
        assert set(names)=={'oracle_v4/'+p.relative_to(OUT).as_posix() for p in paths}
        for p in paths:assert hashlib.sha256(archive.read('oracle_v4/'+p.relative_to(OUT).as_posix())).hexdigest()==hashlib.sha256(p.read_bytes()).hexdigest()
        temp_root=Path(tempfile.gettempdir()).resolve()
        with tempfile.TemporaryDirectory(prefix='HanwooV4_verify_',dir=temp_root) as directory:
            dest=Path(directory).resolve();assert dest.parent==temp_root and dest.name.startswith('HanwooV4_verify_')
            for name in names:assert (dest/name).resolve().is_relative_to(dest)
            archive.extractall(dest)
            extracted=dest/'oracle_v4';csvs=list(extracted.glob('*.csv'))
            assert len(csvs)==22 and {p.stem for p in csvs}==expected
            for p in paths:assert (extracted/p.relative_to(OUT)).read_bytes()==p.read_bytes()
            assert (extracted/'README_KR.txt').read_text(encoding='utf-8-sig')==(OUT/'README_KR.txt').read_text(encoding='utf-8-sig')
    assert hashlib.sha256((ROOT/'Hanwoo_Oracle_Data_V3.zip').read_bytes()).hexdigest()==v3_hash
    assert protected()==json.loads((REPORT/'protected_hashes.json').read_text(encoding='utf-8'))
    result=dict(status='PASS',zip_path=str(zip_path),bytes=zip_path.stat().st_size,MiB=round(zip_path.stat().st_size/1024**2,2),included_files=len(paths),table_csv_count=22,missing_csv=[],CRC='PASS',all_file_SHA256='PASS',actual_extract_and_compare='PASS',Korean_UTF8='PASS',V3_zip_unchanged=True,sha256=hashlib.sha256(zip_path.read_bytes()).hexdigest())
    (PROC/'zip_verification_v4.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':main()
