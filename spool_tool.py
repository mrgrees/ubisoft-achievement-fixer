#!/usr/bin/env python3
"""Ubisoft Connect achievement fixer.

Double-click this file (Windows, Python 3.8+). It reads your achievement file,
shows what you already have, and writes a NEW file with the numbers you type in
next to this script. It never changes or replaces any existing file.
"""
import os, sys, glob, json, shutil, datetime as dt

SPOOL = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Ubisoft Game Launcher", "spool")
HERE = os.path.dirname(os.path.abspath(sys.argv[0]))
GAMES_DIR = os.path.join(HERE, "games")  # optional: games/<game ID>.json, see README


def load_games():
    """Read games/<id>.json files. Missing or broken files only cost the names."""
    games = {}
    for f in sorted(glob.glob(os.path.join(GAMES_DIR, "*.json"))):
        try:
            with open(f, encoding="utf-8") as fh:
                g = json.load(fh)
            games[os.path.splitext(os.path.basename(f))[0]] = {
                "name": str(g.get("name", "")),
                "help": str(g.get("help", "")),
                "achievements": {int(k): str(v) for k, v in g.get("achievements", {}).items()},
            }
        except (OSError, ValueError, TypeError, AttributeError) as e:
            print(f"Skipping game file {os.path.basename(f)}: {e}")
    return games


def label(aid, names):
    return f"{aid:>4}  {names[aid]}" if aid in names else f"{aid:>4}"


def varint(v):
    out = bytearray()
    while True:
        b, v = v & 0x7F, v >> 7
        out.append(b | 0x80 if v else b)
        if not v:
            return bytes(out)


def read_varint(b, i):
    v = s = 0
    while True:
        v |= (b[i] & 0x7F) << s
        s += 7
        i += 1
        if b[i - 1] < 0x80:
            return v, i


def fields(b):
    """Split one protobuf message into [(field number, value)]: varints and byte blobs only."""
    i, out = 0, []
    while i < len(b):
        tag, i = read_varint(b, i)
        f, wire = tag >> 3, tag & 7
        if wire == 0:
            v, i = read_varint(b, i)
        elif wire == 2:
            n, i = read_varint(b, i)
            if i + n > len(b):
                raise ValueError("truncated")
            v, i = b[i:i + n], i + n
        else:
            raise ValueError(f"unexpected wire type {wire}")
        out.append((f, v))
    return out


def parse(data):
    """Return [(id, time, copies)]. copies = how many key fields repeat the ID:
    1 in files the game wrote, 4 in files Ubisoft Connect rebuilt from the server."""
    entries = []
    for f, entry in fields(data):
        e = fields(entry) if f == 1 and isinstance(entry, bytes) else []
        if [k for k, _ in e] != [1, 2] or not isinstance(e[0][1], bytes) or isinstance(e[1][1], bytes):
            raise ValueError("unknown entry")
        key = fields(e[0][1])
        ids = {v for _, v in key}
        if [k for k, _ in key] != list(range(1, len(key) + 1)) or len(ids) != 1 or isinstance(key[0][1], bytes):
            raise ValueError("unknown key")
        entries.append((ids.pop(), e[1][1], len(key)))
    return entries


def load(path):
    with open(path, "rb") as fh:
        return parse(fh.read())


def encode(entries):
    data = b""
    for aid, t, copies in entries:
        key = b"".join(varint(k << 3) + varint(aid) for k in range(1, copies + 1))
        inner = b"\x0a" + varint(len(key)) + key + b"\x10" + varint(t)
        data += b"\x0a" + varint(len(inner)) + inner
    return data


def save(path, original, added):
    # Keep the existing entries byte for byte (their order is not always by time)
    # and append the new ones, the way Ubisoft Connect adds fresh unlocks.
    with open(path, "wb") as fh:
        fh.write(original + encode(added))


def gid_order(path):
    """Sort by game ID as a number (46 before 101); odd names go last."""
    gid = os.path.splitext(os.path.basename(path))[0]
    return (0, int(gid), path) if gid.isdigit() else (1, 0, path)


def pick(files, games):
    print("Achievement files found:\n")
    base = [os.path.basename(f) for f in files]
    # Two accounts can have the same game: then show the account folder too
    tags = [f"[{os.path.basename(os.path.dirname(f))[:8]}/{b}]" if base.count(b) > 1 else f"[{b}]"
            for f, b in zip(files, base)]
    w, nw = max(map(len, tags)), len(str(len(files)))
    for n, (f, tag) in enumerate(zip(files, tags), 1):
        gid = os.path.splitext(os.path.basename(f))[0]
        print(f"  {n:>{nw}}. {tag:<{w}}  {games.get(gid, {}).get('name', '')}".rstrip())
    while True:
        choice = input("\nWhich one? Type its number: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(files):
            return files[int(choice) - 1]


def main():
    print("=== Ubisoft Connect achievement fixer ===\n")
    files = sorted(glob.glob(os.path.join(SPOOL, "*", "*.spool")), key=gid_order)
    if not files:
        print(f"No achievement files found in:\n  {SPOOL}\nPlay the game once with Ubisoft Connect first.")
        return
    games = load_games()
    path = files[0] if len(files) == 1 else pick(files, games)
    gid = os.path.splitext(os.path.basename(path))[0]
    game = games.get(gid, {})
    names = game.get("achievements", {})
    if game.get("name"):
        print(f"\nGame: {game['name']}")

    with open(path, "rb") as fh:
        data = fh.read()
    entries = []
    try:
        entries = parse(data)
        ok = encode(entries) == data
    except (IndexError, ValueError):
        ok = False
    if not ok:
        print("\nThis file doesn't look like a normal achievement file. Nothing was created.")
        return
    layouts = sorted({c for _, _, c in entries})
    if len(layouts) > 1:
        print(f"\nThis file mixes entry layouts ({', '.join(f'{c}x ID' for c in layouts)}),")
        print("so it's unclear how to add to it. Nothing was created.")
        return
    copies = layouts[0] if layouts else 1
    print(f"\nFile layout: ID stored {copies}x per entry", end="")
    if all(t == 0 for _, t, _ in entries) and entries:
        print(" (rebuilt by Ubisoft Connect: no unlock dates)")
    else:
        print()
    have = sorted(a for a, _, _ in entries)
    if names:
        print(f"\nYou have {len(set(have) & set(names))} of {len(names)} achievements ([x] = have, [ ] = missing):")
        for a in sorted(set(names) | set(have)):
            print(f"  [{'x' if a in have else ' '}]{label(a, names)}")
        missing = [a for a in sorted(names) if a not in have]
        if missing:
            print(f"\nMissing: {' '.join(map(str, missing))}")
    else:
        print(f"\nYou have {len(have)} achievements:")
        for a in have:
            print(label(a, names))

    out = os.path.join(HERE, f"{gid}.spool")
    original = os.path.join(HERE, f"{gid}_original.spool")
    taken = [f for f in (out, original) if os.path.exists(f)]
    if taken:
        print("\nThese files already exist next to the script, and they won't be replaced:")
        for f in taken:
            print(f"  {f}")
        print("Move or delete them, then run the script again.")
        return

    if game.get("help"):
        print(f"\nAchievement numbers: {game['help']}")
    typed = input("\nType the achievement numbers to add, separated by spaces (e.g. 41 42 70): ")
    words = typed.replace(",", " ").split()
    bad = [x for x in words if not (x.isascii() and x.isdigit())]
    if bad:
        print(f"Not numbers: {' '.join(bad)}. Nothing was created; run the script again.")
        return
    new = [a for a in dict.fromkeys(map(int, words)) if a not in have]
    if not new:
        print("Nothing to add.")
        return
    unknown = [a for a in new if names and a not in names]
    if unknown:
        print(f"\nNot in this game's achievement list: {' '.join(map(str, unknown))}")
        if input("Add them anyway? Type yes to continue: ").strip().lower() != "yes":
            print("Nothing was created.")
            return

    now = int(dt.datetime.now(dt.timezone.utc).timestamp())
    shutil.copy2(path, original)
    save(out, data, [(a, now + k, copies) for k, a in enumerate(new)])

    print("\nAdded:")
    for a in new:
        print(label(a, names))
    print(f"\nCreated next to this script:\n  {out}   <- new file\n  {original}   <- backup of your current file")
    print("\nNext:\n  1. Close Ubisoft Connect completely (also the tray icon).")
    print(f"  2. Copy the new {gid}.spool into this folder and choose 'Replace':\n     {os.path.dirname(path)}")
    print("  3. Start Ubisoft Connect (online) and launch the game.")
    if os.name == "nt":
        os.startfile(os.path.dirname(path))  # opens the folder for step 2


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\nSomething went wrong: {e}\nYour Ubisoft files were not changed.")
    input("\nPress Enter to close...")
