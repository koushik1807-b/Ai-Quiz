import logging
import yaml
from pathlib import Path

# Load config
config_path = Path(__file__).parent.parent.parent.parent / "config.yml"
try:
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)
except Exception as e:
    print(f"Warning: Could not load config.yml: {e}")
    config = {"logging": {"level": "INFO", "format": "%(levelname)s:%(message)s"}}

# Setup Logger
logger = logging.getLogger("smartquizzer")
log_level = getattr(logging, config.get("logging", {}).get("level", "INFO").upper(), logging.INFO)
logger.setLevel(log_level)

formatter = logging.Formatter(config.get("logging", {}).get("format", "%(asctime)s - %(name)s - %(levelname)s - %(message)s"))

# Console Handler
ch = logging.StreamHandler()
ch.setFormatter(formatter)
logger.addHandler(ch)

# Optional: File Handler
log_file = config.get("logging", {}).get("file")
if log_file:
    try:
        fh = logging.FileHandler(log_file)
        fh.setFormatter(formatter)
        logger.addHandler(fh)
    except Exception as e:
        print(f"Warning: Could not setup file logger: {e}")
