"use client";

import { useEffect, useRef } from "react";
import type { Entry } from "./Desk";

const Tick = () => (
  <svg aria-hidden="true" width="14" height="14" viewBox="0 0 14 14" className="flex-none">
    <path d="M2 7.5 5.5 11 12 3" fill="none" stroke="currentColor" strokeWidth="2.4" />
  </svg>
);

export function Reading({ entry }: { entry: Entry }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  return (
    <div className="box-border flex min-w-0 flex-[999_1_560px] flex-col gap-6 px-4 py-7 md:px-9">
      <h1 ref={heading} tabIndex={-1} className="m-0 text-lg font-semibold">What {entry.name.trim() || "the client"} asked for</h1>
      <p dir="auto" className="m-0 max-w-[33em] text-[22px] leading-normal md:text-[30px]">
        {entry.text}
      </p>
      <ol aria-live="polite" className="m-0 flex list-none flex-col gap-2 p-0 text-base">
        <li className="flex items-center gap-3 text-ink">
          <Tick />
          <span className="text-text">Name and contact details replaced</span>
        </li>
        <li className="flex items-center gap-3 font-semibold">
          <span aria-hidden="true" className="mx-0.5 size-2.5 flex-none animate-pulse rounded-full bg-ink motion-reduce:animate-none" />
          Reading the message, checking every home and drafting a reply
        </li>
      </ol>
    </div>
  );
}
