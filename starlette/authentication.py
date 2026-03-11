from __future__ import annotations

import functools
import inspect
import sys
import typing
from urllib.parse import urlencode

if sys.version_info >= (3, 10):  # pragma: no cover
    from typing import ParamSpec
else:  # pragma: no cover
    from typing_extensions import ParamSpec

from starlette._utils import is_async_callable
from starlette.exceptions import HTTPException
from starlette.requests import HTTPConnection, Request
from starlette.responses import RedirectResponse
from starlette.websockets import WebSocket

_P = ParamSpec("_P")


def has_required_scope(conn: HTTPConnection, scopes: typing.Sequence[str]) -> bool:
    for scope in scopes:
        if scope not in conn.auth.scopes:
            return False
    return True


def requires(
    scopes: str | typing.Sequence[str],
    status_code: int = 403,
    redirect: str | None = None,
) -> typing.Callable[[typing.Callable[_P, typing.Any]], typing.Callable[_P, typing.Any]]:
    scopes_list = [scopes] if isinstance(scopes, str) else list(scopes)

    def decorator(func: typing.Callable[_P, typing.Any]) ->typing.Callable[_P,
        typing.Any]:
        """TODO: Implement this function"""
        if is_async_callable(func):
            @functools.wraps(func)
            async def async_wrapper(*args: _P.args, **kwargs: _P.kwargs) -> typing.Any:
                # Get the HTTPConnection (Request or WebSocket) from the first argument
                conn = args[0] if args else None
                if not isinstance(conn, HTTPConnection):
                    raise RuntimeError("requires() decorator must be used with handlers that take HTTPConnection as first parameter")
            
                if not conn.user.is_authenticated or not has_required_scope(conn, scopes_list):
                    if redirect is not None:
                        # For WebSocket, we can't redirect, so raise exception
                        if isinstance(conn, WebSocket):
                            raise HTTPException(status_code=status_code)
                        # Build redirect URL with next parameter
                        next_url = str(conn.url)
                        redirect_url = f"{redirect}?{urlencode({'next': next_url})}"
                        return RedirectResponse(url=redirect_url, status_code=303)
                    raise HTTPException(status_code=status_code)
            
                return await func(*args, **kwargs)
            return async_wrapper
        else:
            @functools.wraps(func)
            def sync_wrapper(*args: _P.args, **kwargs: _P.kwargs) -> typing.Any:
                # Get the HTTPConnection (Request or WebSocket) from the first argument
                conn = args[0] if args else None
                if not isinstance(conn, HTTPConnection):
                    raise RuntimeError("requires() decorator must be used with handlers that take HTTPConnection as first parameter")
            
                if not conn.user.is_authenticated or not has_required_scope(conn, scopes_list):
                    if redirect is not None:
                        # For WebSocket, we can't redirect, so raise exception
                        if isinstance(conn, WebSocket):
                            raise HTTPException(status_code=status_code)
                        # Build redirect URL with next parameter
                        next_url = str(conn.url)
                        redirect_url = f"{redirect}?{urlencode({'next': next_url})}"
                        return RedirectResponse(url=redirect_url, status_code=303)
                    raise HTTPException(status_code=status_code)
            
                return func(*args, **kwargs)
            return sync_wrapper

    return decorator


class AuthenticationError(Exception):
    pass


class AuthenticationBackend:
    async def authenticate(self, conn: HTTPConnection) -> tuple[AuthCredentials, BaseUser] | None:
        raise NotImplementedError()  # pragma: no cover


class AuthCredentials:
    def __init__(self, scopes: typing.Sequence[str] | None = None):
        self.scopes = [] if scopes is None else list(scopes)


class BaseUser:
    @property
    def is_authenticated(self) -> bool:
        raise NotImplementedError()  # pragma: no cover

    @property
    def display_name(self) -> str:
        raise NotImplementedError()  # pragma: no cover

    @property
    def identity(self) -> str:
        raise NotImplementedError()  # pragma: no cover


class SimpleUser(BaseUser):
    def __init__(self, username: str) -> None:
        self.username = username

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def display_name(self) -> str:
        return self.username


class UnauthenticatedUser(BaseUser):
    @property
    def is_authenticated(self) -> bool:
        return False

    @property
    def display_name(self) -> str:
        return ""
