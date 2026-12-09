"""Vercel entrypoint: Vercel loads the module-level `app` (see [tool.vercel] in pyproject.toml).

Everywhere else, run the factory instead:  uvicorn app.main:create_app --factory
"""
from app.main import create_app

app = create_app()
