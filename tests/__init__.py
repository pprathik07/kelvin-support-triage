# Lets plain `python -m unittest` (run from the project root) find these tests,
# while `from helpers import ...` keeps working in every way of running them.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
