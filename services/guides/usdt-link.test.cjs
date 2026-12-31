'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { usdtHttpsLink } = require('./usdt.js');

test('usdtHttpsLink keeps https shop URLs and refuses javascript, http and userinfo', () => {
  assert.equal(
    usdtHttpsLink('https://esimwithcrypto.com/esim/turkey/', 'https://modelmarket.dev'),
    'https://esimwithcrypto.com/esim/turkey/',
  );
  assert.equal(
    usdtHttpsLink('https://tutuesim.com/en/esim/japan/?src=aimarket', 'https://modelmarket.dev'),
    'https://tutuesim.com/en/esim/japan/?src=aimarket',
  );
  assert.equal(usdtHttpsLink('javascript:alert(1)', 'https://modelmarket.dev'), '');
  assert.equal(usdtHttpsLink('http://evil.example/', 'https://modelmarket.dev'), '');
  assert.equal(usdtHttpsLink('https://user:pass@evil.example/', 'https://modelmarket.dev'), '');
  assert.equal(usdtHttpsLink('data:text/html,hi', 'https://modelmarket.dev'), '');
});
