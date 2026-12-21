"""The HTTP API behind the broker's screen. Nothing sent to it is stored or logged."""

from collections.abc import Callable
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StrictStr

from .claude import Claude, ClaudeError, Usage
from .enquiry import missing, read_enquiry
from .listings import Listing
from .matching import Match, build_shortlist
from .privacy import mask_contacts
from .rents.check import check_rent
from .reply import draft_reply, plain_reply, size_sqft

MAX_LENGTH = 4_000
RECORDS_SHOWN = 20

ERRORS = {
    "unavailable": (503, "Claude could not be reached. Your text is still here, so try again."),
    "refused": (502, "Claude did not answer this message. Check the text and try again."),
    "cut_off": (502, "The answer was cut short. Try again, or shorten the message."),
    "bad_answer": (502, "Claude's answer was not in the expected form. Try again."),
    "not_a_sample": (422, "Without an API key, only the sample enquiries work."),
}


class EnquiryIn(BaseModel):
    text: StrictStr


def dubai_today() -> date:
    return datetime.now(ZoneInfo("Asia/Dubai")).date()


def create_app(
    *,
    claude: Claude,
    listings: list[Listing],
    rent_store: Path | None,
    samples: list[dict],
    mode: Literal["live", "sample"],
    today: Callable[[], date] = dubai_today,
) -> FastAPI:
    app = FastAPI(title="Leasing Desk", docs_url=None, redoc_url=None, openapi_url=None)

    @app.exception_handler(ClaudeError)
    def claude_failed(_: Request, error: ClaudeError) -> JSONResponse:
        status, message = ERRORS[error.kind]
        return _error(status, error.kind, message)

    @app.exception_handler(RequestValidationError)
    def bad_request(_: Request, __: RequestValidationError) -> JSONResponse:
        return _error(422, "bad_request", "Send the enquiry as text.")

    @app.get("/api/status")
    def status() -> dict:
        return {"mode": mode, "rent_data": rent_store is not None and rent_store.exists()}

    @app.get("/api/samples")
    def list_samples() -> list[dict]:
        return [{key: sample[key] for key in ("id", "label", "name", "text")} for sample in samples]

    @app.post("/api/enquiries")
    def answer_enquiry(enquiry: EnquiryIn):
        if not enquiry.text.strip() or len(enquiry.text) > MAX_LENGTH:
            message = f"Paste an enquiry of up to {MAX_LENGTH:,} characters."
            return _error(422, "bad_length", message)

        text, day = mask_contacts(enquiry.text), today()
        reading, read_usage = read_enquiry(text, claude, day)
        shortlist = build_shortlist(reading, listings)
        try:
            reply, write_usage = draft_reply(text, reading, shortlist, claude)
        except ClaudeError:
            # The shortlist is the useful part, so do not lose it.
            reply, write_usage = plain_reply(text, reading, shortlist), None

        return {
            "mode": mode,
            "reading": {
                "language": reading.language,
                "needs": [need.model_dump() for need in reading.needs],
            },
            "missing": missing(reading),
            "shortlist": {
                "matches": [_match(match, rent_store, day) for match in shortlist.matches],
                "fitting": shortlist.fitting,
                "considered": shortlist.considered,
                "removed_by": shortlist.removed_by,
                "not_understood": shortlist.not_understood,
                "not_applied": shortlist.not_applied,
            },
            "reply": reply,
            "usage": _usage(read=read_usage, write=write_usage),
        }

    return app


def _error(status: int, kind: str, message: str) -> JSONResponse:
    return JSONResponse({"error": kind, "message": message}, status_code=status)


def _match(match: Match, rent_store: Path | None, day: date) -> dict:
    listing = match.listing
    rent_check = asdict(check_rent(listing, rent_store, day))
    if rent_check["comparison"]:
        rent_check["comparison"]["record_ids"] = rent_check["comparison"]["record_ids"][
            :RECORDS_SHOWN
        ]
    return {
        "listing": asdict(listing) | {"place": listing.place.name, "size_sqft": size_sqft(listing)},
        "checks": [asdict(check) for check in match.checks],
        "rent_check": rent_check,
    }


def _usage(**calls: Usage | None) -> list[dict]:
    return [{"purpose": name} | asdict(usage) for name, usage in calls.items() if usage]
