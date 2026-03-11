from __future__ import annotations

import os
import typing
import warnings
from pathlib import Path


class undefined:
    pass


class EnvironError(Exception):
    pass


class Environ(typing.MutableMapping[str, str]):
    def __init__(self, environ: typing.MutableMapping[str, str] = os.environ):
        self._environ = environ
        self._has_been_read: set[str] = set()

    def __getitem__(self, key: str) -> str:
        self._has_been_read.add(key)
        return self._environ.__getitem__(key)

    def __setitem__(self, key: str, value: str) -> None:
        if key in self._has_been_read:
            raise EnvironError(f"Attempting to set environ['{key}'], but the value has already been read.")
        self._environ.__setitem__(key, value)

    def __delitem__(self, key: str) -> None:
        if key in self._has_been_read:
            raise EnvironError(f"Attempting to delete environ['{key}'], but the value has already been read.")
        self._environ.__delitem__(key)

    def __iter__(self) -> typing.Iterator[str]:
        return iter(self._environ)

    def __len__(self) -> int:
        return len(self._environ)


environ = Environ()

T = typing.TypeVar("T")


class Config:

    def __init__(self, env_file: (str | Path | None)=None, environ: typing.
        Mapping[str, str]=environ, env_prefix: str='') ->None:
        self.environ = environ
        self.env_prefix = env_prefix
        self.file_values: dict[str, str] = {}
        
        if env_file is not None:
            self.file_values = self._read_file(env_file)

    @typing.overload
    def __call__(self, key: str, *, default: None) ->(str | None):
        ...

    @typing.overload
    def __call__(self, key: str, cast: type[T], default: T=...) ->T:
        ...

    @typing.overload
    def __call__(self, key: str, cast: type[str]=..., default: str=...) ->str:
        ...

    @typing.overload
    def __call__(self, key: str, cast: typing.Callable[[typing.Any], T]=...,
        default: typing.Any=...) ->T:
        ...

    @typing.overload
    def __call__(self, key: str, cast: type[str]=..., default: T=...) ->(T |
        str):
        ...

    def __call__(self, key: str, cast: (typing.Callable[[typing.Any],
        typing.Any] | None)=None, default: typing.Any=undefined) ->typing.Any:
        return self.get(key, cast, default)

    def get(self, key: str, cast: (typing.Callable[[typing.Any], typing.Any
        ] | None)=None, default: typing.Any=undefined) ->typing.Any:
        # Construct the full key with prefix
        prefixed_key = self.env_prefix + key
        
        # Try to get value from environ first, then from file
        if prefixed_key in self.environ:
            value = self.environ[prefixed_key]
        elif key in self.file_values:
            value = self.file_values[key]
        else:
            # Value not found
            if default is not undefined:
                return default
            raise KeyError(f"Config key '{key}' not found")
        
        return self._perform_cast(key, value, cast)

    def _read_file(self, file_name: (str | Path)) ->dict[str, str]:
        file_path = Path(file_name)
        
        if not file_path.exists():
            return {}
        
        result: dict[str, str] = {}
        
        with open(file_path, 'r') as f:
            for line in f:
                line = line.strip()
                
                # Skip empty lines and comments
                if not line or line.startswith('#'):
                    continue
                
                # Parse key=value
                if '=' in line:
                    key, _, value = line.partition('=')
                    key = key.strip()
                    value = value.strip()
                    
                    # Remove quotes if present
                    if len(value) >= 2:
                        if (value[0] == '"' and value[-1] == '"') or \
                           (value[0] == "'" and value[-1] == "'"):
                            value = value[1:-1]
                    
                    result[key] = value
        
        return result

    def _perform_cast(self, key: str, value: typing.Any, cast: (typing.
        Callable[[typing.Any], typing.Any] | None)=None) ->typing.Any:
        if cast is None:
            return value
        
        # Handle bool specially
        if cast is bool:
            if isinstance(value, bool):
                return value
            if isinstance(value, str):
                lower_value = value.lower()
                if lower_value in ('true', '1', 'yes', 'on'):
                    return True
                elif lower_value in ('false', '0', 'no', 'off', ''):
                    return False
            raise ValueError(f"Cannot cast '{value}' to bool for key '{key}'")
        
        # Handle list specially
        if cast is list:
            if isinstance(value, list):
                return value
            if isinstance(value, str):
                if not value:
                    return []
                return [item.strip() for item in value.split(',')]
            raise ValueError(f"Cannot cast '{value}' to list for key '{key}'")
        
        # For other types, just call the cast function
        try:
            return cast(value)
        except (ValueError, TypeError) as e:
            raise ValueError(f"Cannot cast '{value}' to {cast} for key '{key}'") from e
