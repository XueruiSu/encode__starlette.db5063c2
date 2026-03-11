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


def requires(scopes: (str | typing.Sequence[str]), status_code: int=403,
    redirect: (str | None)=None) ->typing.Callable[[typing.Callable[_P,
    typing.Any]], typing.Callable[_P, typing.Any]]:
    """TODO: Implement this function"""
    scope_list = [scopes] if isinstance(scopes, str) else list(scopes)
    
    def decorator(func: typing.Callable[_P, typing.Any]) -> typing.Callable[_P, typing.Any]:
        sig = inspect.signature(func)
        
        # Determine which parameter is the HTTPConnection (Request or WebSocket)
        for idx, parameter in enumerate(sig.parameters.values()):
            if parameter.annotation is inspect.Parameter.empty:
                conn_param_idx = idx
                break
            # Check if it's a Request, WebSocket, or HTTPConnection
            if parameter.annotation is Request or parameter.annotation is WebSocket or parameter.annotation is HTTPConnection:
                conn_param_idx = idx
                break
            # Handle string annotations and generic types
            annotation_str = str(parameter.annotation)
            if 'Request' in annotation_str or 'WebSocket' in annotation_str or 'HTTPConnection' in annotation_str:
                conn_param_idx = idx
                break
        else:
            # Default to first parameter
            conn_param_idx = 0
        
        if is_async_callable(func):
            @functools.wraps(func)
            async def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> typing.Any:
                # Get the connection object
                conn = args[conn_param_idx] if len(args) > conn_param_idx else kwargs.get(list(sig.parameters.keys())[conn_param_idx])
                
                if not has_required_scope(conn, scope_list):
                    if redirect is not None:
                        if isinstance(conn, Request):
                            # Redirect with the original URL as next parameter
                            next_url = str(conn.url)
                            redirect_url = f"{redirect}?{urlencode({'next': next_url})}"
                            return RedirectResponse(url=redirect_url, status_code=303)
                        else:
                            # For WebSocket, we can't redirect, so raise exception
                            raise HTTPException(status_code=status_code)
                    else:
                        raise HTTPException(status_code=status_code)
                
                return await func(*args, **kwargs)
            
            return wrapper
        else:
            @functools.wraps(func)
            def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> typing.Any:
                # Get the connection object
                conn = args[conn_param_idx] if len(args) > conn_param_idx else kwargs.get(list(sig.parameters.keys())[conn_param_idx])
                
                if not has_required_scope(conn, scope_list):
                    if redirect is not None:
                        if isinstance(conn, Request):
                            # Redirect with the original URL as next parameter
                            next_url = str(conn.url)
                            redirect_url = f"{redirect}?{urlencode({'next': next_url})}"
                            return RedirectResponse(url=redirect_url, status_code=303)
                        else:
                            # For WebSocket, we can't redirect, so raise exception
                            raise HTTPException(status_code=status_code)
                    else:
                        raise HTTPException(status_code=status_code)
                
                return func(*args, **kwargs)
            
            return wrapper
    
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
