from datetime import datetime

def info(message):
    print(message)

def error(message):
    print("  Error: " + str(message))

def skip(message):
    print("  Skipped — " + str(message))
