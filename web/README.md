# Web (static Next.js site)

App Router + TypeScript strict + Tailwind + shadcn/ui. Configured for `output: 'export'`.

The site only reads `public/data/*.json` (filled by the exporter in Phase 7a). It never calls a model API or the Python services at runtime.

```bash
pnpm install
pnpm dev      # http://localhost:3000
pnpm build    # writes static files to out/
```

Requires Node 22 (pinned via `devEngines.runtime`; pnpm downloads it on first use).
