"""Test package.

Point Reo's data folder at a throwaway directory before any ``reo`` module is imported, so no test can
write to the real database, audit log, memory or clipboard history. Some tests build a Hub without
passing a store, and the tool bridge audits through whichever Hub was registered last; without this
those rows landed in the user's own data folder.
"""

import atexit
import os
import shutil
import tempfile

if not os.environ.get("REO_DATA_DIR"):
    _tmp = tempfile.mkdtemp(prefix="reo-tests-")
    os.environ["REO_DATA_DIR"] = _tmp
    atexit.register(shutil.rmtree, _tmp, ignore_errors=True)
