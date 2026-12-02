# syntax=docker/dockerfile:1.7

# Pinned to the release the homelab's standalone prime-agent deployment runs.
ARG PRIME_AGENT_VERSION=0.10.2

FROM python:3.11-slim-bookworm AS prime
ARG PRIME_AGENT_VERSION
ENV PRIME_AGENT_RUST_PREFIX=/opt/prime \
    PRIME_AGENT_VERSION=${PRIME_AGENT_VERSION} \
    HOME=/opt/prime \
    UV_CACHE_DIR=/opt/prime/uv-cache \
    PRIME_AGENT_INSTALL_UV=1
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git \
 && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL https://app.primeintellect.ai/prime-agent/install.sh -o /tmp/install-prime-agent.sh \
 && sh /tmp/install-prime-agent.sh 3>/dev/null \
 && rm /tmp/install-prime-agent.sh
RUN /opt/prime/bin/prime-agent --version

# Prewarm the kernel venv and uv cache with the scripted provider. The venv
# lives on the image layer; runtime package installs do not survive a
# substrate suspend, so keep common packages here.
RUN mkdir -p /opt/prime/agent /opt/prime/warm \
 && printf '%s' '{"responses":[{"content":[{"type":"toolCall","name":"python_repl","arguments":{"code":"print(1)"}}]},{"content":[{"type":"text","text":"ok"}],"stopReason":"stop"}]}' > /tmp/faux.json \
 && PRIME_AGENT_FAUX_SCRIPT="$(cat /tmp/faux.json)" \
    PRIME_AGENT_CODING_AGENT_DIR=/opt/prime/agent \
    PRIME_AGENT_KERNEL_VENV=/opt/prime/kernel-venv \
    /opt/prime/bin/prime-agent --mode json -p --no-session --cwd /opt/prime/warm "warm" >/dev/null \
 && rm -rf /opt/prime/agent /opt/prime/warm /tmp/faux.json /opt/prime/.prime /opt/prime/.config /opt/prime/.profile /opt/prime/.zshrc

FROM golang:1.27-bookworm AS shim
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd ./cmd
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/kagent-a2a-shim ./cmd/shim

FROM python:3.11-slim-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates git \
 && rm -rf /var/lib/apt/lists/*
COPY --from=prime /opt/prime /opt/prime
COPY --from=shim /out/kagent-a2a-shim /usr/local/bin/kagent-a2a-shim

ENV HOME=/data/prime/home \
    PRIME_AGENT_CODING_AGENT_DIR=/data/prime/agent \
    PRIME_AGENT_KERNEL_VENV=/opt/prime/kernel-venv \
    PRIME_AGENT_BIN=/opt/prime/bin/prime-agent \
    UV_CACHE_DIR=/opt/prime/uv-cache \
    PATH=/opt/prime/bin:$PATH
# Substrate mounts the durable volume at /data and restores it on every wake.
RUN mkdir -p /data/prime/home /data/prime/agent /data/prime/sessions /data/workspace
EXPOSE 80 8081
ENTRYPOINT ["/usr/local/bin/kagent-a2a-shim"]
