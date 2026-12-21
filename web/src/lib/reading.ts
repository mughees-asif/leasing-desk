/** Turn the API's answer into what the screen shows. */

import type { Check, Need } from "./api";

export type Tone = "firm" | "flexible" | "unclear";
export type Mark = { meaning: string; tone: Tone };
export type Segment = { text: string; trail: string; mark: Mark | null };

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const TO_CONFIRM: Record<string, string> = {
  pets: "pets",
  furnished: "furnishing",
  cheques: "cheques",
  metro: "metro distance",
  move_in: "move-in date",
};

export const aed = (amount: number) => amount.toLocaleString("en-US");

/** What a need was understood to mean, in a few words. */
export function meaning(need: Need): string {
  const n = need.number ?? 0;
  const plural = (word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const words: Record<string, () => string> = {
    bedrooms: () => (n === 0 ? "studio" : plural("bedroom")),
    budget: () => `max AED ${aed(n)} a year`,
    cheques: () => plural("cheque"),
    pets: () => (need.text === "yes" ? "pets allowed" : "no pets"),
    furnished: () => (need.text === "yes" ? "furnished" : "unfurnished"),
    metro: () => "10 min walk or less",
    move_in: () => `by ${day(need.text ?? "")}`,
  };
  const said = words[need.kind]?.() ?? need.text ?? need.kind;
  return need.strength === "flexible" ? `${said}, if possible` : said;
}

export function day(iso: string): string {
  const [year, month, date] = iso.split("-").map(Number);
  return `${date} ${MONTHS[month - 1]} ${year}`;
}

/** Split the message into plain text and the phrases each need came from. */
export function markMessage(
  text: string,
  needs: Need[],
  unclear: string[],
): { segments: Segment[]; unplaced: string[] } {
  type Found = { start: number; end: number; mark: Mark };
  const found: Found[] = [];
  const unplaced: string[] = [];
  const items = needs.map((need) =>
    unclear.includes(need.quote)
      ? { quote: need.quote, mark: { meaning: "could not use this", tone: "unclear" as Tone } }
      : { quote: need.quote, mark: { meaning: meaning(need), tone: need.strength as Tone } },
  );
  for (const quote of unclear) {
    if (!items.some((item) => item.quote === quote)) {
      items.push({ quote, mark: { meaning: "could not use this", tone: "unclear" } });
    }
  }

  // Longer phrases first, so a short one cannot take part of a longer one.
  for (const item of [...items].sort((a, b) => b.quote.length - a.quote.length)) {
    const words = item.quote.trim().split(/\s+/).map(escape).join("\\s+");
    if (!words) continue;
    const same = found.find((f) => sameText(text.slice(f.start, f.end), item.quote));
    const pattern = new RegExp(words, "giu");
    let placed = false;
    for (const match of text.matchAll(pattern)) {
      const start = match.index;
      const end = start + match[0].length;
      if (found.every((f) => end <= f.start || start >= f.end)) {
        found.push({ start, end, mark: item.mark });
        placed = true;
        break;
      }
    }
    if (!placed && same) {
      same.mark = { ...same.mark, meaning: `${same.mark.meaning}; ${item.mark.meaning}` };
    } else if (!placed) {
      unplaced.push(`${item.mark.meaning} (${item.quote})`);
    }
  }

  found.sort((a, b) => a.start - b.start);
  const segments: Segment[] = [];
  let at = 0;
  for (const f of found) {
    if (f.start > at) segments.push({ text: text.slice(at, f.start), trail: "", mark: null });
    // A comma straight after the phrase stays with it, so lines do not start with one.
    const trail = /^[,،]/.test(text.slice(f.end)) ? text[f.end] : "";
    segments.push({ text: text.slice(f.start, f.end), trail, mark: f.mark });
    at = f.end + trail.length;
  }
  if (at < text.length) segments.push({ text: text.slice(at), trail: "", mark: null });
  return { segments, unplaced };
}

/** Positions, as percentages of the bar, for the usual range and the price. */
export function rentBar(rent: number, p25: number, p75: number) {
  const low = Math.min(p25, rent);
  const high = Math.max(p75, rent);
  const pad = (high - low) * 0.2 || p25 * 0.1;
  const from = low - pad;
  const span = high + pad - from;
  const at = (amount: number) => ((amount - from) / span) * 100;
  return { start: at(p25), width: at(p75) - at(p25), marker: at(rent) };
}

export function summarise(checks: Check[]) {
  const met = checks.filter((check) => check.result === "met").length;
  let headline = `Meets ${met} of ${checks.length} needs`;
  if (!checks.length) headline = "No needs to check";
  else if (met === checks.length) headline = "Meets every need";
  return {
    headline,
    confirm: checks.filter((c) => c.result === "confirm").map((c) => TO_CONFIRM[c.kind] ?? c.kind),
    differs: checks.filter((c) => c.result === "missed").map((c) => c.detail),
  };
}

function sameText(a: string, b: string): boolean {
  const tidy = (s: string) => s.toLowerCase().replace(/\s+/g, " ").trim();
  return tidy(a) === tidy(b);
}

function escape(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

const UNUSED: Record<string, string> = { bedrooms: "bedrooms", budget: "budget", place: "area", move_in: "move-in date" };

/** How many homes fit, and which of the client's needs could not be used to choose them. */
export function headline(fitting: number, considered: number, shown: number, notApplied: string[]): string {
  if (!fitting) return `None of the ${considered} homes fit`;
  const fit = `${fitting} of ${considered} homes ${fitting === 1 ? "fits" : "fit"}`;
  if (notApplied.length) {
    const unused = notApplied.map((kind) => `the ${UNUSED[kind] ?? kind.replace("_", " ")}`);
    return `${fit}, without ${unused.join(" or ")}`;
  }
  return fitting > shown ? `${fit}. These are the best ${shown}` : fit;
}
