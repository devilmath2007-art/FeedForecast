"""Oracle 정수와 문자열을 추론 손실 없이 입력 경계에서 보존한다."""
from decimal import Decimal, InvalidOperation
import math
import numbers
import re
from .exceptions import AnalysisError


def integer_value(value, precision=19):
    import pandas as pd
    if value is None or value is pd.NA or pd.isna(value) or value == '':
        return None
    if isinstance(value, bool):
        raise ValueError('boolean은 정수가 아닙니다.')
    if isinstance(value,numbers.Integral) or (isinstance(value,str) and re.fullmatch(r'[+-]?\d+',value)):
        number=int(value)
        if abs(number)>=10**precision:raise ValueError('Oracle 정수 정밀도 범위 위반')
        return number
    if isinstance(value, numbers.Real) and not isinstance(value, numbers.Integral):
        if not math.isfinite(value) or abs(value) > 2**53-1:
            raise ValueError('정확성을 보장할 수 없는 float 식별자입니다. 정수 또는 원문 문자열을 전달하세요.')
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError('정수 변환 불가') from exc
    if not number.is_finite() or number != number.to_integral_value() or abs(number) >= 10**precision:
        raise ValueError('Oracle 정수 정밀도 범위 위반')
    return int(number)


def integer_series(values, precision=19, label='integer'):
    import pandas as pd
    try:
        if pd.api.types.is_integer_dtype(values.dtype):
            present=values.dropna()
            if len(present) and (int(present.min())<=-10**precision or int(present.max())>=10**precision):
                raise ValueError('Oracle 정수 정밀도 범위 위반')
            return values.copy()
        converted = [integer_value(v, precision) for v in values]
    except (ValueError, TypeError) as exc:
        raise AnalysisError('INVALID_INTEGER',label+': '+str(exc)) from exc
    present = [v for v in converted if v is not None]
    signed = all(-(2**63) <= v < 2**63 for v in present)
    dtype = ('Int64' if any(v is None for v in converted) else 'int64') if signed else object
    return pd.Series(converted,index=values.index,dtype=dtype)
