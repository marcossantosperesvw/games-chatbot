"""Entrada da API independente, para desenvolvimento ou gateway externo."""

from app.application import create_app

app = create_app()
