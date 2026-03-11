from __future__ import annotations

import typing
from dataclasses import dataclass, field
from enum import Enum
from tempfile import SpooledTemporaryFile
from urllib.parse import unquote_plus

from starlette.datastructures import FormData, Headers, UploadFile

if typing.TYPE_CHECKING:
    import multipart
    from multipart.multipart import MultipartCallbacks, QuerystringCallbacks, parse_options_header
else:
    try:
        try:
            import python_multipart as multipart
            from python_multipart.multipart import parse_options_header
        except ModuleNotFoundError:  # pragma: no cover
            import multipart
            from multipart.multipart import parse_options_header
    except ModuleNotFoundError:  # pragma: no cover
        multipart = None
        parse_options_header = None


class FormMessage(Enum):
    FIELD_START = 1
    FIELD_NAME = 2
    FIELD_DATA = 3
    FIELD_END = 4
    END = 5


@dataclass
class MultipartPart:
    content_disposition: bytes | None = None
    field_name: str = ""
    data: bytearray = field(default_factory=bytearray)
    file: UploadFile | None = None
    item_headers: list[tuple[bytes, bytes]] = field(default_factory=list)


def _user_safe_decode(src: bytes | bytearray, codec: str) -> str:
    try:
        return src.decode(codec)
    except (UnicodeDecodeError, LookupError):
        return src.decode("latin-1")


class MultiPartException(Exception):
    def __init__(self, message: str) -> None:
        self.message = message


class FormParser:
    def __init__(self, headers: Headers, stream: typing.AsyncGenerator[bytes, None]) -> None:
        assert multipart is not None, "The `python-multipart` library must be installed to use form parsing."
        self.headers = headers
        self.stream = stream
        self.messages: list[tuple[FormMessage, bytes]] = []

    def on_field_start(self) -> None:
        message = (FormMessage.FIELD_START, b"")
        self.messages.append(message)

    def on_field_name(self, data: bytes, start: int, end: int) -> None:
        message = (FormMessage.FIELD_NAME, data[start:end])
        self.messages.append(message)

    def on_field_data(self, data: bytes, start: int, end: int) -> None:
        message = (FormMessage.FIELD_DATA, data[start:end])
        self.messages.append(message)

    def on_field_end(self) -> None:
        message = (FormMessage.FIELD_END, b"")
        self.messages.append(message)

    def on_end(self) -> None:
        message = (FormMessage.END, b"")
        self.messages.append(message)

    async def parse(self) -> FormData:
        # Callbacks dictionary.
        callbacks: QuerystringCallbacks = {
            "on_field_start": self.on_field_start,
            "on_field_name": self.on_field_name,
            "on_field_data": self.on_field_data,
            "on_field_end": self.on_field_end,
            "on_end": self.on_end,
        }

        # Create the parser.
        parser = multipart.QuerystringParser(callbacks)
        field_name = b""
        field_value = b""

        items: list[tuple[str, str | UploadFile]] = []

        # Feed the parser with data from the request.
        async for chunk in self.stream:
            if chunk:
                parser.write(chunk)
            else:
                parser.finalize()
            messages = list(self.messages)
            self.messages.clear()
            for message_type, message_bytes in messages:
                if message_type == FormMessage.FIELD_START:
                    field_name = b""
                    field_value = b""
                elif message_type == FormMessage.FIELD_NAME:
                    field_name += message_bytes
                elif message_type == FormMessage.FIELD_DATA:
                    field_value += message_bytes
                elif message_type == FormMessage.FIELD_END:
                    name = unquote_plus(field_name.decode("latin-1"))
                    value = unquote_plus(field_value.decode("latin-1"))
                    items.append((name, value))

        return FormData(items)


class MultiPartParser:
    max_file_size = 1024 * 1024
    max_part_size = 1024 * 1024

    def __init__(self, headers: Headers, stream: typing.AsyncGenerator[
        bytes, None], *, max_files: (int | float)=1000, max_fields: (int |
        float)=1000) ->None:
        """TODO: Implement this function"""
        assert multipart is not None, "The `python-multipart` library must be installed to use form parsing."
        self.headers = headers
        self.stream = stream
        self.max_files = max_files
        self.max_fields = max_fields
        
        self._current_part = MultipartPart()
        self._current_header_field = bytearray()
        self._current_header_value = bytearray()
        self._charset = "utf-8"
        
        self.items: list[tuple[str, str | UploadFile]] = []
        self._file_parts_to_write: list[tuple[MultipartPart, bytes]] = []
        self._file_parts_to_finish: list[MultipartPart] = []
        self._files_to_close_on_error: list[UploadFile] = []
        
        self._num_files = 0
        self._num_fields = 0

    def on_part_begin(self) ->None:
        """TODO: Implement this function"""
        self._current_part = MultipartPart()

    def on_part_data(self, data: bytes, start: int, end: int) ->None:
        """TODO: Implement this function"""
        chunk = data[start:end]
        
        if self._current_part.file is not None:
            # It's a file upload
            self._file_parts_to_write.append((self._current_part, chunk))
            if self._current_part.file._file.tell() + len(chunk) > self.max_file_size:
                raise MultiPartException(f"File size exceeds max_file_size limit")
        else:
            # It's a regular field
            self._current_part.data.extend(chunk)
            if len(self._current_part.data) > self.max_part_size:
                raise MultiPartException(f"Part size exceeds max_part_size limit")

    def on_part_end(self) ->None:
        """TODO: Implement this function"""
        field_name = self._current_part.field_name
        
        if self._current_part.file is not None:
            # File upload
            self._file_parts_to_finish.append(self._current_part)
            self.items.append((field_name, self._current_part.file))
        else:
            # Regular field
            value = _user_safe_decode(self._current_part.data, self._charset)
            self.items.append((field_name, value))

    def on_header_field(self, data: bytes, start: int, end: int) ->None:
        """TODO: Implement this function"""
        self._current_header_field.extend(data[start:end])

    def on_header_value(self, data: bytes, start: int, end: int) ->None:
        """TODO: Implement this function"""
        self._current_header_value.extend(data[start:end])

    def on_header_end(self) ->None:
        """TODO: Implement this function"""
        field = bytes(self._current_header_field)
        value = bytes(self._current_header_value)
        
        self._current_part.item_headers.append((field, value))
        
        self._current_header_field = bytearray()
        self._current_header_value = bytearray()

    def on_headers_finished(self) ->None:
        """TODO: Implement this function"""
        # Process headers to determine field name and whether it's a file
        for header_field, header_value in self._current_part.item_headers:
            if header_field.lower() == b"content-disposition":
                self._current_part.content_disposition = header_value
                _, options = parse_options_header(header_value)
                
                # Get field name
                if b"name" in options:
                    name = options[b"name"]
                    if isinstance(name, bytes):
                        self._current_part.field_name = name.decode("latin-1")
                    else:
                        self._current_part.field_name = name
                
                # Check if it's a file upload
                if b"filename" in options:
                    # It's a file
                    self._num_files += 1
                    if self._num_files > self.max_files:
                        raise MultiPartException(f"Too many files. Maximum is {self.max_files}")
                    
                    filename = options[b"filename"]
                    if isinstance(filename, bytes):
                        filename = filename.decode("latin-1")
                    
                    # Get content-type if present
                    content_type = None
                    for hf, hv in self._current_part.item_headers:
                        if hf.lower() == b"content-type":
                            content_type = hv.decode("latin-1")
                            break
                    
                    # Create upload file
                    file = SpooledTemporaryFile(max_size=self.max_file_size)
                    self._current_part.file = UploadFile(
                        file=file,
                        filename=filename,
                        headers=Headers(raw=self._current_part.item_headers)
                    )
                    self._files_to_close_on_error.append(self._current_part.file)
                else:
                    # Regular field
                    self._num_fields += 1
                    if self._num_fields > self.max_fields:
                        raise MultiPartException(f"Too many fields. Maximum is {self.max_fields}")

    def on_end(self) ->None:
        """TODO: Implement this function"""
        pass

    async def parse(self) ->FormData:
        _, params = parse_options_header(self.headers['Content-Type'])
        charset = params.get(b'charset', 'utf-8')
        if isinstance(charset, bytes):
            charset = charset.decode('latin-1')
        self._charset = charset
        try:
            boundary = params[b'boundary']
        except KeyError:
            raise MultiPartException('Missing boundary in multipart.')
        callbacks: MultipartCallbacks = {'on_part_begin': self.
            on_part_begin, 'on_part_data': self.on_part_data, 'on_part_end':
            self.on_part_end, 'on_header_field': self.on_header_field,
            'on_header_value': self.on_header_value, 'on_header_end': self.
            on_header_end, 'on_headers_finished': self.on_headers_finished,
            'on_end': self.on_end}
        parser = multipart.MultipartParser(boundary, callbacks)
        try:
            async for chunk in self.stream:
                parser.write(chunk)
                for part, data in self._file_parts_to_write:
                    assert part.file
                    await part.file.write(data)
                for part in self._file_parts_to_finish:
                    assert part.file
                    await part.file.seek(0)
                self._file_parts_to_write.clear()
                self._file_parts_to_finish.clear()
        except MultiPartException as exc:
            for file in self._files_to_close_on_error:
                file.close()
            raise exc
        parser.finalize()
        return FormData(self.items)
