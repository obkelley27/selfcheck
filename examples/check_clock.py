"""Fails when the clock of this computer is obviously wrong."""
import datetime, sys
year = datetime.date.today().year
print("the year is %d" % year)
sys.exit(0 if 2026 <= year < 2100 else 1)
