// Smoke test: start the built site (`npm start`) against a database loaded
// with the SAMPLE data, then run this. It checks the things a visitor does
// first, end to end: home page, search (with a typo), a building report, a
// missing building. CI runs it on every push.
const BASE = process.env.SMOKE_URL ?? "http://localhost:3000";
let failures = 0;

async function check(name, fn) {
  try {
    await fn();
    console.log(`  ok   ${name}`);
  } catch (err) {
    failures++;
    console.log(`  FAIL ${name}: ${err.message}`);
  }
}
const assert = (cond, msg) => { if (!cond) throw new Error(msg); };

await check("home page renders", async () => {
  const res = await fetch(BASE);
  const html = await res.text();
  assert(res.ok, `status ${res.status}`);
  assert(html.includes("Look up a Boston rental"), "headline missing");
});

let lotId;
await check("search finds an exact address", async () => {
  const data = await (await fetch(`${BASE}/api/search?q=${encodeURIComponent("167 Hemenway St")}`)).json();
  assert(data.hits?.length > 0, "no hits");
  assert(data.hits[0].exact, "first hit isn't exact");
  lotId = data.hits[0].lot_id;
});

await check("search tolerates a typo and pasted listing text", async () => {
  const q = "Sunny 2BR! 167 hemmenway street, apt 3. $3,100/mo";
  const data = await (await fetch(`${BASE}/api/search?q=${encodeURIComponent(q)}`)).json();
  assert(data.hits?.some((h) => h.lot_id === lotId), `expected ${lotId}, got ${JSON.stringify(data.hits)}`);
});

// The search PAGE (not just the API). A server-rendering error here still
// returns 200, because the page streams, so look for the error page's text.
await check("search page opens the report for an exact address", async () => {
  const res = await fetch(`${BASE}/search?q=${encodeURIComponent("167 Hemenway St")}`);
  const html = await res.text();
  assert(!html.includes("Something went wrong"), "search page rendered the error page");
  assert(res.url.includes(`/building/${lotId}`) || html.includes(`/building/${lotId}`), "no redirect to the report");
});

await check("search page lists close spellings", async () => {
  const res = await fetch(`${BASE}/search?q=${encodeURIComponent("167 hemmenway")}`);
  const html = await res.text();
  assert(!html.includes("Something went wrong"), "search page rendered the error page");
  assert(html.includes(`/building/${lotId}`), "expected a link to the report");
});

await check("building report renders", async () => {
  const res = await fetch(`${BASE}/building/${lotId}`);
  const html = await res.text();
  assert(res.ok, `status ${res.status}`);
  assert(html.includes("167 Hemenway St"), "address missing");
  assert(/reported in the last 3 years|No code violations/.test(html), "verdict missing");
});

await check("unknown building shows the not-found page, hidden from search engines", async () => {
  // The report streams, so the status may already be 200 when the lookup
  // fails; Next.js then renders the not-found page with a noindex tag
  // (documented behavior). Either way, visitors and crawlers are handled.
  const res = await fetch(`${BASE}/building/0000000001`);
  const html = await res.text();
  assert(res.status === 404 || (html.includes("noindex") && html.includes("have that page")), `status ${res.status}`);
});

if (failures) {
  console.log(`${failures} smoke check(s) failed`);
  process.exit(1);
}
console.log("All smoke checks passed");
