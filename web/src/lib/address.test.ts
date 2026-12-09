import { describe, expect, it } from "vitest";
import { parseAddress } from "./address";

// Same cases as tests/test_address.py, so both parsers behave the same.
const cases: [string, string, string, string | null, string | null][] = [
  ["45 Hemenway St", "45", "Hemenway St", null, null],
  ["45 hemenway street, apt 3, boston ma 02115", "45", "hemenway street", "3", "02115"],
  ["45 Hemenway St #3B", "45", "Hemenway St", "3B", null],
  ["Sunny 3BR in Fenway! 45 Hemenway St Unit 3 · $3,900/mo. Heat included.", "45", "Hemenway St", "3", null],
  ["10-12 Parker Hill Ave, Boston MA 02120", "10", "Parker Hill Ave", null, "02120"],
  ["326 E Broadway, South Boston", "326", "E Broadway", null, null],
  ["1234 Commonwealth Avenue Apt. 5, Allston 02134", "1234", "Commonwealth Avenue", "5", "02134"],
];

describe("parseAddress", () => {
  it.each(cases)("%s", (text, number, street, unit, zip5) => {
    const p = parseAddress(text);
    expect([p.number, p.street, p.unit, p.zip5]).toEqual([number, street, unit, zip5]);
    expect(p.complete).toBe(true);
  });

  it("does not mistake a rent price for an address", () => {
    expect(parseAddress("$3,900 per month, 3 bedrooms").number).toBeNull();
  });

  it("understands an address that is still being typed", () => {
    const p = parseAddress("45 hemen");
    expect([p.number, p.street, p.complete]).toEqual(["45", "hemen", false]);
  });

  it("keeps the unit while typing", () => {
    expect(parseAddress("12 beacon #4").unit).toBe("4");
  });
});
