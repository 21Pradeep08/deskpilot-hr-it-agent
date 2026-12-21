import asyncio
import io
import logging
import re
import secrets
import time
from functools import lru_cache
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StrictBool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.agent import call, graph
from app.boundary import RequestBoundary
from app.safety import clean, redact

app = FastAPI(title="DeskPilot")
app.add_middleware(RequestBoundary)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)
sessions = {}
logger = logging.getLogger(__name__)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return JSONResponse(
        {"detail": "Invalid input. Check your question or recording."}, status_code=422
    )


@app.post("/reset")
async def reset(request: Request, response: Response):
    sessions.pop(request.cookies.get("desk"), None)
    response.delete_cookie("desk")
    return {"reset": True}


class Question(BaseModel):
    text: str = Field(min_length=1, max_length=800)


class Decision(BaseModel):
    token: str
    confirm: StrictBool


def session(request, response):
    now = time.monotonic()
    for key in list(sessions):
        if sessions[key]["expiry"] < now:
            del sessions[key]
    key = request.cookies.get("desk")
    if key not in sessions:
        if len(sessions) >= 500:
            raise HTTPException(429, "Demo is busy.")
        key = secrets.token_urlsafe()
        response.set_cookie("desk", key, httponly=True, samesite="strict")
        sessions[key] = {}
    sessions[key]["expiry"] = now + 600
    return sessions[key]


async def ask(text, request, response):
    if not clean(text):
        raise HTTPException(422, "Please enter a question.")
    start = time.perf_counter()
    state = session(request, response)
    state["revision"] = state.get("revision", 0) + 1
    state.pop("pending", None)
    if state.pop("clarify", False) and re.fullmatch(
        r"[\w]+ (working )?days?[.!?]?", text, re.IGNORECASE
    ):
        text = "Can I take " + text.rstrip(".!?") + " of annual leave?"
    try:
        s = await graph.ainvoke({"question": text})
    except Exception as error:  # noqa: BLE001 - sanitize backend errors at HTTP boundary
        logger.warning("Request failed (%s)", type(error).__name__)
        raise HTTPException(
            503, "A required service is unavailable. Please try again."
        ) from None
    out = {k: s.get(k, []) for k in ("answer", "route", "sources", "tools", "hits")}
    out["display"] = redact(clean(text))
    out["usage"] = s.get("usage", {})
    out["ms"] = round((time.perf_counter() - start) * 1000)
    if s["route"] == "preview":
        out["token"] = str(uuid4())
        state["pending"] = (out["token"], s["issue"])
    if s["route"] == "clarify" and "leave" in s["answer"]:
        state["clarify"] = True
    return out


@app.post("/chat")
async def chat(q: Question, request: Request, response: Response):
    return await ask(q.text, request, response)


@app.post("/decision")
async def decision(d: Decision, request: Request, response: Response):
    state = session(request, response)
    pending = state.get("pending")
    if not pending or pending[0] != d.token:
        raise HTTPException(409, "Preview expired. Request a new ticket.")
    revision = state["revision"]
    del state["pending"]
    if not d.confirm:
        return {"answer": "Cancelled. No ticket was created.", "route": "cancelled"}
    try:
        number = int(await call("create_ticket", request_id=d.token, issue=pending[1]))
    except Exception as error:  # noqa: BLE001 - sanitize backend errors at HTTP boundary
        logger.warning("Request failed (%s)", type(error).__name__)
        if state["revision"] == revision:
            state.setdefault("pending", pending)
        raise HTTPException(
            503, "Couldn't verify creation. Retry the same confirmation."
        ) from None
    return {
        "answer": f"Ticket #{number} created. Status: Open.",
        "route": "created",
        "tools": ["create_ticket"],
    }


@lru_cache
def recognizer():
    from faster_whisper import WhisperModel

    return WhisperModel(
        "models/faster-whisper-base.en",
        device="cpu",
        compute_type="int8",
        cpu_threads=4,
    )


def transcribe(data):
    import av
    import numpy as np

    resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
    frames = []

    with av.open(io.BytesIO(data), options={"protocol_whitelist": "pipe"}) as audio:
        if not set(audio.format.name.split(",")) & {
            "wav",
            "webm",
            "matroska",
            "ogg",
            "mp4",
            "mov",
            "mp3",
        }:
            raise ValueError
        if not audio.streams.audio:
            raise ValueError
        duration = 0
        for frame in audio.decode(audio=0):
            duration += frame.samples / frame.sample_rate
            if duration > 35:
                raise ValueError
            frames.extend(resampler.resample(frame))
        frames.extend(resampler.resample(None))
    samples = np.concatenate([frame.to_ndarray().ravel() for frame in frames])
    segments, _ = recognizer().transcribe(samples, beam_size=3, vad_filter=True)
    return " ".join(s.text.strip() for s in segments).strip()


@app.post("/voice")
async def voice(audio: UploadFile, request: Request, response: Response):
    data = await audio.read(4_000_001)
    if len(data) > 4_000_000:
        raise HTTPException(413, "Record a shorter question.")
    try:
        text = await asyncio.to_thread(transcribe, data)
    except Exception as error:  # noqa: BLE001 - sanitize backend errors at HTTP boundary
        logger.warning("Request failed (%s)", type(error).__name__)
        raise HTTPException(
            422, "Could not process audio. Check the speech model and recording."
        ) from None
    if not text or len(text) > 800:
        raise HTTPException(422, "Please speak again, closer to the microphone.")
    return {**await ask(text, request, response), "transcript": redact(clean(text))}


@app.get("/health")
def health():
    return {"status": "up"}


app.mount("/", StaticFiles(directory="app/static", html=True))
