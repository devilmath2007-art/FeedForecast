from pathlib import Path
R=Path(__file__).resolve().parents[2];p=R/'web/static/js/inventory.js';s=p.read_text(encoding='utf-8');s=s.replace("['scheduled_receipts_kg','정상 예정 입고','receipts']","['scheduled_receipts_kg','등록된 정상 예정 입고','receipts'],['scenario_incoming_kg','선택 시나리오 반영 입고','receipts']");p.write_text(s,encoding='utf-8')
