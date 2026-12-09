import { expect, it } from "vitest";
import { CATEGORIES } from "./categories";
import { standing, verdict, type VerdictInput } from "./verdict";

const empty = Object.fromEntries(CATEGORIES.map((c) => [c.key, { violations: 0, requests: 0 }])) as VerdictInput["recent"];

it("says so plainly when there are no records", () => {
  const v = verdict({ violations_recent: 0, requests_recent: 0, issue_percentile: 0, building_type: "Three-family home", recent: empty });
  expect(v.headline).toBe("No code violations or housing complaints in the last 3 years.");
  expect(v.comparison).toBe("That puts it with the cleanest three-family homes in Boston.");
});

it("compares with buildings of the same type and names the main theme", () => {
  const recent = { ...empty, heat: { violations: 2, requests: 6 }, pests: { violations: 0, requests: 2 } };
  const v = verdict({ violations_recent: 2, requests_recent: 12, issue_percentile: 0.874, building_type: "Three-family home", recent });
  expect(v.headline).toBe("14 issues reported in the last 3 years.");
  expect(v.detail).toBe("2 code violations and 12 housing complaints to the city.");
  expect(v.comparison).toBe("87% of Boston three-family homes have fewer.");
  expect(v.theme).toBe("Most were about heat.");
  expect(v.standing).toBe("more");
});

it("buckets the standing", () => {
  expect([standing(0.1), standing(0.5), standing(0.8), standing(null)]).toEqual(["fewer", "typical", "more", null]);
});
