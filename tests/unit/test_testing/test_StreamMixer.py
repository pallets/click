import gc

from click.testing import _NamedTextIOWrapper
from click.testing import StreamMixer


def test_mixer_buffers_survive_wrapper_gc():
    """After wrappers are garbage-collected, mixer buffers remain open."""
    mixer = StreamMixer()
    out_w = _NamedTextIOWrapper(
        mixer.stdout, encoding="utf-8", name="<stdout>", mode="w"
    )
    err_w = _NamedTextIOWrapper(
        mixer.stderr, encoding="utf-8", name="<stderr>", mode="w"
    )
    out_w.write("out")
    out_w.flush()
    err_w.write("err")
    err_w.flush()

    del out_w, err_w
    gc.collect()

    assert not mixer.stdout.closed
    assert not mixer.stderr.closed
    assert not mixer.output.closed
    assert mixer.stdout.getvalue() == b"out"
    assert mixer.stderr.getvalue() == b"err"
    assert mixer.output.getvalue() == b"outerr"


def test_no_streammixer_del():
    """``StreamMixer`` should not have a ``__del__`` method.

    A ``__del__`` used to close buffers that logging still referenced.
    """
    has_del = hasattr(StreamMixer, "__del__")
    if has_del:
        assert StreamMixer.__del__ is object.__del__  # type: ignore[attr-defined]
