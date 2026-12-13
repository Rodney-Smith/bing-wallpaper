"""Interface with Bing to get the daily wallpaper."""

from http import HTTPStatus, client
from urllib.parse import urlparse

import aiohttp

from .const import LOGGER, LangOption, ResolutionOption

# Official Bing endpoint (replaces the third-party bing.biturl.top proxy)
BING_BASE_URL = "https://www.bing.com"
BING_ARCHIVE_URL = f"{BING_BASE_URL}/HPImageArchive.aspx"
BING_HOST = "www.bing.com"

# Fail fast instead of hanging if Bing does not answer
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=15)


async def request_wallpaper(
    index: int, mkt: LangOption, resolution: ResolutionOption
) -> dict[str, str]:
    """Request the wallpaper directly from Bing's image archive."""
    params = {
        "format": "js",
        "idx": str(index),  # 0 = today, 1 = yesterday ... Bing serves up to 7
        "n": "1",
        "mkt": str(mkt.value),
    }
    LOGGER.info("Requesting wallpaper from Bing (idx=%s, mkt=%s)", index, mkt.value)

    async with (
        aiohttp.ClientSession(timeout=REQUEST_TIMEOUT) as session,
        session.get(BING_ARCHIVE_URL, params=params) as response,
    ):
        if not HTTPStatus(response.status).is_success:
            LOGGER.error("HTTP error from Bing: %s", response.status)
            raise client.HTTPException
        data = await response.json(content_type=None)

    images = data.get("images") or []
    if not images:
        LOGGER.error("Bing returned no images")
        raise client.HTTPException

    image = images[0]
    urlbase = str(image.get("urlbase", ""))

    # Only accept Bing's own image path format
    if not urlbase.startswith("/th?id="):
        LOGGER.error("Unexpected image path from Bing: %s", urlbase)
        raise ValueError

    # Bing size suffixes match the integration's options (UHD, 1920x1080, ...)
    image_url = f"{BING_BASE_URL}{urlbase}_{resolution.value}.jpg"

    # Safety check: the final link must point at bing.com
    if urlparse(image_url).hostname != BING_HOST:
        raise ValueError

    description = str(image.get("copyright", ""))
    return {
        "image_description": description.split("(", 1)[0].strip(),
        "image_url": image_url,
    }
