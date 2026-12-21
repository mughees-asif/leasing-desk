import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, getStatus } from "./api";

afterEach(() => vi.unstubAllGlobals());

function answer(response: Response | Error) {
  vi.stubGlobal("fetch", vi.fn(() => (response instanceof Error ? Promise.reject(response) : Promise.resolve(response))));
}

async function failure(): Promise<ApiError> {
  try {
    await getStatus();
  } catch (error) {
    return error as ApiError;
  }
  throw new Error("expected a failure");
}

describe("call", () => {
  it("passes on the server's own message", async () => {
    answer(Response.json({ error: "bad_answer", message: "Try again." }, { status: 502 }));
    expect(await failure()).toMatchObject({ kind: "bad_answer", message: "Try again." });
  });

  it("says the server could not be reached when there is no answer at all", async () => {
    answer(new TypeError("Failed to fetch"));
    expect((await failure()).kind).toBe("offline");
  });

  it("gives the status code when the answer is an error page", async () => {
    answer(new Response("<html>Internal Server Error</html>", { status: 500 }));
    const error = await failure();
    expect(error.kind).toBe("server");
    expect(error.message).toBe(
      "The Leasing Desk server answered with error 500. Check that it is running and look at its log, then try again.",
    );
  });
});
