from __future__ import annotations

import typing

from starlette._utils import is_async_callable
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.types import ASGIApp, ExceptionHandler, Message, Receive, Scope, Send
from starlette.websockets import WebSocket

ExceptionHandlers = typing.Dict[typing.Any, ExceptionHandler]
StatusHandlers = typing.Dict[int, ExceptionHandler]


def _lookup_exception_handler(exc_handlers: ExceptionHandlers, exc: Exception) -> ExceptionHandler | None:
    for cls in type(exc).__mro__:
        if cls in exc_handlers:
            return exc_handlers[cls]
    return None


def wrap_app_handling_exceptions(app: ASGIApp, conn: (Request | WebSocket)
    ) ->ASGIApp:
    """TODO: Implement this function"""
    async def wrapped_app(scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await app(scope, receive, send)
        except Exception as exc:
            handler = None
            
            if hasattr(conn, 'scope') and 'starlette.exception_handlers' in conn.scope:
                exc_handlers = conn.scope['starlette.exception_handlers']
                handler = _lookup_exception_handler(exc_handlers, exc)
            
            if handler is None:
                raise
            
            if is_async_callable(handler):
                await handler(conn, exc)
            else:
                await run_in_threadpool(handler, conn, exc)
    
    return wrapped_app
