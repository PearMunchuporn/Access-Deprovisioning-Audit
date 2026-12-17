"""ASGI entry point for the FastAPI application."""

try:
    from src.api import app
except ModuleNotFoundError:
    from backend.src.api import app
