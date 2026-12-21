"use client";

import { useEffect, useRef, useState } from "react";
import type { Sample, Status } from "@/lib/api";
import { mask } from "@/lib/privacy";

const MAX_LENGTH = 4000;

export function StartForm({
  initial,
  error,
  samples,
  status,
  onChange,
  onSend,
}: {
  initial: { name: string; text: string };
  error: string | null;
  samples: Sample[];
  status: Status | null;
  onChange?: (draft: { name: string; text: string }) => void;
  onSend: (name: string, text: string) => void;
}) {
  const [name, setName] = useState(initial.name);
  const [text, setText] = useState(initial.text);
  const [empty, setEmpty] = useState(false);
  const alert = useRef<HTMLDivElement>(null);
  useEffect(() => alert.current?.focus(), []);

  return (
    <div className="box-border flex flex-1 flex-wrap justify-center gap-x-18 gap-y-10 px-4 py-8 md:px-7 md:py-11">
      <form
        className="flex min-w-0 max-w-[760px] flex-[2_1_480px] flex-col gap-3.5"
        onSubmit={(event) => {
          event.preventDefault();
          if (!text.trim()) return setEmpty(true);
          onSend(name, text);
        }}
      >
        <h1 className="m-0 text-[30px] leading-tight font-semibold">Paste an enquiry</h1>
        <label htmlFor="client-name" className="text-[15px] font-semibold">
          Client&apos;s name
        </label>
        <input
          id="client-name"
          value={name}
          autoComplete="off"
          onChange={(event) => {
            setName(event.target.value);
            onChange?.({ name: event.target.value, text });
          }}
          className="box-border h-12 w-full max-w-[260px] rounded-[4px] border border-field px-3.5 text-base"
        />
        <label htmlFor="message" className="mt-1.5 text-[15px] font-semibold">
          Their message, in English or Arabic
        </label>
        <textarea
          id="message"
          dir="auto"
          value={text}
          maxLength={MAX_LENGTH}
          aria-invalid={empty || undefined}
          aria-describedby={empty ? "message-empty" : undefined}
          onChange={(event) => {
            setText(event.target.value);
            setEmpty(false);
            onChange?.({ name, text: event.target.value });
          }}
          className="box-border h-44 w-full rounded-[4px] border border-field p-4 text-lg leading-relaxed"
        />
        {empty && (
          <p id="message-empty" className="m-0 text-[15px] text-warn">
            Paste the client&apos;s message first.
          </p>
        )}
        {error && (
          <div ref={alert} role="alert" tabIndex={-1} className="rounded-[4px] bg-alert px-4 py-3 text-[15px] leading-normal">
            {error}
          </div>
        )}
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <button type="submit" className="button-primary min-h-12 px-7 text-base">
            {error ? "Try again" : "Find homes"}
          </button>
        </div>
        <details className="text-sm">
          <summary className="link">See what Claude will be sent</summary>
          <pre dir="auto" className="mt-2 whitespace-pre-wrap rounded-[4px] bg-soft p-3 font-sans text-[15px]">
            {mask(text, name).text || "Nothing yet."}
          </pre>
        </details>
        <p className="m-0 max-w-[40em] text-sm leading-relaxed text-muted">
          The name above, phone numbers and emails are replaced before anything leaves your
          browser, and put back in the reply. Other names in the message are not.
        </p>
        {status?.mode === "sample" && (
          <p className="m-0 max-w-[40em] text-sm leading-relaxed text-muted">
            No API key is set on the server, so only the samples work.
          </p>
        )}
        {status && !status.rent_data && (
          <p className="m-0 max-w-[40em] text-sm leading-relaxed text-muted">
            Rent checks are off, because no rent data is loaded. The README says how to add it.
          </p>
        )}
      </form>
      {samples.length > 0 && (
        <section aria-labelledby="samples" className="min-w-0 max-w-[460px] flex-[1_1_340px]">
          <h2 id="samples" className="mt-1.5 mb-3.5 text-lg font-semibold">
            Or try a sample
          </h2>
          <ul className="m-0 list-none border-b border-line p-0">
            {samples.map((sample) => (
              <li key={sample.id} className="border-t border-line">
                <button
                  type="button"
                  onClick={() => onSend(sample.name, sample.text)}
                  className="flex min-h-13 w-full cursor-pointer items-center gap-4 bg-transparent px-1 py-2 text-left text-[15px] hover:bg-soft"
                >
                  <span dir="auto" className="w-16 flex-none font-semibold text-ink">
                    {sample.name}
                  </span>
                  <span>{sample.label}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
