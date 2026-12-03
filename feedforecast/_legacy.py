"""검증된 함수의 연결부. 원본 수정/전역 monkeypatch/sys.path 변경 없이 호출한다.

특징 모듈의 최상위 mkdir을 피하기 위해 rolling/compute_base 정의만 원본 AST에서
컴파일한다. 알고리즘 본문은 복제·재작성하지 않는다. 나머지 함수도 원본 코드 객체다.
"""
from pathlib import Path
import ast,importlib.util,types,threading,sys

SOURCE=Path(__file__).resolve().parent.parent/'analysis_v4'
_lock=threading.RLock();_modules={}

def operational():
    with _lock:
        if 'operational' not in _modules:
            spec=importlib.util.spec_from_file_location('feedforecast._operational_verified',SOURCE/'operational_forecast_v4.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);_modules['operational']=module
        return _modules['operational']

def pure_definitions(filename,names,namespace):
    tree=ast.parse((SOURCE/filename).read_text(encoding='utf-8'));nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    if {n.name for n in nodes}!=set(names):raise RuntimeError('기존 함수 계약 변경: '+filename)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(SOURCE/filename),'exec'),namespace)
    return namespace

def bind(function,overrides):
    env=function.__globals__.copy();env.update(overrides)
    return types.FunctionType(function.__code__,env,function.__name__,function.__defaults__,function.__closure__)

def feature_base():
    with _lock:
        if 'features' not in _modules:
            import numpy as np,warnings
            e=operational();ns=pure_definitions('16_additional_common.py',['rolling','compute_base'],dict(np=np,warnings=warnings,FEATURES=e.FEATURES,H=e.H));_modules['features']=ns['compute_base']
        return _modules['features']

def base_features():return bind(operational().base_features,{'feature_adapter':feature_base})

def inventory(schema_path):
    path=Path(schema_path).resolve();key=('inventory',str(path))
    with _lock:
        if key not in _modules:
            import numpy as np,pandas as pd,json,math,copy
            source=ast.parse((SOURCE/'inventory_analysis_v4.py').read_text(encoding='utf-8'));scenarios=next(ast.literal_eval(n.value) for n in source.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SCENARIOS' for t in n.targets))
            ns=dict(np=np,pd=pd,json=json,math=math,copy=copy,ROOT=path.parent.parent,TABLES=list(json.loads(path.read_text(encoding='utf-8'))),SCENARIOS=scenarios,demand=operational())
            names=['require','date','cents','known_by','context','current_and_pending','schedules','simulate_product','project','risk','supplier_candidates','recommend'];pure_definitions('inventory_analysis_v4.py',names,ns);_modules[key]=types.SimpleNamespace(**{n:ns[n] for n in names},SCENARIOS=scenarios)
        return _modules[key]

def evaluation():
    with _lock:
        if 'evaluation' not in _modules:
            import numpy as np,pandas as pd
            ns=pure_definitions('model_stability_stats_40_4.py',['measures','sum_first'],dict(np=np,pd=pd));_modules['evaluation']=types.SimpleNamespace(**{n:ns[n] for n in ['measures','sum_first']})
        return _modules['evaluation']
