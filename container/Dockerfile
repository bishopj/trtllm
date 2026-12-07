FROM nvcr.io/nvidia/tensorrt-llm/release:1.4.0rc4

COPY requirements.txt /tmp/requirements.txt

RUN pip install --no-cache-dir \
    -r /tmp/requirements.txt

WORKDIR /workspace
