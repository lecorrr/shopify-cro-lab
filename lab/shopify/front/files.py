"""What Shopify serves from its CDN: the files of the theme, the pictures and its own script."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response

# As written in the pixel. Whoever pastes it into Shopify puts the address of the desk there.
COLLECTOR = "http://localhost:8941/collect"
FOREVER = {"Cache-Control": "public, max-age=31536000, immutable"}
HERE = Path(__file__).parent


def files(theme: Path, pictures: Path, pixel: Path, collector: str) -> APIRouter:
    router = APIRouter()
    source = pixel.read_text(encoding="utf-8")
    if COLLECTOR not in source:
        raise ValueError(f"{pixel} does not send to {COLLECTOR}")
    custom_pixel = source.replace(COLLECTOR, collector)
    # Shopify scales a picture to the width that is asked for. Here three widths are ready.
    widths = sorted({int(file.stem.rsplit("-", 1)[1]) for file in pictures.glob("*.jpg")})

    @router.get("/cdn/shop/t/1/assets/{name}")
    def asset(name: str) -> Response:
        return _file(theme / "assets", name, FOREVER)

    @router.get("/cdn/shop/files/{handle}.jpg")
    def picture(handle: str, width: int) -> Response:
        best = next((each for each in widths if each >= width), widths[-1])
        return _file(pictures, f"{handle}-{best}.jpg", FOREVER)

    @router.get("/cdn/shopifycloud/{name}")
    def shopifys_own(name: str) -> Response:
        return _file(HERE / "static", name, {"Cache-Control": "no-cache"})

    @router.get("/web-pixels/custom.js")
    def pixel_code() -> Response:
        return Response(custom_pixel, media_type="text/javascript")

    return router


def _file(folder: Path, name: str, headers: dict[str, str]) -> Response:
    file = folder / name
    if not file.is_file():
        raise HTTPException(404)
    return FileResponse(file, headers=headers)
