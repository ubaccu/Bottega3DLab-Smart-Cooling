# DEV 02 — revisione tecnica preliminare

Verdetto: non pronto per presentare un plugin installabile. Questa è una proposta di porte base e callback isolate, non una PR, non un pacchetto .b3.

## Cosa è cambiato

- `heater_fan.py.patch`: porta esclusiva `register_cooling_policy(owner, callback)` per la sola power_fan; raccolta dati U1 in base, chiamata durante il callback esistente, mantenimento del ramo nativo senza hook. La guardia esterna è valutata nel ramo attivo; una callback invalida o un errore di raccolta richiede piena ventilazione. Il codice non crea timer nuovi.
- `purifier.py.patch`: porta esclusiva proposta con operazioni `preset` e `adjust`, inserite nella modalità cool chamber. Nessun controller: ramo originale e decremento originale mantenuti nei casi testati. Controller attivo: default decremento .10 (configurazione esplicita mantenuta), conversione preset e intervallo nativo. A temperatura critica, piena ventilazione nei tick; errore di preset mantiene i valori stock, errore di regolazione impone massima velocità. Le altre modalità e le funzioni d'allarme non sono modificate intenzionalmente. Non è stato testato l'intero ciclo purifier.
- Entrambe le porte accettano una sola registrazione prima di ready; il ciclo previsto di disattivazione è restart senza registrazione. Il lifecycle reale deve ancora essere implementato e verificato. I callback nei prototipi non accedono a oggetti Klipper.

## Blocchi prima della pubblicazione (plugin-check, revisione parziale)

1. ADR-0043: i diff toccano file del produttore: devono appartenere esclusivamente alle rispettive base plugin; mai ai due feature package. I backup candidati non costituiscono prova di stock. Ottenere gli originali per il firmware effettivo, verificare hash, creare varianti e test su ogni frammento. Richiedere e concordare le porte con u1-base. Verificare anche la disponibilità reale di `print_stats.get_status()` e il momento della registrazione. Il ramo no-hook deve essere equivalente su tutto il firmware, non solo sui casi testati. La lettura della configurazione esplicita del decremento deve essere verificata nel parser reale.
2. ADR-0045: `u1-top-cover` già pubblicato controlla preset, P3 e minimo di filtrazione. La registrazione esclusiva proposta non impedisce a un wrapper esistente di interferire. Non installare insieme finché non è definito un unico proprietario del controllo termico e l'arbitraggio della filtrazione. Verificare anche blackout e resume, comandi manuali, stati senza top cover, materiale misto e alarm/WAIT_CHAMBER_TEMP. Le politiche per firmware e hardware devono essere validate, non assunte.
3. ADR-0027: il servizio reale del plugin `cpu-temp` è `cpu-temp-sensor`. Manifest futuro Mainboard dovrà richiederlo insieme alla porta base, evitando definizioni Rockchip duplicate. Il Top Cover non lo richiede. Non c'è ancora manifest operativo né loader, e i nomi delle porte sono solo proposte. Validare telemetria mancante/obsoleta e guasti anche fuori dai casi simulati.
4. ADR-0028: prima della migrazione ripristinare file stock verificati e rimuovere eventuali opzioni private non riconosciute, tramite procedura concordata; evitare cattura baseline già modificata. Nessuna modifica alla U1 adesso. Disattivazione e uninstall reali non testati.
5. ADR-0010/0026/0040: niente manifest, workflow, firma o artefatto .b3: revisione di packaging non eseguibile. Verificare permessi, ciclo di installazione, risorse, licenze/attribuzioni dei frammenti, protezioni e test con hardware stock prima di pubblicare. Nessuna nuova stampa richiesta oggi. Non promettere supporto a firmware non verificati.

## Fonti già consultate il 17/12/2026

- https://github.com/Bespok3d/standards/blob/main/agent-skills/plugin-check/SKILL.md
- https://github.com/Bespok3d/standards/blob/main/adr/0043-base-layer-owns-patching.md
- https://github.com/Bespok3d/u1-base (main/dev; nessuna porta cooling individuata)
- https://github.com/Bespok3d/u1-extras/blob/main/u1-top-cover/doc/README.md
- https://github.com/Bespok3d/u1-klipper-config-enhancers/blob/main/cpu-temp/manifest.json

Non sono stati aperti PR, modificati repository o inviati messaggi. Non si dichiara superata la revisione ufficiale plugin-check: il rapporto è solo preliminare.
