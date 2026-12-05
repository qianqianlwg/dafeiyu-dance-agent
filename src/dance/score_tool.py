"""Local structured score tool, invoked with model-supplied JSON arguments."""
from langchain_core.tools import StructuredTool

from .contract import decode_model_score, schema, validate
from .native_tempo import resolve_tempo
from .provider import SCORE_TOOL


def score_tool(catalog, full, manual, prompt, *, save_score, warnings):
    def submit(**args):
        normalized = decode_model_score(args,catalog,manual=manual,warnings=warnings)
        save_score(normalized)
        validate(normalized,catalog,full,manual)
        resolve_tempo(normalized,catalog)
        return normalized

    return StructuredTool.from_function(func=submit,name=SCORE_TOOL,
        description='提交完整编舞舞谱。参数必须是结构化 JSON。',
        args_schema=schema(manual is None,prompt),infer_schema=False)
