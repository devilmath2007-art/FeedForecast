# 학습 안내: 39-1 날짜 규칙을 적용하는 운영 실행기를 호출하는 짧은 진입점이다.
# 학습 관점: 진입점 위임 / 학습·추론 명령 분기.
"""39-1 운영 진입점. 39단계 원본 코드는 작업 전 백업에 보존한다."""
import sys
from date_rule_revision_v4 import main

# 직접 실행할 때 date_rule_revision_v4.main()의 반환값을 종료 코드로 넘긴다. 단순 import 때는 이 조건의 호출을 하지 않는다.
if __name__ == "__main__":
    sys.exit(main())
