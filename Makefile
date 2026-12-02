# Forward Deployed in a Box: one target per pipeline stage (brief §8).
#
# Stages are filled in phase by phase. Until a stage exists its target fails with a message,
# so `make all` cannot look green while doing nothing.

.PHONY: all world systems ontology mcp evals export web test

# pnpm setup puts the CLI under ~/Library/pnpm/bin (see decision-log). Keep make self-contained
# for shells that have not sourced ~/.zshrc yet.
export PATH := $(HOME)/Library/pnpm/bin:$(PATH)

NOT_YET = @echo "make $@: not implemented yet ($(1))" >&2; exit 1

# Clean clone -> world -> entity resolution -> evals -> export -> site build (brief §10).
all: world ontology evals export web

world:
	$(call NOT_YET,Phase 1: data_gen)

systems:
	$(call NOT_YET,Phase 2: source system APIs)

ontology:
	$(call NOT_YET,Phase 3: ontology and entity resolution)

mcp:
	$(call NOT_YET,Phase 4: MCP server)

evals:
	$(call NOT_YET,Phase 6: evals)

export:
	$(call NOT_YET,Phase 7a: exporter)

web:
	cd web && pnpm install --frozen-lockfile && pnpm build

test:
	uv run pytest

