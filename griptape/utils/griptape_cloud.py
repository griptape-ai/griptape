from __future__ import annotations

from urllib.parse import urljoin


def griptape_cloud_url(base_url: str, route: str) -> str:
    if not base_url.endswith("/"):
        base_url += "/"
    return urljoin(base_url, route.lstrip("/"))
