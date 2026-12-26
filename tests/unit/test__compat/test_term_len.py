import pytest

from click._compat import term_len

ESC = "\033"


@pytest.mark.parametrize(
    ("text", "visible"),
    [
        ("", 0),
        ("plain", 5),
        (f"{ESC}[31mred{ESC}[0m", 3),
        (f"{ESC}[38;2;1;2;3mrgb{ESC}[0m", 3),
        (f"{ESC}[38:2:1:2:3mrgb{ESC}[0m", 3),
        (f"{ESC}[<0;1;1Mx{ESC}[<0;1;1m", 1),
        (f"{ESC}[0 qq", 1),
        (f"{ESC}[?25lvisible{ESC}[?25h", 7),
        (f"{ESC}[1m{ESC}[4m{ESC}[31mhello{ESC}[0m", 5),
    ],
)
def test_term_len(text, visible):
    assert term_len(text) == visible
