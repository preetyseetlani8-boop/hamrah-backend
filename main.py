"""
Compatibility entrypoint for running the API from the repository root.

Preferred: `uvicorn app.main:app --reload`
Also supported: `uvicorn main:app --reload`
"""

from app.main import app

