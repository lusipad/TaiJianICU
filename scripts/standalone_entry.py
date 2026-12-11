import os
import sys
from pathlib import Path

os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")
if getattr(sys, "frozen", False):
    tokenizers = Path(getattr(sys, "_MEIPASS")) / "desktop-tokenizers"
    os.environ.setdefault("CUSTOM_TIKTOKEN_CACHE_DIR", str(tokenizers))
    os.environ["TIKTOKEN_CACHE_DIR"] = os.environ["CUSTOM_TIKTOKEN_CACHE_DIR"]

if __name__ == "__main__":
    if len(sys.argv) == 1 or sys.argv[1] == "standalone":
        from cli.standalone_cmd import app

        app(sys.argv[2:])
    else:
        from cli.main import app

        app()
