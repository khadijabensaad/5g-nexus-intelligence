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

  _txTimestamp(ctx) {
    // horodatage de la transaction fixé par le client et signé : identique sur tous les peers (déterministe)
    const t = ctx.stub.getTxTimestamp();
    const secs = Number(t.seconds && t.seconds.low !== undefined ? t.seconds.low : t.seconds);
    return new Date(secs * 1000 + Math.floor((t.nanos || 0) / 1e6)).toISOString();
  }

  async _put(ctx, eventId, eventType, ts, source, payloadHash) {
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
      txTimestamp: this._txTimestamp(ctx),
      submitter: ctx.clientIdentity.getMSPID(),
    };
    await ctx.stub.putState(eventId, Buffer.from(JSON.stringify(evt)));
    return evt;
  }

  async RecordEvent(ctx, eventId, eventType, ts, source, payloadHash) {
    const evt = await this._put(ctx, eventId, eventType, ts, source, payloadHash);
    ctx.stub.setEvent('NexusEventRecorded', Buffer.from(JSON.stringify({ eventId, eventType })));
    return JSON.stringify(evt);
  }

  // Plusieurs empreintes dans UNE transaction (file d'attente du backend) : moins de blocs, même garantie.
  async RecordBatch(ctx, eventsJson) {
    const events = JSON.parse(eventsJson);
    if (!Array.isArray(events) || events.length === 0 || events.length > 100) {
      throw new Error('RecordBatch attend un tableau de 1 à 100 événements');
    }
    const ids = [];
    for (const e of events) {
      const exists = await ctx.stub.getState(e.eventId);
      if (exists && exists.length > 0) {
        continue; // déjà ancré (relance après une erreur réseau) : on n'écrase jamais
      }
      await this._put(ctx, e.eventId, e.eventType, e.ts, e.source, e.payloadHash);
      ids.push(e.eventId);
    }
    ctx.stub.setEvent('NexusBatchRecorded', Buffer.from(JSON.stringify({ count: ids.length })));
    return JSON.stringify({ txId: ctx.stub.getTxID(), recorded: ids });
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
