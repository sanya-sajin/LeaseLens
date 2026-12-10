"use client";

export default function Error({ reset }: { error: Error; reset: () => void }) {
  return (
    <main id="main" className="band flex-1 py-16">
      <div className="measure max-w-[60ch]">
        <h1 className="font-heading text-4xl sm:text-5xl">Something went wrong on our side.</h1>
        <p className="mt-3 text-muted-foreground">The database may be waking up. Try again in a few seconds.</p>
        <button onClick={reset} className="mt-6 inline-flex h-11 items-center btn-ember rounded-xl px-5 font-semibold">
          Try again
        </button>
      </div>
    </main>
  );
}
