"use client";

export default function Error({ reset }: { error: Error; reset: () => void }) {
  return (
    <main id="main" className="band flex-1 py-16">
      <div className="measure max-w-[60ch]">
        <h1 className="text-3xl font-bold">Something went wrong on our side.</h1>
        <p className="mt-3 text-muted-foreground">The database may be waking up. Try again in a few seconds.</p>
        <button onClick={reset} className="mt-6 inline-flex h-11 items-center rounded-lg bg-slate px-4 font-medium text-slate-foreground">
          Try again
        </button>
      </div>
    </main>
  );
}
