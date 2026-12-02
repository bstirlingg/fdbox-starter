import { Button } from "@/components/ui/button";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center gap-6 px-6 py-16">
      <p className="text-sm font-medium tracking-wide text-muted-foreground uppercase">
        Phase 0 scaffold
      </p>
      <h1 className="text-3xl font-semibold tracking-tight text-balance sm:text-4xl">
        Forward Deployed in a Box
      </h1>
      <p className="text-base leading-relaxed text-muted-foreground text-pretty">
        Placeholder page. Later phases fill in discovery, the messy data estate, the dispute
        agent replay, evals and the business case — all from exported JSON, never live model
        calls.
      </p>
      <div>
        <Button type="button" variant="outline" disabled>
          Site shell arrives in Phase 7
        </Button>
      </div>
    </main>
  );
}
