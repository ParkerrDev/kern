"""Use the original paired timing protocol with the precondition corpus."""
from evaluation.builds import time_call_ranges
from evaluation.builds.preconditions import CASES


if __name__ == "__main__":
    time_call_ranges.CASES = CASES
    time_call_ranges.main()
