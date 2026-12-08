"""Serve the built React console from Django for single-origin local runs.

In the Docker stack nginx serves ``frontend/dist`` and proxies ``/api``; this
view exists so ``python manage.py runserver`` can offer the whole application
on one port. If the bundle has not been built yet, a short Persian page explains
how to build it instead of returning a bare 404.
"""
import mimetypes
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404
from django.shortcuts import render


def _dist_root():
    return Path(settings.CONSOLE_DIST).resolve()


def console_view(request, asset=None):
    root = _dist_root()
    index = root / 'index.html'

    if not index.is_file():
        return render(request, 'aml/console_missing.html', status=503)

    if asset:
        candidate = (root / asset).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            raise Http404('Asset outside the console bundle')
        if candidate.is_file():
            content_type, _ = mimetypes.guess_type(str(candidate))
            return FileResponse(candidate.open('rb'), content_type=content_type or 'application/octet-stream')

    # Hashed build assets are immutable; index.html must never be cached so a
    # new build is picked up on the next page load.
    response = FileResponse(index.open('rb'), content_type='text/html; charset=utf-8')
    response['Cache-Control'] = 'no-cache'
    return response
