# UK horse racing odds as CSV files

A small dataset of UK and Irish horse racing odds in plain CSV files: the price on each horse to win at 51 bookmakers,
for one recorded Saturday. It needs no key and no sign-up. With a key for the [OddsRelay][home] API, one short Python
program writes the same files for today's races.

**Recording, not live: Saturday 12 December 2026.** This is the 14:25 at Cheltenham, with the last price before the off
at 6 of the 50 bookmakers that had one:

| Horse | Bet365 | Betfred | Coral | Paddy Power | Sky Bet | Unibet |
|---|---:|---:|---:|---:|---:|---:|
| Calico | 5.00 | 5.00 | 5.00 | 5.00 | 4.50 | 5.00 |
| Jet Of Dreams | 8.50 | 8.50 | 8.00 | 8.50 | 8.00 | 8.50 |
| Matterhorn | 13.00 | 13.00 | 12.00 | 13.00 | 13.00 | 12.00 |
| Sans Bruit | 3.00 | 3.00 | 3.00 | 3.00 | 2.88 | 3.00 |
| We're Red And Blue | 2.75 | 2.75 | 2.75 | 2.62 | 2.62 | 2.75 |

All 40 races, in one line of pandas:

```python
import pandas as pd

odds = pd.read_csv("https://raw.githubusercontent.com/oddsrelay/uk-horse-racing-odds/main/data/horse-racing-odds-2026-12-12.csv")
```

[![Open in Colab][badge]][notebook] shows any race of that day as a table and any horse's price through the day, in your
browser.

## The files

| File | Rows | What it holds |
|---|---:|---|
| [horse-racing-odds-2026-12-12.csv](data/horse-racing-odds-2026-12-12.csv) | 392 | Open this one first. A row for each horse and a column for each bookmaker, with the last price before the off |
| [price-changes-2026-12-12.csv](data/price-changes-2026-12-12.csv) | 175,979 | Each bookmaker's first price of the day on each horse, then a row for each board on which it had changed. At 12 MB it is too large for GitHub to show, but it downloads the same way |
| [each-way-terms-2026-12-12.csv](data/each-way-terms-2026-12-12.csv) | 1,840 | Each bookmaker's each-way terms on each race, at the last board before the off |

To open one in Excel or Numbers, press its name, then the download arrow at the top right of the table. If Excel shows
`####` in a column, widen it.

The day has a board of prices every ten minutes from 07:00 to 18:00, for Cheltenham, Fairyhouse, Lingfield, Newcastle
and Wolverhampton. Times are UK times. Prices are decimal: 5.50 is 9/2.

| Column | What it is |
|---|---|
| `date`, `course`, `off` | The race. `off` is its advertised time |
| `horse` | Its name, without its country |
| `time` | The board that the price is from. In the first file that is the last one before the off. The four races after 18:00 have the prices of 18:00. Eight others were put back five minutes and keep their first time here, so four of them (11:40, 12:47 and 13:57 Lingfield, 15:10 Newcastle) have the prices of one board earlier than the last |
| `Bet365` and the 50 beside it | The price at that bookmaker |
| `bookmaker`, `price` | In `price-changes`, the price from that time on. It stands until the next row for the same horse and bookmaker. A blank there means no price here from that time on |
| `places`, `place_fraction` | 3 and 0.2 mean the first three places at a fifth of the odds. If a bookmaker has no row for a race, there are no terms here |
| `extra_place` | `True` when that is more places than the bookmaker's standard terms pay on the race |

**A blank means that there is no price here.** The bookmaker may have had none, or it is one of the prices that the
recording leaves out (below). In the first file, a bookmaker with no price on that last board is blank, even if it had
one before. Each bookmaker there has a price on every horse in a race or on none.

To see one horse at every bookmaker through the day, carry each price forward until it changes:

```python
changes = pd.read_csv("https://raw.githubusercontent.com/oddsrelay/uk-horse-racing-odds/main/data/price-changes-2026-12-12.csv")
one = changes[changes["horse"] == "Sans Bruit"].fillna({"price": 0})  # a blank means no price here from that time on
prices = one.pivot_table(index="time", columns="bookmaker", values="price", aggfunc="last")
prices = prices.ffill().replace(0, float("nan"))
```

## What is not here

- Results, starting prices and an official list of non-runners. We don't hold them. [This comparison][data] says who
  sells results and starting prices.
- Jockeys, trainers, form and the names of the races.
- Betfair and every other exchange.
- The 30 names that left their races are left out of the first file. 20 of them are at Fairyhouse: in Ireland
  bookmakers also price the reserves, and one that gets no run looks like a withdrawn horse. In `price-changes` all 30
  stop when half of the bookmakers or fewer still priced them, which is not the official time. A horse that came out
  after the last board is still in both.
- Some prices that we hold: those of a bookmaker recorded for only part of the day, such as William Hill or BetVictor,
  those far out of line with everybody else's, and those on a horse that had come out.
- Doncaster, which was called off that day.

## Join your own results

Match them on the day and the horse's name. No horse was in two races that day, so the course and the off can be written
in any way. `same` makes two spellings of a name agree: "We're Red And Blue", "WERE RED AND BLUE" and "Were Red And Blue
(IRE)" are one horse. Your file needs the columns `date`, written as 2026-12-12, and `horse`.

```python
import re, unicodedata

def same(name):
    return re.sub(r"\(.*?\)|[^a-z0-9]", "", unicodedata.normalize("NFKD", str(name)).lower())

results = pd.read_csv("my-results.csv")
for table in odds, results:
    table["horse_key"] = table["horse"].map(same)
both = odds.merge(results, on=["date", "horse_key"], suffixes=("", "_yours"))
print(len(both), "of your", len(results), "rows joined")
```

## Today's races

`racing_odds.py` needs [Python](https://www.python.org/downloads/) 3.9 or later and nothing else. Clone this repository,
or press Code and then Download ZIP. In its folder:

```sh
python3 racing_odds.py
```

That prints the race above and says where the files are. On Windows, type `py` where this says `python3`. For today's
races:

1. [Sign up][signup] and copy your key. Free gives you 50,000 tokens for 14 days, with no card, and then none until you
   choose a plan.
2. Run `python3 racing_odds.py --today` and paste your key when it asks.

You get the British and Irish races still to run today, or the next day's when there are none, in the same three files
in `my-prices/`. Now and then a race in Australia gets in, when the API leaves out its country. The program asks what they
cost first, which is free, and reads nothing above 50 tokens unless you raise `--max-tokens`. On 25 December 2026 the
next day's 77 races cost 16 tokens. Today's files have more bookmakers than the recorded day, and prices far out of line
are still in them. [Horse racing in the API][racing] shows the call behind them and a reply.

Run it again later, and it adds the prices that have changed. A race keeps the last prices you read before its off. One
that is put back moves to its new time, but its earlier rows in `price-changes` keep the old one. One that is called off
stays in. The program reads its own files back, so edit a copy.

To be asked for your key only once, keep it as `ODDSRELAY_KEY`. In a Mac or Linux terminal, type this, paste your key
and press Enter:

```sh
read -s ODDSRELAY_KEY; export ODDSRELAY_KEY
```

In PowerShell on Windows it is `$env:ODDSRELAY_KEY = Read-Host "Key"`.

The paid plans, Starter and Pro, are for personal use only. Showing live prices to other people needs Enterprise. A
business can build on the free trial first. [Plans][pricing]

## Past days

The API holds every price change that it has served in the UK and Ireland since 17 October 2026, at the bookmakers and
at Betfair, Smarkets and Matchbook. The free plan reads them too. You can ask for the board at a past moment, one race's
price changes, a day's closing lines, or a day of racing as one gzipped CSV file. The [historical odds guide][history]
shows the calls.

## More

- [A Betfair bot with bookmakers' prices](https://github.com/oddsrelay/examples/tree/main/flumine-bookmaker-prices):
  each runner's bookmaker prices beside Betfair's own, inside a flumine strategy. It places no orders.
- [odds-board](https://github.com/oddsrelay/odds-board): the same Saturday as an odds board on a web page of your own.
- [arbitrage-betting-finder](https://github.com/oddsrelay/arbitrage-betting-finder): arbitrage, price drops and extra
  places on the same Saturday, in Python.
- [odds-price-alerts](https://github.com/oddsrelay/odds-price-alerts): name a horse and a price, and it tells you once when a
  bookmaker has it. It plays the same Saturday.
- [A guide to the racing API in Python][guide], which posts a race's prices to Discord or Telegram.
- [Cheltenham Festival odds API][cheltenham]: when to expect each day's prices in March 2027, and seven past days at
  the course.

OddsRelay makes all of these, and sells the API. The files in `data/` come from [odds-board's
recording](https://github.com/oddsrelay/odds-board/tree/main/recording). `python3 -m unittest` runs the tests.

## Licence

The files in `data/` are under [CC BY 4.0](data/LICENSE): use, change and share them, as long as you name OddsRelay with
a link to https://oddsrelay.io. The code is under the [MIT License](LICENSE). The prices you read with your own key come
under your OddsRelay plan.

18+. This is data, not betting advice. For help with gambling, see [GamCare](https://www.gamcare.org.uk) or call
the National Gambling Helpline on 0808 8020 133.

[badge]: https://colab.research.google.com/assets/colab-badge.svg
[notebook]: https://colab.research.google.com/github/oddsrelay/uk-horse-racing-odds/blob/main/uk_horse_racing_odds.ipynb
[home]: https://oddsrelay.io/?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[racing]: https://oddsrelay.io/sports/horse-racing?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[guide]: https://oddsrelay.io/blog/horse-racing-api-in-python?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[cheltenham]: https://oddsrelay.io/sports/cheltenham?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[data]: https://oddsrelay.io/compare/horse-racing-apis?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[history]: https://oddsrelay.io/docs/guides/historical-odds?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[pricing]: https://oddsrelay.io/pricing?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[signup]: https://app.oddsrelay.io/signup?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
