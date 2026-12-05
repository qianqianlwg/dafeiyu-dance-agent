"""Local structured score tool, invoked with model-supplied JSON arguments."""
from langchain_core.tools import StructuredTool

from .contract import coverage_error, decode_model_score, schema, validate
from .native_tempo import TempoFitError, resolve_tempo
from .provider import SCORE_TOOL


def score_tool(catalog, full, manual, prompt, *, save_score, warnings):
    def submit(**args):
        normalized = decode_model_score(args,catalog,manual=manual,warnings=warnings)
        save_score(normalized)
        _,duration = validate(normalized,catalog,full,manual,require_full_coverage=False)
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

    return StructuredTool.from_function(func=submit,name=SCORE_TOOL,
        description='提交完整编舞舞谱。参数必须是结构化 JSON。',
        args_schema=schema(manual is None,prompt),infer_schema=False)
