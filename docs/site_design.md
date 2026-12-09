# The website: design and UX plan

The plan for `web/`, the renter-facing site (decision #9). It's written before the code so every page follows the same rules. When a page breaks a rule here, either the page or this doc changes.

**Who it's for:** someone (me, my friends) with a listing open on their phone, 20 minutes before a tour or an hour before signing. They want one answer fast ("is this building a problem?"), then the evidence, then what to ask.

---

## 1. The idea: every building gets a file

A background check is a **file on someone**: a header with the name set large, a ledger of facts, the record, and a verdict written in plain words. LeaseLens gives every Boston building that file. The real-world reference is a city **property record card** or an inspector's case file: plain, dense, exact, trustworthy. It's not a real-estate listing, which sells, and it's not a dashboard, which makes you do the reading.

Everything on the site follows from that:
- **The address is the title.** Big, set in the display face, on a slate band.
- **The verdict comes first, as a sentence.** "14 issues reported in the last 3 years. That's more than 87% of Boston three-family homes. Most were about heat."
- **The record is drawn, not listed.** The signature graphic is the **record strip** (below).
- **Every number opens its records.** Nothing is a black box.
- **Caveats sit next to the numbers they qualify,** not in a footer nobody reads.

## 2. The two signature graphics

**The record strip** (building page). A horizontal timeline from the first record to today. One row per category (Heat, Pests, Mold & water, Safety, Living conditions, Other), one tick per record. Code violations are tall ticks and 311 complaints are short ticks: the shape carries the source, so color isn't needed for identity. **Heating seasons are shaded.** The state sanitary code requires heat from Sept 15 to June 15, so a cluster of heat complaints falling in shaded bands every year reads instantly as "the heat fails every winter". On a phone the strip shows the last 5 years, so it never scrolls sideways.

**Peer standing** (building page and landlord page). A strip of all buildings of the same type, positioned by recent issues, with this building marked and labeled: "More than 87% of three-family homes". It uses a diverging scale: teal = fewer issues, neutral gray = typical, brick = more. Both poles were checked with the color validator (colorblind-safe, 3:1 contrast) in light and dark mode.

## 3. Look

| | Choice | Why |
|---|---|---|
| **Ground** | White `#ffffff`; night `#0f1419` | A record is printed on white. No beige "paper": it reads as a template. |
| **Dominant field** | Slate `#1e2b37` (Boston's slate roofs) | Full-bleed bands for the home search and each report's header. Serious, calm, high contrast for white type. |
| **Accent** | Brick `#b5432a`; night `#e4775c` | Boston brick. The brand mark and "more issues" pole, used sparingly so it keeps its meaning. |
| **Support** | Harbor teal `#00909a`; night `#2fb0b6` | The "fewer issues" pole. |
| **Neutrals** | Ink `#141a21`, muted `#5b6470`, rules `#e3e6ea` | Cool grays that lean toward the slate. |
| **Display type** | Schibsted Grotesk 600/700, tight tracking | A newsroom grotesk (made for a news publisher): investigative, not corporate. Great numerals. |
| **Text type** | Public Sans | The US government's open typeface, designed for public-service sites. Fitting for public records, and very legible small. |
| **Numbers** | Tabular figures in every column | Digits line up. |

Fonts are self-hosted through `next/font`, so there's no layout shift and no third-party request.

**Rules** (from the design guidance this plan follows): four type sizes; body 16 to 17px; nothing under 13px; sentence-case labels; no tracked-out capitals, no emoji icons, no soft drop shadows, no accent stripes on cards, no gradients. Panels use one style (white or slate-tinted surface, 1px rule, 12px radius). Bands reach the screen edges; content sits in at most 1200px.

## 4. Pages (v1)

**Home `/`**
- A slate band holds the wordmark, one line of title ("Look up a Boston rental before you sign."), and the **search box**: big (60px), autofocused on desktop, with suggestions as you type.
- Below the box: "Try 45 Hemenway St" style examples, and a quiet line with last night's numbers ("98,427 buildings · updated 4 a.m.").
- Under the band: what a report contains, shown as **real cropped pieces of a report** rather than icons. Then how the data is built, linking the status page and dbt docs. Then a footer.

**Building report `/building/[lot_id]`** (next PR)
1. Slate header: address (H1), neighborhood · building type · year built · units, owner.
2. The verdict sentence and peer standing.
3. The record strip.
4. Two columns: *What's been reported* (category table: last 3 years, all time, last date) | *Questions for the tour* (checklist with a copy button, evidence under each question).
5. Owner: name (companies only, decision #11), network size, the network's standing, link to the landlord page.
6. All records: a list filterable by category, newest first.
7. What this can't tell you, plus data freshness.

**Landlord `/landlord/[network_id]`** and **Compare `/compare?b=…`** come in Phase 4.

## 5. UX principles

1. **Answer in five seconds.** The verdict sentence is above the fold on a phone.
2. **Paste anything.** An address, a messy address, a whole listing, or a listing URL. The parser pulls out the address, and search tolerates typos ("Hemmenway").
3. **Plain words.** No "percentile", "lot" or "SAM" in the interface. "More issues than 87% of three-family homes", "this building".
4. **Show the evidence.** Every count opens the records behind it.
5. **Fast on a phone.** Pages are rendered on the server and cached for an hour (the data changes nightly), with no client-side data fetching except search suggestions.
6. **Shareable.** Every view is a URL. Links unfurl with the building's address and verdict (Phase 4: preview images).
7. **Honest.** "No record doesn't mean no problem" appears next to any empty record. 311 bias is stated where the ranking is.
8. **Private.** No accounts, no tracking, no cookies. Individuals are never named (decision #11).
9. **Accessible** (WCAG 2.2 AA):
   - Search is a real ARIA combobox (arrow keys, Enter, Escape).
   - Every graphic has a text equivalent: the record strip has a table, and peer standing has its sentence.
   - Color is never the only signal.
   - Focus rings are visible, and motion respects `prefers-reduced-motion`.
   - Targets are 44px.

## 6. Building it

- **Components:** shadcn/ui primitives (button, input, popover, tooltip, tabs, skeleton) restyled with the tokens above. Custom components: `SearchBox`, `RecordStrip`, `PeerStanding`, `FactLedger`, `Verdict`, `QuestionList`.
- **Tokens live in one place** (`web/src/app/globals.css`, Tailwind v4 `@theme`). Components use the token names (`bg-slate`, `text-muted`), never raw hex.
- **States for every view:** loading (skeletons shaped like the content), empty ("no records" + the caveat), not found, error.
- **Done means:** checked at 375px, 768px and 1280px, in light and dark mode, with the keyboard alone.

## 7. Review log

**Dec 9, 2026: checked against the `frontend-design` skill.** The skill lists habits that make a page look generated. Three of them had crept in, and were fixed:
- **"A · B · C" strings** for facts ("Fenway · 02115 · Three-family home"). Now written as plain phrases: "Fenway 02115, three-family home"; "Dorchester, three-family home built in 1905".
- **An arrow (→) on the button.** Removed: "Look it up" already says what happens.
- **A row of identical bordered cards** on the home page. Replaced by a spec sheet: one row per part of a report, the explanation on the left and an example on the right, separated by rules. The four data sources are a plain list instead of boxed tiles.

Already in line with the skill: subject-specific colors (Boston slate and brick), no all-caps labels, no accented word in a headline, no decorative motion, two clearly different typefaces, and copy written from the renter's side.
