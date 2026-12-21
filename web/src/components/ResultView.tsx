"use client";

import { useEffect, useRef, useState } from "react";
import type { Match, Result } from "@/lib/api";
import { restore } from "@/lib/privacy";
import { aed, day, headline, markMessage, rentBar, summarise, type Segment } from "@/lib/reading";
import type { Entry } from "./Desk";

const MISSING: Record<string, string> = {
  bedrooms: "bedrooms",
  budget: "budget",
  place: "area",
  move_in: "move-in date",
};
const KINDS: Record<string, string> = {
  bedrooms: "Bedrooms",
  budget: "Budget",
  place: "Area",
  home_type: "Type of home",
  cheques: "Cheques",
  pets: "Pets",
  furnished: "Furnishing",
  metro: "Near the metro",
  move_in: "Move-in date",
};

export function ResultView({
  entry,
  result,
  onReplyChange,
}: {
  entry: Entry;
  result: Result;
  onReplyChange: (reply: string) => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);

  const who = entry.name.trim() || "the client";
  const back = (text: string) => restore(text, entry.found);
  const needs = result.reading.needs.map((need) => ({ ...need, quote: back(need.quote) }));
  const unclear = result.shortlist.not_understood.map(back);
  const { segments, unplaced } = markMessage(entry.text, needs, unclear);
  const { matches, fitting, considered, removed_by } = result.shortlist;
  const missing = result.missing.map((kind) => MISSING[kind] ?? kind);
  const notApplied = (result.shortlist.not_applied ?? []).map((kind) => MISSING[kind] ?? KINDS[kind] ?? kind);
  const source = matches.find((m) => m.rent_check.comparison)?.rent_check.comparison?.source;

  return (
    <>
      <div className="box-border flex min-w-0 flex-[999_1_560px] flex-col gap-6 px-4 py-7 md:px-9">
        <section aria-labelledby="asked" className="flex flex-col gap-4">
          <h1 id="asked" ref={heading} tabIndex={-1} className="m-0 text-lg font-semibold">
            What {who} asked for
          </h1>
          <p dir="auto" className="m-0 max-w-[33em] text-[22px] leading-normal md:text-[30px]">
            {segments.map((segment, i) => (
              <Phrase key={i} segment={segment} />
            ))}
          </p>
          {unplaced.length > 0 && (
            <p className="m-0 text-sm text-muted">Also understood: {unplaced.join("; ")}</p>
          )}
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2.5 text-sm">
            {notApplied.length > 0 && (
              <span className="chip">Could not use: {notApplied.join(", ")}. The reply asks.</span>
            )}
            {missing.length > 0 && <span className="chip">Not mentioned: {missing.join(", ")}</span>}
            <details>
              <summary className="link">See what Claude was sent</summary>
              <pre dir="auto" className="mt-2 max-w-[60ch] whitespace-pre-wrap rounded-[4px] bg-soft p-3 font-sans text-[15px]">
                {entry.masked}
              </pre>
            </details>
            <span className="text-muted">{usageLine(result)}</span>
          </div>
        </section>

        <section aria-labelledby="homes" className="flex flex-col gap-3.5">
          <h2 id="homes" className="m-0 text-[22px] font-semibold">
            {headline(fitting, considered, matches.length, result.shortlist.not_applied ?? [])}
          </h2>
          {considered > fitting && (
            <details open={fitting === 0}>
              <summary className="link">
                {fitting === 0
                  ? "What ruled the homes out"
                  : `Why the other ${considered - fitting} were left out`}
              </summary>
              <RuledOut removedBy={removed_by} considered={considered} needs={needs} />
            </details>
          )}
          {matches.length > 0 && (
            <ol className="m-0 list-none border-b border-line p-0">
              {matches.map((match) => (
                <Home key={match.listing.ref} match={match} />
              ))}
            </ol>
          )}
          {source && <SourceLine source={source} />}
        </section>
      </div>
      <ReplyPanel who={who} reply={entry.reply} onChange={onReplyChange} />
    </>
  );
}

function Phrase({ segment }: { segment: Segment }) {
  const { mark } = segment;
  if (!mark) return <>{segment.text}</>;
  const colour = mark.tone === "unclear" ? "decoration-amber" : "decoration-ink";
  const style = { firm: "decoration-solid", flexible: "decoration-dashed", unclear: "decoration-dotted" }[mark.tone];
  return (
    <span className="inline-flex max-w-full flex-col items-start align-top">
      <span className="[overflow-wrap:anywhere]">
        <span className={`underline decoration-[3px] underline-offset-[7px] [text-decoration-skip-ink:none] ${colour} ${style}`}>
          {segment.text}
        </span>
        {segment.trail}
      </span>
      {/* As wide as the phrase, so that a long label wraps instead of pushing the next word away. */}
      <span dir="ltr" lang="en" className={`mt-2 w-0 min-w-full text-[13px] leading-snug ${mark.tone === "unclear" ? "text-amber" : "text-ink"}`}>
        {mark.meaning}
      </span>
    </span>
  );
}

function Home({ match }: { match: Match }) {
  const { listing, checks, rent_check: rentCheck } = match;
  const summary = summarise(checks);
  const cheques = listing.max_cheques;
  const facts = [
    cheques && (cheques === 1 ? "1 cheque" : `up to ${cheques} cheques`),
    listing.size_sqft && `${aed(listing.size_sqft)} sq ft`,
  ].filter(Boolean);
  return (
    <li className="flex flex-wrap gap-x-7 gap-y-3.5 border-t border-line py-[18px]">
      <div className="flex flex-[1_1_250px] flex-col gap-1">
        <h3 className="m-0 text-[17px] leading-snug font-semibold">{listing.title}</h3>
        <div className="text-sm text-muted">{[listing.project, listing.place].filter(Boolean).join(", ")}</div>
        <div className="text-[15px] leading-normal">
          <strong>AED {aed(listing.rent_aed)}</strong> a year{facts.length > 0 && `, ${facts.join(", ")}`}
        </div>
        <div className="text-[13px] text-muted">Ref {listing.ref}</div>
      </div>
      <div className="flex-[1_1_200px]">
        <RentBar rent={listing.rent_aed} check={rentCheck} />
      </div>
      <div className="flex flex-[1_1_160px] flex-col gap-2 text-sm">
        <div className="flex items-center gap-2">
          <svg aria-hidden="true" width="14" height="14" viewBox="0 0 14 14" className="flex-none text-ink">
            <path d="M2 7.5 5.5 11 12 3" fill="none" stroke="currentColor" strokeWidth="2.4" />
          </svg>
          {summary.headline}
        </div>
        {summary.confirm.length > 0 && <span className="chip">Confirm: {summary.confirm.join(", ")}</span>}
        {summary.differs.map((text) => (
          <span key={text} className="text-warn">
            {text}
          </span>
        ))}
        {checks.length > 0 && (
          <details>
            <summary className="link">Every check</summary>
            <ul className="m-0 mt-1 flex list-none flex-col gap-1 p-0 text-[13px] text-muted">
              {checks.map((check) => (
                <li key={check.kind}>
                  {check.result === "met" ? "Met" : check.result === "missed" ? "Not met" : "To confirm"}:{" "}
                  {check.detail}
                </li>
              ))}
            </ul>
          </details>
        )}
      </div>
    </li>
  );
}

const UNAVAILABLE = {
  no_data: "No rent check: rent data is not loaded",
  too_few: "No rent check: too few similar contracts nearby",
  out_of_date: "No rent check: the rent data is out of date",
};

function RentBar({ rent, check }: { rent: number; check: Match["rent_check"] }) {
  const c = check.comparison;
  if (!check.position || !c || c.p25_aed === null || c.p75_aed === null) {
    return <p className="m-0 text-sm text-muted">{UNAVAILABLE[check.unavailable ?? "no_data"]}</p>;
  }
  const bar = rentBar(rent, c.p25_aed, c.p75_aed);
  const within = check.position === "within";
  const k = (amount: number) => `${Math.round(amount / 1000)}k`;
  const where = c.level === "project" ? "in the same project" : "nearby";
  return (
    <div className="flex flex-col gap-1.5">
      <div className={`text-sm font-semibold ${within ? "text-ink" : "text-amber"}`}>
        {check.position[0].toUpperCase() + check.position.slice(1)} the usual range
      </div>
      <div
        role="img"
        aria-label={`Rent AED ${aed(rent)}. Usual range AED ${aed(c.p25_aed)} to ${aed(c.p75_aed)}.`}
        className="relative h-[34px]"
      >
        <div className="absolute inset-x-0 top-[9px] h-0.5 bg-line" />
        <div className="absolute top-1 h-3 bg-range" style={{ left: `${bar.start}%`, width: `${bar.width}%` }} />
        <div
          className={`absolute top-0 h-5 w-1 ${within ? "bg-ink" : "bg-amber"}`}
          style={{ left: `calc(${bar.marker}% - 2px)` }}
        />
        <div
          className="absolute top-[19px] flex justify-between gap-2 text-xs text-muted"
          style={{ left: `${bar.start}%`, width: `${bar.width}%` }}
        >
          <span>{k(c.p25_aed)}</span>
          <span>{k(c.p75_aed)}</span>
        </div>
      </div>
      <div className="text-[13px] leading-snug text-muted">
        {aed(c.count)} similar contracts {where}
        {c.earliest_start && c.latest_start
          ? `, started between ${day(c.earliest_start)} and ${day(c.latest_start)}`
          : `, last ${c.window_days} days`}
      </div>
      {c.record_ids.length > 0 && (
        <details className="text-[13px] text-muted">
          <summary className="link">Contract numbers</summary>
          <p className="m-0 mt-1 break-words">{c.record_ids.join(", ")}</p>
        </details>
      )}
    </div>
  );
}

function RuledOut({
  removedBy,
  considered,
  needs,
}: {
  removedBy: Record<string, number>;
  considered: number;
  needs: { kind: string; quote: string }[];
}) {
  const rows = Object.entries(removedBy).sort((a, b) => b[1] - a[1]);
  return (
    <div className="mt-2 max-w-[720px]">
      <p className="m-0 mb-2 text-sm text-muted">
        How many homes each need ruled out. One home can be ruled out by several needs.
      </p>
      <ul className="m-0 list-none border-y border-line p-0 py-2">
        {rows.map(([kind, count]) => {
          const said = needs.filter((n) => n.kind === kind).map((n) => n.quote);
          return (
            <li key={kind} className="grid min-h-10 grid-cols-[minmax(0,190px)_minmax(0,1fr)_84px] items-center gap-4 text-[15px]">
              <span dir="auto">{said.length ? said.join(" or ") : KINDS[kind] ?? kind}</span>
              <span aria-hidden="true" className="h-3 bg-soft">
                <span className="block h-3 bg-range" style={{ width: `${(count / considered) * 100}%` }} />
              </span>
              <span className="text-right">
                {count} home{count === 1 ? "" : "s"}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function SourceLine({ source }: { source: string }) {
  const url = source.match(/https?:\/\/\S+$/)?.[0];
  const words = url ? source.slice(0, -url.length).replace(/,\s*$/, "") : source;
  return (
    <p className="m-0 text-[12.5px] leading-relaxed text-muted">
      Usual range: the middle half of similar registered contracts. {words}
      {url && (
        <>
          , <a href={url}>data.dubai</a>
        </>
      )}
      . Not endorsed by the department.
    </p>
  );
}

function ReplyPanel({ who, reply, onChange }: { who: string; reply: string; onChange: (r: string) => void }) {
  const [copied, setCopied] = useState<"yes" | "failed" | null>(null);
  async function copy() {
    try {
      await navigator.clipboard.writeText(reply);
      setCopied("yes");
    } catch {
      setCopied("failed");
    }
  }
  return (
    <section
      aria-labelledby="reply"
      className="box-border flex flex-[1_1_350px] flex-col gap-3.5 border-line bg-soft px-4 py-6 md:max-w-[420px] md:border-l md:px-6"
    >
      <h2 id="reply" className="m-0 text-lg font-semibold">
        Reply to {who}
      </h2>
      <label htmlFor="draft" className="text-sm text-muted">
        Edit anything before you copy it.
      </label>
      <textarea
        id="draft"
        dir="auto"
        value={reply}
        rows={18}
        onChange={(event) => {
          onChange(event.target.value);
          setCopied(null);
        }}
        className="box-border w-full resize-y rounded-[4px] border border-field bg-white p-4 text-[15px] leading-relaxed"
      />
      <button type="button" onClick={copy} className="button-primary min-h-[50px] w-full text-base">
        {copied === "yes" ? "Copied" : "Approve and copy"}
      </button>
      <p role="status" className="m-0 min-h-5 text-sm">
        {copied === "yes" && "Copied. Paste it into WhatsApp."}
        {copied === "failed" && "Could not copy. Select the text above and copy it yourself."}
      </p>
      <p className="m-0 text-[13px] leading-normal text-muted">
        Nothing is sent from here. You paste the reply yourself.
      </p>
    </section>
  );
}

function usageLine(result: Result): string {
  if (result.mode === "sample") return "Saved sample answer, so Claude was not called";
  const seconds = result.usage.reduce((sum, u) => sum + u.seconds, 0);
  const costs = result.usage.map((u) => u.cost_usd);
  const cost = costs.reduce<number>((sum, c) => sum + (c ?? 0), 0);
  const price = costs.includes(null)
    ? "cost unknown"
    : cost < 0.01
      ? "less than 1 US cent"
      : `about US$${cost.toFixed(2)}`;
  return `Read and drafted in ${seconds.toFixed(1)} seconds, ${price}`;
}
