"""Typed dance agent entry point; this workflow does not go through string chat."""
import os

from .base import BaseAgent
from src.config import settings  # loads project-local .env
from src.dance.sdk_provider import Antigravity
from src.dance.service import DanceService


class DanceAgent(BaseAgent):
    @classmethod
    def from_config(cls, config, provider):
        if os.getenv('DANCE_INPUT_MODE')=='bb-timeline':
            from src.dance.channel import DanceChannels
            from src.dance.storage import ASSETS
            from src.dance.text_provider import BBMusicText
            model = 'gpt-6.2-sol'
            effort = os.getenv('BB_DANCE_REASONING_EFFORT') or 'low'
            primary = BBMusicText(os.getenv('APIPATHS_DANCE_API_KEY'), model, effort, label='APIPaths',
                                  base_url='https://apipaths.com/v1')
            fallback = BBMusicText(os.getenv('ORCA_DANCE_API_KEY'), model, effort, label='ORCA',
                                   base_url='https://orca.newrank.cn/api/v1')
            channels = DanceChannels(primary, fallback, ASSETS/'dance-channel-state-apipaths.json')
            agent = cls(config=config, llm=None, tools=[])
            agent.dance = DanceService(primary, prompt=config.prompt_config, channels=channels)
            return agent
        def build(model_name):
            entry = next((m for m in provider.available_models if m.name==model_name),None)
            if provider.provider!='gemini_native' or entry is None:
                raise ValueError('舞蹈 Agent 需要在 models.yaml 注册原生 Gemini 模型')
            return Antigravity(os.getenv(provider.base_url_env) or 'https://orca.newrank.cn/api/v1beta',
                               entry.api_model,entry.effort.upper(),os.getenv(provider.api_key_env))

        primary = build(config.model.model_name)
        fallbacks = [build(name) for name in config.model.fallback_model_names]
        agent = cls(config=config,llm=None,tools=[])
        agent.dance = DanceService(primary, prompt=config.prompt_config, fallback_providers=fallbacks)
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
