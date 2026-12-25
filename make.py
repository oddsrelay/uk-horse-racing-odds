"""Makes the files in data/ from the recording, and puts the results into the notebook.

    curl -O https://raw.githubusercontent.com/oddsrelay/odds-board/main/recording/racing.json
    python3 make.py racing.json    the three files, then the notebook
    python3 make.py                the notebook only. It needs pandas

The recording is one board every ten minutes from 07:00 to 18:00. It keeps a price only when it changes: a line is a
list of [board, price], and each price stands until the next. No price is a null.
"""
import contextlib
import io
import json
import sys

import racing_odds

DATA = racing_odds.HERE / "data"
NOTEBOOK = racing_odds.HERE / "uk_horse_racing_odds.ipynb"
ON_GITHUB = "https://raw.githubusercontent.com/oddsrelay/uk-horse-racing-odds/main/data/"


def standing(line, board):
    """What a line said on one board, or nothing."""
    now = None
    for change in line or []:
        if change[0] > board:
            break
        now = change[1:]
    return now if now and now[0] else None


def boards(day):
    """Each board as racing_odds.add() takes it: when it was, and the races that hadn't gone off."""
    names = day["bookmakers"]
    for n, clock in enumerate(day["boards"]):
        races = {}
        for event in day["events"]:
            if clock < event["start"]:
                market, horses = event["markets"][0], {}
                for i, runner in enumerate(market["selections"]):
                    prices = {names[key]: standing(lines[i], n) for key, lines in market["prices"].items()}
                    horses[runner["name"]] = {name: f"{price[0]:g}" for name, price in prices.items() if price}
                each_way = {names[key]: standing(line, n) for key, line in market["each_way"].items()}
                races[day["day"], event["name"][6:], event["start"]] = (  # the name is "14:25 Cheltenham"
                    horses, {name: list(map(str, row)) for name, row in each_way.items() if row})
        yield f"{day['day']} {clock}", races


def files(day, folder):
    odds, terms, changes = {}, {}, []
    for now, races in boards(day):
        changes += racing_odds.add(odds, terms, now, races)
    racing_odds.save(folder, day["day"], odds, terms, changes)


def results(cell):
    """What a box of the notebook shows, in the form that a notebook saves it. It reads the files here, not GitHub's."""
    outputs, printed = [], io.StringIO()

    def display(shown, raw=False):
        shown = shown if raw else {"text/html": shown.to_html(), "text/plain": shown.to_string()}
        outputs.append({"output_type": "display_data", "metadata": {},
                        "data": {kind: text.splitlines(True) for kind, text in shown.items()}})

    code = "".join(cell["source"]).replace(ON_GITHUB, f"{DATA.as_posix()}/")
    with contextlib.redirect_stdout(printed):
        exec(code, {"display": display})
    if printed.getvalue():
        outputs.insert(0, {"output_type": "stream", "name": "stdout", "text": printed.getvalue().splitlines(True)})
    return outputs


def notebook():
    """The notebook with the recorded day's results under the boxes that show it. The box that needs a key has none."""
    book = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    for cell in book["cells"]:
        if cell["cell_type"] == "code":
            cell["outputs"] = results(cell) if ON_GITHUB in "".join(cell["source"]) else []
    return json.dumps(book, indent=1, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    if sys.argv[1:]:
        with open(sys.argv[1], encoding="utf-8") as file:
            recording = json.load(file)
        for path in DATA.glob("*.csv"):
            path.unlink()
        files(recording, DATA)
    NOTEBOOK.write_text(notebook(), encoding="utf-8")
