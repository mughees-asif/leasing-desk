/**
 * Replace contact details and the client's name with tokens before text leaves the browser,
 * and put them back in what comes back. The server never sees the originals.
 */

export type Masked = { text: string; found: Record<string, string> };

const ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹";
const EMAIL = /[\w.+-]+@[\w-]+(?:\.[\w-]+)+/g;
const GAP = "[\\s().\\-\\u2010-\\u2015]{0,3}";
const PHONE = new RegExp(
  "(?<![\\d.,])(?:" +
    `(?:\\+|00)\\d(?:${GAP}\\d){7,13}` + // international
    `|971${GAP}\\d(?:${GAP}\\d){7,8}` +
    `|0?5[024568](?:${GAP}\\d){7}` + // UAE mobile, with or without the 0
    `|0[234679](?:${GAP}\\d){7}` + // UAE landline
    ")(?!\\d)",
  "g",
);
const TOKEN = /\[(?:CLIENT|PHONE|EMAIL)(?: \d+)?\]/g;

export function mask(text: string, clientName: string): Masked {
  const found: Record<string, string> = {};
  const tokens = new Map<string, string>();
  const counts: Record<string, number> = {};

  function tokenFor(kind: string, original: string): string {
    const known = tokens.get(original);
    if (known) return known;
    counts[kind] = (counts[kind] ?? 0) + 1;
    // The first name keeps a plain [CLIENT], which the reply is written to greet.
    const token =
      kind === "CLIENT" && counts[kind] === 1 ? "[CLIENT]" : `[${kind} ${counts[kind]}]`;
    tokens.set(original, token);
    found[token] = original;
    return token;
  }

  let masked = text.replace(EMAIL, (email) => tokenFor("EMAIL", email));
  masked = replaceOver(masked, PHONE, westernDigits, (phone) => tokenFor("PHONE", phone));
  const name = clientName.trim();
  if (name) {
    // Any spacing between the parts of the name, and an Arabic prefix joined to the front
    // (and, by, for, so, like), which stays outside the token.
    const parts = name.split(/\s+/).map(escape).join("\\s+");
    const whole = new RegExp(
      `(?<![\\p{L}\\p{N}_])([\u0648\u0628\u0644\u0641\u0643]?)(${parts})(?![\\p{L}\\p{N}_])`,
      "giu",
    );
    masked = masked.replace(whole, (_, prefix: string, spelling: string) =>
      prefix + tokenFor("CLIENT", spelling),
    );
  }
  return { text: masked, found };
}

export function restore(text: string, found: Record<string, string>): string {
  return text.replace(TOKEN, (token) => found[token] ?? token);
}

/** Find matches in a converted copy of the text, and replace them in the original. */
function replaceOver(
  text: string,
  pattern: RegExp,
  convert: (text: string) => string,
  replace: (original: string) => string,
): string {
  let out = "";
  let end = 0;
  for (const match of convert(text).matchAll(pattern)) {
    const start = match.index;
    const original = text.slice(start, start + match[0].length);
    out += text.slice(end, start) + replace(original);
    end = start + match[0].length;
  }
  return out + text.slice(end);
}

// Each Arabic digit is one character, like the digit it becomes, so positions stay the same.
function westernDigits(text: string): string {
  return text.replace(/[٠-٩۰-۹]/g, (digit) => String(ARABIC_DIGITS.indexOf(digit) % 10));
}

function escape(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
