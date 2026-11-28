# App container: FastAPI + rescue parser + SAM 2.1 tiny with mask clean-up (CPU torch, scipy). The model itself runs in
# the llm container.
# Build: docker build -f docker/Dockerfile -t weed-vlm-service:local .
FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    SAM2_BUILD_CUDA=0

# CPU torch, same versions as the validated SAM 2 environment (Stage 6).
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch==2.7.1 torchvision==0.22.1

# Official SAM 2 at the validated revision; the archive is checked against the Stage 6 sha256.
ARG SAM2_REV=2b90b9f5ceec907a1c18123530e92e794ad901a4
ARG SAM2_SHA256=1f2fbfad3ffa38110368abac76c6ef9df9c282a66d5c2807bc94abf4d2fb30f8
ADD --checksum=sha256:${SAM2_SHA256} https://github.com/facebookresearch/sam2/archive/${SAM2_REV}.tar.gz /tmp/sam2.tar.gz
RUN pip install setuptools wheel hydra-core==1.3.2 iopath==0.1.10 tqdm \
 && pip install --no-build-isolation --no-deps /tmp/sam2.tar.gz && rm /tmp/sam2.tar.gz \
 && python -c "import sam2, sam2.build_sam; print('sam2 ok')"

WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app ./app
COPY docs ./docs

RUN useradd --create-home --uid 10001 app
USER app

ENV MODELS_DIR=/models LLM_MODEL=weed_vlm_v2-Q4_K_M.gguf LLM_MMPROJ=weed_vlm_v2-mmproj-F16.gguf LLM_URL=http://llm:8080 \
    SAM_DEVICE=cpu SAM_CHECKPOINT=/models/sam2.1_hiera_tiny.pt MODEL_VERSION="weed_vlm_v2-Q4_K_M + weed_vlm_v5_to_pilot_diff-lora"
EXPOSE 8000
# healthy only when /health says ok (model server up, all model files present)
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=2 \
  CMD python -c "import json,urllib.request,sys; sys.exit(0 if json.load(urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=4))['status']=='ok' else 1)"
CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000"]
