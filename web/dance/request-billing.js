// User-supplied reference tariff only; this page never reads account debits.
const ModelBilling = (() => {
  const tariffs = Object.freeze({
    'gemini-3.8-flash': {input: 1.5, output: 7.5, cacheRead: 0.15, cacheWrite: 0.08, groups: {mxz: 0.35}},
    'gemini-4-argon': {input: 2, output: 20, cacheRead: 0.2, cacheWrite: 0.375, groups: {mxz: 0.35}},
    'gemini-4-carbon': {input: 4, output: 20, cacheRead: 0.2, cacheWrite: 4, groups: {mxz: 0.35}},
    'gemini-4-neon': {input: 3, output: 15, cacheRead: 0.15, cacheWrite: 0.15, groups: {mxz: 0.35, a6: 0.50}}
  });
  const providerName = (...fields) => fields.map(v => typeof v === 'string' &&
    /^(mxz|a6|orca)(?:$|[\s_-])/i.exec(v.trim())?.[1]?.toLowerCase()).find(Boolean);
  const price = n => n == null ? '未配置' : `¥${n.toLocaleString('zh-CN', {minimumFractionDigits: 2, maximumFractionDigits: 3})}`;
  const count = n => Number.isSafeInteger(n) && n >= 0 ? n : null;
  const money = n => `¥${n.toFixed(6)}`;
  const fmt = n => n === null ? '—' : n.toLocaleString('zh-CN');
  const local = r => String(r.origin || '').startsWith('local-') || r.localRevision;
  function calculate(r) {
    const u = r.usage || {}, rate = Object.hasOwn(tariffs, r.model) ? tariffs[r.model] : null;
    const prompt = count(u.promptTokenCount), text = count(u.candidatesTokenCount);
    const thoughts = count(u.thoughtsTokenCount), read = count(u.cachedContentTokenCount);
    const write = count(u.cacheCreationTokenCount);
    // The displayed basic input bucket excludes the separately priced cache buckets.
    const input = prompt === null ? null : prompt - (read ?? 0) - (write ?? 0);
    const output = text === null ? null : text + (thoughts ?? 0);
    const missing = [read === null && '缓存读', write === null && '缓存写', thoughts === null && '思考'].filter(Boolean);
    let reason = '';
    if (u.unit && !['token', 'tokens'].includes(u.unit)) reason = '单位：' + u.unit + '，未折算';
    else if (!rate) reason = '未配置该模型单价';
    else if (input === null || output === null) reason = '缺少输入或输出用量';
    else if (input < 0) reason = '缓存量超出输入量，未折算';
    const unpricedCache = rate ? [read > 0 && rate.cacheRead == null && '缓存读',
      write > 0 && rate.cacheWrite == null && '缓存写'].filter(Boolean) : [];
    const base = reason ? null :
      (input * rate.input + output * rate.output + (read ?? 0) * (rate.cacheRead ?? 0) + (write ?? 0) * (rate.cacheWrite ?? 0)) / 1e6;
    const provider = providerName(r.provider);
    const quotes = base === null ? [] : Object.entries(rate.groups)
      .filter(([name]) => !provider || name === provider)
      .map(([name, multiplier]) => ({name, multiplier, amount: base * multiplier}));
    if (base !== null && !quotes.length) reason = '未配置该供应商倍率';
    return {input, prompt, text, thoughts, output, read, write, base, quotes, missing, reason, unpricedCache};
  }

  const box = typeof document !== 'undefined' && document.getElementById('requestBilling');
  const details = box && document.getElementById('billingDetails');
  const node = (tag, text) => { const n = document.createElement(tag); n.textContent = text; return n; };
  const note = text => box.append(node('small', text));
  let current, loaded = false, serial = 0;

  const stages = [
    ['agent/single-receipt.json', '单轮编舞'],
    ['agent/listening-receipt.json', '听感'],
    ['agent/moves-receipt.json', '选招'],
    ['agent/moves-refinement-receipt.json', '选招重跑']
  ];
  async function getJson(address) {
    const response = await fetch(address, {cache: 'no-store'});
    if (response.status === 404) return null;
    if (!response.ok) throw new Error(String(response.status));
    return response.json();
  }
  async function fallback(r) {
    const fetchReceipt = async ([file, stage, attempt = 1]) => {
      try {
        const v = await getJson(url(r.id, file));
        if (!v?.requestedModel || (!v.usageMetadata && !v.httpStatus && v.timing?.atMs?.bodySent == null)) return null;
        return {stage, attempt, model: v.returnedModel || v.requestedModel, httpStatus: v.httpStatus,
          provider: providerName(v.provider, v.providerName, v.supplier, v.supplierName, v.channel, v.channelName),
          thinkingLevel: v.generationConfig?.thinkingConfig?.thinkingLevel, usage: v.usageMetadata || {}};
      } catch { return null; }
    };
    const legacy = [['listen-request','听感',r.listenAttempt],['score-request','编舞',r.scoreAttempt],['request','编舞',r.attempt]]
      .flatMap(([stem, stage, n]) => Array.from({length: Math.min(10, Math.max(0, Number(n) || 0))},
        (_, i) => [`${stem}-${i+1}.json`,stage,i+1]));
    const receipts = (await Promise.all([...stages, ...legacy].map(fetchReceipt))).filter(Boolean);
    if (!receipts.length) {
      const last = await fetchReceipt(['choreography-request.json', '编舞（最近一轮）']);
      if (last) receipts.push(last);
    }
    return {requests: receipts, partial: true};
  }
  async function read(r) {
    if (local(r) || location.protocol === 'file:') return {requests: []};
    const data = await getJson('/api/request-billing/' + encodeURIComponent(r.id));
    return Array.isArray(data?.requests) ? data : fallback(r);
  }
  function billingTable(label) {
    const table = document.createElement('table');
    table.setAttribute('aria-label', label);
    const add = (tag, cells) => {
      const tr = table.insertRow();
      for (const text of cells) tr.append(node(tag, text));
      return tr;
    };
    return {table, add};
  }
  function priceList() {
    const list = document.createElement('details');
    const {table, add} = billingTable('模型参考价目表');
    add('th', ['模型', '供应商 / 倍率', '输入', '输出', '缓存读', '缓存写']);
    for (const [model, rate] of Object.entries(tariffs)) {
      for (const [name, multiplier] of Object.entries(rate.groups)) {
        add('td', [model, `${name} / ${multiplier.toFixed(2)}×`, price(rate.input), price(rate.output), price(rate.cacheRead), price(rate.cacheWrite)]);
      }
    }
    list.append(node('summary', '模型参考价目表（元 / 百万 token，倍率前单价）'), table);
    box.append(list);
  }
  function render(r, result) {
    box.replaceChildren();
    priceList();
    if (local(r)) { note('本地处理，没有新的模型请求。'); return; }
    if (location.protocol === 'file:') { note('通过本机调度服务打开此页后可读取回执。'); return; }
    if (result.partial) note('当前服务尚未提供完整回执列表；这里只显示能直接读取的回执，可能缺少选段或较早的重试。');
    if (!result.requests.length) { note('未找到本次调度的模型用量回执。'); return; }
    const {table, add} = billingTable('逐轮模型用量与参考费用');
    add('th', ['请求轮次', '普通输入', '计费输出', '缓存读', '缓存写', '基础费用', '倍率后参考费用']);
    let priced = 0, sum = 0, alternatives = 0, partialFees = 0;
    for (const request of result.requests) {
      const c = calculate(request);
      const stage = `${request.stage} ${request.attempt || 1} · ${request.model}${request.thinkingLevel ? ' / '+request.thinkingLevel : ''}${request.httpStatus && request.httpStatus !== 200 ? ' · HTTP '+request.httpStatus : ''}`;
      const row = add('td', [stage, c.input === null || c.input < 0 ? '—' : fmt(c.input), fmt(c.output), fmt(c.read), fmt(c.write),
        c.base === null ? '—' : money(c.base) + (c.unpricedCache.length ? '（仅已知项）' : ''), c.quotes.length ? '' : c.reason]);
      for (const warning of request.warnings || []) row.cells[0].append(node('div', warning));
      if (request.modelVerification === 'different' && request.requestedModel) {
        row.cells[0].append(node('div', '请求模型：'+request.requestedModel));
      }
      row.cells[1].title = `回执总输入 ${fmt(c.prompt)}；普通输入扣除单列的缓存读和写。`;
      row.cells[2].title = `正文 ${fmt(c.text)} + 思考 ${fmt(c.thoughts)}`;
      for (const quote of c.quotes) {
        row.cells[6].append(node('div', `${quote.name} ${quote.multiplier.toFixed(2)}×：${money(quote.amount)}`));
      }
      if (c.quotes.length > 1) {
        alternatives++;
        row.cells[6].append(node('small', '供应商未报告，分档列示'));
      }
      if (c.quotes.length && c.unpricedCache.length) {
        partialFees++;
        row.cells[6].append(node('small', c.unpricedCache.join('、')+'单价未配置，上方仅为已知费用'));
      } else if (c.quotes.length === 1) {
        priced++;
        sum += c.quotes[0].amount;
      }
      if (c.quotes.length && c.missing.length) row.cells[6].append(node('small', c.missing.join('、')+'未报告，暂未计入'));
    }
    box.append(table);
    if (priced) box.append(node('p', `已计入 ${priced}/${result.requests.length} 轮，参考小计 ${money(sum)}${result.partial ? '（仅已读取回执）' : ''}。`));
    if (alternatives || partialFees) note('小计不包含多档报价或有缓存单价待定的请求。');
    note('基础费用＝各项用量分别乘对应单价后相加，再除以 1,000,000；参考费用＝基础费用 × 对应供应商倍率。普通输入不重复计缓存，计费输出含思考。— 表示未报告；参考费用不是平台实际扣费。');
  }
  async function load() {
    if (!current || !details.open || loaded) return;
    loaded = true;
    const ticket = ++serial, r = current;
    box.textContent = '读取模型用量回执…';
    try {
      const result = await read(r);
      if (ticket === serial) render(r, result);
    } catch {
      if (ticket === serial) { box.textContent = '暂时无法读取模型用量；重新展开可再试。'; loaded = false; }
    }
  }
  if (details) details.addEventListener('toggle', () => { if (details.open) load(); else loaded = false; });
  function archive(r) {
    if (!details) return;
    current = r; loaded = false; serial++;
    box.replaceChildren();
    load();
  }
  return {archive, calculate};
})();
