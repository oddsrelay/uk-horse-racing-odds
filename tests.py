"""python3 -m unittest

They need no network and no key. Without pandas, the ones that run the notebook and the README's code are skipped.
"""
import contextlib
import csv
import gzip
import io
import json
import os
import re
import tempfile
import unittest
from datetime import datetime, timezone
from email.message import Message
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

import racing_odds

try:
    import pandas
except ImportError:
    pandas = None
DATA = racing_odds.HERE / "data"
README = (racing_odds.HERE / "README.md").read_text(encoding="utf-8")
WORDS = " ".join(README.split())
CELLS = json.loads((racing_odds.HERE / "uk_horse_racing_odds.ipynb").read_text(encoding="utf-8"))["cells"]


def here(code):
    """Code that reads the files on GitHub, made to read the ones in this folder."""
    return code.replace("https://raw.githubusercontent.com/oddsrelay/uk-horse-racing-odds/main/data", DATA.as_posix())


def rows(name, date="2026-12-12", folder=DATA):
    with open(folder / f"{name}-{date}.csv", newline="", encoding="utf-8") as file:
        return list(csv.reader(file))


def run(*options, key="", now="2026-12-26T09:00:00", typed=""):
    """What the program prints, with its last words if it stopped early."""
    printed = io.StringIO()
    clock = mock.Mock(wraps=datetime)
    clock.now.return_value = datetime.fromisoformat(now).replace(tzinfo=timezone.utc)
    with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed), \
            mock.patch.dict(os.environ, {"ODDSRELAY_KEY": key}), \
            mock.patch("getpass.getpass", side_effect=[typed]), mock.patch("racing_odds.datetime", clock):
        try:
            racing_odds.main(options)
        except SystemExit as stop:
            print(stop)
    return printed.getvalue()


class RecordedDay(unittest.TestCase):
    head, *horses = rows("horse-racing-odds")
    changes = rows("price-changes")[1:]
    terms = rows("each-way-terms")[1:]

    def test_the_first_file_opens_anywhere(self):
        size = (DATA / "horse-racing-odds-2026-12-12.csv").stat().st_size
        self.assertLess(size, 512_000)  # above that, GitHub shows no table
        self.assertEqual(self.head[:5], ["date", "course", "off", "horse", "time"])
        for row in self.horses:
            self.assertEqual(len(row), len(self.head))
            self.assertRegex(row[3], r"^[A-Za-z][A-Za-z' ]+$")  # nothing that a spreadsheet reads as a date or a sum
            self.assertTrue(row[4][11:] < row[2])
            self.assertTrue(all(float(price) > 1 for price in row[5:] if price))
        self.assertFalse([name for name in self.head if re.search("betfair|smarkets|matchbook", name, re.I)])

    def test_the_changes_end_at_the_first_file(self):
        last, races = {}, {tuple(row[:3]) for row in self.horses}
        for *line, time, price in self.changes:
            self.assertNotEqual(last.get(tuple(line), ""), price)
            last[tuple(line)] = price
            self.assertIn(tuple(line[:3]), races)
        self.assertEqual([row[5] for row in self.changes], sorted(row[5] for row in self.changes))
        self.assertEqual({line: price for line, price in last.items() if price}, {
            (*row[:4], name): price for row in self.horses for name, price in zip(self.head[5:], row[5:]) if price})
        priced = {(*line[:3], line[4]) for line, price in last.items() if price}
        self.assertLessEqual({tuple(row[:4]) for row in self.terms}, priced)

    def test_what_the_readme_says_of_them(self):
        races, listed = {}, {tuple(row[:4]) for row in self.changes}
        for row in self.horses:
            races.setdefault(tuple(row[1:3]), []).append([bool(price) for price in row[5:]])
        for race in races.values():
            self.assertTrue(all(len(set(bookmaker)) == 1 for bookmaker in zip(*race)))  # every horse or none
        self.assertEqual(len({racing_odds.same(horse) for *_, horse in listed}), len(listed))  # none in two races
        shown = sum(races["Cheltenham", "14:25"][0])
        for text in [f"at {len(self.head) - 5} bookmakers", f"All {len(races)} races", f"6 of the {shown} bookmakers",
                     f"| {len(self.horses)} |", f"| {len(self.changes):,} |", f"| {len(self.terms):,} |",
                     f"`Bet365` and the {len(self.head) - 6} beside it",
                     f"The {len(listed) - len(self.horses)} names that left their races",
                     f"{len({row for row in listed if row[1] == 'Fairyhouse'} - {tuple(row[:4]) for row in self.horses})} of them are at Fairyhouse"]:
            self.assertIn(text, WORDS)
        for course in {row[1] for row in self.horses}:
            self.assertIn(course, WORDS)

    def test_the_program_prints_the_race_in_the_readme(self):
        printed = run()
        self.assertIn("Recording, not live", printed)
        table = re.findall(r"^\| (.+?) \| (\d+\.\d\d .+) \|$", README, re.M)
        self.assertEqual(len(table), 5)
        for horse, prices in table:
            self.assertRegex(printed, re.escape(horse) + r"\s+" + r"\s+".join(prices.split(" | ")))
        for name in racing_odds.FILES:
            self.assertIn(f"{name}-2026-12-12.csv", printed)

    @unittest.skipUnless(pandas, "needs pandas")
    def test_the_notebook_shows_what_it_saved(self):
        def words(shown):  # without the tags, because another pandas can write other ones
            return re.sub(r"<(style|title).*?</\1>|<[^>]+>", " ", shown, flags=re.S).split()
        for cell in CELLS[1:3]:
            shown, saved = io.StringIO(), []
            with contextlib.redirect_stdout(shown):
                exec(here("".join(cell["source"])), {"display": lambda it, raw=False: print(
                    it["image/svg+xml"] if raw else it.to_html())})
            for output in cell["outputs"]:
                saved += output.get("text") or output["data"].get("image/svg+xml") or output["data"]["text/html"]
            self.assertEqual(words(shown.getvalue()), words("".join(saved)))
        choices = re.search(r'#@param (\[".*\])', "".join(CELLS[1]["source"]))[1]
        self.assertEqual(json.loads(choices), list(dict.fromkeys(f"{row[2]} {row[1]}" for row in self.horses)))

    @unittest.skipUnless(pandas, "needs pandas")
    def test_the_readme_code_runs(self):
        first, changes, join = re.findall(r"```python\n(.*?)```", README, re.S)
        names, printed = {}, io.StringIO()
        exec(here(first + changes), names)
        self.assertEqual(names["prices"].iloc[-1]["Sky Bet"], 2.88)
        names["changes"] = pandas.DataFrame({"horse": "Sans Bruit", "time": "09:00", "bookmaker": "A", "price": [3, 4]})
        exec(changes.split("\n", 1)[1], names)  # two looks in one minute: the later one counts
        self.assertEqual(names["prices"].values.tolist(), [[4]])

        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(printed):
            results = Path(folder, "my-results.csv")
            results.write_text("date,course,off,horse,place\n"
                               "2026-12-12,CHELTENHAM (GB),2:25,WERE RED AND BLUE (IRE),1\n"
                               "2026-12-12,Lingfield Park,14:32:00,Icaque De Lisle,2\n"
                               "12/12/2026,Cheltenham,14:25,Calico,3\n2026-12-12,Cheltenham,14:25,,4\n")
            exec(join.replace("my-results.csv", results.as_posix()), names)
        self.assertEqual(names["both"][["off", "horse", "place", "Bet365"]].values.tolist(), [
            ["14:25", "We're Red And Blue", 1, 2.75], ["14:32", "Icaque De L'Isle", 2, 9]])
        self.assertEqual(printed.getvalue(), "2 of your 4 rows joined\n")
        for name in ["Bobbi's Beauty", "BOBBIS BEAUTY", "Bobbis Beauty (IRE)", "Bobbi\u2019s B\u00e9auty"]:
            self.assertEqual({names["same"](name), racing_odds.same(name)}, {"bobbisbeauty"})


class Today(unittest.TestCase):
    """The API is played by reply(). What it is asked is kept in self.asked."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name) / "my-prices"
        self.asked, self.cost, self.left, self.status, self.damaged = [], 9, 50000, 200, False
        self.prices = {  # one race, as each bookmaker spells its horses. Betfair and the exchange must not get in
            "bet365": {"Bobbi's Beauty": 2.5, "Second String": 6.0, "Drops Out": 11.0},
            "sky_bet": {"BOBBIS BEAUTY": 2.38, "Second String": 6.5, "Drops Out": 13.0},
            "coral": {"Bobbi's Beauty": 2.5, "Second String": 6.0, "Drops Out": 11.0},
            "betfred": {"Bobbis Beauty#GB": 2.5, "Second String": 6.0, "Drops Out": None},
            "betfair_sportsbook": {"Second String": 99.0}, "smarkets": {"Second String": 99.0}}
        for target, value in [("racing_odds.HERE", Path(folder.name)), ("racing_odds.urlopen", self.reply)]:
            patch = mock.patch(target, value)
            patch.start()
            self.addCleanup(patch.stop)

    def reply(self, request, timeout, context):
        address = urlsplit(request.full_url)
        query = {name: value[0] for name, value in parse_qs(address.query).items()}
        self.asked.append((address.path, query))
        self.assertEqual(request.get_header("Authorization"), "Bearer a-key")
        self.assertNotIn("a-key", request.full_url)
        self.assertEqual(request.get_header("User-agent"), "uk-horse-racing-odds")
        headers = Message()
        headers["Content-Encoding"] = "gzip"
        if self.status != 200:
            body = {"error": {"message": "Unknown key.", "request_id": "r1"}}
        elif address.path == "/v2/bookmakers":
            body = {"data": [{"key": key, "name": key.replace("_", " ").title(), "is_exchange": key == "smarkets"}
                             for key in self.prices]}
        elif address.path == "/v2/events":  # two pages
            if "cursor" not in query:  # not one of these is a race in Britain or Ireland
                races = [("Newcastle (AUS)", "26T10:00", None), ("Sandown", "26T04:10", None), (None, "26T11:00", None),
                         ("Los Alamitos", "26T20:00", None), ("Ascot Au", "26T09:30", None),
                         ("Cheltenham", "26T13:30", "Ante-Post Cheltenham Festival")]
                headers["X-Next-Cursor"] = "page 2"
            else:
                races = [*(("Kempton", f"26T12:{n:02}", None) for n in range(60)), ("Limerick", "27T12:27", None)]
            body = [{"id": f"{venue} {when[3:]}", "venue": venue, "commence_time": f"2026-12-{when}:00Z", "event_name": name}
                    for venue, when, name in races]
        elif query.get("quote"):
            body = {"cost": self.cost, "remaining": self.left}
        else:
            body = [{"id": id, "venue": "Kempton", "commence_time": "2026-12-26T12:45:00Z", "bookmakers": [
                {"key": key, "markets": [{"key": "outright_winner", "places": 3, "place_fraction": 0.2,
                                          "extra_place": key == "sky_bet",
                                          "outcomes": [{"name": name, "price": price} for name, price in book.items()]}]}
                for key, book in self.prices.items()]} for id in query["eventIds"].split(",") if id == "Kempton 12:45"]
        reply = mock.MagicMock(status=self.status, headers=headers)
        packed = gzip.compress(json.dumps(body).encode())
        reply.read.return_value = packed[:12] + b"\xff" * 12 if self.damaged else packed
        reply.__enter__.return_value = reply
        return reply

    def test_two_looks_at_a_day(self):
        printed = run("--today", typed="a-key")
        self.assertIn("60 races on 2026-12-26, at Kempton.\nThey cost 18 tokens to read. You have 50,000.", printed)
        self.assertRegex(printed, r"Bobbi's Beauty +2.50 +2.50 +2.50 +2.38\n")
        self.assertNotIn("a-key", printed)
        reads = [query for path, query in self.asked if path == "/v2/odds/raw"]
        self.assertEqual([(query.pop("quote", None), len(query.pop("eventIds").split(","))) for query in reads],
                         [("true", 50), ("true", 10), (None, 50), (None, 10)])
        for query in reads:
            self.assertEqual(query, {"region": "uk", "sports": "horse_racing", "markets": "outright_winner", "format": "bare"})
        race = ["2026-12-26", "Kempton", "12:45"]
        self.assertEqual(rows("horse-racing-odds", "2026-12-26", self.folder), [
            [*racing_odds.RACE, "horse", "time", "Bet365", "Betfred", "Coral", "Sky Bet"],
            [*race, "Bobbi's Beauty", "2026-12-26 09:00", "2.5", "2.5", "2.5", "2.38"],
            [*race, "Drops Out", "2026-12-26 09:00", "11", "", "11", "13"],
            [*race, "Second String", "2026-12-26 09:00", "6", "6", "6", "6.5"]])
        self.assertEqual(rows("each-way-terms", "2026-12-26", self.folder)[-1], [*race, "Sky Bet", "3", "0.2", "True"])
        self.assertEqual(len(rows("price-changes", "2026-12-26", self.folder)), 1 + 11)

        # an hour later: one price moves, a horse is taken down by half of them, and another spelling is the commonest
        self.prices["bet365"].update({"Second String": 5.5, "Drops Out": None})
        self.prices["coral"] = {"BOBBIS BEAUTY": 2.5, "Second String": 6.0, "Drops Out": 11.0}
        run("--today", key="a-key", now="2026-12-26T10:00:00")
        self.assertEqual(rows("horse-racing-odds", "2026-12-26", self.folder)[1:], [
            [*race, "Bobbi's Beauty", "2026-12-26 10:00", "2.5", "2.5", "2.5", "2.38"],
            [*race, "Second String", "2026-12-26 10:00", "5.5", "6", "6", "6.5"]])
        self.assertEqual(rows("price-changes", "2026-12-26", self.folder)[12:], [
            [*race, "Drops Out", bookmaker, "2026-12-26 10:00", ""] for bookmaker in ["Bet365", "Coral", "Sky Bet"]] + [
            [*race, "Second String", "Bet365", "2026-12-26 10:00", "5.5"]])

        # the race has gone off: it keeps its last prices, and there is nothing new to add
        with mock.patch("racing_odds.read", return_value={("2026-12-26", "Kempton", "12:59"): ({"Late": {"Coral": "3"}}, {})}):
            run("--today", key="a-key", now="2026-12-26T12:50:00")
        self.assertEqual([row[2:6] for row in rows("horse-racing-odds", "2026-12-26", self.folder)[1:]], [
            ["12:45", "Bobbi's Beauty", "2026-12-26 10:00", "2.5"], ["12:45", "Second String", "2026-12-26 10:00", "5.5"],
            ["12:59", "Late", "2026-12-26 12:50", ""]])

    def test_it_reads_nothing_above_the_limit(self):
        self.cost, self.left = 30, "unlimited"
        self.assertRegex(run("--today", key="a-key"), r"They cost 60 tokens to read.\n\nNothing was read.+--max-tokens")
        self.assertIn("Nothing was read", run("--today", "--max-tokens", "59", key="a-key"))
        self.assertTrue(all(query.get("quote") for path, query in self.asked if path == "/v2/odds/raw"))
        self.assertFalse(self.folder.exists())
        with mock.patch("pathlib.Path.mkdir", side_effect=PermissionError(13, "Permission denied", "my-prices")):
            self.assertIn("my-prices can't be written to", run("--today", "--max-tokens", "60", key="a-key"))
        self.assertTrue(all(query.get("quote") for path, query in self.asked if path == "/v2/odds/raw"))
        self.assertNotIn("Nothing was read", run("--today", "--max-tokens", "60", key="a-key"))
        (self.folder / "price-changes-2026-12-26.csv").chmod(0o444)  # as Excel on Windows holds a file that is open
        self.asked.clear()
        self.assertIn("price-changes-2026-12-26.csv can't be written to", run("--today", "--max-tokens", "60", key="a-key"))
        self.assertTrue(all(query.get("quote") for path, query in self.asked if path == "/v2/odds/raw"))

    def test_a_key_that_is_missing_or_wrong(self):
        self.assertIn("No key", run("--today"))
        self.assertIn("No key", run("--today", typed=EOFError))  # nobody is there to paste it
        self.assertIn("isn't a whole key", run("--today", typed="abc…xyz"))
        printed = run("--today", "a-key")
        self.assertIn("--today asks for it", printed)
        self.assertNotIn("a-key", printed)
        self.assertEqual(self.asked, [])
        self.status = 401
        self.assertIn("Unknown key. Copy your key again", run("--today", key="a-key"))

    def test_a_damaged_reply(self):
        self.damaged = True
        self.assertIn("The API gave no prices. It did not say why. (HTTP 200", run("--today", key="a-key"))

    def test_a_race_that_is_put_back(self):
        def race(off, horses):
            return {("2026-12-26", "Naas", off): (
                {horse: {"A": price} for horse, price in horses.items()}, {"A": ["3", "0.2", "False"]})}
        odds, terms = {}, {}
        later = race("13:20", {"One": "5", "Four": "6", "Five": "7"})  # One is a reserve in it
        racing_odds.add(odds, terms, "12:40", {**race("12:45", {"One": "2", "Two": "3", "Three": "4"}), **later})
        put_back = race("12:50", {"ONE": "2", "Two": "9", "Three": "4"})
        changes = racing_odds.add(odds, terms, "12:45", {**put_back, **later})
        self.assertEqual(changes, [["2026-12-26", "Naas", "12:50", "Two", "A", "12:45", "9"]])
        racing_odds.add(odds, terms, "12:55", later)  # it has gone off, and it keeps its last prices
        self.assertEqual([(*key[2:], row["A"]) for key, row in sorted(odds.items())], [
            ("12:50", "One", "2"), ("12:50", "Three", "4"), ("12:50", "Two", "9"),
            ("13:20", "Five", "7"), ("13:20", "Four", "6"), ("13:20", "One", "5")])
        self.assertEqual(sorted(key[2] for key in terms), ["12:50", "13:20"])

    def test_the_notebook_box(self):
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), mock.patch("getpass.getpass", return_value=""), \
                mock.patch.dict(os.environ, {"ODDSRELAY_KEY": ""}), mock.patch("urllib.request.urlretrieve"):
            exec("".join(CELLS[4]["source"]), {})
        self.assertIn("No key, so nothing was read", printed.getvalue())

    def test_summer_time(self):
        for stamp, clock in [("2026-12-26T12:45:00Z", "2026-12-26 12:45"), ("2026-07-01T14:30:00Z", "2026-07-01 15:30"),
                             ("2026-03-29T00:59:00Z", "2026-03-29 00:59"), ("2026-03-29T01:00:00Z", "2026-03-29 02:00"),
                             ("2026-10-25T00:59:00Z", "2026-10-25 01:59"), ("2026-10-25T01:00:00Z", "2026-10-25 01:00")]:
            self.assertEqual(racing_odds.uk_time(stamp), clock)


if __name__ == "__main__":
    unittest.main()
