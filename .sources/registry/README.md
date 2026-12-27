# Content registry

[`generic-simple-registry-app`](https://github.com/Trevojan/generic-simple-registry-app) holds a project's content as catalogues of linked records. **Regency has no content for it**, checked on 27 December 2026, so there are no parameters to start one here.

| List | Where it is | Why it stays |
| --- | --- | --- |
| Commands | `library/registry.json` | `scripts/build.py` generates the aliases and tables from it, and `scripts/doctor.py` checks them |
| Grants, returns, packs and headless routes | Their own JSON files in `library/` and `packs/` | A script reads and checks each one |
| Work in progress | `.shortcuts/.virtual/ongoing.json` | `scripts/vp.py ongoing` reads it |

**Do not run a call on this folder.** The app writes its record under `.guidelines/`, which Regency does not have at its root: its own axes sit there directly. `library/layouts.md` probes `.guidelines/` first, so a new one would hide them.

In any other project, look for `.sources/registry/README.md` under the guidelines root. It says whether the registry fits, what it would hold and how to start it.
