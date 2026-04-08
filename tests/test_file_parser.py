import os
import tempfile
import pytest


def test_parse_txt_returns_content():
    from backend.file_parser import parse_file

    with tempfile.NamedTemporaryFile(suffix=".txt", mode="w", delete=False, encoding="utf-8") as f:
        f.write("Hello research world")
        tmp_path = f.name

    try:
        result = parse_file(tmp_path, "text/plain")
        assert "Hello research world" in result
    finally:
        os.unlink(tmp_path)


def test_parse_unsupported_type_raises():
    from backend.file_parser import parse_file, UnsupportedFileTypeError

    with pytest.raises(UnsupportedFileTypeError):
        parse_file("some_file.xyz", "application/octet-stream")


def test_parse_txt_strips_excess_whitespace():
    from backend.file_parser import parse_file

    with tempfile.NamedTemporaryFile(suffix=".txt", mode="w", delete=False, encoding="utf-8") as f:
        f.write("  line one  \n\n\n  line two  \n")
        tmp_path = f.name

    try:
        result = parse_file(tmp_path, "text/plain")
        assert "line one" in result
        assert "line two" in result
        assert "\n\n\n" not in result
    finally:
        os.unlink(tmp_path)
