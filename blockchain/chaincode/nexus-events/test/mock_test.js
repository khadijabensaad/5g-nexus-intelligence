'use strict';
// Test du chaincode SANS réseau Fabric : `fabric-contract-api` est remplacé par un bouchon minimal.
// Lancer : node test/mock_test.js   (prouve la logique, PAS le déploiement Fabric)
const Module = require('module');
const path = require('path');
const origResolve = Module._resolveFilename;
Module._resolveFilename = function (req, ...rest) {
  if (req === 'fabric-contract-api') return path.join(__dirname, 'contract_api_stub.js');
  return origResolve.call(this, req, ...rest);
};
const assert = require('assert');
const Contract = require('../lib/nexusEvents');

function ctx(state, txid) {
  const history = {};
  return {
    stub: {
      getTxID: () => txid,
      getTxTimestamp: () => ({ seconds: { low: 1764982800 }, nanos: 0 }),
      getState: async (k) => state[k] ? Buffer.from(state[k]) : Buffer.alloc(0),
      putState: async (k, v) => { state[k] = v.toString(); (history[k] = history[k] || []).push(v.toString()); },
      setEvent: () => {},
      getStateByRange: async () => { const ks = Object.keys(state); let i = 0;
        return { next: async () => i < ks.length ? { done: false, value: { value: Buffer.from(state[ks[i++]]) } } : { done: true }, close: async () => {} }; },
    },
    clientIdentity: { getMSPID: () => 'Org1MSP' },
  };
}

(async () => {
  const c = new Contract();
  const st = {};
  const h = 'a'.repeat(64);
  const r = JSON.parse(await c.RecordEvent(ctx(st, 'tx1'), 'evt-1', 'security_alert', '2026-12-06T00:00:00Z', 'test', h));
  assert.strictEqual(r.payloadHash, h); assert.strictEqual(r.txId, 'tx1'); assert.strictEqual(r.submitter, 'Org1MSP');
  assert.ok(r.txTimestamp.startsWith('2025-12-06'));
  await assert.rejects(() => c.RecordEvent(ctx(st, 'tx2'), 'evt-1', 'x', 't', 's', h), /existe déjà/);
  await assert.rejects(() => c.RecordEvent(ctx(st, 'tx3'), 'evt-2', 'x', 't', 's', 'pas-un-hash'), /SHA-256/);
  const b = JSON.parse(await c.RecordBatch(ctx(st, 'tx4'), JSON.stringify([
    { eventId: 'evt-1', eventType: 'x', ts: 't', source: 's', payloadHash: h },
    { eventId: 'evt-3', eventType: 'mitigation_applied', ts: 't', source: 's', payloadHash: 'b'.repeat(64) }])));
  assert.deepStrictEqual(b.recorded, ['evt-3']);          // evt-1 jamais écrasé
  assert.strictEqual(JSON.parse(st['evt-1']).txId, 'tx1');
  const v = JSON.parse(await c.VerifyEvent(ctx(st, 'tx5'), 'evt-3', 'c'.repeat(64)));
  assert.strictEqual(v.integrityOk, false);
  console.log('chaincode nexusevents : 6 vérifications OK (bouchon, sans réseau Fabric)');
})().catch((e) => { console.error(e); process.exit(1); });
