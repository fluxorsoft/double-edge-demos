# The test runner and the demo apps (one image). No language model runs here: the apps call the gateway doors.
FROM python:3.12-slim
WORKDIR /work
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
ENV PYTHONPATH=/work PYTHONDONTWRITEBYTECODE=1
