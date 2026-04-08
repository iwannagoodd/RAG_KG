import os

from dotenv import load_dotenv

load_dotenv(override=True)

url = os.getenv("NEO4J_URI", "").strip()
username = os.getenv("NEO4J_USER", "").strip()
password = os.getenv("NEO4J_PASSWORD", "").strip()
