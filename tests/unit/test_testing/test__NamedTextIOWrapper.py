import gc
import io

from click.testing import _NamedTextIOWrapper


def test_wrapper_close_does_not_close_underlying_buffer():
    """Calling ``close()`` on the wrapper must leave the buffer open."""
    buf = io.BytesIO()
    wrapper = _NamedTextIOWrapper(buf, encoding="utf-8", name="t", mode="w")
    wrapper.write("hello")
    wrapper.flush()
    wrapper.close()
    assert not buf.closed
    assert buf.getvalue() == b"hello"


def test_wrapper_del_does_not_close_underlying_buffer():
    """Garbage-collecting the wrapper must leave the buffer open."""
    buf = io.BytesIO()
    wrapper = _NamedTextIOWrapper(buf, encoding="utf-8", name="t", mode="w")
    wrapper.write("world")
    wrapper.flush()
    del wrapper
    gc.collect()
    assert not buf.closed
    assert buf.getvalue() == b"world"


def test_multiple_wrappers_same_buffer():
    """Multiple wrappers on the same buffer can be closed independently."""
    buf = io.BytesIO()
    w1 = _NamedTextIOWrapper(buf, encoding="utf-8", name="a", mode="w")
    w2 = _NamedTextIOWrapper(buf, encoding="utf-8", name="b", mode="w")
    w1.write("one")
    w1.flush()
    w1.close()
    # buf survives, second wrapper can still write
    w2.write("two")
    w2.flush()
    w2.close()
    assert not buf.closed
    assert buf.getvalue() == b"onetwo"


def test_wrapper_preserves_name_and_mode():
    buf = io.BytesIO()
    wrapper = _NamedTextIOWrapper(buf, encoding="utf-8", name="<stdout>", mode="w")
    assert wrapper.name == "<stdout>"
    assert wrapper.mode == "w"
