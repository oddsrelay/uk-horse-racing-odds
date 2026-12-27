---
license: cc-by-4.0
pretty_name: "UK horse racing odds dataset: prices by bookmaker, one day"
language:
- en
tags:
- horse-racing
- odds
- betting-odds
- bookmakers
- sports
- uk
- tabular
- timeseries
size_categories:
- 100K<n<1M
configs:
- config_name: horse-racing-odds
  data_files: horse-racing-odds-2026-12-12.csv
  default: true
- config_name: price-changes
  data_files: price-changes-2026-12-12.csv
- config_name: each-way-terms
  data_files: each-way-terms-2026-12-12.csv
---

# UK horse racing odds dataset: prices by bookmaker, one day

Horse racing data as three CSV files: the price on each horse to win at 51 bookmakers, in 40 UK and Irish races on Saturday 12 December 2026, and how those prices changed through the day.

**It has no results and no form.** It has no starting prices, jockeys or trainers either. To test anything against what won, [join your own results](https://github.com/oddsrelay/uk-horse-racing-odds#join-your-own-results) on the day and the horse's name.

**How it differs:** racing datasets usually hold the results and one price for each horse, its starting price or an average. This one holds each bookmaker's own price, by name.

It is a recording of one day, not live prices. OddsRelay made it, and sells the API that the prices come from.

## The files

- `horse-racing-odds-2026-12-12.csv` (392 rows): open this one first. A row for each horse and a column for each bookmaker, with the last price before the off.
- `price-changes-2026-12-12.csv` (175,979 rows): each bookmaker's first price of the day on each horse, then a row each time it had changed.
- `each-way-terms-2026-12-12.csv` (1,840 rows): each bookmaker's each-way terms on each race, as they were at the last price before the off.

They hold the prices every ten minutes from 07:00 to 18:00, at Cheltenham, Fairyhouse, Lingfield, Newcastle and Wolverhampton. Times are UK times. Prices are decimal: 5.50 is 9/2.

## The columns

- `date`, `course`, `off`: the race. `off` is its advertised time.
- `horse`: its name, without its country.
- `time`: the time of the price. In the first file it is the last one before the off, and 18:00 for the four races after that.
- `Bet365` and the 50 beside it: the price at that bookmaker.
- `bookmaker`, `price`: in `price-changes`, the price from that time on. It stands until the next row for the same horse and bookmaker.
- `places`, `place_fraction`: 3 and 0.2 mean the first three places at a fifth of the odds. Where a bookmaker has no row for a race, there are no terms here. The 17:00 at Wolverhampton, with three runners, has none at all, and the 12:05 at Cheltenham, with four, has them at three bookmakers.
- `extra_place`: `True` where that is more places than the bookmaker's standard terms pay on the race.

**A blank means that there is no price here.** The bookmaker may have had none, or it is one of those left out (below). In the first file, a bookmaker with no price at that last time is blank, even if it had one before, and each bookmaker has a price on every horse in a race or on none.

Eight races were put back five minutes and keep their first time here. For four of them (11:40, 12:47 and 13:57 at Lingfield, 15:10 at Newcastle), the last price in the first file is ten minutes older than it could be.

## What is left out

- Betfair and every other exchange.
- From the first file, the 30 names that left their races. 20 of them are at Fairyhouse: in Ireland bookmakers also price the reserves, and one that gets no run looks like a withdrawn horse. In `price-changes` all 30 stop when half of the bookmakers or fewer still priced them, which is not the official time. A horse that came out after the last prices is still in both.
- Some prices that we hold: those of a bookmaker recorded for only part of the day, such as William Hill or BetVictor, those far out of line with everybody else's, and those on a horse that had come out.
- An official list of non-runners, and the names of the races.

Every count here is of these files. None says how many bookmakers or races the OddsRelay API has.

## Open it

```python
import pandas as pd

odds = pd.read_csv("horse-racing-odds-2026-12-12.csv")
race = odds[(odds["course"] == "Cheltenham") & (odds["off"] == "14:25")]
print(race[["horse", "Bet365", "Sky Bet", "Unibet"]])
```

[The same files on GitHub](https://github.com/oddsrelay/uk-horse-racing-odds) come with [a notebook](https://colab.research.google.com/github/oddsrelay/uk-horse-racing-odds/blob/main/uk_horse_racing_odds.ipynb) that shows any race as a table and any horse's price through the day, in your browser.

## Today's races, and other days

[A short Python program](https://github.com/oddsrelay/uk-horse-racing-odds#todays-races) writes the same three files for today's races, with a key for the [OddsRelay API](https://oddsrelay.io/sports/horse-racing?utm_source=huggingface&utm_medium=readme&utm_campaign=uk-horse-racing-odds). [Sign up](https://app.oddsrelay.io/signup?utm_source=huggingface&utm_medium=readme&utm_campaign=uk-horse-racing-odds) for one: Free gives you 50,000 tokens for 14 days, with no card, and then none until you choose a plan. Starter and Pro are for personal use only. A business tests on the free trial and needs Enterprise.

For other days, the API holds every price change that it has served in the UK and Ireland since 17 October 2026. [The historical odds guide](https://oddsrelay.io/docs/guides/historical-odds?utm_source=huggingface&utm_medium=readme&utm_campaign=uk-horse-racing-odds) shows the calls.

## Licence

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): use, change and share the files, as long as you name OddsRelay with a link to https://oddsrelay.io.

18+. Prices move, and money can be lost. This is data, not betting advice. For help with gambling, see [GamCare](https://www.gamcare.org.uk) or call the National Gambling Helpline on 0808 8020 133.
