# LeaseLens website

The renter-facing site: search any Boston address and get the building's file. Next.js (App Router, Cache Components) · TypeScript · Tailwind CSS v4 · shadcn/ui · Postgres via [`postgres`](https://github.com/porsager/postgres). Deployed on Vercel.

- Design and UX plan: [`../docs/site_design.md`](../docs/site_design.md)
- Why it's built this way: decisions #9, #13 and #14 in [`../docs/decisions.md`](../docs/decisions.md)

## Run it locally

```bash
cd web
npm install
# one line, with the read-only login's *transaction pooler* URI from Supabase:
#   DATABASE_URL=postgresql://web_reader.<project-ref>:<password>@aws-0-us-west-2.pooler.supabase.com:6543/postgres
# saved in web/.env.local (git ignores it)
npm run dev          # http://localhost:3000
```

## Checks

```bash
npm run lint && npm run typecheck && npm test   # unit tests (vitest)
npm run build && npm start & npm run smoke      # end-to-end smoke test (needs a database)
```

CI runs all of them on every push, against a throwaway Postgres loaded with the sample data, logged in as the same read-only role production uses.

## Where things are

```
src/app/                    pages: home, /search, /building/[lotId], 404, error; /api/search
src/components/             search box (ARIA combobox), peer standing, example file, header/footer
src/lib/db.ts               the only database connection (server-only, read-only role, pooler-safe)
src/lib/queries.ts          every query the site runs, each cached for an hour ("use cache")
src/lib/address.ts          finds an address inside pasted text (port of leaselens/address.py)
src/lib/verdict.ts          numbers -> the plain-English verdict
src/app/globals.css         design tokens: every color and font, light and dark
scripts/smoke.mjs           end-to-end smoke test
```
