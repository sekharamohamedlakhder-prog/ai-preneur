"""Frozen settings. Single source: the exam-tested model file (frozen_model.py)."""
from .frozen_model import H, N, K_NEAR, K_FAR, WATCH, DANGER, MAIN, MIN_OWN  # noqa: F401

NEVER = 999          # delay code for "never paid"
LOST_AFTER = 45      # a customer still unpaid 45 days after the due date = "may never pay"
SEED = 42            # same seed everywhere: same file -> same numbers
PAYDAY = "26 to 3"   # payday window used by the model (is_payday)
