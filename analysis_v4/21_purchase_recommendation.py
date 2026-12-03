# 학습 안내: 7일 범위의 순수 kg 부분 발주 검토을 공통 실행기에 위임하는 진입점이다.
# 학습 관점: 단계 번호 위임 / 예측/계산과 거래 생성 구분.
"""40-3 순수kg 부분 권장. 실제 발주 생성 없음."""
from inventory_stage40_runner import main
# 직접 실행할 때만 공통 main(3)을 호출해 해당 단계를 선택한다. 여기서 계산식을 중복 구현하거나 실제 거래를 생성하지 않는다.
if __name__=='__main__':raise SystemExit(main(3))
