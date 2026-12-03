# 40단계 검증

| check | status |
| --- | --- |
| 부분 입고/취소/미확정 제외 | PASS |
| 부분 출고/취소/미확정 제외 | PASS |
| 원장만 합산하고 입출고 이중 합산 안 함 | PASS |
| 지연 납품 다음날 가정과 MAX 기본정책 | PASS |
| 독립 수요 합산 대체정책 | PASS |
| 주문→납품 이동과 7일 밖 물량 보존 | PASS |
| 확정 입고 잔량/정상 재고 | PASS |
| 만료일 당일 사용/미사용 잔량만 만료 | PASS |
| 유통기한 중복 차감 방지 | PASS |
| FEFO로 사용한 LOT를 다시 만료 차감하지 않음 | PASS |
| 물리재고/이월 부족/순재고 분리 | PASS |
| 당일 미충족 이월을 매일 다시 누적하지 않음 | PASS |
| 정확히0은 부족이 아님 | PASS |
| 안전재고 미달과 실제 부족 구분 | PASS |
| 미래 원장 변조/삭제 전후 기준일 재고 불변 | PASS |
| 상태 변경 이력 없는 과거 복원 거부 | PASS |
| 재고 마감 근거 없음 거부 | PASS |
| 소비 누락을0으로 확정하지 않음 | PASS |
| 음수 LOT 원장 거부 | PASS |
| 품질 차단 재고 제외 | PASS |
| 만료 재고 제외 | PASS |
| 사용불가 사유 합집합 중복 제거 | PASS |
| 지연 입고 기본 제외/회수는 가정 시나리오 | PASS |
| 정상 예정 입고 1일 지연 | PASS |
| 미래 입고 미확보 시나리오 | PASS |
| 권장량 음수/중복 입고 차감 없음 | PASS |
| 정상 납기 이전 부족은 남음 | PASS |
| 권장 적용 후 부족 감소/악화 없음 | PASS |
| 목표 입고일/실제 효과 가정일/발주일 일치 | PASS |
| 포장중량/참고 배수를 실제 신규 발주 단위로 강제하지 않음 | PASS |
| 보호기간 초과는 미확보수요0으로 처리하지 않음 | PASS |
| 비활성 공급업체 추천 제외 | PASS |
| 동적 완료일/월말/연말/윤년 2032-02-29 | PASS |
| 동적 완료일/월말/연말/윤년 2032-12-31 | PASS |
| 동적 완료일/월말/연말/윤년 2033-04-30 | PASS |
| 최신39-1 예측 범위와 재고 동일 기준일 | PASS |
| 학습일 엄격 이전 | PASS |
| 원장 장부/가용/사용불가 관계 | PASS |
| BASE 상품×날짜 행수 | PASS |
| 전체 시나리오 모든 상품 포함 | PASS |
| 권장 수량 비음수 | PASS |
| 공급업체 사업자 연결 | PASS |
| 기존 파일 전체 SHA 일치 | PASS |
| 비교 그래프12개 | PASS |
| 신규 실거래/모델 학습 없음 | PASS |
| 12개 PNG 무결성 | PASS |

{
  "status": "PASS_WITH_DOCUMENTED_LIMITATIONS",
  "checks": 46,
  "failed": 0,
  "protected_files": 1817,
  "complete_asof_reconstruction": false,
  "final_procurement_policy_confirmed": false,
  "actual_oracle_access": false,
  "actual_purchase_created": false,
  "model_training": false
}

추가 독립 Decimal/납기/파일/무학습 검증 10개 통과. 최종 총 56개 통과.
                                check status
       독립 Decimal 원장 합계와 전체 LOT 잔량 일치   PASS
 독립 Decimal purchase_orders 미이행 잔량 일치   PASS
          독립 Decimal orders 미이행 잔량 일치   PASS
            권장 효과 입고일/납기/입고 후 안전재고 일치   PASS
         미확정 최종 권장량과 보호기간을0으로 위조하지 않음   PASS
                  예측 범위 밖 추가 수요 날짜 순서   PASS
                     필수 19개 실행 산출물 존재   PASS
             UTF-8 BOM CSV/한글 대체문자 없음   PASS
fit/train/predict 금지 패치 상태에서 통합 실행 완료   PASS
                      최종 기존 1817파일 보존   PASS
