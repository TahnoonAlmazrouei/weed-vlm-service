"""FastAPI app. Run: uvicorn --factory app.main:create_app --host 0.0.0.0 --port 8000"""

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.concurrency import run_in_threadpool

from . import SCHEMA_VERSION, __version__
from .config import Settings
from .impact import ImpactTable
from .llm import LlamaServer, LLMError
from .model_io import SPECIES, STAGES, BadImage
from .pipeline import analyze


def create_app(settings: Settings | None = None, llm=None, sam=None, load_sam: bool = True) -> FastAPI:
    s = settings or Settings.from_env()
    llm = llm or LlamaServer(s.llm_url, s.llm_timeout_s)
    if sam is None and load_sam and s.sam_enabled:
        from .sam import SamTiny
        sam = SamTiny(s.sam_checkpoint, s.sam_device)
    impact = ImpactTable(s.impact_table)
    app = FastAPI(title="Weed VLM service", version=__version__,
                  description="Photo in; weed species, growth stage, box, mask and impact sentence out.")

    @app.get("/health")
    def health():
        llm_ok = llm.ready()
        return {"status": "ok" if llm_ok else "degraded", "llm": llm_ok, "sam": sam is not None}

    @app.get("/version")
    def version():
        return {"service_version": __version__, "schema_version": SCHEMA_VERSION, "model_version": s.model_version}

    @app.get("/species")
    def species():
        return {"species": SPECIES, "stages": STAGES}

    @app.post("/analyze")
    async def analyze_photo(image: UploadFile = File(...),
                            return_mask: str = Query("rle", pattern="^(rle|png|none)$")):
        data = await image.read(int(s.max_upload_mb * 1024 * 1024) + 1)
        if len(data) > s.max_upload_mb * 1024 * 1024:
            raise HTTPException(413, f"Image larger than {s.max_upload_mb} MB")
        try:
            return await run_in_threadpool(analyze, data, llm, sam, impact, s.model_version, return_mask)
        except BadImage as e:
            raise HTTPException(400, str(e)) from e
        except LLMError as e:
            raise HTTPException(502, str(e)) from e

    return app
