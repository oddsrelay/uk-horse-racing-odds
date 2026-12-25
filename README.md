# UK horse racing odds as CSV files

A small dataset of UK and Irish horse racing odds in plain CSV files: the price on each horse to win at 51 bookmakers,
for one recorded Saturday. It needs no key and no sign-up. With a key for the [OddsRelay][home] API, one short Python
program writes the same files for today's races.

**Recording, not live: Saturday 12 December 2026.** This is the 14:25 at Cheltenham, with the last price before the off
at 6 of the 51 bookmakers:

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
| [price-changes-2026-12-12.csv](data/price-changes-2026-12-12.csv) | 175,979 | Each bookmaker's first price of the day on each horse, then a row each time that it changed. At 12 MB it is too large for GitHub to show, but it downloads the same way |
| [each-way-terms-2026-12-12.csv](data/each-way-terms-2026-12-12.csv) | 1,840 | Each bookmaker's each-way terms on each race |

To open one in Excel or Numbers, press its name, then **Download raw file**.

The day has a board of prices every ten minutes from 07:00 to 18:00, for Cheltenham, Fairyhouse, Lingfield, Newcastle and
Wolverhampton. Times are UK times. Prices are decimal: 5.50 is 9/2.

| Column | What it is |
|---|---|
| `date`, `course`, `off` | The race. `off` is its advertised time |
| `horse` | Its name, without its country |
| `time` | The board that the price is from. In the first file that is the last one before the off. The four races after 18:00 have the prices of 18:00 |
| `Bet365` and the 50 beside it | The price at that bookmaker |
| `bookmaker`, `price` | In `price-changes`, the price from that time on. It stands until the next row for the same horse and bookmaker, and a blank there is a price that was taken down |
| `places`, `place_fraction` | 3 and 0.2 mean the first three places at a fifth of the odds. If a bookmaker has no row for a race, there are no terms here |
| `extra_place` | `True` when the bookmaker marks those places as an extra-place offer |

**A blank means that there is no price here.** The bookmaker may have had none, or it is one of the prices that the
recording leaves out (below).

To see one horse at every bookmaker through the day, carry each price forward until it changes:

```python
changes = pd.read_csv("https://raw.githubusercontent.com/oddsrelay/uk-horse-racing-odds/main/data/price-changes-2026-12-12.csv")
one = changes[changes["horse"] == "Sans Bruit"].fillna({"price": 0})  # a blank is a price that was taken down
prices = one.pivot(index="time", columns="bookmaker", values="price").ffill().replace(0, float("nan"))
```

## What is not here

- Results, starting prices and an official list of non-runners. We don't hold them. [This comparison][data] says who sells
  them.
- Jockeys, trainers, form and the names of the races.
- Betfair and every other exchange.
- The 30 horses that came out of their races are left out of the first file. In `price-changes` they stop when half of
  the bookmakers or fewer still priced them, which is not the official time. A horse that came out after the last board
  is still in both.
- Some prices that we hold: William Hill, BetVictor, bookmakers that have closed or that we don't have all day, one that
  we have for less than half of the day on a race, prices far out of line with everybody else's, and prices left up on a
  horse that had come out.
- Doncaster, which was called off that day.

## Join your own results

Match them on the day, the course, the off time and the horse's name. `same` makes two spellings of a name agree, so
"We're Red And Blue", "WERE RED AND BLUE" and "Were Red And Blue (IRE)" are one horse. Your file needs the columns `date`,
`course`, `off` and `horse`, written as they are here. Results often have 2:25 for 14:25, so change that first.

```python
import re, unicodedata

def same(name):
    return re.sub(r"\(.*?\)|[^a-z0-9]", "", unicodedata.normalize("NFKD", name).lower())

results = pd.read_csv("my-results.csv")
for table in odds, results:
    table["course_key"] = table["course"].map(same)
    table["horse_key"] = table["horse"].map(same)
both = odds.merge(results, on=["date", "off", "course_key", "horse_key"], suffixes=("", "_yours"))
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
2. Run `python3 racing_odds.py --today` and paste your key when it asks. It doesn't ask when the key is in your
   environment as `ODDSRELAY_KEY`.

You get the British and Irish races still to run today, or the next day's when there are none, in the same three files in
`my-prices/`. The program asks what they cost first, which is free, and reads nothing above 50 tokens unless you raise
`--max-tokens`. On 25 December 2026 the next day's 77 races cost 16 tokens. Today's files have more bookmakers than the
recorded day, and prices far out of line are still in them.

Run it again later, and it adds the prices that have changed. A race keeps the last prices you read before its off. Run it
every ten minutes, and you record a day like this one. It reads its own files back, so edit a copy.

Starter and Pro are for personal use only. Showing live prices to other people needs Enterprise. A business can build on
the free trial first. [Plans][pricing]

## Past days

The API holds every price change that it has served in the UK and Ireland since 17 October 2026, at the bookmakers and at
Betfair, Smarkets and Matchbook. The free plan reads them too. You can ask for the board at a past moment, one race's
price changes, a day's closing lines, or a day of racing as one gzipped CSV file. The [historical odds guide][history]
shows the calls.

## More

- [A Betfair bot with bookmakers' prices](https://github.com/oddsrelay/examples/tree/main/flumine-bookmaker-prices): each
  runner's bookmaker prices beside Betfair's own, inside a flumine strategy. It places no orders.
- [odds-board](https://github.com/oddsrelay/odds-board): the same Saturday as an odds board on a web page of your own.
- [arbitrage-betting-finder](https://github.com/oddsrelay/arbitrage-betting-finder): arbitrage, price drops and extra
  places on the same Saturday, in Python.
- [Horse racing in the API][racing], and [a guide to reading it in Python][guide].

OddsRelay makes all of these, and sells the API. `make.py` made the files in `data/` from
[odds-board's recording](https://github.com/oddsrelay/odds-board/tree/main/recording), and `python3 -m unittest` runs the
tests.

## Licence

The files in `data/` are under [CC BY 4.0](data/LICENSE): use, change and share them, as long as you name OddsRelay with
a link to https://oddsrelay.io. The code is under the [MIT License](LICENSE). The prices you read with your own key come
under your OddsRelay plan.

18+. This is data, not betting advice. For help with gambling, see [GamCare](https://www.gamcare.org.uk) or call the
National Gambling Helpline on 0808 8020 133.

[badge]: https://colab.research.google.com/assets/colab-badge.svg
[notebook]: https://colab.research.google.com/github/oddsrelay/uk-horse-racing-odds/blob/main/uk_horse_racing_odds.ipynb
[home]: https://oddsrelay.io/?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[racing]: https://oddsrelay.io/sports/horse-racing?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[guide]: https://oddsrelay.io/blog/horse-racing-api-in-python?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[data]: https://oddsrelay.io/compare/horse-racing-apis?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[history]: https://oddsrelay.io/docs/guides/historical-odds?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[pricing]: https://oddsrelay.io/pricing?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
[signup]: https://app.oddsrelay.io/signup?utm_source=github&utm_medium=readme&utm_campaign=uk-horse-racing-odds
