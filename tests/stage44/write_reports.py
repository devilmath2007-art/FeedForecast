"""44단계 설계 사실/현재 구현/향후 제안을 구분하는 한글 보고서 생성."""
import ast,inspect,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'data/processed_v4/oracle_mapping_stage_44'
def write(name,text):(OUT/name).write_text(text.strip()+'\n',encoding='utf-8')
def csv_rows(name,values):
    import csv
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(values[0]));w.writeheader();w.writerows(values)

def reports(s,design,spec,model,usage,full,example,gaps):
    from feedforecast import AnalysisService
    from api.main import app
    endpoints=[]
    for path,operations in app.openapi()['paths'].items():
        for method,operation in operations.items():
            if method not in ['get','post']:continue
            category='평가용 확정 실제값+예측행' if '/evaluation/' in path else '서버 기본정보' if path=='/health' else '없음(내부CSV·모델 조회)' if method=='get' else '날짜/7일/사업자·상품/상세/시나리오/저장예측옵션; 거래자료 없음'
            db='제품별 forecast_runs/results 후보' if path.endswith('/forecast/demand') or path.endswith('/analysis/run') else '동일 실행의 실제 평가일 때 MAE/RMSE만 후보' if '/evaluation/' in path else '전용 저장테이블 없음/조회용'
            response_fields={'/health':'status/application/api_version (data 없음)','/api/v1/data/status':'data: coverage/history_from/latest_completed_date/data_available/confirmed/business_count/product_count/base_date_selectable','/api/v1/status':'data: ready/data_available/model_available/latest_completed_date/active_model_version/missing','/api/v1/models/current':'data: model_name/version/model_count/training_from/training_to/threshold/trained_horizon/is_simulated/features/feature_dtype/model_available','/api/v1/forecast/demand':'data: total_predicted_kg/farm_rows/product_daily_rows/weekly_rows/business; product/weekly(상세),farm(detail=farm)','/api/v1/inventory/projection':'data: available/expected_receipts/pending_shipments/expiry/summary/daily; lot_balance/shipping_conversion(detail=farm)','/api/v1/inventory/risk':'data: scenarios/business/product','/api/v1/purchase/recommendation':'data: recommendations/candidates/summary; projection_with_recommendation/comparison(detail=farm)','/api/v1/analysis/run':'data: forecast/inventory/risk/purchase/stages','/api/v1/evaluation/forecast':'data: overall/product/business/classification (matched는HTTP에서제외)'}[path]
            endpoints.append(dict(method=method.upper(),path=path,role=operation['summary'],request=category,response_fields=response_fields,Oracle_mapping=db,metadata='AnalysisResult status/run_id/data_id/model_name/model_version/training_to/base/start/end/unit/policies/warnings/missing/error; training_from은forecast헤더에없음',not_DB_stored='API UUID/정책/경고/위험·발주/추가평가지표는전용DB컬럼없음',notes='오류상태400/404/409/422/503/500; OK/WARNING/PARTIAL은200. 업무상태와DB상태별개'))
    csv_rows('api_oracle_scope_44.csv',endpoints)
    endpoint_table='\n'.join(f"| {x['method']} | `{x['path']}` | {x['Oracle_mapping']} |" for x in endpoints)
    view_data=[
      ('v_stock_balances','LOT별 원장 증감량 합계. 원장이 없는 LOT도 0으로 조회한다.','lots LEFT JOIN stock_movements; lot별SUM(quantity_delta_kg)','현재 장부 잔량 대조','occurred_at <= 기준일/초기원장/전거래순서/LOT속성이 필요. 현재합을 과거합으로 사용 금지'),
      ('v_available_stock','활성 상품이며 상품·LOT가 출고 가능하고 유통기한이 지나지 않은 재고의 합계.','products/lots/stock_movements 및잔량','현재 가용 수량 대조','기준일 상태이력/유통기한 당일경계/LOT FEFO/미래입고 품질은 View설명만으로 부족'),
      ('v_purchase_order_remaining','확정 발주 품목 수량에서 확정 입고 수량을 뺀 미입고량.','purchase_orders/items/supplier_products/receipts/items','미입고 수량 대조','기준일까지만확정입고차감/부분입고/예정일/지연상태 필요'),
      ('v_order_remaining','확정 주문 품목 수량에서 확정 출고 수량을 뺀 미출고량.','orders/items/shipments/items','미출고 잔량 대조','기준일 출고만차감/부분출고/예정납품일/지연건 별도 필요'),
      ('v_daily_product_demand','사업자·상품·주문 확정일 기준 일별 주문량.','orders/items/farms/products','상품별 일별타깃 대조','농가단위/전체주기/출처/완료일 증빙없음. 확정일컬럼은없고Python은CONFIRMED의ordered_at 사용: 의미협의 필요'),
      ('v_daily_product_shipments','사업자·상품·실제 출고일 기준 일별 출고량.','shipments/items/order_items/products/farms/orders','공급실적/배송지연 보조대조','수요타깃으로주문과합산금지/LOT할당과주문별잔량/과거시점 필요')]
    view_columns={
      'v_stock_balances':'lots.lot_id; stock_movements.lot_id/quantity_delta_kg/occurred_at',
      'v_available_stock':'products.product_id/is_active/supply_status/supply_status_changed_at; lots.lot_id/product_id/quality_status/quality_status_changed_at/expires_on; stock_movements.lot_id/quantity_delta_kg/occurred_at',
      'v_purchase_order_remaining':'purchase_orders.purchase_order_id/purchase_order_status/ordered_at; purchase_order_items.purchase_order_item_id/purchase_order_id/supplier_product_id/ordered_qty_kg/expected_receipt_date; receipt_items.purchase_order_item_id/receipt_id/received_qty_kg; receipts.receipt_id/receipt_status/received_at',
      'v_order_remaining':'orders.order_id/order_status/ordered_at/expected_delivery_date; order_items.order_item_id/order_id/product_id/ordered_qty_kg; shipment_items.order_item_id/shipment_id/shipped_qty_kg; shipments.shipment_id/shipment_status/shipped_at',
      'v_daily_product_demand':'orders.order_id/farm_id/order_status/ordered_at/data_source; order_items.order_id/product_id/ordered_qty_kg; farms.farm_id/business_id; products.product_id/business_id',
      'v_daily_product_shipments':'shipments.shipment_id/shipment_status/shipped_at; shipment_items.shipment_id/order_item_id/shipped_qty_kg/lot_id; order_items.order_item_id/order_id/product_id; orders.order_id/farm_id/data_source; farms.farm_id/business_id; products.product_id/business_id'}
    csv_rows('oracle_view_mapping_44.csv',[dict(view=v,design_definition=text,source_table_relation_interpretation=tables,source_columns_required_for_semantics=view_columns[v],can_support=can,insufficient=missing,exact_SQL_and_alias='설계미제공; 컬럼목록은명시된기능을구현할때필요한해석이며 실제View SELECT정의아님',actual_Oracle_execution=False) for v,text,tables,can,missing in view_data])
    write('oracle_design_audit_44.md',f'''# Oracle 설계 조사 — 44단계
## 근거와 검증 범위
원문 `{ROOT/'data/기말 프로젝트 1차 데이터베이스 설계.hwp'}`를 기존 읽기 전용 extract 함수로 메모리에서 추출했고 `{ROOT/'etl/design_extracted.txt'}`와 정확히 일치했다. 원문22 TABLE/160컬럼과 `{ROOT/'etl/oracle_v3_schema.json'}` 및 Oracle V4 CSV22개 컬럼/순서를 대조했다. 원문은2026-11-23수정 공동설계 검토안이며 마지막에 최종DDL을 후속작성한다고 명시한다. 프로젝트 .sql/.ddl 파일과 실제Oracle접속/적용 제약은 확인하지 못했다. 실제 DB에 설계대로 만들어졌다고 주장하지 않는다.

설계서2장(식별자/DATE/TIMESTAMP/IDENTITY/NULL),4장22표,5장참조,6장View/제약,7장확정·잠금,8장예측/재고,11~12장미확정범위를 근거로 삼았다. 각컬럼 추출문줄번호는 input mapping CSV의 design_line이다.

## 테이블·키·상태
독립PK NUMBER(19) IDENTITY, FK는설계참조, 사업자→상품/농가/공급업체, 상품모델설정→실행→일별결과다. 농가보고잔량은 창고재고가 아니고 accounts는 분석입력에서 제외한다. 거래상태 DRAFT/CONFIRMED/CANCELLED, 공급·품질 AVAILABLE/BLOCKED, Y/N과선택NULL을 구분한다. 수량·상태·행날짜는DB CHECK 대상설계, 서로다른테이블의 사업자일치/초과이행/원장연결/잔고음수는서비스트랜잭션 검증사항이다. 현재Python이모든DB제약을대신한다고가정하지 않는다.

## 발견한 추출스키마 차이
HWP `forecast_runs.error_message: VARCHAR2(1000 CHAR)`에는 NN이 없다. 별도표기없는선택컬럼은NULL허용이라는2장규칙에 따라 NULL허용이다. 하지만 기존 oracle_v3_schema.json은 nn=true다. 현재재고validator는이JSON을읽으므로, 이컬럼이NULL인실행행을입력하면원문과다르게거부한다. 현재forecast_runs가0행이어서기존CSV검증에서는드러나지않았다. 원문/추출스키마/실제DDL을팀이대조해야하며이번에는어느파일도수정하지않았다. 불일치이외159컬럼의NULL정책은일치했다.

## 공통 주의
V4 CSV created_at 공란은기존적재안에서Oracle기본값으로생성하도록남겨둔상태다. 명시NULL INSERT는NN/DEFAULT를자동만족하지않는다. 실제Oracle SELECT자료의created_at이NULL일수있다는뜻이아니다. 실제DDL과공란처리/생략정책은별도적재검증필요. CSV양과표상태만확인했으며 V4원본은불변이다.
''')
    write('oracle_business_rules_44.md',f'''# 데이터 연결 업무 규칙 — 44단계
## 현재 구현 / 제안
현재: CSV→load_csv 또는 Python 테이블별DataFrame/records→from_frames→AnalysisService. HTTP AnalysisRequest는옵션만받고내부인증CSV를읽으며거래자료tables는422다. 평가API의predictions/actuals 입력은업무거래입력과다른기능이다. oracle_input_example_44.json의envelope는향후연동제안이고 현재HTTP에보낼수없다. 신규endpoint/Oracle연결/동기화/운영adapter는만들지않았다. 테스트도구의Decimal검증은새운영기능이아니다.

우선제안A: Spring이권한과일관된Oracle조회snapshot을보증→명시DTO/계약구성→향후Python입력adapter/HTTP수신기능→기존서비스→JSON→Spring이필요결과저장. Python직접Oracle조회B는드라이버/DB계정/네트워크/조회트랜잭션책임이Python으로늘지만전체거래JSON전송을줄일수있다. A도대량거래를매회보내면크기/직렬화/재전송비용이높다. 이번실제내부records직렬화추정 {s['structured_payload_estimated_bytes']:,}bytes이며계정행은없다. 이수치는payload크기측정이지전송부하시험이아니다. 증분은watermark만으로완성되지않고중복/upsert/지연확정/변경·취소/전송원자성/마감/누락처리규칙이필요하다. 현재상태ful증분입력/요약특징캐시는구현하지않았다.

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
''')
    fc=full.data['forecast']['product'];inv=full.data['inventory']['available'];risk=full.data['risk']['scenarios'].set_index('scenario');purchase=full.data['purchase']['recommendations'];base=purchase[purchase.scenario=='BASE'];receipts=full.data['inventory']['expected_receipts'];normal_receipts=receipts.loc[~receipts.overdue,'remaining_kg'].sum();late_receipts=receipts.loc[receipts.overdue,'remaining_kg'].sum()
    values=f'''| 항목 | 기존 구조화 입력을 통한 실제 계산 |
|---|---:|
| 학습 종료/예측 기준일 | {model['training_to']} / {full.forecast_base_date} |
| 농가/상품일/상품주간 | {len(full.data['forecast']['farm'])} / {len(fc)} / {len(full.data['forecast']['weekly'])}행 |
| 원 예측 합계 | {s['raw_forecast_total_kg']}kg |
| 원 예측 표시 합계 | {s['raw_total_display']}kg |
| 가용 재고 | {inv.available_stock_kg.sum():.2f}kg |
| 정상 예정입고 / 지연 제외 | {normal_receipts:.2f} / {late_receipts:.2f}kg |
| 안전재고 미달 / 부족 | {risk.loc['BASE','safety_breach_products']} / {risk.loc['BASE','shortage_products']}개 |
| BASE 미충족 | {risk.loc['BASE','unmet_at_due_kg']:.12f}kg |
| 검토 대상 / 부분검토량 | {int(base.pure_required_7d_kg.gt(1e-8).sum())}개 / {base.recommended_7d_kg.sum():.12f}kg |
| NUMBER(12,2) 일별 저장후 합계 | {s['DB_daily_rows_sum_kg']}kg |
| 경계반올림 합계 차이 | {s['sum_rounding_difference_kg']}kg |
'''
    write('oracle_mapping_validation_44.md',f'''# 규격 검증 — 44단계
검사 {s['passed']}/{s['checks']}개통과. HWP직접추출=기존추출문,22표/160컬럼·순서·자료형·PK/FK대조, 소규모오류입력,Decimal/ID/날짜/NULL/출처정책,현재HTTP거래입력422,기존Pythonrecords입력실행,15표행별회귀,27상품별실행후보/189일별결과와날짜연속성/정밀도를검증했다. 검사는Oracle제약실행이아니다. HWP와추출스키마error_message NN차이는예상외실패로숨기지않고gaps에명시했다.

{values}
행별회귀는rtol0/atol1e-7kg,상태/날짜는정확비교이며records_regression_comparison_44.csv에15표기록이다. 기존모델fit/train을차단한상태에서계산했고재학습은없다. 계정내용은records에서빈리스트로제외했다. 실제입력구조의행수/컬럼은oracle_table_usage_44.csv/입력예시의full_source_structure에있고작은예시는분석준비완료자료가아니다.

DB소수2자리변환후총합이원실수총합과완전히같지는않다. 각행오차는0.005kg이하, 원합표시는282379.09kg인데저장행합은282379.14kg이다. 합계를억지로맞추는잔차재배분을하지않았으며원예측·기존CSV는불변이다. forecast_rounding_comparison_44.csv가모든189행을기록한다.

실제Oracle연결/INSERT/DDL/View실행/JavaDTO실행은없다. 저장JSON은PK/FK바인딩전제의제안템플릿이며실제적재완료가아니다. run_id/forecast_id를임의발급하지않았다. 각그룹의부모OraclePK를받은후7개결과FK에넣어야한다. 오류메시지NULL정책과실제DDL및PK일치를확인해야SQL적재가능하다. 저장미래예측에evaluation기간/MAE/RMSE는NULL이고과거연구수치를복사하지않았다.

기존파일 {s['preservation']['files']}개 SHA256 변경0/누락0. 소스/API/Oracle설계/모델/데이터/기존보고서/ZIP을포함한다. 중지했던이전요청의oracle_integration_stage_44/preservation_before_44.json도보존했다. 상세검사 validation_results_44.json, 보존 preservation_after_44.json. 47단계보류사항은그대로이며45단계작업을하지않았다.
''')
    methods='\n'.join(f'- `AnalysisService.{name}{inspect.signature(fn)}`' for name,fn in inspect.getmembers(AnalysisService,inspect.isfunction) if not name.startswith('_'))
    write('python_input_contracts_44.md',f'''# 현재 Python 입력/반환 계약 조사 — 44단계
{methods}

| 모듈 | 실제 입력과 책임 | 반환/제한 |
|---|---|---|
| data_loader | load_csv:인증22CSV+증빙, from_frames:표이름→DF/records+metadata; 복사·타입변환 | InputData, SQL/HTTP수신모듈없음 |
| data_validation | 수요5표의MINIMUM, 재고는22표전체헤더; 정수/상태/PK/FK/NN/일부수량 | 정규화dict; 설계전체제약대체아님 |
| date_manager | coverage/모든농가상품연속소비/명시as_of | 공통최신완료일/엄격학습일/7일 |
| model_manager | version/latest, metadata,해시,사업자상품키 | 54리소스;연구모델거부;자동학습없음 |
| demand_forecast | InputData+Settings+manager | farm/product/weekly DataFrame |
| inventory_projection |22표+같은입력·기준일·모델예측+재고마감 | LOT/가용/예정/미출고/7시나리오 |
| inventory_risk |projection Python객체의private runtime |상품/사업자/시나리오위험 |
| purchase_recommendation |risk Python객체 |후보/부분량/효과;실제발주없음 |
| model_evaluation |예측DF+확정실제DF+마감 |MAE/RMSE/Bias/WAPE/주간;무실제평가거부 |
| analysis_service |None→CSV, InputData,표이름→DF/records | AnalysisResult/공통오류 |
| contracts |run_id 문자열UUID/data_id/model/training_to/base/data/policies |to_dict JSON;private runtime제외;training_from헤더없음 |

최소수요컬럼은input mapping의required_for_demand다. 각테이블의전체컬럼/관측dtype/NN/PK/FK는같은CSV에서확인한다. 재고는함수들이전체정식헤더를검사하므로논리미사용테이블을생략하면현재는실패한다. `analyze_inventory_risk`/`recommend_purchase`는직전Python객체의_runtime이필요해JSON만으로직접복원하는API는없다. API가요청마다내부서비스체인을구성한다. 평가실제값은일반재고소비량이아니고동일사업자·상품·origin/date/horizon키의확정주문타깃이다.
현재forecast AnalysisResult에는training_from이없어외부저장매핑에는trusted model metadata가추가로필요하다. timestamp실행구간도DB에자동저장되지않는다. 기존elapsed_seconds표시문제는47단계보류이며시작/완료시각을그값에서만역산하지않는다.
''')
    write('oracle_mapping_report_44.md',f'''# FeedForecast V4 — 44단계 Oracle 연결 형식 보고서

## 1. 조사 범위와 근거
기존 HWP를 읽기 전용으로 직접 추출한 결과가 design_extracted.txt와 일치했다. 설계의 22개 테이블·160개 컬럼을 V4 CSV와 대조했으며, 컬럼 이름·순서·자료형·PK/FK가 일치했다. 설계는 공동 검토안이고 실제 DDL이나 Oracle 적용 상태를 확인한 것은 아니다. 실제 Oracle 접속, INSERT/UPDATE/DELETE, 새 테이블·컬럼 추가, 모델 학습은 수행하지 않았다.

설계와 추출 스키마 사이에는 forecast_runs.error_message의 NULL 정책 차이가 있다. HWP에는 NN이 없지만 기존 oracle_v3_schema.json은 nn=true다. 이번에는 양쪽을 수정하지 않고 차이를 명세에 표시했다. 근거와 줄 번호는 oracle_design_audit_44.md 및 컬럼 매핑 CSV에 기록했다.

## 2. 시스템 역할과 현재 연결 범위
제안하는 방식 A는 Oracle → Spring Boot의 권한 확인·일관된 자료 조회 → 명시적인 전달 계약 → 향후 Python 수신 adapter → AnalysisService → JSON → Spring의 필요한 결과 저장이다. 현재 구현된 것은 Python의 CSV/DataFrame/테이블별 records 입력과, 내부 CSV를 분석하는 HTTP API다. 현재 HTTP 요청에 거래 tables를 넣으면 422이며 외부 Oracle 자료를 직접 받을 수 없다. 평가 API의 predictions/actuals 입력도 거래 입력 기능과 구분한다.

방식 A는 DB 조회·권한·업무 트랜잭션 책임을 Spring에 둘 수 있지만 대량 거래 JSON의 반복 전송 비용이 있다. 방식 B인 Python 직접 Oracle 조회는 전송량을 줄일 수 있으나 DB 계정·driver·네트워크·조회 트랜잭션 책임이 추가된다. B는 구현하지 않았다. 이번 내부 records 직렬화 규모는 {s['structured_payload_estimated_bytes']:,}bytes였으며, 네트워크 부하 시험을 수행한 것은 아니다. 증분 전달에는 중복/upsert·지연 확정·변경/취소·마감·원자성 규칙이 필요하고 단순 watermark만으로 완성되지 않는다. 신규 동기화 시스템은 만들지 않았다.

## 3. 필요한 테이블과 View
수요의 직접 입력은 farms/products/orders/order_items/farm_daily_consumptions 5개다. 사업자·공급업체·LOT·원장·입출고·발주까지 포함한 논리 분석 입력은 16개이며, forecast_configs는 결과 저장 연결을 위한 추가 조회다. 현재 재고 validator는 미사용 표까지 22개 헤더를 요구한다. 계정·비밀번호를 전달하라는 의미가 아니며, 향후 입력 경계에서 빈 placeholder 처리 규칙을 명시해야 한다.

accounts, product_substitutes, farm_feed_profiles는 현재 분석에 사용하지 않는다. forecast_runs/results는 저장 대상이지 현재 수요·재고 계산의 원자료가 아니다. 농가 보고 잔량은 창고 재고와 별개이고, 대체 상품 관계가 존재해도 현재 코드가 대체 출고를 자동 실행하지 않는다.

설계의 6개 View는 목적만 설명돼 있고 SQL·반환 alias·정확한 집계 단위가 제시되지 않았다. oracle_view_mapping_44.csv에는 실제 원본 컬럼에 근거한 연결 해석과 부족 정보를 구분했다. 현재 재고 합계 View만으로 과거 기준일의 LOT 잔고·상태·유통기한·FEFO를 재현할 수 없다. 미입고/미출고 View도 부분 이행과 시점별 확정 상세가 필요하고, 상품별 일별 수요 합계만으로 농가별 주문 주기를 복원할 수 없다.

## 4. 자료형과 날짜 계약
NUMBER(19)의 전체 범위는 Java Long 범위보다 크고 JS 안전정수 범위도 고려해야 한다. 제안 규격은 식별자를 십진 문자열로 전달하고 Java BigInteger 또는 범위를 확인한 Long, Python int로 처리한다. 현재 HTTP 옵션 ID는 StrictInt 숫자이므로 제안 문자열 계약에는 별도 adapter가 필요하다. NUMBER(10)도 Integer 범위 검증 없이 매핑하면 안 된다. 현재 pandas/NumPy 코드의 int64/float64 경유가 설계 전체 ID 범위를 보장한다고 표현하지 않았다.

수량은 Java BigDecimal/전달 Decimal 정밀도와 Python 모델의 실수 계산을 구분한다. 입력 scale 초과는 임의로 반올림하지 않고 거부하며, 예측 저장 경계에서만 농가 합산 후 HALF_UP 2자리를 적용한다. NUMBER(12,2)는 최대 9,999,999,999.99kg이고 평가 지표 NUMBER(12,4)는 최대 99,999,999.9999다. Oracle 빈 문자열은 NULL이다. NN DEFAULT 컬럼도 명시 NULL INSERT와 컬럼 생략이 같지 않다. 입력 NaN/Infinity는 거부하고, 결과의 미정의 값은 null과 사유로 표현하며 0으로 바꾸지 않는다.

Oracle DATE는 시각을 포함할 수 있으나 이 설계의 업무 날짜는 자정이다. 처리 시각 TIMESTAMP(6)은 시각을 보존하고, 시간대 없는 값을 외부에서 해석할 기준은 팀이 확정해야 한다. Asia/Seoul local ISO는 제안 규약이다. 주문/발주/입고/출고/원장 발생 시각과 등록·수정 시각을 혼동하지 않는다.

별도 confirmed_at·전체 변경 이력·자료 마감 컬럼은 없다. coverage/inventory_coverage는 Python 호출 metadata이며 DB 컬럼을 추가한 것이 아니다. 실제 운영에서는 같은 snapshot의 자료와 수집 마감을 Spring/수집기가 보증해야 한다. 현재 CONFIRMED 상태만으로 과거 시점에도 확정됐다고 가정할 수 없다. training_from <= training_to < forecast_base_date 및 기준일 다음 날부터 7일 규칙은 유지한다. 오늘 날짜를 무조건 기준일로 사용하지 않는다.

## 5. 수요 이력과 모델 호환성
30일 연속 자료는 실행의 최소 검사 조건이며 동일 예측을 만드는 충분한 이력이라는 뜻은 아니다. 이동평균·lag·최근 소비뿐 아니라 전체 관측 주문 간격, 최근 5회 주문, 마지막 주문 이후 경과일과 누적 소비를 사용한다. 현재 21개 특징은 거래에서 계산되는 파생값이지 새 DB 필수 컬럼이 아니다. 요약 특징만 전달하는 입력 방식은 구현돼 있지 않다.

현재 TWO_STAGE_RF_HARD는 SIMULATED/SIMULATED 출처 정책으로 학습됐다. ACTUAL 주문/REPORTED 소비를 넣으면 SOURCE_POLICY_REVIEW_REQUIRED로 거부되는 것을 메모리 오류 예제로 확인했다. 구조가 같다고 실제 자료와 모델 출처 정책까지 호환되는 것은 아니다. 실자료를 SIMULATED로 표시하거나 자동 재학습하여 통과시키지 않는다. Oracle PK가 학습 때의 사업자·상품 ID와 다르면 명시적인 대응 정책도 필요하다.

## 6. 재고·위험·발주와 사업자 범위
기준일까지의 LOT 원장 전체, 초기/조정 사유, 입출고 상세의 movement_id 연결과 수량 부호, 부분 입출고, 예정일·지연 상태가 필요하다. 현재 잔고 View를 초기값으로 넣고 같은 전체 원장을 다시 더하면 중복이다. 실제 원장의 음수 금지와 예상 순재고의 음수 부족 표시는 구분한다. 현재 품질/공급 상태만으로 과거 상태를 복원할 수 없으며 기존 시점 검사·가정을 그대로 유지한다.

BASE의 MAX(확정 미출고, AI 총수요) 정책과 기존 비교 시나리오를 유지했다. 주문 발생일과 납품 예정일의 계획 날짜 대응은 단순화이며 출고량을 수요 타깃에 다시 합산하지 않는다. MOQ·운영 발주 배수·검토 주기는 확정 컬럼이 없고, 포장 중량을 발주 배수로 대체하지 않는다. 7일 초과 보호 기간을 모르는 상태에서 최종량을 확정하지 않고 PARTIAL/null을 유지한다.

사업자 소속은 상품·농가·공급업체와 헤더/상세/LOT 참조로 검증한다. 현재 API는 전체 내부 자료 계산 후 출력 필터를 적용하므로 business_id 필터가 사용자 권한이나 원자료 조회 격리를 보장하지 않는다. Spring은 인증 주체로 접근 범위를 결정해야 하며 서비스 간 보호는 향후 실제 연동의 협의 사항이다.

## 7. forecast_configs / forecast_runs / forecast_results
Oracle 설계의 허용 모델 코드는 BASELINE/RANDOM_FOREST/LSTM이다. 현재 구현은 기존 RANDOM_FOREST 설정과 applied_model_version으로 표현할 수 있다. 버전 문자열은 `{model['model_name']}@{model['version']}`이며 {len(model['model_name']+'@'+model['version'])}CHAR로 100CHAR 안에 들어간다. 현재 CSV에서 27개 상품별 활성 RF config를 연결했고, 실제 Oracle PK 조회까지 검증한 것은 아니다.

통합 요청 1건은 상품별 forecast_runs 27개 후보와 각 7행, 총 forecast_results 189행에 대응한다. API run_id는 문자열 UUID이고 Oracle run_id는 NUMBER(19) IDENTITY다. Spring이 각 부모 INSERT 반환 PK를 받아 해당 7개 자식 FK에 바인딩해야 하며 하나의 API UUID를 숫자 PK나 모든 상품의 공통 DB run_id로 넣으면 안 된다. 현재 DB에는 별도 배치/외부 요청 UUID 컬럼이 없다. 이번에는 임의 DB 키나 새 컬럼을 만들지 않았다.

DB run_status는 RUNNING/SUCCEEDED/FAILED다. 수요 계산이 정상 완료되면 상품별 SUCCEEDED 후보이고, 통합 API의 PARTIAL이 발주 정책 미확정 때문이라면 수요 실패로 매핑하지 않는다. 실제 날짜·저장·완료 행 검증에 실패한 실행은 성공 처리하면 안 된다. forecast_results는 run_id FK, UK(run_id,forecast_date), 연속 7일·기간·비음수·정밀도를 검증해야 한다.

training_from은 현재 예측 헤더에 없으므로 신뢰된 모델 metadata에서 보완해야 한다. 실행 시작/완료는 실제 업무 경계에서 기록하고 elapsed_seconds만으로 역산하지 않는다. 저장 예시는 이번 Python 검증 실행의 clock를 사용했으며 운영 DB 실행으로 표현하지 않았다. PK/FK 바인딩과 실제 DDL 확인 전이므로 JSON은 NOT_INSERT_READY다.

## 8. 평가 및 저장 가능한 결과
과거 연구 점수, 현재 운영 모델 학습 정보, 현재 실행의 예측, 이후 실제값으로 평가한 오차를 분리했다. 입력은 2026-11-21까지만 있으므로 예측 대상 날짜가 달력상 이미 지났더라도 실제값이 확보됐다고 간주하지 않는다. 저장 예시의 evaluation_from/to와 MAE/RMSE는 NULL이다. 해당 모델·학습·평가 구간의 실제 평가 후에만 MAE/RMSE NUMBER(12,4)를 저장할 수 있다. Bias/WAPE/7일 누적 MAE/분류 지표는 기존 저장 컬럼이 없어 JSON·보고서 범위다.

예상 재고, 최초 부족일, 미충족량, 시나리오, 권장 발주일·후보·부분량·경고를 저장하는 전용 구조는 현재 22표에 없다. forecast_results는 수요, purchase_orders는 실제 승인 발주, stock_movements는 실제 원장이다. 분석 결과를 이들 업무 기록으로 자동 변경하지 않는다. 추가 저장 구조는 향후 검토 사항일 뿐 이번에 설계·추가하지 않았다.

## 9. 실제 검증 결과와 반올림
{values}
검사 {s['passed']}/{s['checks']}개가 통과했고 기존 결과 15개 표가 행별로 일치했다. 수량은 절대오차 1e-7kg, 날짜·상태는 정확 비교했다. 이는 Python 계약 검증이며 Oracle 제약 실행이나 Java DTO 실행 검증은 아니다. 기존 fit/train을 차단한 상태에서 계산했다.

189개 일별 결과를 DB의 소수 2자리로 각각 반올림하면 합계는282379.14kg이다. 원 예측 합계의 표시값282379.09kg과 0.05kg 차이가 나며 원 계산 변경이 아니라 저장 표현의 차이다. 각 행 오차는0.005kg 이하이고, 합계를 맞추기 위한 임의 잔차 재배분을 하지 않았다. 전체 행의 차이는 forecast_rounding_comparison_44.csv에 기록했다.

추가로 현재 CSV 로더는 문자열 business_number `0000000001`을 정수1로 읽어 앞자리0을 잃는다. 예측 조인은 business_id를 사용하므로 수요 결과에는 영향이 없지만 외부 시스템의 문자열 연동에는 부적합하다. 기존 로더는 고치지 않고 원 CSV를 문자열로 보존한 새 검증 입력으로 전체 행 계약과 15개 결과를 다시 확인했다. 새 입력 예시는 올바른 문자열을 보존한다.

## 10. 충돌·미확정 사항과 후속 준비
총 {len(gaps)}건을 oracle_mapping_gaps_44.csv에 근거·영향·후속 조치로 정리했다. error_message NULL 정책 차이, CSV 문자열 추론 손실, 실제 DDL/View 미확인, HTTP 거래 수신, 실자료 출처 정책, 수집 마감/과거 상태, 큰 ID 및 PK 대응, 저장 반올림 합계, 발주 정책, 저장 구조, 보안 경계를 팀과 확정해야 한다.

47단계 대상인 elapsed_seconds 표시, 절대경로 저장 writer, 신구 저장 형식 호환성, 과거 실행 범위의 이동 독립성은 수정하지 않았다. 새 전달 예시는 데이터/모델/요청 식별자와 계약을 사용하고 특정 컴퓨터의 실행 경로를 포함하지 않는다. 기존 자료와 포인터도 변경하지 않았다.

현재 API의 Oracle 연결 관련 범위는 아래와 같다. 정확한 반환 필드와 비저장 정보를 api_oracle_scope_44.csv에 기록했으며, 이는45단계 최종 API 명세서가 아니다.

| 메서드 | 경로 | 저장/연결 의미 |
|---|---|---|
{endpoint_table}

기존 {s['preservation']['files']}개 파일의 SHA256은 변경0/누락0이다. 중지된 이전 요청의 해시 파일도 보존했다. 새 자료는 `{OUT}`에만 저장했고 전체 신규 보고서·검증 도구의 절대경로/크기/SHA256은 oracle_mapping_output_manifest_44.csv에 있다. manifest 자체의 자기 해시는 제외한다.

45단계 명세 작성의 근거는 정리했지만 미구현 연결 기능을 완료로 표시하지 않았다. 이번에는45단계 이후 작업을 수행하지 않았다. ERPModuleV2에도 원문 스키마와 실제 구현의 차이 추적, 파생변수와 DB 컬럼 분리, 업무 시각과 자료 마감 구분, Decimal/ID 정밀도, 외부 요청 ID와 DB ID 분리, 버전·출처·부분 상태를 명시하는 원칙을 재사용할 수 있다. 해당 프로젝트는 수정하지 않았다.
''')
    write('oracle_mapping_brief_44.md',f'''# 44단계 요약
- 설계HWP 직접확인,22표160컬럼매핑. 논리분석16표/수요직접5표, 현재재고validator는22헤더요구. 저장config는추가조회.
- 기존View6개는목적만정의돼있고실행SQL/반환alias미확인. 원장/LOT/상태시점/농가이력필요.
- 현재HTTP는거래JSON수신미지원,Python DF/records는지원·실제검증. 제안envelope와현재옵션요청을분리.
- RF구현은기존RANDOM_FOREST config+applied_model_version으로표현. 27상품별실행후보/189결과. UUID와Oracle PK는별도.
- MAE/RMSE만조건부DB저장,현재미평가NULL. Bias/WAPE/주간지표와재고위험·발주권장전용표없음.
- 실제구조화입력예측표시{s['raw_total_display']}kg,기존15표일치. DB행별반올림합{s['DB_daily_rows_sum_kg']}kg(0.05kg차이),임의재배분없음.
- error_message NN추출불일치와HTTP입력/실자료출처/ID/마감/정책등{len(gaps)}개gap 명시. 기존소스/설계미수정.
- 검사{s['passed']}/{s['checks']}통과,기존{s['preservation']['files']}파일 해시보존. 실제Oracle/DDL/INSERT/학습없음.45단계미진행.
''')
