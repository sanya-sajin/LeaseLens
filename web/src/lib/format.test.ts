import { expect, it } from "vitest";
import { peersLabel, plural } from "./format";

it("names a building's peer group in plain words", () => {
  expect(peersLabel("Three-family home")).toBe("three-family homes");
  expect(peersLabel("Condo building")).toBe("condo buildings");
  expect(peersLabel("Apartment building (7+ units)")).toBe("apartment buildings (7+ units)");
  expect(peersLabel("Subsidized housing")).toBe("subsidized housing");
  expect(peersLabel("Mixed residential/commercial")).toBe("mixed residential/commercial");
});

it("pluralizes", () => {
  expect(plural(1, "record")).toBe("1 record");
  expect(plural(1200, "record")).toBe("1,200 records");
});
