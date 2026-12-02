'use strict';
/*
 * Chaincode « nexusevents » — Atelier 21.
 * On n'enregistre PAS les logs bruts : uniquement l'identifiant, le type, l'horodatage,
 * la source et l'empreinte SHA-256 du contenu (stocké hors chaîne par le backend).
 */
const { Contract } = require('fabric-contract-api');

class NexusEventsContract extends Contract {
  async InitLedger() {
    return 'nexusevents ready';
  }

  async RecordEvent(ctx, eventId, eventType, ts, source, payloadHash) {
    if (!/^[a-f0-9]{64}$/.test(payloadHash)) {
      throw new Error('payloadHash doit être un SHA-256 hexadécimal');
    }
    const exists = await ctx.stub.getState(eventId);
    if (exists && exists.length > 0) {
      throw new Error(`L'événement ${eventId} existe déjà (immuabilité)`);
    }
    const evt = {
      docType: 'nexusEvent', eventId, eventType, ts, source, payloadHash,
      txId: ctx.stub.getTxID(),
      submitter: ctx.clientIdentity.getMSPID(),
    };
    await ctx.stub.putState(eventId, Buffer.from(JSON.stringify(evt)));
    ctx.stub.setEvent('NexusEventRecorded', Buffer.from(JSON.stringify({ eventId, eventType })));
    return JSON.stringify(evt);
  }

  async GetEvent(ctx, eventId) {
    const data = await ctx.stub.getState(eventId);
    if (!data || data.length === 0) {
      throw new Error(`Événement ${eventId} introuvable`);
    }
    return data.toString();
  }

  async VerifyEvent(ctx, eventId, recomputedHash) {
    const evt = JSON.parse(await this.GetEvent(ctx, eventId));
    return JSON.stringify({ eventId, onchain: evt.payloadHash, recomputed: recomputedHash,
      integrityOk: evt.payloadHash === recomputedHash });
  }

  async GetHistory(ctx, eventId) {
    const it = await ctx.stub.getHistoryForKey(eventId);
    const out = [];
    let r = await it.next();
    while (!r.done) {
      out.push({ txId: r.value.txId, timestamp: r.value.timestamp, isDelete: r.value.isDelete,
        value: r.value.value.toString('utf8') });
      r = await it.next();
    }
    await it.close();
    return JSON.stringify(out);
  }

  async GetAllEvents(ctx) {
    const it = await ctx.stub.getStateByRange('', '');
    const out = [];
    let r = await it.next();
    while (!r.done) {
      out.push(JSON.parse(r.value.value.toString('utf8')));
      r = await it.next();
    }
    await it.close();
    return JSON.stringify(out);
  }
}

module.exports = NexusEventsContract;
