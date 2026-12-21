import type { Entry } from "./Desk";

export function SessionList({
  entries,
  selected,
  onSelect,
}: {
  entries: Entry[];
  selected: number | null;
  onSelect: (id: number) => void;
}) {
  return (
    <nav aria-label="Enquiries" className="box-border basis-full bg-tint px-3 py-4 md:flex-none md:basis-[208px] md:py-6">
      <h2 className="m-0 mb-3 px-3 text-[15px] font-semibold">This session</h2>
      <ul className="m-0 flex list-none gap-1 overflow-x-auto p-0 md:flex-col">
        {entries.map((entry) => {
          const on = entry.id === selected;
          return (
            <li key={entry.id} className="flex-none">
              <button
                type="button"
                aria-current={on ? "true" : undefined}
                onClick={() => onSelect(entry.id)}
                className={`flex min-h-12 w-full cursor-pointer items-center justify-between gap-4 rounded-[4px] px-3 text-left ${
                  on ? "bg-ink font-semibold text-white" : "bg-transparent text-text hover:bg-soft"
                }`}
              >
                <span dir="auto" className="text-base">
                  {entry.name.trim() || "Client"}
                </span>
                <span className={`text-[13px] font-normal ${on ? "text-white" : "text-muted"}`}>
                  {statusOf(entry)}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      <p className="m-0 mt-5 hidden px-3 text-[13px] leading-normal text-muted md:block">
        Enquiries are not saved. They go when you close this tab.
      </p>
    </nav>
  );
}

function statusOf(entry: Entry): string {
  if (entry.error) return "Failed";
  if (!entry.result) return "Reading";
  const fitting = entry.result.shortlist.fitting;
  if (!fitting) return "No match";
  return `${fitting} home${fitting === 1 ? "" : "s"}`;
}
