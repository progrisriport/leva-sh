# DESIGN-STATUS — Leva (leva-sh)

- Data: 2026-11-20 · Versione: 0.1 · Stato: chiuso, vedi "Stato al 2026-12-15"
- Doc: [PRD](PRD.md) · [ARCHITECTURE](ARCHITECTURE.md) · [DESIGN-PATTERNS](DESIGN-PATTERNS.md) · [DESIGN-IN-THE-SMALL](DESIGN-IN-THE-SMALL.md) · [TEST-STRATEGY](TEST-STRATEGY.md) · ADR/ADR-0001..0006

## Fasi
- [x] 1. Discovery — done (greenfield)
- [x] 2. Analysis — done
- [x] 3. Stack recommendation — done (ADR-0001)
- [x] 4. Architecture — done
- [x] 5. Design patterns — done
- [x] 6. Design-in-the-small — done
- [x] 7. Test strategy — done
- [x] 8. PRD assembly — done
- [x] 9. Self-review — done (eseguita sui doc presenti; fallimento annotato sotto)
- [x] 10. Report — done

## Self-review: fallimenti annotati
- `ANALYSIS.md` presente, salvato dopo la sessione di progettazione: i link nei doc non sono piu' pendenti.
- Check meccanici sui doc presenti: nessun marcatore di lavoro incompleto, nessuna sezione vuota, ogni FR/NFR tracciato in ARCHITECTURE sez. 7, nessuna contraddizione residua nota (corretto ADR-0003 vs schema).

## Quality gate
- Mantenibilità — pass (15 moduli a responsabilità singola, errori tipizzati, naming in DESIGN-IN-THE-SMALL)
- Riproducibilità — pass (uv.lock, LEVA_HOME, env fisso, fixture sintetiche, index_digest)
- Modularità — pass (grafo aciclico, Protocol, import-linter)
- Estensibilità — pass (ARCHITECTURE sez. 5)

## Blocking questions
- (nessuna)

## Non-blocking questions
- NB-1 Licenze codice (MIT) e contenuto (CC BY 4.0)
- NB-2 Aggiornare il design system `PyDF Tool/CLAUDE.md` per Textual e nuove convenzioni, prima della UI
- NB-3 Verificare licenza reale di tldr-pages (fonti discordanti BY / BY-SA) — risolta 2026-12-03 (T-7.1): CC BY 4.0 a v2.3, vedi `spikes/NB-3-tldr-license.md`
- NB-4 Org/utente GitHub e nome del tap
- NB-5 Conferma lista comandi curati e priorità
- NB-6 Sezioni man oltre 1 e 8 in v1
- NB-7 Supporto Mac Intel
- NB-8 Versioni minime macOS 13 / Python 3.11
- NB-9 Riverificare nome `leva` su PyPI prima della publish

## Stato al 2026-12-15
- La sessione di progettazione e' chiusa (fasi 1-10). Da allora valgono [PLAN](../../../PLAN.md) per i lavori e [DECISIONS](DECISIONS.md) per le scelte.
- Implementazione completa tranne T-8.11 (evidenziazione dei placeholder e marcatore `>`), bloccata da U-2 (NB-2).
- Chiuse: NB-1 (MIT e CC BY 4.0), NB-3, NB-4 per la parte repo, NB-5 (198 comandi curati), NB-6 (sezioni 1 e 8 di default, `sections` in `config.toml`).
- Aperte: NB-2; NB-4 per il nome del tap e NB-9 (solo alla pubblicazione, D-081); NB-7 e NB-8: provato solo su Apple Silicon con macOS 27, Python 3.11 e 3.13.
- Per l'utente: U-1, U-2, U-3, U-4, U-5, U-6 (vedi PLAN).
