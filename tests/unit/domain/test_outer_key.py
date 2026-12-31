"""确定性外层密钥派生。"""

from guanxing.domain.keys.outer import derive_outer_key


def test_known_outer_key_vector() -> None:
    assert derive_outer_key('12345678901', '0123456789abcdef') == '0ceb4820885f548e'


def test_outer_key_inputs_are_trimmed() -> None:
    assert derive_outer_key(' 12345678901 ', ' 0123456789abcdef ') == '0ceb4820885f548e'
