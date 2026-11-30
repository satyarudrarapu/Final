import json
import os
import sys

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config.json")

def load_config():
    if not os.path.exists(CONFIG_PATH):
        print("[FATAL] config.json not found at: " + CONFIG_PATH)
        sys.exit(1)

    with open(CONFIG_PATH, "r") as f:
        config = json.load(f)

    required_keys = ["database", "feeds"]
    for key in required_keys:
        if key not in config:
            print("[FATAL] Missing key in config.json: " + key)
            sys.exit(1)

    if not config["feeds"]:
        print("[FATAL] No feeds defined in config.json")
        sys.exit(1)

    return config

def get_feed_names(config):
    return [feed["name"] for feed in config["feeds"]]
