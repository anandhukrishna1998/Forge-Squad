# Forge Squad build targets (spec §6).
.PHONY: help import sanitize build check test validate sandbox

UV ?= uv

help:
	@echo "Targets: import sanitize build check test validate sandbox"

import:
	$(UV) run tools/import_sources.py

sanitize:
	@echo "sanitize: not implemented yet (T2.3)"

build:
	@echo "build: not implemented yet (T2.4)"

check:
	@echo "check: not implemented yet (T2.5)"

test:
	$(UV) run pytest -q

validate:
	@echo "validate: not implemented yet (T2.8)"

sandbox:
	@echo "sandbox: not implemented yet (T2.8)"
