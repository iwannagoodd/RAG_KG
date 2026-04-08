import os

from dotenv import load_dotenv

load_dotenv(override=True)

ZHIPU_API_KEY = os.getenv("ZHIPU_API_KEY", "").strip()
