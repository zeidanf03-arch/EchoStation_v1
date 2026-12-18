# EchoStation

An open-source space exploring resonance, human expression, and thoughtful human–AI dialogue—part of the **Humanity's Echo** vision.

- **Author:** Fadi Zeidan (`@zeidanf03-arch`)
- **ORCID:** `0009-0006-0225-7856`

---

## Core Focus

- **Resonance & Clarity:** Creating calm, structured spaces for meaningful reflection and dialogue.
- **Human Voice First:** Supporting human expression, intention, and awareness alongside intelligent tools.
- **Iterative Exploration:** Documenting ideas, experiments, and practical notes openly as the project evolves.

---

## Project Status

Active early-stage development. Structure, modules, and documentation are refined step by step.

## Running EchoStation

From the repository root, record events and verify or rebuild the projection:

```bash
python -m echostation.cli record --type RULE_ADOPTED --data '{"rule_id":"transparency-01","version":"1.0","summary":"كل قرار يُفسَّر بمصدره"}'
python -m echostation.cli record --type ETHICS_VERDICT --data '{"verdict":"allow","rule_id":"transparency-01"}'
python -m echostation.cli verify
python -m echostation.cli project
```

Events that fail validation are not appended. They are recorded with their rejection reason under `ledger/quarantined/`. Install the test dependency with `python -m pip install -r requirements-dev.txt`, then run `python -m pytest`.
