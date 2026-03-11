from __future__ import annotations

import typing
import warnings
from os import PathLike

from starlette.background import BackgroundTask
from starlette.datastructures import URL
from starlette.requests import Request
from starlette.responses import HTMLResponse
from starlette.types import Receive, Scope, Send

try:
    import jinja2

    # @contextfunction was renamed to @pass_context in Jinja 3.0, and was removed in 3.1
    # hence we try to get pass_context (most installs will be >=3.1)
    # and fall back to contextfunction,
    # adding a type ignore for mypy to let us access an attribute that may not exist
    if hasattr(jinja2, "pass_context"):
        pass_context = jinja2.pass_context
    else:  # pragma: no cover
        pass_context = jinja2.contextfunction  # type: ignore[attr-defined]
except ModuleNotFoundError:  # pragma: no cover
    jinja2 = None  # type: ignore[assignment]


class _TemplateResponse(HTMLResponse):
    def __init__(
        self,
        template: typing.Any,
        context: dict[str, typing.Any],
        status_code: int = 200,
        headers: typing.Mapping[str, str] | None = None,
        media_type: str | None = None,
        background: BackgroundTask | None = None,
    ):
        self.template = template
        self.context = context
        content = template.render(context)
        super().__init__(content, status_code, headers, media_type, background)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        request = self.context.get("request", {})
        extensions = request.get("extensions", {})
        if "http.response.debug" in extensions:
            await send(
                {
                    "type": "http.response.debug",
                    "info": {
                        "template": self.template,
                        "context": self.context,
                    },
                }
            )
        await super().__call__(scope, receive, send)


class Jinja2Templates:
    """
    templates = Jinja2Templates("templates")

    return templates.TemplateResponse("index.html", {"request": request})
    """

    @typing.overload
    def __init__(self, directory: (str | PathLike[str] | typing.Sequence[
        str | PathLike[str]]), *, context_processors: (list[typing.Callable
        [[Request], dict[str, typing.Any]]] | None)=None, **env_options:
        typing.Any) ->None:
        ...

    @typing.overload
    def __init__(self, *, env: jinja2.Environment, context_processors: (
        list[typing.Callable[[Request], dict[str, typing.Any]]] | None)=None
        ) ->None:
        ...

    def __init__(self, directory: (str | PathLike[str] | typing.Sequence[
        str | PathLike[str]] | None)=None, *, context_processors: (list[
        typing.Callable[[Request], dict[str, typing.Any]]] | None)=None,
        env: (jinja2.Environment | None)=None, **env_options: typing.Any
        ) ->None:
        if jinja2 is None:
            raise RuntimeError("jinja2 must be installed to use Jinja2Templates")
        
        if env is not None:
            self.env = env
        elif directory is not None:
            self.env = self._create_env(directory, **env_options)
        else:
            raise ValueError("Either 'directory' or 'env' must be provided")
        
        self._setup_env_defaults(self.env)
        self.context_processors = context_processors or []

    def _create_env(self, directory: (str | PathLike[str] | typing.Sequence
        [str | PathLike[str]]), **env_options: typing.Any
        ) ->jinja2.Environment:
        loader = jinja2.FileSystemLoader(directory)
        env = jinja2.Environment(loader=loader, **env_options)
        return env

    def _setup_env_defaults(self, env: jinja2.Environment) ->None:
        @pass_context
        def url_for(context: dict[str, typing.Any], name: str, **path_params: typing.Any) -> URL:
            request = context["request"]
            return request.url_for(name, **path_params)
        
        env.globals.setdefault("url_for", url_for)

    def get_template(self, name: str) ->jinja2.Template:
        return self.env.get_template(name)

    @typing.overload
    def TemplateResponse(self, request: Request, name: str, context: (dict[
        str, typing.Any] | None)=None, status_code: int=200, headers: (
        typing.Mapping[str, str] | None)=None, media_type: (str | None)=
        None, background: (BackgroundTask | None)=None) ->_TemplateResponse:
        ...

    @typing.overload
    def TemplateResponse(self, name: str, context: (dict[str, typing.Any] |
        None)=None, status_code: int=200, headers: (typing.Mapping[str, str
        ] | None)=None, media_type: (str | None)=None, background: (
        BackgroundTask | None)=None) ->_TemplateResponse:
        ...

    def TemplateResponse(self, *args: typing.Any, **kwargs: typing.Any
        ) ->_TemplateResponse:
        # Handle both calling conventions
        if args and isinstance(args[0], Request):
            # New API: TemplateResponse(request, name, ...)
            request = args[0]
            name = args[1]
            context = kwargs.get("context") if len(args) <= 2 else args[2]
            if context is None:
                context = {}
            context.setdefault("request", request)
            
            # Extract other parameters
            status_code = kwargs.get("status_code", 200)
            headers = kwargs.get("headers")
            media_type = kwargs.get("media_type")
            background = kwargs.get("background")
        else:
            # Legacy API: TemplateResponse(name, context, ...)
            if args:
                name = args[0]
                context = args[1] if len(args) > 1 else kwargs.get("context")
            else:
                name = kwargs["name"]
                context = kwargs.get("context")
            
            if context is None:
                context = {}
            
            # Issue deprecation warning if request not in context
            if "request" not in context:
                warnings.warn(
                    "The `TemplateResponse` method should be called with a `request` "
                    "parameter. The legacy calling convention without a `request` "
                    "parameter is deprecated.",
                    DeprecationWarning,
                    stacklevel=2,
                )
            
            status_code = kwargs.get("status_code", 200)
            headers = kwargs.get("headers")
            media_type = kwargs.get("media_type")
            background = kwargs.get("background")
        
        # Apply context processors
        if "request" in context:
            for processor in self.context_processors:
                context.update(processor(context["request"]))
        
        # Get template and create response
        template = self.get_template(name)
        return _TemplateResponse(
            template,
            context,
            status_code=status_code,
            headers=headers,
            media_type=media_type,
            background=background,
        )
