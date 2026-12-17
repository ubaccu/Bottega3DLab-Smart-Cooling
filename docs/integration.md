# Integrazione Bespok3d — proposta, non API pubblica

## Risultato preliminare della revisione secondo plugin-check

**Non pronto per la pubblicazione.** Nessun `.b3`, manifest operativo, CI, firma o PR in questo archivio. I motori isolati non toccano sorgenti stock e non accedono a oggetti Klipper; i contratti di collegamento non sono implementati.

### 1. Ownership / ADR-0043

I moduli base proprietari di `extras/heater_fan.py` e `extras/purifier.py` non compaiono negli alberi `main`/`dev` di `Bespok3d/u1-base` letti il 17/12/2026. Le PR aperte viste (u1-base #5 e #7, main-index #103 e #104) non propongono questi hook. Proporre due porte base (nomi provvisori `u1-base-heater-fan`, `u1-base-purifier`) con comportamento stock identico quando nessun controller è registrato. Niente modifica stock da feature plugin, niente monkeypatch, niente lettura/scrittura di attributi privati di altri oggetti. La porta e l'adapter restano responsabili dei dettagli U1, non il motore. Un nome di servizio non garantisce da solo che la porta esista nella versione presente: verificare disponibilità e loggare fallback. Non inventare vincoli di versione non ancora supportati.

### 2. Sovrapposizione Top Cover / ADR-0045

Esiste già `u1-top-cover` v0.1.0 nel repository ufficiale `Bespok3d/u1-extras` (manifest main). Il plugin documenta livelli di raffreddamento basati su temperatura di vetrificazione dei materiali effettivamente usati, supporto M106 P3, filtrazione e fine stampa. I sorgenti dev letti mostrano wrapping di `M106` e `SET_PURIFIER_MODE`, modifica di `exhaust_fan_speed_threshold` e comandi di velocità. Non eseguire i due controllori in parallelo: rischiano di imporre minimi e target diversi. Proposta da concordare: portare le operazioni comuni su porte base e usare un'unica policy termica attiva, eventualmente offrendo la nostra come alternativa nel plugin esistente oppure come feature separata interoperabile. Prima della decisione nessuna modifica al plugin ufficiale. La gestione P3 e filtrazione richiede la collaborazione del suo maintainer. Non riusare i wrapper a runtime come scorciatoia: la skill corrente li considera fuori contratto per nuove pubblicazioni.

### 3. CPU sensor

Il manifest ufficiale `cpu-temp` v0.1.2 fornisce il servizio `cpu-temp-sensor` (non `cpu-temp`). La configurazione registra `[temperature_sensor Rockchip]`, `sensor_type: temperature_host`, min_temp 10, max_temp 100. Proposta require del servizio `cpu-temp-sensor` per il controller Mainboard; verificare anche la presenza del sensore prima dell'attivazione, evitare definizioni duplicate se la configurazione manuale è già presente. La Top Cover non lo richiede. Non confondere le soglie di regolazione con i limiti di sicurezza configurati da Klipper.

## Contratti proposti (nomi e firme da concordare)

### Mainboard

- Una registrazione esclusiva per `power_fan` tramite porta pubblica; nessuna modifica alle altre heater fan. Attivazione solo in fase di configurazione/ready sicura; nessun cambio a metà stampa. Alla disattivazione, ritorno al comportamento stock al restart.
- La base calcola prima la richiesta stock non filtrata; fornisce uno snapshot (tempo monotono, richiesta stock, min_speed, stato stampa, heater bed e hotends attuale/target, abilitazione motori, temperature CPU e driver, flag allarmi driver, probing). I nomi fisici e le unità della U1 sono normalizzati nell'adapter; il nucleo usa gli identificativi logici X/Y.
- `MainboardPolicy.demand(eventtime, native_speed, sample, guard_floor=..., guard_fault=...)`: una richiesta numerica 0–1 per tick. La base possiede la guardia esterna con la sua isteresi, sa quando è applicabile e passa il minimo richiesto (zero se non attivo) o l'indicatore di telemetria invalida. Non duplicare la guardia. In particolare rispettare probing e l'ordine del callback collaudato. Non è ancora dimostrata l'equivalenza di tale adapter.
- La base convalida ogni risultato e preserva condizioni di shutdown, errori MCU, allarmi e richiesta di piena ventilazione; eccezioni/telemetria invalida durante uso della policy non possono abbassare il raffreddamento. Non scambiare fallback stock a porta assente con fallback a un sensore guasto durante una stampa.
- Cadenza proposta uguale al callback nativo (1 s). Nessun timer nuovo nel feature plugin. Il ciclo post-stampa dipende dallo stato stampa e mantiene un minimo temporizzato; calore residuo e cache possono tenere la ventola accesa più a lungo.

### Top Cover

- Due operazioni logiche su una sola interfaccia: (a) trasformazione di un preset in ingresso in modalità raffreddamento, (b) calcolo della velocità quando è già il momento della regolazione nativa. Le altre modalità devono bypassare entrambe.
- `native_preset(...)`: riceve i valori già validati di un comando mode 1 e provenienza dalla stampa, flag dynamic esplicito, presenza sensore e ventola, capacità, temperatura, minimo differenziale. Restituisce `None` per non intervenire oppure un preset. Strong 42/48/60% -> 35/40/20%; weak 45/51/60% -> 45/51/20%. A temperatura già critica partenza 100%. Non identifica da solo il materiale. Una firma identica può anche essere intenzionale: non è una prova che sia un preset nativo.
- `next_speed(...)`: riceve temperatura media e precedente, velocità e limiti, setpoint e incremento/decremento; restituisce velocità desiderata. Decremento predefinito 0.10, isteresi 2 C, arrotondamento per incremento 0.01; la base applica l'intervallo nativo (50 s di default). Nessun loop parallelo.
- La base preserva l'allarme, i timeout, i comandi manuali diretti, la funzione WAIT_CHAMBER_TEMP, i ritardi spegnimento, il ricircolo, la recovery dopo blackout, le protezioni della ventola. L'interfaccia deve garantire arbitraggio con P3 e minimi di filtrazione; non è ancora implementata. I dati non validi vanno gestiti dalla base senza alterare la protezione stock. Non applicare una policy a dati stale o assenti.
- La versione di prova cambiava il decremento predefinito e il ramo dinamico anche con `smart_chamber_cooling: False`; questo flag disattivava solo la conversione preset. Nell'integrazione, invece, nessuna policy registrata deve comportare comportamento stock completo: inclusi decremento 0.05, ramo originale e soglia di scrittura stock. Non copiare il flag locale nella base.

## Migrazione e test mancanti

- Ottenere sorgenti stock certificati per il firmware effettivo (inclusi i due file non presenti nel corpus u1-base). I `.bak` locali sono candidati, non una certificazione di provenienza/versione. Verificare hash e firmware. La porta base deve avere frammenti/varianti per firmware supportati, test no-hook equivalenti allo stock e test hook attivo. Evitare che la base acquisisca il nostro file già modificato come baseline; ripristino stock verificato e gestione dell'opzione custom nel printer.cfg prima di eventuale migrazione sulla U1 di prova. Non eseguire questa migrazione oggi.
- Validazione di compatibilità con il sensore e la ventilazione stock. Verificare arresto, pausa/cancel/error, sensore guasto, restart, resume da blackout, configurazioni miste, manuali, P3 e filtrazione; mantenere sicurezze native. Verificare anche la temporizzazione con log continui. Le due stampe PLA confermano il comportamento riferito, non tutti i casi limite.
- Definire installazione e disattivazione tramite il sistema di plugin; nessuna modifica manuale a printer.cfg o G-code per gli utenti. La configurazione dinamica ADR-0044 era ancora proposta nei documenti privati già esaminati; non assumerla disponibile. Il progetto non necessita di un'opzione custom in stock se il controllo è attivato dalla registrazione della feature.
- Verificare licenze dei sorgenti produttore e attribuzioni, creare manifest dopo scelta API e service, tests per ogni variante, changelog, documentazione, tag e CI secondo CONTRIBUTING, firma e revisione plugin-check. Versione 0.x experiment per i nuovi pacchetti secondo skill corrente. Nessun pacchetto installabile o pubblicazione prima di questi passaggi.

## Riferimenti ufficiali consultati 17/12/2026

- https://github.com/Bespok3d/standards/blob/main/agent-skills/plugin-check/SKILL.md
- https://github.com/Bespok3d/standards/blob/main/adr/0043-base-layer-owns-patching.md
- https://github.com/Bespok3d/standards/blob/main/adr/0045-common-ground-of-last-resort.md
- https://github.com/Bespok3d/u1-base/tree/main
- https://github.com/Bespok3d/u1-base/tree/dev
- https://github.com/Bespok3d/u1-extras/blob/main/u1-top-cover/doc/README.md
- https://github.com/Bespok3d/u1-extras/blob/main/u1-top-cover/manifest.json
- https://github.com/Bespok3d/u1-extras/tree/dev/u1-top-cover/files/klipper/klippy/extras
- https://github.com/Bespok3d/u1-klipper-config-enhancers/blob/main/cpu-temp/manifest.json
- https://github.com/Bespok3d/u1-klipper-config-enhancers/blob/main/cpu-temp/files/cfg/klipper/cpu-temp.cfg

## Provenienza

Il nucleo deriva dalla copia privata di riferimento datata 17 dicembre 2026. Il file heater_fan.py di riferimento contiene l'attribuzione Kevin O'Connor (2016–2020), GNU GPLv3. Conservare attribuzioni e verificare licenze Snapmaker prima di ogni distribuzione. Nessun codice del plugin ufficiale u1-top-cover è copiato qui. La licenza finale non è ancora decisa; questa nota non rimuove i vincoli delle fonti originali.
