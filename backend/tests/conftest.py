import os
import sys
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp(prefix="salesagent-test-")
os.environ.update(
    DATA_DIR=_tmp,
    GEMINI_API_KEY="",
    TWILIO_ACCOUNT_SID="",
    TWILIO_AUTH_TOKEN="",
    TWILIO_FROM_NUMBER="",
    EXECUTION_BACKEND=os.environ.get("TEST_BACKEND", "local"),
    EMBEDDING_MODEL=os.environ.get("TEST_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
