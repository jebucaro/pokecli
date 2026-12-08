"""Tests for the stdout/stderr safety net installed at CLI startup.

A redirected Windows stdout encodes with the ANSI code page (cp1252) and
errors="strict", so one character the codec cannot encode, from PokeAPI data or
a stray glyph, raised UnicodeEncodeError and turned a successful command into
exit 1. The safety net swaps strict for "replace" and leaves the encoding alone.
"""

import io

from pokecli._stdio import make_output_safe


def _strict_cp1252() -> tuple[io.TextIOWrapper, io.BytesIO]:
    buf = io.BytesIO()
    return io.TextIOWrapper(buf, encoding="cp1252", errors="strict"), buf


def test_unencodable_text_is_replaced_instead_of_raising(monkeypatch):
    stream, buf = _strict_cp1252()
    monkeypatch.setattr("sys.stdout", stream)
    make_output_safe()
    stream.write("ok \u2713\u2192 done")
    stream.flush()
    assert buf.getvalue().decode("cp1252") == "ok ?? done"


def test_encoding_is_kept_so_ascii_fallbacks_still_apply(monkeypatch):
    stream, _ = _strict_cp1252()
    monkeypatch.setattr("sys.stdout", stream)
    make_output_safe()
    assert stream.encoding == "cp1252"
    assert stream.errors == "replace"


def test_both_stdout_and_stderr_are_covered(monkeypatch):
    out, _ = _strict_cp1252()
    err, _ = _strict_cp1252()
    monkeypatch.setattr("sys.stdout", out)
    monkeypatch.setattr("sys.stderr", err)
    make_output_safe()
    assert (out.errors, err.errors) == ("replace", "replace")


def test_non_strict_handlers_are_kept(monkeypatch):
    # stderr defaults to backslashreplace, which already never raises
    buf = io.BytesIO()
    err = io.TextIOWrapper(buf, encoding="cp1252", errors="backslashreplace")
    monkeypatch.setattr("sys.stderr", err)
    make_output_safe()
    assert err.errors == "backslashreplace"


def test_missing_and_non_wrapper_streams_are_left_alone(monkeypatch):
    # pythonw sets the standard streams to None; test runners swap in StringIO
    text = io.StringIO()
    monkeypatch.setattr("sys.stdout", None)
    monkeypatch.setattr("sys.stderr", text)
    make_output_safe()  # must not raise
    assert text.errors is None  # untouched: StringIO has no codec to relax
