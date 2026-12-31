"""Fails when the disk has less than 5 GB free."""
import shutil, sys
free = shutil.disk_usage("/").free / 1e9
print("%.0f GB free" % free)
sys.exit(0 if free >= 5 else 1)
