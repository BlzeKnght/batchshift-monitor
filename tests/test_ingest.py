import pytest

from batchshift.ingest import MAX_BYTES, MAX_COLUMNS, MAX_ROWS, InputError, parse_csv


def test_quoted_unicode_csv_with_bom_and_crlf():
    batch = parse_csv('\ufeff city ,tag\r\n"Kuala Lumpur","yes,no"\r\n\r\n')
    assert batch.columns == {"city": ["Kuala Lumpur"], "tag": ["yes,no"]}
    assert batch.rows == 1


@pytest.mark.parametrize(
    "text",
    [
        "",
        "x\n",
        "x,x\n1,2",
        " ,x\n1,2",
        "a,b\n1",
        "a\n1,2",
        'a\n"unclosed',
        "a\n\x00",
        "a\n" + "z" * 257,
        "x" * (MAX_BYTES + 1),
        "a\n" + "x\n" * (MAX_ROWS + 1),
        ",".join(map(str, range(MAX_COLUMNS + 1))),
        "x\n\ud800",
        None,
    ],
)
def test_invalid_csv(text):
    with pytest.raises(InputError):
        parse_csv(text)
