"""Vercel Python entrypoint exporting the FastAPI ASGI app."""
from app.main import app

__all__ = ["app"]
