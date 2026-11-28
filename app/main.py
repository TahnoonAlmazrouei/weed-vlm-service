"""FastAPI app. Run: uvicorn --factory app.main:create_app --host 0.0.0.0 --port 8000"""

import hashlib
import logging
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import SCHEMA_VERSION, __version__
from . import ask as ask_mod
from .config import Settings
from .describe import describe
from .impact import ImpactTable
from .llm import LlamaServer, LLMError
from .model_io import DRY, PHOTO_PROMPT, SPECIES, STAGES, BadImage, model_jpeg
from .parser import DUPLICATE_IOU, MAX_PER_SPECIES
from .pipeline import analyze, species_summary, summary
from .plant_check import check as plant_check
from .species import load_species

log = logging.getLogger("uvicorn.error")  # uvicorn shows it, so it appears in `docker compose logs app`
FIX_HINT = ("Fix: on the host run `bash scripts/download_models.sh`, then "
            "`docker compose --profile gpu up -d --force-recreate` (or --profile cpu).")


def missing_model_files(s: Settings, check_sam: bool = True) -> list[str]:
    """Model files the service needs that are not in MODELS_DIR (checked only when MODELS_DIR is set)."""
    if not s.models_dir:
        return []
    need = [Path(s.models_dir) / f for f in (s.llm_model, s.llm_mmproj, *s.llm_loras)]
    if check_sam and s.sam_enabled:
        need.append(Path(s.sam_checkpoint))
    return [str(p) for p in need if not p.is_file()]


def _llm_status(llm) -> str | None:
    if hasattr(llm, "status"):
        return llm.status()
    return None if llm.ready() else "Model server not ready."


def create_app(settings: Settings | None = None, llm=None, sam=None, load_sam: bool = True) -> FastAPI:
    s = settings or Settings.from_env()
    llm = llm or LlamaServer(s.llm_url, s.llm_timeout_s, s.llm_max_tokens, s.llm_dry, loras=len(s.llm_loras))
    will_load_sam = sam is None and load_sam and s.sam_enabled
    problems = [f"Model file missing: {p}" for p in missing_model_files(s, check_sam=will_load_sam)]
    if will_load_sam:
        if not Path(s.sam_checkpoint).is_file():
            if f"Model file missing: {s.sam_checkpoint}" not in problems:
                problems.append(f"SAM checkpoint not found: {s.sam_checkpoint}")
        else:
            try:
                from .sam import SamTiny
                sam = SamTiny(s.sam_checkpoint, s.sam_device, cleanup=s.sam_cleanup)
            except Exception as e:  # keep the API up so /health can explain the problem
                problems.append(f"SAM failed to load from {s.sam_checkpoint}: {type(e).__name__}: {e}")
    if problems:
        problems.append(FIX_HINT)
    masks_off = ("Masks are unavailable: SAM did not load (see /health)." if will_load_sam and sam is None
                 else "Masks are disabled on this server (SAM_ENABLED=0).")
    impact = ImpactTable(s.impact_table)
    colors = load_species()
    names = ask_mod.aliases(impact.scientific_names)
    # photo_id -> {"jpeg": the model's input JPEG, "plants": /describe's shown plants with RLE masks}
    # shortcut: in-memory, lost on restart and per worker; move to Redis/disk if the app runs >1 worker
    cache, cache_lock = OrderedDict(), threading.Lock()
    last_llm_problem = {"value": "unchecked"}

    def llm_problem() -> str | None:
        p = _llm_status(llm)
        if p != last_llm_problem["value"]:  # log only when the state changes
            (log.warning if p else log.info)("Model server: %s", p or f"ready at {s.llm_url}")
            last_llm_problem["value"] = p
        return p

    @asynccontextmanager
    async def lifespan(_app):
        if problems:
            log.error("SERVICE NOT READY:\n  - %s", "\n  - ".join(problems))
        await run_in_threadpool(llm_problem)
        yield

    app = FastAPI(title="Weed VLM service", version=__version__, lifespan=lifespan,
                  description="Photo in; numbered weed plants (species, growth stage, box, mask) and a per-species "
                              "summary with a sourced impact text out.")

    @app.get("/health")
    def health():
        p = llm_problem()
        all_problems = ([p] if p else []) + problems
        return {"status": "degraded" if all_problems else "ok", "llm": p is None, "sam": sam is not None,
                "problems": all_problems}

    @app.get("/version")
    def version():
        return {"service_version": __version__, "schema_version": SCHEMA_VERSION, "model_version": s.model_version,
                "prompt": PHOTO_PROMPT, "max_new_tokens": s.llm_max_tokens, "dry_sampler": DRY if s.llm_dry else None,
                "max_plants_per_species": MAX_PER_SPECIES, "duplicate_iou": DUPLICATE_IOU,
                "mask_cleanup": s.sam_cleanup}

    @app.get("/species")
    def species():
        return {"species": SPECIES, "stages": STAGES}

    async def read_upload(image: UploadFile) -> bytes:
        data = await image.read(int(s.max_upload_mb * 1024 * 1024) + 1)
        if len(data) > s.max_upload_mb * 1024 * 1024:
            raise HTTPException(413, f"Image larger than {s.max_upload_mb} MB")
        return data

    async def run(fn, *args):
        try:
            return await run_in_threadpool(fn, *args)
        except BadImage as e:
            raise HTTPException(400, str(e)) from e
        except LLMError as e:
            raise HTTPException(502, str(e)) from e

    @app.post("/analyze")
    async def analyze_photo(image: UploadFile = File(...),
                            return_mask: str = Query("rle", pattern="^(rle|png|none)$")):
        data = await read_upload(image)
        return await run(analyze, data, llm, sam, impact, s.model_version, return_mask, masks_off)

    def describe_photo_sync(data: bytes, include_analysis: bool):
        extras: dict = {}
        a = analyze(data, llm, sam, impact, s.model_version, "rle", masks_off, extras)  # RLE kept for /ask
        photo_id = hashlib.sha256(data).hexdigest()[:16]
        with_masks = {p["number"]: p for p in a["plants"]}
        a = {**a, "plants": [{**p, "mask": None} for p in a["plants"]]}  # 2.0.1 /describe output: no masks
        rgb, masks = extras["model_rgb"], extras["masks"]
        # plant check per plant; without masks (SAM off) nothing can be checked, so nothing is hidden
        checks = {n: plant_check(rgb, m) for n, m in masks.items()} if rgb is not None else {}
        passed = [p for p in a["plants"] if checks.get(p["number"], {"passed": True})["passed"]]
        rows = species_summary(passed, impact)
        shown = {**a, "plants": passed, "species_summary": rows, "summary": summary(passed, rows)}
        out = {"photo_id": photo_id, **describe(shown, extras["image"], masks, colors)}
        with cache_lock:
            cache[photo_id] = {"jpeg": model_jpeg(extras["image"])[0],
                               "plants": [with_masks[p["number"]] for p in passed]}
            cache.move_to_end(photo_id)
            while len(cache) > s.ask_cache_photos:
                cache.popitem(last=False)
        if include_analysis:
            out["analysis"] = a  # the unfiltered /analyze answer (schema v2)
            out["plant_check"] = [{"number": p["number"], "species": p["species"],
                                   **checks.get(p["number"], {"passed": None, "green_pct": None})} for p in a["plants"]]
        return out

    @app.post("/describe")
    async def describe_photo(image: UploadFile = File(...), include: str = Query("", pattern="^(|analysis)$")):
        """Fixed-template text per species, colour legend and numbered overlay PNG (base64) for one photo."""
        data = await read_upload(image)
        return await run(describe_photo_sync, data, include == "analysis")

    class AskRequest(BaseModel):
        photo_id: str = Field(pattern="^[0-9a-f]{16}$")
        question: str = Field(min_length=1, max_length=500)

    def ask_sync(req: AskRequest):
        with cache_lock:
            hit = cache.get(req.photo_id)
        if hit is None:
            raise HTTPException(404, "Unknown photo_id: send the photo to /describe first (the last "
                                     f"{s.ask_cache_photos} photos are kept until the service restarts).")
        sentence = llm.ask(hit["jpeg"], req.question).text.strip()
        return {"photo_id": req.photo_id, "question": req.question,
                **ask_mod.answer(req.question, sentence, hit["plants"], names)}

    @app.post("/ask")
    async def ask_photo(req: AskRequest):
        """One-sentence answer (pilot LoRA) about a photo sent to /describe; the /describe plants and masks are the
        facts: on a species or count disagreement the answer is the JSON fact and "disagreement" is true."""
        return await run(ask_sync, req)

    static_dir = Path(__file__).resolve().parent / "static"

    @app.get("/ui", include_in_schema=False)
    def ui():
        return FileResponse(static_dir / "ui.html", media_type="text/html")

    # 2.2.0: the page's sample photos and icon (no external resources: the page works offline)
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    return app
