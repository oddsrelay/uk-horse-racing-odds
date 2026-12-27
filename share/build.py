"""Puts together the two folders to upload, for Hugging Face and for Kaggle, checks them, and says what to press.

    python3 share/build.py

The CSV files come from data/, and the words from this folder: README.md is the card on Hugging Face, and its text is
the description on Kaggle too. It stops at the first thing that is wrong. It needs Python 3.9 or later, nothing else.
"""
import csv
import json
import re
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
READ = {  # Kaggle's name for each kind of column, and how one of its cells is read
    "string": str,
    "numeric": float,
    "integer": int,
    "datetime": datetime.fromisoformat,
    "boolean": {"True": True, "False": False}.__getitem__,
}
STEPS = """Every check passed. The two folders are in {out}

Hugging Face
1. Sign in and open https://huggingface.co/new-dataset. The owner is oddsrelay, the name uk-horse-racing-odds, the
   licence cc-by-4.0, and it is private for now.
2. Under Files and versions, press Add file, then Upload files. Drag in the four files from the folder huggingface, and
   commit them.
3. Look at the card. Then, under Settings, make it public, and look at its three tables. On a free account they only
   show once it is public.

Kaggle
1. In a terminal: python3 -m pip install kaggle, then kaggle auth login. Sign in, and allow it in the browser.
2. cd {out}/kaggle
3. In dataset-metadata.json, put the account's name in place of KAGGLE-ACCOUNT.
4. kaggle datasets create
5. kaggle datasets metadata --update KAGGLE-ACCOUNT/uk-horse-racing-odds, with the account's name again.
6. Open the address from step 4. It should still be private. Look at the words, the columns and the tags. Then, under
   Settings, make it public."""


def must(ok, what):
    if not ok:
        sys.exit(f"Stopped: {what}")


def check(folder, header, card, resources):
    """Every file opens, every column has its line, and the counts in the words are the files' own."""
    names = [resource["path"] for resource in resources]
    in_folder, in_card = [path.name for path in folder.glob("*.csv")], re.findall(r"data_files: (\S+)", header)
    must(sorted(names) == sorted(in_folder) == sorted(in_card),
         "the card, Kaggle's file and the folder don't name the same CSV files")
    for name, resource in zip(names, resources):
        with open(folder / name, newline="", encoding="utf-8") as file:
            head, *rows = csv.reader(file)
        must(all(len(row) == len(head) for row in rows), f"{name}: a row is too short or too long")
        count = f"{len(rows):,} rows"
        must(count in resource["description"] and f"`{name}` ({count})" in card,
             f"{name}: it has {count}, and the words don't say so")
        fields, columns = resource["schema"]["fields"], dict(zip(head, zip(*rows)))
        must([field["name"] for field in fields] == head,
             f"{name}: Kaggle needs a line for every column, in the file's order")
        for field in fields:
            column, kind = field["name"], field["type"]
            must(field["description"].strip(), f"{name}: nothing says what {column} is")
            must(all(columns[column]) or kind == "numeric",
                 f"{name}: {column} has a blank, and only a price can have one")
            try:
                for cell in filter(None, columns[column]):
                    READ[kind](cell)
            except (KeyError, ValueError):
                must(False, f"{name}: {column} has {cell!r}, which is not {kind}")
        if name == names[0]:  # a column for each bookmaker
            bookmakers, races = head[5:], set(zip(columns["course"], columns["off"]))
            must(f"{len(bookmakers)} bookmakers, in {len(races)} UK and Irish races" in card,
                 "the card counts the bookmakers or the races wrong")
            must(not re.search("betfair|smarkets|matchbook", " ".join(bookmakers), re.I), "an exchange is in the files")
        else:
            must(set(columns["bookmaker"]) == set(bookmakers), f"{name}: its bookmakers are not the first file's")
        must(all(f"`{column}`" in card for column in set(head) - set(bookmakers)),
             f"{name}: the card leaves a column out")


def main():
    _, header, card = (HERE / "README.md").read_text(encoding="utf-8").split("---\n", 2)
    kaggle = json.loads((HERE / "dataset-metadata.json").read_text(encoding="utf-8"))
    must(6 <= len(kaggle["title"]) <= 50 and 20 <= len(kaggle["subtitle"]) <= 80,
         "Kaggle takes a title of 6 to 50 characters and a subtitle of 20 to 80")
    must(kaggle.get("isPrivate") is True, "without isPrivate, Kaggle's update command makes the dataset public")
    text = card.strip().split("\n\n", 1)[1]  # without the title, because Kaggle shows its own
    kaggle["description"] = text.replace("utm_source=huggingface", "utm_source=kaggle")

    out = Path(tempfile.mkdtemp(prefix="uk-horse-racing-odds-"))
    for site in "huggingface", "kaggle":
        shutil.copytree(HERE.parent / "data", out / site, ignore=shutil.ignore_patterns("LICENSE", ".*"))
    shutil.copy(HERE / "README.md", out / "huggingface")
    (out / "kaggle" / "dataset-metadata.json").write_text(
        json.dumps(kaggle, indent=2, ensure_ascii=False), encoding="utf-8")
    for site in "huggingface", "kaggle":
        check(out / site, header, card, kaggle["resources"])
    print(STEPS.format(out=out))


if __name__ == "__main__":
    main()
