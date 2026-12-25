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

import make
import racing_odds

try:
    import pandas
except ImportError:
    pandas = None
README = (racing_odds.HERE / "README.md").read_text(encoding="utf-8")
WORDS = " ".join(README.split())
CELLS = json.loads(make.NOTEBOOK.read_text(encoding="utf-8"))["cells"]


def rows(name, date="2026-12-12", folder=make.DATA):
    with open(folder / f"{name}-{date}.csv", newline="", encoding="utf-8") as file:
        return list(csv.reader(file))


def run(*options, key="", now="2026-12-26T09:00:00", typed=""):
    """What the program prints, with its last words if it stopped early."""
    printed = io.StringIO()
    clock = mock.Mock(wraps=datetime)
    clock.now.return_value = datetime.fromisoformat(now).replace(tzinfo=timezone.utc)
    with contextlib.redirect_stdout(printed), mock.patch.dict(os.environ, {"ODDSRELAY_KEY": key}), \
            mock.patch("getpass.getpass", return_value=typed), mock.patch("racing_odds.datetime", clock):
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
        size = (make.DATA / "horse-racing-odds-2026-12-12.csv").stat().st_size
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

    def test_the_readme_has_the_same_figures(self):
        listed = {tuple(row[:4]) for row in self.changes}
        for text in [f"at {len(self.head) - 5} bookmakers", f"All {len({row[1] + row[2] for row in self.horses})} races",
                     f"| {len(self.horses)} |", f"| {len(self.changes):,} |", f"| {len(self.terms):,} |",
                     f"`Bet365` and the {len(self.head) - 6} beside it",
                     f"The {len(listed) - len(self.horses)} horses that came out"]:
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

    def test_make(self):
        day = {"day": "2026-12-12", "boards": ["07:00", "07:10", "07:20"], "bookmakers": {"a": "A", "b": "B"}, "events": [
            {"name": "07:20 Ayr", "start": "07:20", "markets": [{
                "selections": [{"name": "Stays"}, {"name": "Goes", "out": 1}],
                "prices": {"a": [[[0, 2.5], [1, 3]], [[0, 11.0], [1, None]]], "b": [[[1, 2.75]], []]},
                "each_way": {"a": [[0, 2, 0.25, False], [1, 3, 0.2, True]], "b": [[0, 2, 0.25, False], [1, None]]}}]}]}
        with tempfile.TemporaryDirectory() as folder:
            make.files(day, Path(folder))
            race = ["2026-12-12", "Ayr", "07:20"]
            self.assertEqual(rows("horse-racing-odds", folder=Path(folder)), [
                [*racing_odds.RACE, "horse", "time", "A", "B"], [*race, "Stays", "2026-12-12 07:10", "3", "2.75"]])
            self.assertEqual(rows("price-changes", folder=Path(folder))[1:], [
                [*race, "Goes", "A", "2026-12-12 07:00", "11"], [*race, "Stays", "A", "2026-12-12 07:00", "2.5"],
                [*race, "Goes", "A", "2026-12-12 07:10", ""], [*race, "Stays", "A", "2026-12-12 07:10", "3"],
                [*race, "Stays", "B", "2026-12-12 07:10", "2.75"]])
            self.assertEqual(rows("each-way-terms", folder=Path(folder))[1:], [[*race, "A", "3", "0.2", "True"]])
            self.assertFalse([path for path in Path(folder).iterdir() if b"\r" in path.read_bytes()])

    @unittest.skipUnless(pandas, "needs pandas")
    def test_the_notebook_is_up_to_date(self):
        def shown(cells):  # the words and prices, because another pandas can write other tags round them
            return re.sub(r"<(style|title).*?</\1>|<[^>]+>|\s+", " ", json.dumps([
                [output.get("text") or output["data"] for output in cell.get("outputs", [])] for cell in cells]))
        self.assertEqual(shown(CELLS), shown(json.loads(make.notebook())["cells"]), "run python3 make.py")
        choices = re.search(r'#@param (\[".*\])', "".join(CELLS[1]["source"]))[1]
        self.assertEqual(json.loads(choices), list(dict.fromkeys(f"{row[2]} {row[1]}" for row in self.horses)))

    @unittest.skipUnless(pandas, "needs pandas")
    def test_the_readme_code_runs(self):
        code = "\n".join(re.findall(r"```python\n(.*?)```", README, re.S)).replace(make.ON_GITHUB, f"{make.DATA.as_posix()}/")
        with tempfile.TemporaryDirectory() as folder:
            results = Path(folder, "my-results.csv")
            results.write_text("date,course,off,horse,place\n2026-12-12,Cheltenham (GB),14:25,WERE RED AND BLUE (IRE),1\n")
            names = {}
            exec(code.replace("my-results.csv", results.as_posix()), names)
        self.assertEqual(names["both"][["horse", "place", "Bet365"]].values.tolist(), [["We're Red And Blue", 1, 2.75]])
        self.assertEqual(names["prices"].iloc[-1]["Sky Bet"], 2.88)
        for name in ["Bobbi's Beauty", "BOBBIS BEAUTY", "Bobbis Beauty (IRE)", "Bobbi’s Béauty"]:
            self.assertEqual({names["same"](name), racing_odds.same(name)}, {"bobbisbeauty"})


class Today(unittest.TestCase):
    """The API is played by reply(). What it is asked is kept in self.asked."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name) / "my-prices"
        self.asked, self.cost, self.left, self.status = [], 9, 50000, 200
        self.prices = {  # one race, as each bookmaker spells its horses. Betfair and the exchange must not get in
            "bet365": {"Bobbi's Beauty": 2.5, "Second String": 6.0, "Drops Out": 11.0},
            "sky_bet": {"BOBBIS BEAUTY": 2.38, "Second String": 6.5, "Drops Out": 13.0},
            "coral": {"Bobbi's Beauty": 2.5, "Second String": 6.0, "Drops Out": 11.0},
            "betfred": {"Bobbis Beauty (IRE)": 2.5, "Second String": 6.0, "Drops Out": None},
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
            body = [{"id": id, "venue": venue, "commence_time": when} for id, venue, when in [
                ("abroad", "Sha Tin (HK)", "2026-12-26T10:00:00Z"), ("night", "Sandown", "2026-12-26T04:10:00Z"),
                ("none", None, "2026-12-26T11:00:00Z")]] if "cursor" not in query else [
                {"id": f"r{n}", "venue": "Kempton", "commence_time": f"2026-12-26T12:{n:02}:00Z"} for n in range(60)] + [
                {"id": "tomorrow", "venue": "Limerick", "commence_time": "2026-12-27T12:27:00Z"}]
            if "cursor" not in query:
                headers["X-Next-Cursor"] = "page 2"
        elif query.get("quote"):
            body = {"cost": self.cost, "remaining": self.left}
        else:
            body = [{"id": id, "venue": "Kempton", "commence_time": "2026-12-26T12:45:00Z", "bookmakers": [
                {"key": key, "markets": [{"key": "outright_winner", "places": 3, "place_fraction": 0.2,
                                          "extra_place": key == "sky_bet",
                                          "outcomes": [{"name": name, "price": price} for name, price in book.items()]}]}
                for key, book in self.prices.items()]} for id in query["eventIds"].split(",") if id == "r45"]
        reply = mock.MagicMock(status=self.status, headers=headers)
        reply.read.return_value = gzip.compress(json.dumps(body).encode())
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
        self.assertIn("They cost 60 tokens to read.\n\nNothing was read", run("--today", key="a-key"))
        self.assertIn("Nothing was read", run("--today", "--max-tokens", "59", key="a-key"))
        self.assertTrue(all(query.get("quote") for path, query in self.asked if path == "/v2/odds/raw"))
        self.assertFalse(self.folder.exists())
        self.assertNotIn("Nothing was read", run("--today", "--max-tokens", "60", key="a-key"))
        (self.folder / "price-changes-2026-12-26.csv").chmod(0o444)  # as Excel on Windows holds a file that is open
        self.asked.clear()
        self.assertIn("price-changes-2026-12-26.csv can't be written to", run("--today", "--max-tokens", "60", key="a-key"))
        self.assertTrue(all(query.get("quote") for path, query in self.asked if path == "/v2/odds/raw"))

    def test_a_key_that_is_missing_or_wrong(self):
        self.assertIn("No key", run("--today"))
        self.assertIn("isn't a whole key", run("--today", typed="abc…xyz"))
        self.assertEqual(self.asked, [])
        self.status = 401
        self.assertIn("Unknown key. Copy your key again", run("--today", key="a-key"))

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
