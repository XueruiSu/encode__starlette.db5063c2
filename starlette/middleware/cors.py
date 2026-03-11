from __future__ import annotations

import functools
import re
import typing

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import PlainTextResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

ALL_METHODS = ("DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT")
SAFELISTED_HEADERS = {"Accept", "Accept-Language", "Content-Language", "Content-Type"}


class CORSMiddleware:

    def __init__(self, app: ASGIApp, allow_origins: typing.Sequence[str]=(),
        allow_methods: typing.Sequence[str]=('GET',), allow_headers: typing
        .Sequence[str]=(), allow_credentials: bool=False,
        allow_origin_regex: (str | None)=None, expose_headers: typing.
        Sequence[str]=(), max_age: int=600) ->None:
        """TODO: Implement this function"""
        self.app = app
        self.allow_origins = list(allow_origins)
        self.allow_methods = list(allow_methods)
        self.allow_headers = [h.lower() for h in allow_headers]
        self.allow_credentials = allow_credentials
        self.allow_origin_regex = None if allow_origin_regex is None else re.compile(allow_origin_regex)
        self.expose_headers = list(expose_headers)
        self.max_age = max_age
        
        # Check if we allow all origins
        self.allow_all_origins = "*" in allow_origins
        self.allow_all_methods = "*" in allow_methods
        self.allow_all_headers = "*" in allow_headers
        
        # Prepare simple headers that are always sent
        self.simple_headers = {}
        if self.allow_all_origins:
            self.simple_headers["Access-Control-Allow-Origin"] = "*"
        if self.allow_credentials:
            self.simple_headers["Access-Control-Allow-Credentials"] = "true"
        if self.expose_headers:
            self.simple_headers["Access-Control-Expose-Headers"] = ", ".join(self.expose_headers)
        
        # Prepare preflight headers
        self.preflight_headers = dict(self.simple_headers)
        if self.allow_all_methods:
            self.preflight_headers["Access-Control-Allow-Methods"] = ", ".join(ALL_METHODS)
        else:
            self.preflight_headers["Access-Control-Allow-Methods"] = ", ".join(self.allow_methods)
        
        self.preflight_headers["Access-Control-Max-Age"] = str(self.max_age)
        
        if self.allow_all_headers:
            pass  # Will be set dynamically based on request
        elif self.allow_headers:
            self.preflight_headers["Access-Control-Allow-Headers"] = ", ".join(self.allow_headers)

    async def __call__(self, scope: Scope, receive: Receive, send: Send
        ) ->None:
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return
        method = scope['method']
        headers = Headers(scope=scope)
        origin = headers.get('origin')
        if origin is None:
            await self.app(scope, receive, send)
            return
        if method == 'OPTIONS' and 'access-control-request-method' in headers:
            response = self.preflight_response(request_headers=headers)
            await response(scope, receive, send)
            return
        await self.simple_response(scope, receive, send, request_headers=
            headers)

    def is_allowed_origin(self, origin: str) ->bool:
        """TODO: Implement this function"""
        if self.allow_all_origins:
            return True
        
        if origin in self.allow_origins:
            return True
        
        if self.allow_origin_regex is not None and self.allow_origin_regex.fullmatch(origin):
            return True
        
        return False

    def preflight_response(self, request_headers: Headers) ->Response:
        """TODO: Implement this function"""
        origin = request_headers.get("origin")
        
        # Start with a 200 OK response
        response = PlainTextResponse("OK", status_code=200)
        response.headers.update(self.preflight_headers)
        
        # Handle Access-Control-Allow-Origin
        has_cookie = "cookie" in request_headers
        if self.allow_all_origins and has_cookie:
            # If we have cookies, we need to set explicit origin instead of *
            self.allow_explicit_origin(response.headers, origin)
        elif not self.allow_all_origins and self.is_allowed_origin(origin):
            self.allow_explicit_origin(response.headers, origin)
        
        # Handle Access-Control-Allow-Headers dynamically if allow_all_headers is set
        if self.allow_all_headers:
            requested_headers = request_headers.get("access-control-request-headers")
            if requested_headers:
                response.headers["Access-Control-Allow-Headers"] = requested_headers
        
        return response

    async def simple_response(self, scope: Scope, receive: Receive, send:
        Send, request_headers: Headers) ->None:
        send = functools.partial(self.send, send=send, request_headers=
            request_headers)
        await self.app(scope, receive, send)

    async def send(self, message: Message, send: Send, request_headers: Headers
        ) ->None:
        if message['type'] != 'http.response.start':
            await send(message)
            return
        message.setdefault('headers', [])
        headers = MutableHeaders(scope=message)
        headers.update(self.simple_headers)
        origin = request_headers['Origin']
        has_cookie = 'cookie' in request_headers
        if self.allow_all_origins and has_cookie:
            self.allow_explicit_origin(headers, origin)
        elif not self.allow_all_origins and self.is_allowed_origin(origin=
            origin):
            self.allow_explicit_origin(headers, origin)
        await send(message)

    @staticmethod
    def allow_explicit_origin(headers: MutableHeaders, origin: str) ->None:
        """TODO: Implement this function"""
        headers["Access-Control-Allow-Origin"] = origin
        headers.add_vary_header("Origin")
