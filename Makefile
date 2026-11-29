# Forge Squad build targets (spec §6).
.PHONY: help import sanitize build check test validate sandbox viewer cost

UV ?= uv
BMAD ?= bmad-method@6.12.4
SANDBOX ?= .sandbox/app

help:
	@echo "Targets: import sanitize build check test validate sandbox"

import:
	$(UV) run tools/import_sources.py

sanitize:
	$(UV) run tools/sanitize.py --check

build:
	$(UV) run tools/build.py

check:
	$(UV) run tools/check_skills.py

test:
	$(UV) run pytest -q

# Install (or update) BMAD + TEA + Forge Squad into the sandbox app. Re-running the full install
# command is the supported update path for a local-path custom module (spec §2 item 9a).
sandbox:
	@mkdir -p $(SANDBOX)
	@test -d $(SANDBOX)/.git || git -C $(SANDBOX) init -q
	cd $(SANDBOX) && npx -y $(BMAD) install --directory . --modules bmm,tea --custom-source $(CURDIR) --tools claude-code --yes > install.log 2>&1 || (tail -20 install.log; exit 1)
	$(UV) run tools/assert_sandbox.py $(SANDBOX)

# import → sanitize → build → (build is deterministic) → check → pytest → sandbox reinstall → manifest assertion
validate: import sanitize build
	$(UV) run tools/build.py --check
	$(MAKE) check test sandbox
	@echo "validate: OK"

# Replay / live viewer for a project's agent activity and cost (spec §13).
#   make viewer PROJECT=~/projects/DocDesk   then open http://localhost:8765
# To follow a build live, also run tools/trace_export.py with --watch and press "Follow live".
PROJECT ?= $(SANDBOX)
EXPORT = viewer/data/$(notdir $(abspath $(PROJECT))).json
viewer:
	$(UV) run tools/trace_export.py --project $(PROJECT) --out $(EXPORT)
	@echo "Serving the viewer at http://localhost:8765 (Ctrl-C stops it)"
	python3 -m http.server 8765 --bind 127.0.0.1 --directory viewer

cost:
	$(UV) run tools/cost_report.py --project $(PROJECT) --by story
