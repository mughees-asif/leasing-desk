import { describe, expect, it } from "vitest";
import type { Check, Need } from "./api";
import { headline, markMessage, meaning, rentBar, summarise } from "./reading";

const need = (kind: string, quote: string, extra: Partial<Need> = {}): Need => ({
  kind,
  quote,
  strength: "firm",
  number: null,
  period: "none",
  text: null,
  ...extra,
});

describe("meaning", () => {
  it.each([
    [need("bedrooms", "q", { number: 2 }), "2 bedrooms"],
    [need("bedrooms", "q", { number: 1 }), "1 bedroom"],
    [need("bedrooms", "q", { number: 0 }), "studio"],
    [need("budget", "q", { number: 130000, period: "year" }), "max AED 130,000 a year"],
    [need("place", "q", { text: "Dubai Marina" }), "Dubai Marina"],
    [need("cheques", "q", { number: 1 }), "1 cheque"],
    [need("cheques", "q", { number: 4 }), "4 cheques"],
    [need("pets", "q", { text: "yes" }), "pets allowed"],
    [need("furnished", "q", { text: "no" }), "unfurnished"],
    [need("metro", "q"), "10 min walk or less"],
    [need("move_in", "q", { text: "2027-02-01" }), "by 1 Feb 2027"],
    [need("home_type", "q", { text: "villa" }), "villa"],
    [need("furnished", "q", { text: "yes", strength: "flexible" }), "furnished, if possible"],
  ])("%o means %s", (given, expected) => {
    expect(meaning(given)).toBe(expected);
  });
});

describe("markMessage", () => {
  const text = "Hi, Sara here. 2 bed near metro in JLT or Marina, 130k";

  it("marks each quote where it appears, in order, with following commas kept", () => {
    const parts = markMessage(text, [
      need("place", "Marina", { text: "Dubai Marina" }),
      need("bedrooms", "2 bed", { number: 2 }),
      need("budget", "130k", { number: 130000, period: "year" }),
    ], []);
    expect(parts.segments.map((s) => (s.mark ? `[${s.text}|${s.trail}]` : s.text)).join("")).toBe(
      "Hi, Sara here. [2 bed|] near metro in JLT or [Marina|,] [130k|]",
    );
    expect(parts.unplaced).toEqual([]);
  });

  it("finds quotes that differ in case and spacing", () => {
    const parts = markMessage("Need a 2  Bed flat", [need("bedrooms", "2 bed", { number: 2 })], []);
    expect(parts.segments.find((s) => s.mark)?.text).toBe("2  Bed");
  });

  it("marks words it could not use, and lists quotes it cannot find", () => {
    const parts = markMessage("near Marinaa please", [
      need("place", "Marinaa", { text: "Marinaa" }),
      need("bedrooms", "two beds", { number: 2 }),
    ], ["Marinaa"]);
    const mark = parts.segments.find((s) => s.mark)?.mark;
    expect(mark).toEqual({ meaning: "could not use this", tone: "unclear" });
    expect(parts.unplaced).toEqual(["2 bedrooms (two beds)"]);
  });

  it("gives one place two meanings when two needs share a quote", () => {
    const parts = markMessage("a studio please", [
      need("bedrooms", "studio", { number: 0 }),
      need("home_type", "studio", { text: "flat" }),
    ], []);
    expect(parts.segments.filter((s) => s.mark)).toHaveLength(1);
    expect(parts.segments.find((s) => s.mark)?.mark?.meaning).toBe("studio; flat");
  });
});

describe("rentBar", () => {
  it("places the range and the price on one scale", () => {
    const bar = rentBar(118_000, 95_000, 120_000);
    expect(bar.marker).toBeGreaterThan(bar.start);
    expect(bar.marker).toBeLessThan(bar.start + bar.width);
    expect(bar.start).toBeGreaterThanOrEqual(0);
    expect(bar.start + bar.width).toBeLessThanOrEqual(100);
  });

  it("keeps a price far outside the range on the scale", () => {
    for (const rent of [10_000, 900_000]) {
      const bar = rentBar(rent, 95_000, 120_000);
      expect(bar.marker).toBeGreaterThanOrEqual(0);
      expect(bar.marker).toBeLessThanOrEqual(100);
    }
  });
});

describe("summarise", () => {
  const check = (kind: string, result: Check["result"], detail = ""): Check => ({
    kind,
    result,
    strength: "firm",
    detail,
  });

  it("says every need is met", () => {
    expect(summarise([check("bedrooms", "met")]).headline).toBe("Meets every need");
  });

  it("counts, and lists what to confirm and what differs", () => {
    const summary = summarise([
      check("bedrooms", "met"),
      check("pets", "confirm"),
      check("furnished", "missed", "Unfurnished; asked for furnished"),
    ]);
    expect(summary).toEqual({
      headline: "Meets 1 of 3 needs",
      confirm: ["pets"],
      differs: ["Unfurnished; asked for furnished"],
    });
  });

  it("handles a client with no needs", () => {
    expect(summarise([]).headline).toBe("No needs to check");
  });
});

describe("headline", () => {
  it.each([
    [3, 40, 3, [], "3 of 40 homes fit"],
    [1, 40, 1, [], "1 of 40 homes fits"],
    [12, 40, 5, [], "12 of 40 homes fit. These are the best 5"],
    [0, 40, 0, [], "None of the 40 homes fit"],
    [12, 40, 5, ["place"], "12 of 40 homes fit, without the area"],
    [3, 40, 3, ["budget", "place"], "3 of 40 homes fit, without the budget or the area"],
  ])("%i fit of %i, %i shown, not applied %o", (fitting, considered, shown, notApplied, expected) => {
    expect(headline(fitting, considered, shown, notApplied)).toBe(expected);
  });
});
