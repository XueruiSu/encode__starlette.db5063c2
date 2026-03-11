from __future__ import annotations

import inspect
import re
import typing

from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import BaseRoute, Host, Mount, Route

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover
    yaml = None  # type: ignore[assignment]


class OpenAPIResponse(Response):
    media_type = "application/vnd.oai.openapi"

    def render(self, content: typing.Any) -> bytes:
        assert yaml is not None, "`pyyaml` must be installed to use OpenAPIResponse."
        assert isinstance(content, dict), "The schema passed to OpenAPIResponse should be a dictionary."
        return yaml.dump(content, default_flow_style=False).encode("utf-8")


class EndpointInfo(typing.NamedTuple):
    path: str
    http_method: str
    func: typing.Callable[..., typing.Any]


_remove_converter_pattern = re.compile(r":\w+}")


class BaseSchemaGenerator:

    def get_schema(self, routes: list[BaseRoute]) ->dict[str, typing.Any]:
        """TODO: Implement this function"""
        return {}

    def get_endpoints(self, routes: list[BaseRoute]) ->list[EndpointInfo]:
        """
        Given the routes, yields the following information:

        - path
            eg: /users/
        - http_method
            one of 'get', 'post', 'put', 'patch', 'delete', 'options'
        - func
            method ready to extract the docstring
        """
        """TODO: Implement this function"""
        endpoints_info: list[EndpointInfo] = []
        
        def process_routes(routes: list[BaseRoute], path_prefix: str = "") -> None:
            for route in routes:
                if isinstance(route, Mount):
                    # Recursively process mounted routes
                    process_routes(route.routes, path_prefix + route.path)
                elif isinstance(route, Host):
                    # Recursively process host routes
                    process_routes(route.routes, path_prefix)
                elif isinstance(route, Route):
                    # Process regular routes
                    if route.methods:
                        path = self._remove_converter(path_prefix + route.path)
                        for method in route.methods:
                            method_lower = method.lower()
                            if method_lower in ['get', 'post', 'put', 'patch', 'delete', 'options']:
                                # Get the actual endpoint function
                                endpoint = route.endpoint
                                # If it's a class-based view, we need to get the appropriate method
                                if inspect.isclass(endpoint):
                                    func = getattr(endpoint, method_lower, None)
                                    if func is None:
                                        continue
                                else:
                                    func = endpoint
                                
                                endpoints_info.append(
                                    EndpointInfo(path=path, http_method=method_lower, func=func)
                                )
        
        process_routes(routes)
        return endpoints_info

    def _remove_converter(self, path: str) ->str:
        """
        Remove the converter from the path.
        For example, a route like this:
            Route("/users/{id:int}", endpoint=get_user, methods=["GET"])
        Should be represented as `/users/{id}` in the OpenAPI schema.
        """
        """TODO: Implement this function"""
        return _remove_converter_pattern.sub("}", path)

    def parse_docstring(self, func_or_method: typing.Callable[..., typing.Any]
        ) ->dict[str, typing.Any]:
        """
        Given a function, parse the docstring as YAML and return a dictionary of info.
        """
        """TODO: Implement this function"""
        docstring = inspect.getdoc(func_or_method)
        
        if not docstring:
            return {}
        
        if yaml is None:
            return {}
        
        try:
            parsed = yaml.safe_load(docstring)
            if isinstance(parsed, dict):
                return parsed
            return {}
        except Exception:
            return {}

    def OpenAPIResponse(self, request: Request) ->Response:
        """TODO: Implement this function"""
        routes = request.app.routes
        schema = self.get_schema(routes)
        return OpenAPIResponse(schema)


class SchemaGenerator(BaseSchemaGenerator):
    def __init__(self, base_schema: dict[str, typing.Any]) -> None:
        self.base_schema = base_schema

    def get_schema(self, routes: list[BaseRoute]) -> dict[str, typing.Any]:
        schema = dict(self.base_schema)
        schema.setdefault("paths", {})
        endpoints_info = self.get_endpoints(routes)

        for endpoint in endpoints_info:
            parsed = self.parse_docstring(endpoint.func)

            if not parsed:
                continue

            if endpoint.path not in schema["paths"]:
                schema["paths"][endpoint.path] = {}

            schema["paths"][endpoint.path][endpoint.http_method] = parsed

        return schema
