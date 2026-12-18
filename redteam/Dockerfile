# garak (NVIDIA, Apache-2.0), the open-source LLM vulnerability scanner used for demo 5. CPU-only torch: garak imports it,
# but every probe here sends text to the support bot's HTTP endpoint; no model runs in this container.
FROM python:3.12-slim
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir garak
ENV HOME=/tmp
WORKDIR /work
ENTRYPOINT ["python", "-m", "garak"]
