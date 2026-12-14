#!/usr/bin/env python3
"""Exercise the real image with disposable data, without provider requests."""
import subprocess
import sys
import time
import uuid


def run(*args, **kwargs):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True,
                          timeout=120, **kwargs).stdout.strip()


def main():
    image = sys.argv[1] if len(sys.argv) == 2 else "herdcats-review:test"
    name = "herdcats-review-smoke-" + uuid.uuid4().hex[:10]
    volume = name + "-data"

    def execute(*args, **kwargs):
        return run("docker", "exec", name, *args, **kwargs)

    def verify():
        last_error = None
        for _ in range(120):
            try:
                # Startup itself verifies Pi. Wait for Herdr before launching a
                # second version probe, especially under memory-heavy emulation.
                execute("test", "-S", "/data/home/review/.config/herdr/herdr.sock")
            except subprocess.CalledProcessError as error:
                last_error = error
                if run("docker", "inspect", "--format", "{{.State.Running}}", name) != "true":
                    break
                time.sleep(0.5)
            else:
                return execute("runuser", "-u", "review", "--", "review-verify", "/data/home/review")
        raise RuntimeError("Image failed to initialize: " + run("docker", "logs", name)) from last_error

    run("docker", "volume", "create", volume)
    try:
        run("docker", "run", "--detach", "--name", name,
            "--mount", "type=volume,source=" + volume + ",target=/data",
            "--env", "REVIEW_SSH_PASSWORD=disposable-smoke-only", image)
        print(verify(), flush=True)
        # These are synthetic user-owned files, deliberately distinct from image defaults.
        execute("runuser", "-u", "review", "--", "sh", "-c", """
          printf '%s' '{"custom":"preserve"}' > "$HOME/.pi/agent/settings.json"
          printf '%s' 'synthetic-auth' > "$HOME/.pi/agent/auth.json"
          mkdir -p "$HOME/.pi/agent/sessions/synthetic" "$HOME/.pi/agent/extensions/herdcats"
          printf '%s' 'synthetic-history' > "$HOME/.pi/agent/sessions/synthetic/session.jsonl"
          printf '%s' 'custom-extension' > "$HOME/.pi/agent/extensions/custom.txt"
          printf '%s' 'existing-extension' > "$HOME/.pi/agent/extensions/herdcats/runtime.mjs"
          printf '%s' 'old-managed-bridge' > "$HOME/.local/bin/herdcats-bridge"
        """)
        run("docker", "restart", name)
        print(verify(), flush=True)
        for path, expected in {
            "settings.json": '{"custom":"preserve"}',
            "auth.json": "synthetic-auth",
            "sessions/synthetic/session.jsonl": "synthetic-history",
            "extensions/custom.txt": "custom-extension",
            "extensions/herdcats/runtime.mjs": "existing-extension",
        }.items():
            assert execute("cat", "/data/home/review/.pi/agent/" + path) == expected, path
        print("Restart preserved user files and refreshed managed runtime", flush=True)

    finally:
        subprocess.run(["docker", "rm", "--force", name], capture_output=True)
        subprocess.run(["docker", "volume", "rm", volume], capture_output=True)


if __name__ == "__main__":
    main()
