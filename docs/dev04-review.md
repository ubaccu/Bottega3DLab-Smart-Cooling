# Smart Cooling - DEV 04 / verifica provenienza

**Revisione locale, NON installabile.** DEV 04 conserva integralmente il codice della DEV 03; aggiunge solo la verifica di provenienza e un test riproducibile. I due backup coincidono con i blob Git del commit Snapmaker 2.0.0; vedere `docs/stock-provenance-2.0.0.md`. Le precedenti note sulla provenienza sono aggiornate da questa verifica, non dalla certificazione dell’immagine firmware. 27 test locali superati, nessuno saltato. Rimangono da approvare i nuovi owner, concordare il controller Top Cover comune, validare firmware effettivi e gate ufficiale, build e firma.

---

# Smart Cooling - Bottega3DLab
## DEV 03 / 17 dicembre 2026 - revisione locale, NON installabile

Conservare il backup 2.0 collaudato sulla U1, che non è stato modificato. Questo archivio non è un pacchetto .b3. Non caricarlo sulla stampante.

### Avanzamento

- DEV 02 conservata: policy separate, diff candidati, prototipi e test.
- `feature-candidates/`: due extra Klipper separati con configurazione propria, policy identiche alle copie DEV 02 e `manifest.candidate.json` per revisione. Registrazione proposta su `klippy:connect`, prima della chiusura delle porte al ready. Nessuna riscrittura runtime dei comandi stock. Se porta o sensore richiesto mancano, log e nessuna registrazione. Se la porta è occupata, non si sostituisce il proprietario.
- Mainboard: require proposto `u1-base-heater-fan` e servizio ufficiale `cpu-temp-sensor`. Nessuna definizione duplicata di Rockchip.
- Top Cover: require proposto `u1-base-purifier`; conflitto temporaneo dichiarato con `u1-top-cover`, e controllo di presenza dell'extra ufficiale durante connect. Il conflitto evita la coesistenza nella bozza, non risolve il problema architetturale ADR-0045. Concordare una porta/policy condivisa prima della pubblicazione; preservare filtrazione, gestione P3, comandi manuali e recovery. Non rimuovere il plugin altrui per installare questa bozza.
- `base-manifest-outlines/`: bozze informative, non manifest validi; nessun selettore firmware inventato. I diff DEV 02 si applicano ai backup candidati, non a sorgenti stock certificati.

### Test riproducibili

```
COOLING_CANDIDATE_DIR=/percorso/backup COOLING_REFERENCE_ZIP=/percorso/riferimento.zip python -m unittest discover -s tests -v
```

26 test superati su Python 3.13.5, inclusi i 3.380 casi di regressione precedenti e 6 nuovi test dei loader e dei manifest candidati. Vedi `docs/dev03-test-results.txt`. La registrazione è simulata; non sono stati eseguiti Klipper reale, il gate ufficiale (Python 3.11) o il builder .b3. I test originali saltano il confronto se mancano i riferimenti. Nessun test saltato in questa esecuzione.

### Blocchi

1. Il CONTRIBUTING.md ufficiale di u1-base richiede che il maintainer decida i nuovi proprietari dei file, prima di proporre le porte in PR. Le due porte restano proposte e non API esistenti. Rivedere anche il contratto di registrazione con il maintainer; l'esclusività provvisoria non è il contratto generico multi-owner documentato.
2. Sorgenti ufficiali stock per ciascun firmware e verifica reale del lifecycle, ripristino baseline e test gate. Nessun supporto firmware dichiarato. Le copie .bak non sono prova di stock. Non installare su file già modificati manualmente.
3. ADR-0045: soluzione condivisa con `u1-top-cover`. Il conflitto candidato è temporaneo e il suo enforcement non è stato testato sul daemon. Non pubblicare così.
4. Manifest candidati: source/license URL, attribuzioni definitive, versione minima daemon, compatibilità, schema/build, firma e CI ancora da completare. Nessun manifest operativo, artefatto .b3 o PR.
5. Test fisici su altri materiali e hardware originale, recovery, filtrazione e sicurezza non ancora completati. Nessun nuovo test fisico richiesto stasera.

Documentazione consultata:
- https://github.com/Bespok3d/u1-base/blob/dev/CONTRIBUTING.md
- https://github.com/Bespok3d/u1-base/blob/dev/u1-base-filament-detect/manifest.json
- https://github.com/Bespok3d/b3-builder/blob/main/doc/anatomy-of-the-manifest.md
- https://github.com/Bespok3d/standards/blob/main/adr/0027-service-model.md
- https://github.com/Bespok3d/standards/blob/main/adr/0045-common-ground-of-last-resort.md
- fonti DEV 02 in docs/dev02-review.md

Nessun repository modificato, nessun messaggio inviato, nessuna modifica alla stampante. Non è stato superato il controllo ufficiale plugin-check: questa è una revisione preliminare.
