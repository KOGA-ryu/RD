- status: active
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Scripts

This folder is reserved for helper scripts that support build phases, verification, or artifact inspection.

Rules:

- scripts do not own production business logic
- scripts must name the phase or subsystem they support
- scripts that change persistent state must be documented in the relevant task brief

Current helper scripts:

- `validate_docs.py`: validates markdown metadata headers, portable links, canonical-doc links to superseded docs, and `active/` folder status rules
