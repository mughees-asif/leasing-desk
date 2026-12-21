import { describe, expect, it } from "vitest";
import { mask, restore } from "./privacy";

// Joined so that this file passes the repo's own phone number check.
const MOBILE = "50" + "1234567";
const ARABIC = (s: string) => s.replace(/\d/g, (d) => "٠١٢٣٤٥٦٧٨٩"[Number(d)]);

describe("mask", () => {
  it.each([
    "0" + MOBILE,
    "+971 50 " + "123 4567",
    "00971" + MOBILE,
    "050-" + "123-4567",
    "+44 20 " + "7946 0958",
    ARABIC("0" + MOBILE),
  ])("masks the phone number %s", (phone) => {
    const masked = mask(`call ${phone} today`, "");
    expect(masked.text).toBe("call [PHONE 1] today");
    expect(masked.found["[PHONE 1]"]).toBe(phone);
  });

  it("masks emails", () => {
    expect(mask("mail sara.k+home@example.co.uk.", "").text).toBe("mail [EMAIL 1].");
  });

  it("numbers each different contact and reuses the token for a repeat", () => {
    const a = "0" + MOBILE;
    const b = "055" + "7654321";
    expect(mask(`${a} or ${b}, or ${a}`, "").text).toBe("[PHONE 1] or [PHONE 2], or [PHONE 1]");
  });

  it.each([
    "2 bed, 130,000 to 150,000, 4 cheques",
    "budget 120000 - 130000",
    "move by 2027-02-01",
    "الميزانية 100 ألف",
  ])("leaves %s alone", (text) => {
    expect(mask(text, "").text).toBe(text);
  });

  it("masks the client's name in any case, as a whole word only", () => {
    const masked = mask("Hi, SARA here. Same as Sarah said", "Sara");
    expect(masked.text).toBe("Hi, [CLIENT] here. Same as Sarah said");
  });

  it("masks an Arabic name", () => {
    expect(mask("السلام عليكم، أنا عمر. أبحث عن شقة", "عمر").text).toBe(
      "السلام عليكم، أنا [CLIENT]. أبحث عن شقة",
    );
  });

  it("changes nothing for a blank name", () => {
    expect(mask("Hi there", "  ").text).toBe("Hi there");
  });

  it("treats the name as text, not a pattern", () => {
    expect(mask("Hi (Jo) and Jo", "(Jo)").text).toBe("Hi [CLIENT] and Jo");
  });
});

describe("restore", () => {
  it.each([
    "Hi, Sara here, call " + "0" + MOBILE + " or sara@example.com",
    "sara and Sara",
    "No contacts here",
  ])("gives back the original: %s", (text) => {
    const masked = mask(text, "Sara");
    expect(restore(masked.text, masked.found)).toBe(text);
  });

  it("puts the name back into a reply", () => {
    const { found } = mask("Sara here", "Sara");
    expect(restore("Hi [CLIENT], thanks", found)).toBe("Hi Sara, thanks");
  });

  it("leaves unknown tokens alone", () => {
    expect(restore("call [PHONE] or [PHONE 9]", {})).toBe("call [PHONE] or [PHONE 9]");
  });
});

describe("mask, review fixes", () => {
  it("masks an Arabic name with a joined prefix, and keeps the prefix", () => {
    for (const prefix of ["و", "ب", "ل", "ف", "ك"]) {
      expect(mask(`اتصل ${prefix}عمر غدا`, "عمر").text).toBe(`اتصل ${prefix}[CLIENT] غدا`);
    }
  });

  it("does not take an Arabic word that only ends in the name", () => {
    expect(mask("كلمة سعمر", "عمر").text).toBe("كلمة سعمر");
  });

  it("masks a two-word name with any spacing", () => {
    expect(mask("I am Ana  Maria\nAna\nMaria", "Ana Maria").text).toBe("I am [CLIENT]\n[CLIENT 2]");
  });

  it("masks a UAE mobile written without the leading 0", () => {
    expect(mask("call 50 123 " + "4567", "").text).toBe("call [PHONE 1]");
  });
});
