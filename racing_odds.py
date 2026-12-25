"""UK and Irish horse racing odds as CSV files: each bookmaker's price on each horse to win.

    python3 racing_odds.py            one race of the recorded day, and where its files are. This needs no key
    python3 racing_odds.py --today    the same three files for today's races, with your OddsRelay key

Run --today again later, and it adds the prices that have changed. A race keeps the last prices read before its off.
It needs Python 3.9 or later, and nothing else.
"""
import argparse
import csv
import getpass
import gzip
import json
import os
import re
import ssl
import sys
import time
import unicodedata
import zlib
from collections import Counter
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
RACE = ["date", "course", "off"]
TERMS = ["places", "place_fraction", "extra_place"]
FILES = {
    "horse-racing-odds": "a row for each horse and a column for each bookmaker: the last price read before the off",
    "price-changes": "each bookmaker's first price on each horse, then a row for each look that found it changed",
    "each-way-terms": "each bookmaker's each-way places and fraction on each race, at the last look before the off",
}
SHOWN = ["Bet365", "Betfred", "Coral", "Paddy Power", "Sky Bet", "Unibet"]  # in the table that it prints
API = "https://api.oddsrelay.io"
TRUST = ssl.create_default_context()
if sys.platform == "darwin" and Path("/etc/ssl/cert.pem").exists():  # Python from python.org can come without any
    TRUST.load_verify_locations("/etc/ssl/cert.pem")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--today", action="store_true", help="today's races. It asks for your key if it can't find it")
    parser.add_argument("--max-tokens", metavar="N", type=int, default=50, help="read nothing that costs more (50)")
    args, other = parser.parse_known_args(argv)
    if other:  # it may be a key, so it isn't printed
        parser.error("those are all the options. If you typed your key, leave it out: --today asks for it")
    if args.today:
        show(*today(find_key(), args.max_tokens))
        return
    print("Recording, not live: Saturday 12 December 2026. Prices by OddsRelay (https://oddsrelay.io), CC BY 4.0.\n")
    show(HERE / "data", ("2026-12-12", "Cheltenham", "14:25"))
    print("\nFor today's races, add --today. It asks for a key, from https://app.oddsrelay.io/signup")


def show(folder, race):
    """Print one race at a few of the bookmakers, and say where the files are."""
    odds = load(folder / f"horse-racing-odds-{race[0]}.csv", [*RACE, "horse"])
    horses = {key[3]: row for key, row in odds.items() if key[:3] == race}
    if not horses:
        sys.exit(f"There are no prices for {race[2]} {race[1]} in {folder}. The recorded day's files are at "
                 "https://github.com/oddsrelay/uk-horse-racing-odds")
    there = {name for row in horses.values() for name in row} - {"time"}
    shown = [name for name in SHOWN if name in there] or sorted(there)[:6]
    wide = max(map(len, horses))
    print(f"{race[2]} {race[1]}, {race[0]}. The last prices, at {len(shown)} of {len(there)} bookmakers:\n")
    print("  ".join(["".ljust(wide), *(name.rjust(6) for name in shown)]))
    for horse, row in horses.items():
        prices = [f"{float(row[name]):.2f}" if name in row else "" for name in shown]
        print("  ".join([horse.ljust(wide), *(p.rjust(max(6, len(name))) for p, name in zip(prices, shown))]).rstrip())
    print(f"\nAll of them are in {folder}")
    for name, what in FILES.items():
        print(f"  {name}-{race[0]}.csv\n    {what}")


# ---- the three files ------------------------------------------------------------------------------------------------

def add(odds, terms, now, races):
    """Put one moment's prices into the two tables. It returns a row for each price that is new or has changed.

    odds    {(date, course, off, horse): {"time": when these prices were read, bookmaker: price}}
    terms   {(date, course, off, bookmaker): {"places", "place_fraction", "extra_place"}}
    races   {(date, course, off): ({horse: {bookmaker: price}}, {bookmaker: its three terms})}

    A race that was put back comes with a new off. Its old one is no longer in races, and at least half of the horses
    it had are in the new one.
    """
    changes = []
    for race, (horses, each_way) in races.items():
        names, gone = {same(horse) for horse in horses}, {}
        for key in odds:
            if key[:2] == race[:2] and key[:3] not in races:
                gone.setdefault(key[:3], []).append(same(key[3]) in names)
        was = {race, *(old for old, here in gone.items() if 2 * sum(here) >= len(here))}
        before = {key[3]: odds.pop(key) for key in list(odds) if key[:3] in was}
        spelt = {same(horse): horse for horse in before}  # as it was the first time
        horses = {spelt.get(same(horse), horse): prices for horse, prices in horses.items()}
        for horse in sorted({*before, *horses}):
            old, new = before.get(horse, {}), horses.get(horse, {})
            for bookmaker in sorted({*old, *new} - {"time"}, key=str.lower):
                if old.get(bookmaker) != new.get(bookmaker):
                    changes.append([*race, horse, bookmaker, now, new.get(bookmaker)])
            if new:
                odds[(*race, horse)] = {"time": now, **new}
        for key in [key for key in terms if key[:3] in was]:
            del terms[key]
        terms.update({(*race, bookmaker): dict(zip(TERMS, row)) for bookmaker, row in each_way.items()})
    return changes


def same(name):
    """One form for a horse's spellings: "Bobbi's Beauty", "BOBBIS BEAUTY" and "Bobbis Beauty (IRE)" are one horse."""
    return re.sub(r"\(.*?\)|#.*|[^a-z0-9]", "", unicodedata.normalize("NFKD", name).lower())


def save(folder, date, odds, terms, changes):
    """Add the changes to the end of their file, then write the other two again."""
    path = folder / f"price-changes-{date}.csv"
    started = path.exists()
    with open(path, "a", newline="", encoding="utf-8") as file:
        out = csv.writer(file, lineterminator="\n")
        out.writerows(changes if started else [[*RACE, "horse", "bookmaker", "time", "price"], *changes])
    bookmakers = sorted({name for row in odds.values() for name in row} - {"time"}, key=str.lower)
    for name, last, columns, table in [("horse-racing-odds", "horse", ["time", *bookmakers], odds),
                                       ("each-way-terms", "bookmaker", TERMS, terms)]:
        part = folder / f"{name}-{date}.part"
        with open(part, "w", newline="", encoding="utf-8") as file:
            out = csv.writer(file, lineterminator="\n")
            out.writerow([*RACE, last, *columns])
            for key in sorted(table, key=lambda key: (key[2], key[1], key[3].lower())):
                out.writerow([*key, *(table[key].get(column) for column in columns)])
        os.replace(part, part.with_suffix(".csv"))  # so that a stop half way leaves the old file whole


def load(path, keys):
    """A table as it was saved, without its blanks. It is empty if there is no such file yet."""
    table = {}
    if path.exists():
        with open(path, newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                key = tuple(row.pop(name) for name in keys)
                table[key] = {name: cell for name, cell in row.items() if cell}
    return table


# ---- today's races --------------------------------------------------------------------------------------------------

# The API's races don't say which country they are in, so these are the courses of Britain, then the courses of Ireland
COURSES = re.compile(
    "(The )?(Aintree|Ascot|Ayr|Bangor|Bath|Beverley|Brighton|Carlisle|Cartmel|Catterick|Chelmsford|Cheltenham|Chepstow|"
    "Chester|Doncaster|Epsom|Exeter|Fakenham|Ffos Las|Fontwell|Goodwood|Great Yarmouth|Hamilton|Haydock|Hereford|"
    "Hexham|Huntingdon|Kelso|Kempton|Leicester|Lingfield|Ludlow|Market Rasen|Musselburgh|Newbury|Newcastle|Newmarket|"
    "Newton Abbot|Nottingham|Perth|Plumpton|Pontefract|Redcar|Ripon|Salisbury|Sandown|Sedgefield|Southwell|Stratford|"
    "Taunton|Thirsk|Uttoxeter|Warwick|Wetherby|Wincanton|Windsor|Wolverhampton|Worcester|Yarmouth|York|"
    "Ballinrobe|Bellewstown|Clonmel|Cork|Curragh|Down Royal|Downpatrick|Dundalk|Fairyhouse|Galway|Gowran|Kilbeggan|"
    "Killarney|Laytown|Leopardstown|Limerick|Listowel|Naas|Navan|Punchestown|Roscommon|Sligo|Thurles|Tipperary|"
    "Tramore|Wexford)\\b(?! Au\\b)", re.I)


def today(key, most):
    """Read the next day of racing with races still to run, and add it to its files. Returns the folder and a race."""
    now = datetime.now(timezone.utc)
    names = {b["key"]: b["name"] for b in get("/v2/bookmakers", key, region="uk")[0]["data"]
             if not b["is_exchange"] and not b["key"].startswith("betfair")}
    coming, page = [], {}
    while page is not None:
        found, headers = get("/v2/events", key, region="uk", sport="horse_racing", format="bare",
                             commenceTimeFrom=f"{now:%Y-%m-%dT%H:%M:%SZ}",
                             commenceTimeTo=f"{now + timedelta(days=3):%Y-%m-%dT%H:%M:%SZ}", **page)
        # A course abroad that shares a name has its country after it, or it races in our night, as Australia's Sandown
        # does. An event with a name of its own isn't a race, but a market on one that opened weeks before it
        coming += [e for e in found if COURSES.match(e.get("venue") or "") and "(" not in e["venue"]
                   and e["commence_time"][11:13] >= "09" and not e.get("event_name")]
        page = {"cursor": headers["X-Next-Cursor"]} if headers.get("X-Next-Cursor") else None
    if not coming:
        sys.exit("There are no British or Irish races to read in the next three days.")
    date = min(uk_time(e["commence_time"]) for e in coming)[:10]
    coming = [e for e in coming if uk_time(e["commence_time"])[:10] == date]
    asks = [dict(region="uk", sports="horse_racing", markets="outright_winner", format="bare",
                 eventIds=",".join(e["id"] for e in coming[n:n + 50])) for n in range(0, len(coming), 50)]  # 50 at most
    quotes = [get("/v2/odds/raw", key, **ask, quote="true")[0] for ask in asks]
    cost, left = sum(quote["cost"] for quote in quotes), quotes[0].get("remaining")
    print(f"{len(coming)} races on {date}, at {', '.join(sorted({e['venue'] for e in coming}))}.")
    have = f" You have {left:,}." if type(left) is int else ""  # some accounts have no count
    print(f"They cost {cost} token{'s' * (cost != 1)} to read.{have}\n")
    if cost > most:
        sys.exit(f"Nothing was read, because your limit is {most}. Raise it with --max-tokens, or with most_tokens in "
                 "the notebook.")
    folder = HERE / "my-prices"
    try:
        folder.mkdir(exist_ok=True)
        for path in folder.glob(f"*-{date}.csv"):
            open(path, "a").close()
    except OSError as error:  # Excel on Windows lets nothing else write to a file that it has open
        sys.exit(f"Nothing was read, because {error.filename} can't be written to. If another program has it open, "
                 "close it there.")
    odds, terms = (load(folder / f"{name}-{date}.csv", [*RACE, last])
                   for name, last in [("horse-racing-odds", "horse"), ("each-way-terms", "bookmaker")])
    races = read([event for ask in asks for event in get("/v2/odds/raw", key, **ask)[0]], names)
    if not races:
        sys.exit("No bookmaker has prices on these races yet.")
    os.environ["ODDSRELAY_KEY"] = key  # so that a second press in a notebook needn't ask for it again
    changes = add(odds, terms, uk_time(f"{now:%Y-%m-%dT%H:%M}"), races)
    save(folder, date, odds, terms, changes)
    return folder, min(races, key=lambda race: race[2])


def read(events, names):
    """The API's events as add() takes them."""
    races = {}
    for event in events:
        prices, spelt, each_way = {}, {}, {}
        for bookmaker in event["bookmakers"]:
            name = names.get(bookmaker["key"])  # an exchange has none here, so none of its prices get in
            for market in bookmaker["markets"] if name else []:
                for o in market["outcomes"]:
                    if (o.get("price") or 0) > 1:
                        prices.setdefault(same(o["name"]), {})[name] = f"{o['price']:g}"
                        spelt.setdefault(same(o["name"]), Counter())[o["name"]] += 1
                if (market.get("places") or 0) > 1 and market.get("place_fraction"):  # one place means win only
                    each_way[name] = [str(market["places"]), f"{market['place_fraction']:g}",
                                      str(bool(market.get("extra_place")))]
        # a horse that half of the bookmakers or fewer still price has most likely come out of the race
        there = len({name for row in prices.values() for name in row})
        horses = {spelt[h].most_common(1)[0][0]: row for h, row in prices.items() if 2 * len(row) > there or there < 4}
        if horses:
            date, off = uk_time(event["commence_time"]).split()
            races[date, event["venue"], off] = horses, each_way
    return races


def uk_time(stamp):
    """'2026-07-01T14:30:00Z' on a clock in Britain: '2026-07-01 15:30'. Summer time ends on October's last Sunday."""
    when = datetime.strptime(stamp[:16], "%Y-%m-%dT%H:%M")
    ends = [datetime(when.year, month, 31, 1) for month in (3, 10)]
    first, last = (end - timedelta(days=(end.weekday() + 1) % 7) for end in ends)
    return f"{when + timedelta(hours=first <= when < last):%Y-%m-%d %H:%M}"


def find_key():
    """Your key, from ODDSRELAY_KEY in the environment or in Colab's Secrets, or typed in."""
    key = os.environ.get("ODDSRELAY_KEY")
    if not key:
        try:
            from google.colab import userdata
            key = userdata.get("ODDSRELAY_KEY")
        except Exception:  # this isn't Colab, there is no such secret, or the notebook may not read it
            pass
    try:
        key = key or getpass.getpass("Paste your OddsRelay key and press Enter. It is hidden and isn't saved: ")
    except EOFError:  # nobody is there to paste it, as when a timer runs this
        key = ""
    key = key.strip()
    if not key:
        sys.exit("No key, so nothing was read. You can get one at https://app.oddsrelay.io/signup")
    if not re.fullmatch("[!-~]+", key):  # such as a key with its middle shown as dots
        sys.exit("That isn't a whole key. Copy it again from https://app.oddsrelay.io")
    return key


def get(path, key, **query):
    """One call to the API: the reply and its headers. If there is no good reply it says why, and stops."""
    request = Request(f"{API}{path}?{urlencode(query)}", headers={
        "Authorization": f"Bearer {key}", "Accept-Encoding": "gzip", "User-Agent": "uk-horse-racing-odds"})
    for _ in range(3):
        try:
            try:
                reply = urlopen(request, timeout=30, context=TRUST)
            except HTTPError as error:  # it can be read as a reply can
                reply = error
            with reply:
                status, headers, body = reply.status, reply.headers, reply.read()
        except (OSError, HTTPException) as error:
            sys.exit(f"Could not reach {API}: {getattr(error, 'reason', error)}")
        wait = str(headers.get("Retry-After") or 1)
        if status != 429 or not wait.isdigit() or int(wait) > 60:
            break
        time.sleep(int(wait))  # too many calls at once
    try:
        body = json.loads(gzip.decompress(body) if headers.get("Content-Encoding") == "gzip" else body)
    except (OSError, EOFError, ValueError, zlib.error):  # cut short, or not from the API at all
        body = None
    if status == 200 and body is not None:
        return body, headers
    error = body.get("error") if isinstance(body, dict) else None
    error = error if isinstance(error, dict) else {}
    hint = " Copy your key again from https://app.oddsrelay.io" if status == 401 else ""
    sys.exit(f"The API gave no prices. {error.get('message', 'It did not say why.')}{hint} "
             f"(HTTP {status}, request {error.get('request_id', 'unknown')})")


if __name__ == "__main__":
    main()
