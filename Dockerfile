# EvoBench, the task factory itself, in one container.
#
# The factory starts its own containers (the project's test image, Harbor's task containers). Inside this container
# it talks to the computer's Docker through the Docker socket, so mount the project folder at the SAME path it has
# on the computer: the paths the factory hands to Docker then mean the same folder on both sides. Linux or macOS
# (or WSL on Windows); see TECHNICAL.md, "Run it in Docker".
#
#   docker build -t evobench .
#   docker run --rm evobench                                   # the factory's own unit tests (no Docker, no keys)
#   mkdir -p .cache/tmp
#   docker run --rm -it -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD:$PWD" -w "$PWD" \
#       -e TMPDIR="$PWD/.cache/tmp" evobench python scripts/harbor_all.py       # Harbor nop/oracle for every task
#
# AI keys are never baked in: pass them at run time (--env-file .env) only for commands that call an AI.

# The same Python image the tasks use, pinned to one exact build (config/target.click-8.5.1.yaml).
FROM python:3.12@sha256:c4aa5ba43fd26d3474002e6cac09b44e1ff61bd25429a727db81c2d3bd502bcd

# Docker's command-line tool and its compose/buildx plug-ins, so the factory and Harbor can drive the computer's Docker.
COPY --from=docker:28.3.2-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker:28.3.2-cli /usr/local/libexec/docker/cli-plugins /usr/local/libexec/docker/cli-plugins

WORKDIR /factory
COPY . .
RUN pip install --no-cache-dir -r requirements.txt \
    && git config --system --add safe.directory '*'

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    EVOBENCH_SANDBOX=docker

CMD ["python", "-m", "pytest", "-q", "tests"]
