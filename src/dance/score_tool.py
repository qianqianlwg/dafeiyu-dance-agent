"""Local structured score tool, invoked with model-supplied JSON arguments."""
from langchain_core.tools import StructuredTool

from .contract import coverage_error, decode_model_score, schema, validate
from .native_tempo import TempoFitError, resolve_tempo
from .provider import SCORE_TOOL


def score_tool(catalog, full, manual, prompt, *, save_score, warnings, selection_flag='heard', first_climax=False):
    def submit(**args):
        normalized = decode_model_score(args,catalog,manual=manual,warnings=warnings,selection_flag=selection_flag,first_climax=first_climax)
        save_score(normalized)
        _,duration = validate(normalized,catalog,full,manual,require_full_coverage=False,selection_flag=selection_flag,first_climax=first_climax)
        coverage = coverage_error(normalized,duration)
        try:
            resolve_tempo(normalized,catalog)
        except TempoFitError as fit:
            if not coverage:
                raise
            coverage.details['issues'] = [dict(coverage.details,message=str(coverage)),
                *fit.details.get('issues',[dict(fit.details,message=str(fit))])]
            raise coverage from fit
        if coverage:
            raise coverage
        return normalized

    spec=schema(manual is None,prompt)
    if selection_flag!='heard' and manual is None:
        spec['properties'].pop('heard')
        spec['properties'][selection_flag]=dict(type='boolean',description='已读取可用的音乐分析时间轴')
        spec['required']=[selection_flag if k=='heard' else k for k in spec['required']]
    if first_climax and manual is None:
        spec['properties'].update(
            climaxStart={'type':['number','null'],'description':'第一段完整高潮开始的原曲绝对秒；无法辨认时 null'},
            climaxEnd={'type':['number','null'],'description':'第一段完整高潮结束的原曲绝对秒；无法辨认时 null'},
            selectionReason={'type':'string','description':'为什么这是第一段高潮，以及前后切点的依据'})
        spec['required'].extend(('climaxStart','climaxEnd','selectionReason'))
    return StructuredTool.from_function(func=submit,name=SCORE_TOOL,
        description='提交完整编舞舞谱。参数必须是结构化 JSON。',
        args_schema=spec,infer_schema=False)
