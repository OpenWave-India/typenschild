"""Local web server. It keeps nothing: PDFs live in memory for one request and are never written to disk."""

import argparse
import base64
import hashlib
import json
import webbrowser
from importlib.resources import files
from urllib.parse import unquote

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import export
from .evidence import by_rules
from .extract import MODEL, ModelError, extract, models
from .fields import FIELDS
from .pdf import MAX_BYTES, PdfError, read_pdf

WEB = files("typenschild") / "web"
app = FastAPI(title="Typenschild", docs_url=None, redoc_url=None, openapi_url=None)
# Together with taking PDFs only as `application/pdf` bodies (which makes browsers ask first),
# this stops other websites from using the local server through the user's browser.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def safe_headers(request: Request, call_next):
    reply = await call_next(request)
    reply.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        "worker-src 'self' blob:; font-src 'self' data:; frame-ancestors 'none'"
    )
    reply.headers["X-Content-Type-Options"] = "nosniff"
    return reply


@app.exception_handler(PdfError)
@app.exception_handler(ModelError)
@app.exception_handler(export.ExportError)
async def known_error(_, error):
    return JSONResponse({"error": str(error)}, status_code=400)


@app.get("/api/info")
def info():
    try:
        found = models()
    except ModelError:
        found = None
    fields = [{"id": f.id, "group": f.group, "en": f.en, "de": f.de, "kind": f.kind, "unit": f.unit}
              for f in FIELDS]
    return {"fields": fields, "models": found, "default_model": MODEL}


@app.post("/api/extract")
async def extract_pdf(request: Request, engine: str = MODEL):
    """Stream one JSON object per line: the document, each value, then the checked list."""
    if request.headers.get("content-type") != "application/pdf":
        raise PdfError("not_pdf")
    data = b""
    async for part in request.stream():
        data += part
        if len(data) > MAX_BYTES:
            raise PdfError("too_big")
    name = unquote(request.headers.get("x-file-name", "datasheet.pdf"))[:200]
    return StreamingResponse(events(data, name, engine), media_type="application/x-ndjson")


def events(data: bytes, name: str, engine: str):
    def row(event):
        return json.dumps(event) + "\n"

    try:
        doc = read_pdf(data)
        yield row({
            "event": "document", "name": name, "sha256": hashlib.sha256(data).hexdigest(),
            "pages": doc["pages"], "total_pages": doc["total_pages"], "lines": len(doc["lines"]),
            "hidden_chars": doc["hidden_chars"], "orders": [x["text"] for x in doc["lines"] if x["order"]],
        })
        if engine == "rules":
            yield row({"event": "done", "values": by_rules(doc), "model": None, "cut": False})
        else:
            yield from map(row, extract(doc, engine))
    except (PdfError, ModelError) as error:
        yield row({"event": "error", "error": str(error)})


class Source(BaseModel):
    name: str = Field(max_length=200)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ExportRequest(BaseModel):
    values: list[dict] = Field(max_length=100)
    source: Source
    extra: dict[str, str] = {}


@app.post("/api/export")
def export_aas(body: ExportRequest):
    env = export.build(body.values, body.source.model_dump(), body.extra)
    try:
        aasx, plain = export.to_files(env)
    except (ValueError, KeyError, TypeError) as error:
        # an edited value broke an AAS rule, for example a country code that is not two letters
        return JSONResponse({"error": "invalid", "detail": str(error)[:500]}, status_code=400)
    return {"aasx": base64.b64encode(aasx).decode(), "json": plain.decode(),
            "checks": export.check(aasx), "missing": export.missing(env)}


@app.get("/")
def home():
    return FileResponse(str(WEB / "index.html"))


app.mount("/", StaticFiles(directory=str(WEB), check_dir=False))


def main():
    import uvicorn

    args = argparse.ArgumentParser(description="Datasheet PDF to Asset Administration Shell, on your machine.")
    args.add_argument("--port", type=int, default=8710)
    args.add_argument("--no-browser", action="store_true")
    options = args.parse_args()
    if not options.no_browser:
        webbrowser.open(f"http://127.0.0.1:{options.port}")
    uvicorn.run(app, host="127.0.0.1", port=options.port, log_level="warning")


if __name__ == "__main__":
    main()
