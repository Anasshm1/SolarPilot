"""Tests use a temporary storage folder, never the real database, and never call a real AI service."""
import os
import tempfile

os.environ["SOLARPILOT_STORAGE"] = tempfile.mkdtemp(prefix="solarpilot_test_")
# No AI provider in tests (values already in the environment are not replaced by .env):
# code that would call the AI gets an LLMError instead, and tests pass fake clients.
os.environ["LLM_PROVIDER"] = ""
os.environ["LLM_MODEL"] = ""
