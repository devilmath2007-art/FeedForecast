# 데이터 연결 업무 규칙 — 44단계
## 현재 구현 / 제안
현재: CSV→load_csv 또는 Python 테이블별DataFrame/records→from_frames→AnalysisService. HTTP AnalysisRequest는옵션만받고내부인증CSV를읽으며거래자료tables는422다. 평가API의predictions/actuals 입력은업무거래입력과다른기능이다. oracle_input_example_44.json의envelope는향후연동제안이고 현재HTTP에보낼수없다. 신규endpoint/Oracle연결/동기화/운영adapter는만들지않았다. 테스트도구의Decimal검증은새운영기능이아니다.

우선제안A: Spring이권한과일관된Oracle조회snapshot을보증→명시DTO/계약구성→향후Python입력adapter/HTTP수신기능→기존서비스→JSON→Spring이필요결과저장. Python직접Oracle조회B는드라이버/DB계정/네트워크/조회트랜잭션책임이Python으로늘지만전체거래JSON전송을줄일수있다. A도대량거래를매회보내면크기/직렬화/재전송비용이높다. 이번실제내부records직렬화추정 140,124,672bytes이며계정행은없다. 이수치는payload크기측정이지전송부하시험이아니다. 증분은watermark만으로완성되지않고중복/upsert/지연확정/변경·취소/전송원자성/마감/누락처리규칙이필요하다. 현재상태ful증분입력/요약특징캐시는구현하지않았다.

## 자료형
NUMBER(19) 전체양수범위상한9,999,999,999,999,999,999는Java Long상한9,223,372,036,854,775,807보다크다. ID는수량과분리하고제안전달규격은십진문자열/JavaBigInteger 또는범위보증된Long/Python int다. JS number 안전정수2^53-1도고려한다. 현재API옵션ID는StrictInt라문자열을받지않으며제안형식은추가adapter가필요하다. 기존pandas/NumPy검증은int64/float64를거쳐설계전범위ID의완전호환을보장하지않는다. 현데이터ID범위는별도검증했다.
NUMBER(10)도최대9,999,999,999여서Integer범위검증없는int매핑은부적절하다. 수량NUMBER(12,2) 최대9,999,999,999.99kg, package_weight NUMBER(10,2) 최대99,999,999.99kg, 평가NUMBER(12,4) 최대99,999,999.9999kg다. JavaBigDecimal/전달십진문자열로경계를보존하고Python모델계산은기존float32특징/float64집계를유지한다. 원입력2자리초과는임의반올림하지않고오류, 예측저장경계만합산후HALF_UP2자리다.
VARCHAR2(n CHAR)는문자길이, CHAR(1)Y/N은boolean과동일자료형이아니다. bool('N')은True가되므로명시매핑한다. Oracle빈문자열은NULL로취급한다. 입력NaN/Infinity는거부하며미수집/NULL을0으로바꾸지않는다. JSON응답의NaN/NaT/Infinity는기존to_dict에서null이되므로미정의사유도반환한다. 숫자0과자료없음은다르다.

## 날짜·확정·시간
Oracle DATE는시각도저장하지만설계의업무날짜는자정이다. usage_date/expected_receipt_date/expected_delivery_date/manufactured_on/expires_on/학습·예측·평가DATE는LocalDate/ISO날짜로전달하되원DB시각이자정인지먼저확인한다. ordered_at/received_at/shipped_at/occurred_at/created_at/updated_at/상태변경일/실행시각은TIMESTAMP(6)와LocalDateTime이며실제시각을보존한다. 시간대없는DB값의전달기준은Asia/Seoul local을제안했지만팀확정이필요하고UTC오프셋을임의로버리지않는다.
주문발생=orders.ordered_at, 소비발생=usage_date, 발주발생=purchase_orders.ordered_at, 입고예정=expected_receipt_date, 실제입고=received_at, 납품예정=expected_delivery_date, 실제출고=shipped_at, 원장이동=occurred_at, 등록/수정=created_at/updated_at다. 별도confirmed_at·전체변경이력·collection_complete_at컬럼은없다. 거래CONFIRMED와그시각NN이수집완료전체증빙은아니다.
metadata.coverage/불완전날짜/출처, inventory_coverage는Python호출문맥이며DB필수컬럼을추가한것이아니다. 현재인증V4는해시/생성범위로마감을설명한다. 실제운영은Spring조회snapshot/수집기보증으로대체해야한다. 같은snapshot의마스터·헤더·상세·원장을읽어야하고여러READ COMMITTED조회가자동으로같은시점이라는가정은하지않는다. 과거기준일은당시상태snapshot이필요하며현재CONFIRMED만보고과거확정여부를추정하지않는다. demand.normalize는ordered_at와최종status를사용하므로과거조회자료의당시가용성은상위추출계약이보증해야한다. inventory.known_by는등록/수정시각과상태변경시각도검사하지만전체과거이력을복원하지않는다.
training_from<=training_to<forecast_base_date, 예측=base+1..7. 기준일확정관측은설명변수에사용하고학습에는포함하지않는다. 오늘날짜를기준일로강제하지않는다. 대상11/22~11/28이현재달력상과거여도입력마감11/21밖의실제자료가새로확보된것은아니므로오차평가를만들지않는다.

## 수요 입력 이력
직접수요테이블은farms/products/orders/order_items/farm_daily_consumptions5개다. businesses는FK/권한범위확인에사용한다. 최소30일연속완료는실행검사하한이고동일예측을만드는충분이력은아니다. lag1/3/7/14/30, MA7/14/30, std7/30, 최근소비7/30/std30, 전체관측주문간격평균·표준편차, 마지막주문이후일수, 최근5회평균주문량, 마지막주문이후누적소비, 향후요일/주기위치가21변수다. 주문간격·최근5회·누적소비는30일이전이력을쓸수있다. 현재compute_base는일반MA/std와소비std는모집단ddof0, 주문간격std는표본ddof1이다. 주기반올림floor(mean+0.5), 최소1일과미확보-1기존정의를유지한다.
현재운영모델은SIMULATED/SIMULATED정책이므로실제주문ACTUAL·소비REPORTED로바꾸면SOURCE_POLICY_REVIEW_REQUIRED를반환한다. 구조호환과모델출처호환은다르다. 실제자료를SIMULATED로표시해통과시키지않는다. 신규사업자/상품/모델PK매핑변경도자동학습으로해결하지않는다. 학습은충분한과거목표까지필요하고저장모델예측은기존모델과기준일까지자료만필요하다.

## 재고·위험·발주
논리업무입력16개: businesses/products/farms/consumption, suppliers/supplier_products, purchase_orders/items, receipts/items, lots/stock_movements, orders/items, shipments/items. 현재재고인터페이스는미사용6표까지22개헤더를요구한다. accounts내용/비밀번호를조회·전송하지말고향후경계에서빈헤더대체정책을정해야한다. forecast_configs는저장연결용추가조회이며일별재고수학에는미사용이다.
LOT원장합+초기원장+조정사유+전거래순서가필요하다. 현재View잔고를초기값으로넣고같은전체원장을또합산하면중복이다. 현재코어는원장으로계산하며현재잔고View만으로과거LOT/FEFO/만료손실을재현하지못한다. 확정입출고상세는movement_id의LOT/부호/수량/중복이일치해야한다. 발주·주문은확정상세이행만기준일까지차감하고잔량·부분이행·지연예정일을보존한다. 실제원장음수금지와예상순재고음수부족표시는구분한다.
BASE는일별MAX(확정미출고,총수요예측),독립합산/입고차질/납품일이동등6비교시나리오를기존대로유지한다. 주문발생일과납품예정일대응은단순화이며View출고량을수요타깃에다시더하지않는다. 유통기한당일까지가용/FEFO분배/입고당일선반영은현재분석정책이며실제ViewSQL확인이필요하다. 공급제한과자료부족, 안전재고미달과수요미충족을구분한다.
공급업체·상품연결활성/납품소요일은DB에있지만MOQ/운영발주배수/검토주기는확정컬럼이없다. 포장중량을이미kg인수량에곱하거나발주배수로대체하지않는다. 기존1000/2000kg 및5일은참고자료일뿐승인운영정책아니다.7일초과보호기간은미확정이고final_recommended_qty_kg=null/PARTIAL을유지한다. product_substitutes는검토된방향성관계지만현재알고리즘은대체출고에사용하지않는다.

## 사업자·보호 범위
products/farms/suppliers는business_id를갖고orders는farm으로, PO는supplier_product상세로, LOT/원장은product로소속을따른다. receipt/shipment연결을통해같은사업자·상품을확인한다. 요청business_id는권한근거가아니다. 현재HTTP는기본전체CSV분석후출력필터이므로인증격리나테넌트별원자료조회구현으로표현하면안된다. Spring이인증주체의사업자권한을검증하고조회범위를닫힌FK집합으로구성해야한다. service간보호는향후협의이며이번인증/권한구현은없다.
