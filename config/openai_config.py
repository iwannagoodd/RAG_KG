import os

from dotenv import load_dotenv

load_dotenv(override=True)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
model = os.getenv("DEFAULT_MODEL", "gpt-4o").strip()
base_url = os.getenv("OPENAI_API_BASE", "").strip()
