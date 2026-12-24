












'use strict';

const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const LETTORE = path.join(__dirname, '..', 'dati_propri.py');
const _avvisati = new Set();
let _cartella = null;

function _avvisa(chiave, messaggio) {
  if (_avvisati.has(chiave)) return;
  _avvisati.add(chiave);
  process.stderr.write(`dati_propri: ${messaggio}\n`);
}








function cartella() {
  if (_cartella === null) {
    let uscita = '';
    try {

      uscita = execFileSync(process.env.DATI_PROPRI_PYTHON || 'python3', ['-B', LETTORE, '--cartella'], {
        encoding: 'utf8',
        stdio: ['ignore', 'pipe', 'pipe'],
        timeout: 60000,
        killSignal: 'SIGKILL',
      }).replace(/\r?\n$/, '');
    } catch (_e) {
      uscita = '';
    }
    if (!uscita || /[\r\n]/.test(uscita)) {
      const python = process.env.DATI_PROPRI_PYTHON || 'python3';
      throw new Error(`dati_propri: ${python} ${LETTORE} --cartella: no answer (DATI_PROPRI_PYTHON=<python>)`);
    }
    _cartella = uscita;
  }
  return _cartella;
}



function _stessaForma(valore, predefinito) {
  if (valore === undefined || valore === null) return false;
  if (typeof valore !== typeof predefinito) return false;
  return Array.isArray(valore) === Array.isArray(predefinito);
}




function carica(modulo, chiave, predefinito, opzioni) {
  const dove = cartella();
  try {
    const dati = JSON.parse(fs.readFileSync(path.join(dove, `${modulo}.json`), 'utf8'));

    if (dati && typeof dati === 'object' && !Array.isArray(dati) && Object.prototype.hasOwnProperty.call(dati, chiave)) {
      if (_stessaForma(dati[chiave], predefinito)) return dati[chiave];
    }
  } catch (_e) {

  }
  if (!(opzioni && opzioni.facoltativa === true)) _avvisa(`${modulo}:${chiave}`, `${modulo}.json ${chiave}: default`);
  return predefinito;
}

module.exports = { cartella, carica };
