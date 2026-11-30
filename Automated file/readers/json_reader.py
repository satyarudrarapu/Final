import json
from readers.common import post_process
from processing.flatten import flatten_json_data

def read_json(file_path):
    with open(file_path, "r", encoding="utf-8") as json_file:
        data = json.load(json_file)

    df = flatten_json_data(data)
    return post_process(df, ".json")
