# rsa-lint

[![tests](https://github.com/deny32324/rsa-lint/actions/workflows/tests.yml/badge.svg)](https://github.com/deny32324/rsa-lint/actions/workflows/tests.yml)

A small command-line linter for Google Ads **Responsive Search Ads**. Point it at a CSV or TSV
export (Google Ads Editor, a spreadsheet, your own script) and it reports text that Google will
reject or that is likely to be disapproved, before you upload anything.

Pure Python 3.10+, no dependencies.

## What it checks

| Rule | Severity | Description |
|---|---|---|
| `headline-too-long` | error | Headline longer than 30 characters |
| `description-too-long` | error | Description longer than 90 characters |
| `path-too-long` | error | Display path longer than 15 characters |
| `keyword-default-too-long` | error | `{KeyWord:default}` whose default text exceeds the field limit |
| `keyword-default-missing` | error | `{KeyWord:}` with no default text |
| `too-few-headlines` | error | Fewer than 3 headlines |
| `too-few-descriptions` | error | Fewer than 2 descriptions |
| `duplicate-headline` / `duplicate-description` | error | Same text as another field in the ad (case-insensitive) |
| `near-duplicate-headline` / `near-duplicate-description` | warning | Same text apart from punctuation, or the same words in a different order |
| `repeated-exclamation` | error | `!!` anywhere |
| `headline-exclamation` | warning | `!` in a headline (Google does not allow it there) |
| `excessive-caps` | warning | More than 60% of letters are capitals |
| `all-caps-word` | warning | A word of 4+ letters in ALL CAPS (short acronyms such as `USA` are fine) |
| `missing-final-url` | error | The `Final URL` column exists but is empty for this ad |

Lengths are counted the way Google counts them: one per character for Latin, Cyrillic, Greek
and so on; two for double-width characters (Chinese, Japanese, Korean, full-width forms).
Keyword insertion is measured by its default text, so `{KeyWord:Shoes} Sale` is 10 characters.

## Install

```bash
pip install git+https://github.com/deny32324/rsa-lint
```

## Usage

```bash
rsa-lint ads.csv
rsa-lint editor-export.tsv --errors-only
rsa-lint ads.csv --json > report.json
```

The input needs a header row. Recognised columns (case-insensitive):
`Campaign`, `Ad group`, `Headline 1` … `Headline 15`, `Description 1` … `Description 4`,
`Path 1`, `Path 2`, `Final URL` (or `Final URLs`). Other columns are ignored, and rows with no
headline or description text (keyword rows, campaign rows in an Editor export) are skipped.

The file format is detected automatically: UTF-8 (with or without BOM) or UTF-16 (the Google Ads
Editor default), separated by commas, semicolons or tabs.

### Options

| Option | Description |
|---|---|
| `--json` | Print the report as JSON instead of text |
| `--errors-only` | Hide warnings |
| `--strict` | Exit with code 1 when there are warnings too |
| `--delimiter {comma,semicolon,tab}` | Force the delimiter instead of detecting it |
| `--encoding ENCODING` | Force the encoding, e.g. `cp1251` |
| `--version` | Print the version |

Exit codes: `0` no errors, `1` errors found (or warnings with `--strict`), `2` file could not be read.
This makes it easy to use in CI or a pre-upload script.

## Example output

Running it on [`examples/ads.csv`](examples/ads.csv):

```text
$ rsa-lint examples/ads.csv
examples/ads.csv:3  Shoes / Trail
  warning Headline 2     headline-exclamation: Google disapproves '!' in headlines
  error   Headline 3     headline-too-long: 'BEST Trail Shoes For Every Runner Out There' is 43 chars (max 30)
  warning Headline 3     all-caps-word: ALL CAPS word(s): BEST
  error   Headline 4     keyword-default-too-long: keyword default text 'Waterproof Trail Running Shoes UK' is 33 chars (max 30)
  error   Description 1  repeated-exclamation: repeated '!' in 'Grip on any terrain!!'
  error   Path 1         path-too-long: 'trail-running-shoes' is 19 chars (max 15)
  warning Headline 2     near-duplicate-headline: same as Headline 1 except case/punctuation: 'trail shoes!'
  error   Final URL      missing-final-url: final URL is empty

examples/ads.csv:4  Обувь / Кроссовки
  error   Headline 1     headline-too-long: 'Кроссовки для бега со скидкой 30%' is 33 chars (max 30)

3 ad(s) checked: 6 error(s), 3 warning(s)
```

`examples/ads.csv:3` is the file and line number, so you can jump straight to the row.

## Contributing

Bug reports and pull requests are welcome. If Google rejects an ad that `rsa-lint` passed (or the
other way round), please open an issue with the text that was misjudged.

```bash
git clone https://github.com/deny32324/rsa-lint
cd rsa-lint
pip install -e . pytest
pytest -q
```

Please add a test for any new rule or bug fix, keep the tool free of runtime dependencies, and
keep it working on Python 3.10.

## License

[MIT](LICENSE)
