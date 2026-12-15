# ubisoft-achievement-fixer

A small Python script to **check and fix bugged achievements** in Ubisoft Connect's local achievement files (`.spool`).

Sometimes a game doesn't unlock an achievement you clearly earned. A sequence gets skipped after a connection drop, or a challenge never triggers. Ubisoft Connect keeps your unlocked achievements in a small local file, and this tool shows what's in it and lets you add the missing entry.

Tested on **Assassin's Creed III Remastered**: three bugged achievements (Sequence 7, Sequence 8, and the Jäger notoriety challenge) unlocked after adding them. They also unlocked on **Steam**, which picks them up once Ubisoft Connect has them.

> **Only use this for achievements you actually earned.** This is an unofficial tool, not affiliated with or supported by Ubisoft. Use at your own risk, and always keep a backup.

## Requirements

- [Python 3.8+](https://www.python.org/downloads/). No extra packages needed.

## Where the files are

```
%LOCALAPPDATA%\Ubisoft Game Launcher\spool\<your account ID>\<game ID>.spool
```

Each game has its own file, named after its Ubisoft game ID. A game sold in more than one edition (for example on Steam and in Ubisoft Connect) can have a separate ID, and file, for each.

Games with an achievement list in the [`games`](games) folder:

| Game | File | Achievements |
|---|---|---|
| Far Cry 3 | `46.spool`, `101.spool` (two editions) | 44 |
| Assassin's Creed Revelations | `59.spool` | 48 |
| Far Cry 3 Blood Dragon | `316.spool` | 19 |
| Assassin's Creed IV Black Flag | `437.spool` | 60 |
| Assassin's Creed III Remastered | `5184.spool` | 84 |

## Usage

1. Download `spool_tool.py` and the `games` folder into the same folder, for example `Desktop\spool_fix\`. The script works without `games`, but then it shows only numbers, not names, and can't tell which achievements are missing.
2. **Double-click `spool_tool.py`.** (If it opens in a text editor instead: right-click → Open with → Python.)
3. Pick the game. For games in the table above, the script lists every achievement and marks which ones you have (`[x]`) and which are missing (`[ ]`). To only check, press Enter at the next prompt.
4. Type the achievement numbers to add, for example `41 42 70`, and press Enter.
5. **Close Ubisoft Connect completely**, including the tray icon.
6. Copy the new `<game ID>.spool` from the script's folder into the spool folder and choose **Replace**. The script opens the folder for you; if it doesn't, paste `%LOCALAPPDATA%\Ubisoft Game Launcher\spool` into the File Explorer address bar and open the folder inside it (named after your Ubisoft account ID).
7. Start Ubisoft Connect **while online**, launch the game, and check that the achievements appeared.

**The script never changes or replaces any existing file.** It reads your achievement file and creates two new files next to the script:

- `<game ID>.spool`: your achievements plus the new ones, ready to copy in
- `<game ID>_original.spool`: an untouched copy of your current file

Your existing entries are kept byte for byte, and the new ones are added at the end with the current time, the same way Ubisoft Connect adds an unlock.

The script also:
- skips numbers you already have
- stops if you type something that isn't a number
- asks before adding a number that isn't in the game's achievement list
- won't create anything from a file it doesn't recognise
- stops instead of overwriting if its output files already exist next to it

**Double-check the numbers before step 6.** Once Ubisoft Connect syncs an achievement, it most likely can't be removed again.

**To restore your original file:** close Ubisoft Connect, rename `<game ID>_original.spool` to `<game ID>.spool`, and copy it into the spool folder. This only helps before Ubisoft Connect has synced; it doesn't remove achievements that already unlocked.

### Don't delete spool files

If you delete a spool file, Ubisoft Connect rebuilds it from your account the next time you play that edition of the game. The achievements come back, but **the unlock dates don't**: every entry gets time `0`, and the file uses a different layout (see [File format](#file-format)). Playing again doesn't restore the dates. Keep a copy of your spool folder before trying anything.

## Achievement IDs

The file only stores numbers, not names. For the games in the table, the script shows the names itself. For other games, find the achievement on SteamDB (`https://steamdb.info/app/<Steam app ID>/stats/`) and use the number at the end of its API name, for example `AC3Remaster_Ach_41` → `41`.

That the Steam number matches the Ubisoft ID has been checked against real spool files for every game in the table. For other games, check it before trusting it. Numbering doesn't always start at 1 or have no gaps: in AC Revelations it starts at 12, and 29 and 40 don't exist.

## File format

A `.spool` file is a plain [protobuf](https://protobuf.dev/programming-guides/encoding/) message. It has no header and no checksum, just one entry per unlocked achievement:

```proto
message SpoolFile {
  repeated Entry entries = 1;
}
message Entry {
  AchievementKey key = 1;
  uint64 unlocked_at = 2;   // Unix time, seconds, UTC; 0 in rebuilt files
}
message AchievementKey {
  uint32 id = 1;            // Ubisoft achievement ID
  uint32 id_2 = 2;          // only in rebuilt files: same value as id
  uint32 id_3 = 3;          // only in rebuilt files: same value as id
  uint32 id_4 = 4;          // only in rebuilt files: same value as id
}
```

(Field names are made up. Protobuf only stores field numbers.)

Entries are not always in unlock order. Older entries can come sorted by ID, with newer ones added after them in time order.

### Two layouts

**Normal files** store the ID once. One entry, byte by byte:

```
0a 0a  0a 02 08 1f  10 d8 f2 87 d8 06
│  │   │  │  │  │   │  └─ timestamp varint (2026-11-21 20:04:40 UTC)
│  │   │  │  │  │   └─ field 2, varint
│  │   │  │  │  └─ ID 31
│  │   │  │  └─ field 1, varint
│  │   │  └─ key length 2
│  │   └─ field 1 (key), length-delimited
│  └─ entry length 10
└─ field 1 (entry), length-delimited
```

**Rebuilt files**, which Ubisoft Connect writes when a spool file is missing, store the ID four times and have no date:

```
0a 0c  0a 08 08 1f 10 1f 18 1f 20 1f  10 00
             └─────── ID 31 ×4 ──────┘ └─ time 0
```

The script detects the layout and writes new entries the same way. New entries in a rebuilt file get the current time and all four ID copies. This matches both layouts as seen so far, but nobody has yet seen Ubisoft Connect itself add an unlock to a rebuilt file, so treat your first fix on one as a test. A file that mixes both layouts is refused.

You can inspect any file with `protoc --decode_raw < 5184.spool`.

## Troubleshooting

- **"doesn't look like a normal achievement file"**: the file is damaged or in a layout the script doesn't know, so it was left alone. To send a spool file to someone, zip it first, because some upload paths corrupt binary files.
- **"mixes entry layouts"**: the file has entries in both layouts, so it's unclear how to add to it. Nothing was created. Please [open an issue](../../issues).
- **"rebuilt by Ubisoft Connect: no unlock dates"**: only for information. The file was rebuilt after being deleted; see [Don't delete spool files](#dont-delete-spool-files).
- **"Not in this game's achievement list"**: the number is almost certainly a typo. Type `yes` only if you're sure.
- **"No achievement files found"**: play the game at least once through Ubisoft Connect so the file exists.
- **"These files already exist"**: move or delete the old `<game ID>.spool` and `<game ID>_original.spool` next to the script, then run it again.
- **Achievements didn't appear**: Ubisoft Connect was probably still running when you copied the file. Close it fully and copy the file again.

## Adding a game

Each game can have a file in the [`games`](games) folder named `<game ID>.json`. The script works without one; the file adds the game's name, achievement names, and a hint for finding IDs:

```json
{
  "name": "Assassin's Creed III Remastered",
  "help": "Where to look up achievement numbers for this game.",
  "achievements": {
    "41": "The Whites of Their Eyes: Complete Sequence 7",
    "70": "Jager Bomb: After becoming fully Notorious, kill 10 Jagers before losing your notoriety"
  }
}
```

All fields are optional. Only list a game's full achievement list if you've checked that its numbers match the spool file, for example that story achievements appear in the file in the order you played them. A wrong name next to a number is worse than no name, and the script treats numbers missing from the list as typos. Save the file as UTF-8. A file that can't be read is skipped with a warning.

If you get it working for another game, please open a pull request with its file, or [open an issue](../../issues) with the game and the numbers you used.

## License

[MIT](LICENSE)
