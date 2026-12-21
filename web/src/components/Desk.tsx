"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError, findHomes, getSamples, getStatus, type Result, type Sample, type Status } from "@/lib/api";
import { mask, restore } from "@/lib/privacy";
import { Reading } from "./Reading";
import { ResultView } from "./ResultView";
import { SessionList } from "./SessionList";
import { StartForm } from "./StartForm";

export type Entry = {
  id: number;
  name: string;
  text: string;
  masked: string;
  found: Record<string, string>;
  result: Result | null;
  reply: string;
};

/** The whole screen. Enquiries live only in this tab's memory. */
export function Desk() {
  const [status, setStatus] = useState<Status | null>(null);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [draft, setDraft] = useState({ name: "", text: "" });
  const [error, setError] = useState<string | null>(null);
  const nextId = useRef(1);

  useEffect(() => {
    getStatus().then(setStatus, () => setStatus(null));
    getSamples().then(setSamples, () => setSamples([]));
  }, []);

  async function send(name: string, text: string) {
    const masked = mask(text, name);
    const id = nextId.current++;
    setDraft({ name, text });
    setError(null);
    setEntries((all) => [
      ...all,
      { id, name, text, masked: masked.text, found: masked.found, result: null, reply: "" },
    ]);
    setSelected(id);
    try {
      const result = await findHomes(masked.text);
      const reply = restore(result.reply, masked.found);
      setEntries((all) => all.map((e) => (e.id === id ? { ...e, result, reply } : e)));
      setDraft({ name: "", text: "" });
    } catch (failure) {
      // Back to the form, with the text still there.
      setEntries((all) => all.filter((e) => e.id !== id));
      setSelected((current) => (current === id ? null : current));
      setError(failure instanceof ApiError ? failure.message : "Something went wrong. Try again.");
    }
  }

  const current = entries.find((e) => e.id === selected);
  const sampleMode = (status?.mode ?? current?.result?.mode) === "sample";

  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex flex-wrap items-center gap-x-6 gap-y-3 border-b-2 border-ink bg-white px-4 py-3 md:px-7">
        <div className="text-xl font-bold text-ink">Leasing Desk</div>
        <p className="order-last m-0 basis-full rounded-[3px] bg-amber-bg px-2.5 py-1 text-[13px] md:order-none md:basis-auto">
          {sampleMode
            ? "Sample data: the brokerage, homes and clients are made up"
            : "Sample brokerage: the homes are made up"}
        </p>
        <button
          type="button"
          className="button-secondary ml-auto"
          onClick={() => {
            setSelected(null);
            setError(null);
          }}
        >
          New enquiry
        </button>
      </header>
      <main className="flex flex-1 flex-wrap items-stretch">
        {entries.length > 0 && (
          <SessionList entries={entries} selected={selected} onSelect={setSelected} />
        )}
        {!current && (
          <StartForm
            key={`${draft.name}\u0000${draft.text}\u0000${error}`}
            initial={draft}
            error={error}
            samples={samples}
            status={status}
            onSend={send}
          />
        )}
        {current && !current.result && <Reading entry={current} />}
        {current?.result && (
          <ResultView
            key={current.id}
            entry={current}
            result={current.result}
            onReplyChange={(reply) =>
              setEntries((all) => all.map((e) => (e.id === current.id ? { ...e, reply } : e)))
            }
          />
        )}
      </main>
    </div>
  );
}
