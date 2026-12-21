'use strict';
(() => {
  const id = key => document.getElementById(key);
  const type = id('carrierType'), number = id('carrierNumber'), form = id('carrierForm');
  const quote = id('carrierQuote'), official = id('carrierOfficial'), message = id('carrierMessage');
  const offer = id('carrierOffer'), instructions = id('carrierInstructions'), state = id('pilotState');
  const payCopy = id('carrierPayCopy'), payStatus = id('carrierPayStatus');
  const endpoint = '/tools/mcp/x402';
  const provider = 'https://agents.nibiashara.biz/shelf/';
  const recipient = '0x403b72e2edbc9db738e09d3064a6a54f8a027055';
  const end = Date.parse('2027-01-04T00:00:00Z');
  let generation = 0, validated = false, paymentInstruction = '', deadline = 0;
  const updatePayment = () => {
    payCopy.hidden = !validated || !paymentInstruction || Date.now() >= deadline;
  };
  const report = action => {
    const params = new URLSearchParams({page: 'carrier-authority-check', action});
    if (window.mmPlacement) params.set('from', window.mmPlacement);
    fetch('/services/event?' + params, {keepalive: true}).catch(() => {});
  };
  const selection = () => {
    const value = number.value.trim();
    const limit = type.value === 'dot' ? 8 : 7;
    return new RegExp('^\\d{1,' + limit + '}$').test(value) && /[1-9]/.test(value)
      ? {kind: type.value, value} : null;
  };
  const update = () => {
    generation++;
    offer.hidden = true;
    paymentInstruction = '';
    updatePayment();
    payStatus.textContent = '';
    message.textContent = '';
    const current = selection();
    quote.disabled = !current;
    if (!current) {
      official.removeAttribute('href');
      official.setAttribute('aria-disabled', 'true');
      instructions.textContent = '';
      return;
    }
    official.removeAttribute('aria-disabled');
    const query = new URLSearchParams({
      query_type: 'queryCarrierSnapshot',
      query_param: current.kind === 'dot' ? 'USDOT' : 'MC_MX',
      query_string: current.value,
    });
    official.href = 'https://safer.fmcsa.dot.gov/query.asp?' + query;
    const call = JSON.stringify({jsonrpc:'2.0', id:1, method:'tools/call',
      params:{name:'check_carrier', arguments:{[current.kind]:current.value}}}, null, 2);
    instructions.textContent = 'POST https://modelmarket.dev' + endpoint + '\nContent-Type: application/json\nAccept: application/json, text/event-stream\n\n' + call +
      '\n\nRead the provider quote. Request explicit buyer approval before any separate payment; verify the carrier against FMCSA SAFER.';
  };
  type.addEventListener('change', update);
  number.addEventListener('input', update);
  id('carrierSample').addEventListener('click', () => {
    type.value = 'dot';
    number.value = '44110';
    update();
  });
  official.addEventListener('click', () => { if (selection()) report('carrier-official'); });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const current = selection();
    if (!current) { message.textContent = message.dataset.invalid; return; }
    const active = ++generation;
    quote.disabled = true;
    offer.hidden = true;
    paymentInstruction = '';
    updatePayment();
    payStatus.textContent = '';
    message.textContent = message.dataset.wait;
    report('carrier-request');
    try {
      const response = await fetch(endpoint, {method:'POST',
        headers:{'Content-Type':'application/json','Accept':'application/json, text/event-stream'},
        body:JSON.stringify({jsonrpc:'2.0',id:1,method:'tools/call',
          params:{name:'check_carrier',arguments:{[current.kind]:current.value}}})});
      if (!response.ok) throw Error('HTTP');
      const payload = await response.json();
      const result = payload.result?.structuredContent;
      const price = result?.price, run = result?.pay_and_run;
      const pilot = Date.now() < end;
      const sku = pilot ? 'carrier-authority-check-03' : 'carrier-authority-check';
      const expected = pilot ? '30000' : '20000';
      const url = provider + sku + '?' + current.kind + '=' + current.value;
      if (payload.result?.isError || result?.status !== 'ok' || result.provider !== 'Ni Biashara' ||
          result.carrier?.[current.kind] !== current.value || price?.sku !== sku ||
          price.amount_atomic !== expected || price.usd !== Number(expected)/1e6 ||
          price.asset !== 'USDC' || price.network !== 'eip155:8453 (Base)' ||
          price.pay_to?.toLowerCase() !== recipient ||
          !Number.isInteger(price.valid_for_seconds) || price.valid_for_seconds < 1 ||
          run?.method !== 'GET' || run.url !== url ||
          (pilot && run.headers?.['X-ModelMarket-Pilot'] !== '1')) throw Error('Unexpected quote');
      if (active !== generation) return;
      id('carrierAmount').textContent = price.usd.toFixed(2) + ' USDC · Base';
      id('carrierExpiry').textContent = price.valid_for_seconds;
      id('carrierRecipient').textContent = price.pay_to;
      deadline = Date.now() + price.valid_for_seconds * 1000;
      paymentInstruction = 'GET ' + run.url + '\nAccept: application/json' +
        (pilot ? '\nX-ModelMarket-Pilot: 1' : '') +
        '\n\nRequest fresh x402 v2 exact payment terms, verify ' + price.usd.toFixed(2) +
        ' USDC on Base (chain 8453), recipient ' + price.pay_to +
        ', and obtain buyer approval. Use the approved x402 client to sign the payment and replay the same GET with PAYMENT-SIGNATURE. Verify the returned carrier record against FMCSA SAFER. Stop if the terms differ or delivery fails.';
      updatePayment();
      offer.hidden = false;
      message.textContent = message.dataset.ready;
      report('carrier-quoted');
    } catch {
      if (active !== generation) return;
      message.textContent = message.dataset.error;
      report('carrier-unavailable');
    } finally {
      if (active === generation) quote.disabled = false;
    }
  });
  id('carrierCopy').addEventListener('click', async () => {
    if (!selection()) return;
    const button = id('carrierCopy'), status = id('carrierCopyStatus');
    try {
      await navigator.clipboard.writeText(instructions.textContent);
      status.textContent = button.dataset.copied;
      report('carrier-command');
    } catch { status.textContent = button.dataset.error; }
  });
  payCopy.addEventListener('click', async () => {
    updatePayment();
    if (payCopy.hidden) return;
    try {
      await navigator.clipboard.writeText(paymentInstruction);
      payStatus.textContent = payCopy.dataset.copied;
      report('carrier-payment-instructions');
    } catch { payStatus.textContent = payCopy.dataset.error; }
  });
  const count = id('carrierCount'), budget = id('carrierBudget');
  const calculate = () => {
    budget.textContent = count.value && count.validity.valid
      ? (Number(count.value) * 3 / 100).toFixed(2) + ' USDC' : '—';
  };
  count.addEventListener('input', calculate);
  update();
  calculate();
  if (Date.now() >= end) {
    state.textContent = state.dataset.ended;
  } else {
    fetch('/services/carrier-status.json', {cache:'no-store'}).then(response => {
      if (!response.ok) throw Error('HTTP');
      return response.json();
    }).then(data => {
      if (data.status === 'verified' && data.pilot_end === new Date(end).toISOString().replace('.000Z','Z') &&
          /^0x[0-9a-f]{64}$/i.test(data.transaction || '') &&
          Number.isFinite(Date.parse(data.verified_at)) && Date.parse(data.verified_at) <= Date.now()) {
        state.textContent = state.dataset.verified;
        state.classList.add('verified');
        validated = true;
        updatePayment();
      }
    }).catch(() => {});
  }
})();
