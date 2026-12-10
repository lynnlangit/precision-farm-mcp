"""Run the real web app with Gemma's recorded replies and the demo's own
farms, so capture.py can draw it with no Ollama (on a laptop or in CI).

    python scripts/demo_site/serve.py --port 7899 --audit-log /tmp/audit.jsonl

Anything after the script name goes to farm-web as it is.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import demo_env  # noqa: E402
import gemma_replay  # noqa: E402


def main(argv: list[str]) -> int:
    demo_env.use_demo_farms()
    # As long as Gemma takes, so the page shows what it shows while it works.
    gemma_replay.install("replay", farm_roots=demo_env.farm_roots(), delay=1.5)
    from farm_web.app import main as farm_web

    return farm_web(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
