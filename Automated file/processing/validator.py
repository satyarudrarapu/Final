import os

def is_valid_file_type(file_path, feed):
    expected_type = feed.get("file_type", "").lower()
    actual_ext = os.path.splitext(file_path)[1].lower()
    return actual_ext == expected_type
