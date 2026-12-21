/** Talks to the Python API, which the Next.js server proxies at /api. */

export type Need = {
  kind: string;
  strength: "firm" | "flexible";
  quote: string;
  number: number | null;
  period: string;
  text: string | null;
};

export type Check = {
  kind: string;
  result: "met" | "missed" | "confirm";
  strength: string;
  detail: string;
};

export type Comparison = {
  status: string;
  count: number;
  level: "project" | "place" | null;
  window_days: number | null;
  median_aed: number | null;
  p25_aed: number | null;
  p75_aed: number | null;
  earliest_start: string | null;
  latest_start: string | null;
  record_ids: string[];
  source: string;
};

export type RentCheck = {
  position: "below" | "within" | "above" | null;
  unavailable: "no_data" | "too_few" | "out_of_date" | null;
  comparison: Comparison | null;
};

export type Listing = {
  ref: string;
  title: string;
  place: string;
  project: string | null;
  bedrooms: number;
  home_type: "flat" | "villa";
  rent_aed: number;
  size_sqft: number | null;
  max_cheques: number | null;
};

export type Match = { listing: Listing; checks: Check[]; rent_check: RentCheck };

export type Usage = { purpose: string; seconds: number; cost_usd: number | null };

export type Result = {
  mode: "live" | "sample";
  reading: { language: "en" | "ar" | "mixed"; needs: Need[] };
  missing: string[];
  shortlist: {
    matches: Match[];
    fitting: number;
    considered: number;
    removed_by: Record<string, number>;
    not_understood: string[];
    not_applied: string[];
  };
  reply: string;
  usage: Usage[];
};

export type Sample = { id: string; label: string; name: string; text: string };
export type Status = { mode: "live" | "sample"; rent_data: boolean };

export class ApiError extends Error {
  constructor(
    readonly kind: string,
    message: string,
  ) {
    super(message);
  }
}

const OFFLINE =
  "The Leasing Desk server could not be reached. Check that it is running, then try again.";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError("offline", OFFLINE);
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    if (body && typeof body.message === "string") {
      throw new ApiError(String(body.error ?? "error"), body.message);
    }
    throw new ApiError(
      "server",
      `The Leasing Desk server answered with error ${response.status}. ` +
        "Check that it is running and look at its log, then try again.",
    );
  }
  return body as T;
}

export const getStatus = () => call<Status>("/api/status");
export const getSamples = () => call<Sample[]>("/api/samples");

/** Send text that has already been masked. */
export const findHomes = (maskedText: string) =>
  call<Result>("/api/enquiries", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ text: maskedText }),
  });
