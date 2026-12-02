# Decision log

One line per real decision. These become the ADRs in Phase 8.

| Date | Decision | Why | Alternatives considered |
|---|---|---|---|
| 2026-12-01 | uv workspace with one hatchling package per pipeline stage (`src/<name>/`) | Matches brief §8 layout and keeps later phases independently versionable | Single flat package; poetry; no workspace |
| 2026-12-01 | Install `uv` via `python3.12 -m pip install uv` into the existing Frameworks Python | Official Astral installer was blocked by the agent sandbox; Frameworks 3.12 is already present | Astral curl\|sh installer; Homebrew (no bottles on macOS 13) |
| 2026-12-01 | Install pnpm via official `@pnpm/exe` binary + `pnpm setup` → `~/Library/pnpm` | System Node is 16; Homebrew has no bottles on this macOS; `@pnpm/exe` is a standalone binary that can fetch Node 22 per project | Homebrew pnpm; corepack; nvm; global npm (needs Node ≥18) |
| 2026-12-01 | Pin Node 22 for `web/` via `pnpm runtime` / `devEngines.runtime` | Next 16 and shadcn need Node ≥20; keep the system Node 16 untouched | Upgrade system Node; Homebrew node@22 (no bottles) |
| 2026-12-01 | Next.js `output: 'export'` + `images.unoptimized` from day one | Brief requires a static Netlify site that never calls backends | Keep `next start` until Phase 7; Image Optimisation API |
| 2026-12-02 | Messiness is a separate pass after clean records are derived; config rates are allocated as exact counts then shuffled with the seeded RNG | Keeps every rate measurable and the ±2% test free of Bernoulli flake, and the same seed byte-identical across processes | Bake noise into each generator; independent coin-flips per row |
