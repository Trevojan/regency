# regency's own station (skills/station/SKILL.md, "Make"). Repository only: scripts/package.py does not ship it.
# make runs what it reads: the Regent reviews this file (station.py ratify) and ratifies it before any make call.

PYTHON ?= python

# The mechanical gate: CI's checks (.github/workflows/doctor.yml) and the conventions check.
gate: build-check conventions doctor

build-check:
	$(PYTHON) scripts/build.py --check

conventions:
	$(PYTHON) scripts/conventions_check.py

doctor:
	$(PYTHON) scripts/doctor.py

# Returning to a repository (library/conventions.md section 10): the version gate, the work ledger, every trace of
# agent work, the entry index with its live state. The version gate stops the chain when the project is not current.
resume:
	$(PYTHON) scripts/migrate.py gate
	$(PYTHON) scripts/vp.py ongoing
	$(PYTHON) scripts/vp.py trace
	$(PYTHON) scripts/shortcuts.py peek

.PHONY: gate build-check conventions doctor resume
