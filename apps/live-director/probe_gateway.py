"""Opt-in real-provider smoke; the only tool is a read-only in-process echo."""
import json
from integrations import Failure, Gateway, MODEL


def main():
    g = Gateway()
    user = {'role': 'user', 'content': '请只回答：大肥鱼在线。'}
    try:
        content = g.reply([user], '你是本机网关连通测试。')
        if not any(b.get('type') == 'text' and b.get('text', '').strip() for b in content):
            raise Failure('no_reply', '普通回复缺失')
        print('普通回复通过：', MODEL)
        tools = [{'name': 'verify_echo', 'description': '返回本机固定验收短语。',
                  'input_schema': {'type': 'object', 'properties': {}, 'required': []}}]
        user = {'role': 'user', 'content': '必须调用 verify_echo，再原样复述它返回的 phrase。'}
        sys = '本地验收：不猜测验收短语，必须先执行工具。'
        content = g.reply([user], sys, tools)
        call = next((b for b in content if b.get('type') == 'tool_use' and b.get('name') == 'verify_echo'), None)
        if not call or not isinstance(call.get('id'), str):
            raise Failure('no_tool_use', '未返回 verify_echo 工具调用')
        marker = '蓝鱼验收通过'
        result = {'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': call['id'],
                  'content': json.dumps({'phrase': marker}, ensure_ascii=False)}]}
        response = g.reply([user, {'role': 'assistant', 'content': content}, result], sys, tools)
        if not any(b.get('type') == 'text' and marker in b.get('text', '') for b in response):
            raise Failure('tool_unconfirmed', '模型没有复述工具结果')
        print('真实工具往返通过。')
    except Failure as ex:
        print(ex.code, ex)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
