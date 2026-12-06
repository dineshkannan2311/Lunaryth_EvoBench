# The project at the exact base commit, with its test tools installed.
# The full Python image already contains git. `less` is added because the project's own pager
# tests (test_echo_via_pager) run it; without it 24 existing tests fail.
FROM python:3.12@sha256:c4aa5ba43fd26d3474002e6cac09b44e1ff61bd25429a727db81c2d3bd502bcd
RUN apt-get update \
 && apt-get install -y --no-install-recommends less \
 && rm -rf /var/lib/apt/lists/*
# Fetch exactly the base commit (no later history a solver could read), then prove it is that commit.
RUN git init -q /app \
 && git -C /app remote add origin https://github.com/pallets/click.git \
 && git -C /app fetch -q --depth 1 origin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
 && git -C /app -c advice.detachedHead=false checkout --quiet FETCH_HEAD \
 && test "$(git -C /app rev-parse HEAD)" = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1" \
 && git -C /app config user.email "agent@example.com" \
 && git -C /app config user.name "agent"
WORKDIR /app
RUN pip install --no-cache-dir pytest==8.4.1 && pip install --no-cache-dir -e /app
# An ordinary user for the solver (task.toml: agent.user = "agent"). The grader runs as root, so git
# must accept a folder owned by another user.
RUN useradd --create-home --shell /bin/bash agent \
 && chown -R agent:agent /app \
 && git config --system --add safe.directory /app
