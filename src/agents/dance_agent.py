"""Typed dance agent entry point; this workflow does not go through string chat."""
import os

from .base import BaseAgent
from src.config import settings  # loads project-local .env
from src.dance.provider import Gemini
from src.dance.service import DanceService


class DanceAgent(BaseAgent):
    @classmethod
    def from_config(cls, config, provider):
        def build(model_name):
            entry = next((m for m in provider.available_models if m.name==model_name),None)
            if provider.provider!='gemini_native' or entry is None:
                raise ValueError('舞蹈 Agent 需要在 models.yaml 注册原生 Gemini 模型')
            return Gemini(os.getenv(provider.base_url_env) or 'https://orca.newrank.cn/api/v1beta',
                          entry.api_model,entry.effort.upper(),os.getenv(provider.api_key_env),config.model.temperature)

        primary = build(config.model.model_name)
        fallback = build(config.model.fallback_model_name) if config.model.fallback_model_name else None
        agent = cls(config=config,llm=None,tools=[])
        agent.dance = DanceService(primary, policy=config.system_prompt, retry_on_failure=config.model.retry_on_failure,
                                   fallback_provider=fallback)
        return agent

    def build_graph(self):
        raise NotImplementedError('舞蹈 Agent 请使用 compose(track_id, ...) / get_status(job_id)')

    def compile(self, **kwargs):
        # DanceService runs the typed workflow; there is no generic text-chat graph.
        return self

    def compose(self, track_id, **kwargs):
        return self.dance.compose(track_id,**kwargs)

    def get_status(self, job_id):
        return self.dance.get_status(job_id)

    def render_saved(self, job_id, answer=None):
        return self.dance.render_saved(job_id,answer)
