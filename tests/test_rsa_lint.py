import json
from pathlib import Path

import pytest

from rsa_lint.checks import Ad, ad_length, check_ad
from rsa_lint.cli import main
from rsa_lint.reader import decode, parse

EXAMPLE = Path(__file__).parent.parent / "examples" / "ads.csv"
GOOD_HEADS = {"Headline 1": "Running Shoes Sale", "Headline 2": "Free Delivery Today",
              "Headline 3": "Shop 200 Models"}
GOOD_DESCS = {"Description 1": "Lightweight shoes for every distance.",
              "Description 2": "Free returns within 30 days."}


def make_ad(**kw):
    base = dict(row=2, headlines=dict(GOOD_HEADS), descriptions=dict(GOOD_DESCS),
                final_url="https://example.com")
    for key in ("headlines", "descriptions"):
        base[key].update(kw.pop(key, {}))
    return Ad(**{**base, **kw})


def rules(ad):
    return {i.rule for i in check_ad(ad).issues}


def test_clean_ad_has_no_issues():
    assert check_ad(make_ad()).issues == []


@pytest.mark.parametrize("text,expected", [
    ("Hello", 5),
    ("Кроссовки", 9),            # Cyrillic counts 1 per char
    ("日本語", 6),                # CJK wide chars count 2
    ("ＡＢ", 4),                  # full-width Latin counts 2
    ("{KeyWord:Shoes} Sale", 10),  # keyword insertion counts default text
    ("é", 1),               # combining accent is not an extra char
])
def test_ad_length(text, expected):
    assert ad_length(text) == expected


def test_length_limits():
    ad = make_ad(headlines={"Headline 4": "x" * 31}, descriptions={"Description 3": "y" * 91},
                 paths={"Path 1": "z" * 16, "Path 2": "ok"})
    assert {"headline-too-long", "description-too-long", "path-too-long"} <= rules(ad)
    assert not rules(make_ad(headlines={"Headline 4": "x" * 30}))


def test_cjk_headline_over_limit():
    assert "headline-too-long" in rules(make_ad(headlines={"Headline 4": "日" * 16}))
    assert not rules(make_ad(headlines={"Headline 4": "日" * 15}))


def test_duplicate_and_near_duplicate_headlines():
    issues = check_ad(make_ad(headlines={"Headline 4": "running shoes sale",
                                         "Headline 5": "Free Delivery, Today!",
                                         "Headline 6": "Today Free Delivery"})).issues
    by_field = {i.field: (i.severity, i.rule) for i in issues if "duplicate" in i.rule}
    assert by_field["Headline 4"] == ("error", "duplicate-headline")
    assert by_field["Headline 5"] == ("warning", "near-duplicate-headline")
    assert by_field["Headline 6"] == ("warning", "near-duplicate-headline")


def test_too_few_headlines_and_descriptions():
    ad = Ad(row=2, headlines={"Headline 1": "One", "Headline 2": "Two", "Headline 3": " "},
            descriptions={"Description 1": "Only one."}, final_url="https://x.io")
    assert {"too-few-headlines", "too-few-descriptions"} <= rules(ad)


def test_capitalization_and_exclamation():
    assert "all-caps-word" in rules(make_ad(headlines={"Headline 4": "FREE Shipping"}))
    assert "excessive-caps" in rules(make_ad(descriptions={"Description 3": "BUY SHOES NOW TODAY"}))
    assert "all-caps-word" not in rules(make_ad(headlines={"Headline 4": "Shoes in USA"}))
    assert "repeated-exclamation" in rules(make_ad(descriptions={"Description 3": "Buy now!!"}))
    assert "headline-exclamation" in rules(make_ad(headlines={"Headline 4": "Buy now!"}))


def test_keyword_insertion_default():
    ad = make_ad(headlines={"Headline 4": "{KeyWord:Waterproof Trail Running Shoes UK}",
                            "Headline 5": "{keyword:} Sale"})
    assert {"keyword-default-too-long", "keyword-default-missing"} <= rules(ad)
    assert "headline-too-long" not in rules(ad)


def test_missing_final_url_only_when_column_present():
    assert "missing-final-url" in rules(make_ad(final_url=""))
    assert "missing-final-url" not in rules(make_ad(final_url=None))


def test_parse_semicolon_and_skip_non_ad_rows():
    text = "Campaign;Ad group;Keyword;Headline 1;Description 1\nC;G;shoes;;\nC;G;;Hi;There\n"
    ads = parse(text)
    assert len(ads) == 1 and ads[0].row == 3
    assert ads[0].headlines == {"Headline 1": "Hi"} and ads[0].final_url is None


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "utf-16-le"])
def test_decode_tsv_encodings(encoding):
    text = "Campaign\tHeadline 1\tFinal URL\nОбувь\tКроссовки\t\n"
    ads = parse(decode(text.encode(encoding)))
    assert ads[0].campaign == "Обувь" and ads[0].headlines["Headline 1"] == "Кроссовки"
    assert ads[0].final_url == ""


def test_cli_text_report_and_exit_code(capsys):
    assert main([str(EXAMPLE)]) == 1
    out = capsys.readouterr().out
    assert "Shoes / Trail" in out and "keyword-default-too-long" in out
    assert "3 ad(s) checked" in out


def test_cli_json(tmp_path, capsys):
    f = tmp_path / "ok.csv"
    f.write_text("Headline 1,Headline 2,Headline 3,Description 1,Description 2\n"
                 "A shoe,B shoe,C shoe,Desc one.,Desc two FREE\n", encoding="utf-8")
    assert main(["--json", str(f)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["errors"] == 0 and data["warnings"] == 1
    assert main(["--strict", str(f)]) == 1
    assert main(["--errors-only", "--strict", str(f)]) == 0


def test_cli_missing_file(capsys):
    assert main(["does-not-exist.csv"]) == 2
