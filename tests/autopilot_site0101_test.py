"""«Автопилот», вторая часть (tests/autopilot0101_test.py): настоящий сайт с номером выпуска правда меняет сам себя — хороший выпуск, битый, обрыв посреди замены."""
import os, runpy
from pathlib import Path
os.environ["AP_PART"] = "site"
runpy.run_path(str(Path(__file__).with_name("autopilot0101_test.py")), run_name="__main__")
