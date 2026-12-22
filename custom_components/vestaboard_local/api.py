"""Thin client for the Vestaboard Local API."""
from __future__ import annotations

import asyncio

import aiohttp

from .const import DEFAULT_PORT


class VestaboardError(Exception):
    """Board unreachable or returned an error."""


class VestaboardAuthError(VestaboardError):
    """Key or enablement token rejected."""


def base_url(host: str) -> str:
    host = host.strip().rstrip("/")
    if not host.startswith("http"):
        host = f"http://{host}"
    if host.count(":") < 2:  # no port given
        host += f":{DEFAULT_PORT}"
    return host


async def async_enable(session: aiohttp.ClientSession, host: str, token: str) -> str:
    """Trade a one-time enablement token for the permanent API key."""
    try:
        async with session.post(
            f"{base_url(host)}/local-api/enablement",
            headers={"X-Vestaboard-Local-Api-Enablement-Token": token.strip()},
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            if resp.status in (401, 403):
                raise VestaboardAuthError("enablement token rejected")
            if resp.status >= 400:
                raise VestaboardError(f"HTTP {resp.status}: {(await resp.text())[:200]}")
            data = await resp.json(content_type=None)
    except (aiohttp.ClientError, asyncio.TimeoutError) as err:
        raise VestaboardError(str(err)) from err
    key = (data or {}).get("apiKey")
    if not key:
        raise VestaboardAuthError(f"no apiKey in response: {data}")
    return key


async def async_check(session: aiohttp.ClientSession, host: str, api_key: str) -> None:
    """Read the current message to prove the host and key work."""
    try:
        async with session.get(
            f"{base_url(host)}/local-api/message",
            headers={"X-Vestaboard-Local-Api-Key": api_key.strip()},
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            if resp.status in (401, 403):
                raise VestaboardAuthError("API key rejected")
            if resp.status >= 400:
                raise VestaboardError(f"HTTP {resp.status}")
    except (aiohttp.ClientError, asyncio.TimeoutError) as err:
        raise VestaboardError(str(err)) from err


async def async_post(session: aiohttp.ClientSession, host: str, api_key: str, body) -> None:
    try:
        async with session.post(
            f"{base_url(host)}/local-api/message",
            json=body,
            headers={"X-Vestaboard-Local-Api-Key": api_key},
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            if resp.status in (401, 403):
                raise VestaboardAuthError("API key rejected")
            if resp.status >= 400:
                raise VestaboardError(f"Vestaboard returned {resp.status}: {(await resp.text())[:200]}")
    except (aiohttp.ClientError, asyncio.TimeoutError) as err:
        raise VestaboardError(f"Could not reach Vestaboard: {err}") from err


def _find_grid(value):
    """The board's reply shape isn't documented in detail; find the first grid of ints in it."""
    import json as _json
    if isinstance(value, str):
        try:
            value = _json.loads(value)
        except ValueError:
            return None
    if isinstance(value, list) and value and all(isinstance(r, list) for r in value):
        if all(isinstance(c, int) for r in value for c in r):
            return value
    if isinstance(value, dict):
        for v in value.values():
            grid = _find_grid(v)
            if grid:
                return grid
    return None


async def async_read(session: aiohttp.ClientSession, host: str, api_key: str):
    """What the board is showing right now, as a grid of codes (None if unreadable)."""
    try:
        async with session.get(
            f"{base_url(host)}/local-api/message",
            headers={"X-Vestaboard-Local-Api-Key": api_key},
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            if resp.status >= 400:
                return None
            return _find_grid(await resp.json(content_type=None))
    except Exception:  # noqa: BLE001 - only a nicety; never let it block setup
        return None
