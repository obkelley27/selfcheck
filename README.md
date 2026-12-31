# selfcheck

Runs a folder of small checks, for example every night, and tells you what changed since last time.

A list with thirty green lines and one red line is easy to misread. So selfcheck tells you which failure is new, since when an old one has been failing, what was fixed, and which check has disappeared.

## What you need

macOS or Linux and Python 3.9 or newer. Nothing to install.

## Try it

```sh
python3 selfcheck.py run examples
```

```
PASS  clock                          0.0 s  the year is 2030
PASS  disk space                     0.0 s  120 GB free
SKIP  web page                       0.0 s  SELFCHECK_URL is not set
2 passed, 0 failed, 1 skipped
```

## Write your own check

Make a file whose name starts with `check_` and ends in `.py` or `.sh`. The last line it prints is shown as the reason.

| Exit code | Means |
|---|---|
| 0 | passed |
| 77 | skipped |
| anything else | failed |

```sh
# my-checks/check_backup.sh
find "$HOME/backup" -name "*.zip" -mtime -2 | grep -q . || { echo "no backup in the last two days"; exit 1; }
echo "the backup is fresh"
```

Then run `python3 selfcheck.py run my-checks`.

## Useful to know

- Four checks run at the same time. Use `--jobs 1` when they get in each other's way.
- A check that hangs is stopped after 60 seconds, together with what it started, and counts as failed. Change it with `--timeout`.
- A folder without checks counts as failed. A run that tests nothing should not look green.
- `--only disk` runs a part. A part run is not written to the history.
- `python3 selfcheck.py history my-checks` shows the last runs.
- The exit code is 0 when all is well and 1 when something failed, so other tools can use it.

## Every night

With cron, at 3:15 AM (use your own folders):

```
15 3 * * * cd /path/to/selfcheck && python3 selfcheck.py run my-checks > last-night.txt 2>&1
```

## Limits

- Checks run as you, with your rights. Only run checks you have read.
- selfcheck doesn't send messages. It gives you text and an exit code.
- The history file grows by one line per run and is never shortened.

## Tests

```sh
python3 test_selfcheck.py
```
