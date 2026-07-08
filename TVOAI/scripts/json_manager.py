"""
Module: json_manger.py
Author: Marco Graciano
Date: Jun 29, 2026
"""

import json
import logging


__logger = logging.getLogger(__name__)


def save_json(data: dict, file_path: str) -> bool:
    """
    Save a dict to disk as a JSON file.

    Returns False if there is no data to save or if writing fails, so the
    caller can react without dealing with exceptions itself.

    :param data: Dict to serialize. If None, nothing is written.
    :param file_path: Destination path for the JSON file.
    :return: True if the file was written, False otherwise.
    """
    if data is None:
        __logger.warning("No data to save for %s", file_path)
        return False

    __logger.debug("Saving JSON to %s", file_path)

    try:
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        __logger.info("Saved JSON to %s", file_path)
        return True

    except Exception as e:
        __logger.error("Failed to save JSON to %s: %s", file_path, e)
        return False


def load_json(file_path: str) -> dict | None:
    """
    Load a JSON file from disk and return it as a dict.

    Returns None if the file is missing, unreadable, or contains invalid
    JSON, so the caller can react without dealing with exceptions itself.

    :param file_path: Path to the JSON file to read.
    :return: Parsed content as a dict, or None if loading fails.
    """
    __logger.debug("Loading JSON from %s", file_path)

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        __logger.info("Loaded JSON from %s", file_path)
        return data

    except Exception as e:
        __logger.error("Failed to load JSON from %s: %s", file_path, e)
        return None
