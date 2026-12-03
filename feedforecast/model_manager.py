# 학습 안내: 운영 모델의 버전·특징·파일 무결성을 확인하고 모델 객체만 캐시한다.
# 학습 관점: 연구/운영 분리 / 해시 키 캐시 / 명시 후보학습.
"""모델 리소스만 캐시한다. 요청별 원자료·특징·예측 결과는 저장하지 않는다."""
from pathlib import Path
import json,threading,copy
from . import _legacy
from .config import Settings
from .contracts import Status
from .exceptions import AnalysisError

class ModelManager:
    def __init__(self,settings=None):self.settings=settings or Settings();self._pairs={};self._lock=threading.RLock();self.loads=0
    # 지원하는39-1 HARD 운영 버전만 읽어 메타데이터 사본과 폴더를 반환한다. 연구전용/경로이탈/미완료 버전을 거부한다.
    def info(self,version=None):
        e=_legacy.operational();root=self.settings.model_dir;version=version or self.settings.model_version
        if version is None:
            p=root/'latest.json'
            if not p.is_file():raise AnalysisError('MODEL_NOT_FOUND',str(p),Status.MODEL_UNAVAILABLE)
            version=json.loads(p.read_text(encoding='utf-8'))['version']
        if str(version) in ['.','..'] or Path(str(version)).name!=str(version) or (root/str(version)).resolve().parent!=root.resolve():raise AnalysisError('MODEL_VERSION_INVALID','버전은 단일 식별자여야 합니다.',Status.MODEL_UNAVAILABLE)
        try:m,directory=e.load_metadata(version,root)
        except FileNotFoundError as exc:raise AnalysisError('MODEL_NOT_FOUND',str(exc),Status.MODEL_UNAVAILABLE) from exc
        if m['version']!=version:raise AnalysisError('MODEL_VERSION_MISMATCH','디렉터리와 메타데이터 버전 불일치',Status.MODEL_UNAVAILABLE)
        if m.get('research_only') or m.get('validation_stage') or m.get('purpose','').startswith('VALIDATION'):raise AnalysisError('RESEARCH_ONLY','검증용 모델을 운영 모델로 선택할 수 없습니다.',Status.MODEL_UNAVAILABLE)
        if m['model_name']!='TWO_STAGE_RF_HARD' or m.get('stage')!='39-1':raise AnalysisError('MODEL_UNSUPPORTED','39-1 운영 모델 필요',Status.MODEL_UNAVAILABLE)
        return copy.deepcopy(m),directory
    # 두 파일 해시를 포함한 캐시 키와 잠금으로 분류/회귀 모델을 재사용한다. 같은 이름의 파일이 바뀌면 이전 객체를 그대로 쓰지 않는다.
    def load_pair(self,entry,directory):
        e=_legacy.operational();directory=Path(directory).resolve();hashes=[]
        for role in ['classifier','regressor']:
            item=entry[role];path=(directory/item['file']).resolve()
            if path.parent!=directory or not path.is_file():raise AnalysisError('MODEL_NOT_FOUND',str(path),Status.MODEL_UNAVAILABLE)
            digest=e.digest(path)
            if digest!=item['sha256']:raise AnalysisError('MODEL_INTEGRITY_FAILED',str(path),Status.MODEL_UNAVAILABLE)
            hashes.append(digest)
        key=(str(directory),entry['business_id'],entry['product_id'],*hashes)
        with self._lock:
            if key not in self._pairs:self._pairs[key]=e.load_pair(entry,directory);self.loads+=len(self._pairs[key])
            return self._pairs[key]
    # load=False는 모델 파일 해시만 확인하고 True는 적재까지 한다. 어느 쪽도 새 예측이나 학습을 뜻하지 않는다.
    def verify(self,version=None,*,load=False):
        e=_legacy.operational();m,d=self.info(version)
        for entry in m['model_mapping']:
            if load:self.load_pair(entry,d)
            else:
                for role in ['classifier','regressor']:
                    p=d/entry[role]['file']
                    if not p.exists() or e.digest(p)!=entry[role]['sha256']:raise AnalysisError('MODEL_INTEGRITY_FAILED',str(p),Status.MODEL_UNAVAILABLE)
        return m
    # 새 학습은 명시 staging 안에서만 수행하고 후보 정보·activated=False를 반환한다. 운영 포인터와 기존 모델을 덮어쓰지 않는다.
    def train_candidate(self,bundle,*,output_root=None,as_of=None,trainer=None):
        """명시 호출만 가능. 41단계는 테스트 대역으로 연결만 확인하며 실제 fit은 안 한다."""
        root=Path(output_root or self.settings.staging_dir).resolve()
        if not root.is_relative_to(self.settings.staging_dir) or root==self.settings.model_dir or root.is_relative_to(self.settings.model_dir):raise AnalysisError('TRAINING_DESTINATION_FORBIDDEN','새 후보는 별도 staging 경로에만 저장합니다.')
        e=_legacy.operational();fn=trainer or _legacy.bind(e.train,{'base_features':_legacy.base_features()})
        metadata=fn(bundle.frames,bundle.metadata,model_root=root,as_of=as_of)
        return {'metadata':metadata,'candidate_root':str(root),'activated':False,'activation_required':True}
    # 활성화는 별도 행위라는 계획 정보만 반환하며 여기서 자동 교체하지 않는다.
    def activation_plan(self,version):return {'version':version,'performed':False,'message':'학습과 활성화는 별도 행위입니다. 이 패키지는 운영 포인터를 변경하지 않습니다.'}
