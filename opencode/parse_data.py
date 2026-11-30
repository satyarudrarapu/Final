import re
import json
from datetime import datetime, timezone
from pathlib import Path
from bs4 import BeautifulSoup

HTML_FILE = Path("raw_data/opencode_data.html")
OUTPUT_FILE = Path("raw_data/opencode_data.json")

def get_large_script(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    scripts = soup.find_all("script")
    return max((s.string or s.get_text() for s in scripts), key=len)

def extract_objects(section_name: str, script: str) -> list[dict]:
    pattern = re.compile(
        rf'\b{re.escape(section_name)}\s*:\s*(?:\$R\[\d+\]\s*=\s*)?([\[{{])',
        re.DOTALL,
    )
    m = pattern.search(script)
    if not m:
        return []

    open_char = m.group(1)
    close_char = ']' if open_char == '[' else '}'
    start_pos = m.start(1)

    depth, in_str, esc, end_pos = 0, False, False, start_pos
    for i, ch in enumerate(script[start_pos:], start_pos):
        if esc:esc = False; continue
        if ch == '\\' and in_str: esc = True; continue
        if ch == '"' and not esc: in_str = not in_str; continue
        if in_str: continue
        if ch == open_char: depth += 1
        elif ch == close_char:
            depth -= 1
            if depth == 0:  end_pos = i;  break

    raw_block = script[start_pos : end_pos + 1]

    records = []
    obj_depth, obj_start, in_str, esc = 0, None, False, False
    for i, ch in enumerate(raw_block):
        if esc: esc = False; continue
        if ch == '\\' and in_str: esc = True; continue
        if ch == '"' and not esc: in_str = not in_str; continue
        if in_str: continue
        if ch == '{':
            if obj_depth == 0:  obj_start = i
            obj_depth += 1
        elif ch == '}':
            obj_depth -= 1
            if obj_depth == 0 and obj_start is not None:
                record = js_object_to_dict(raw_block[obj_start : i + 1])
                if record:
                    records.append(record)
                obj_start = None
    return records


def js_object_to_dict(js_obj: str) -> dict | None:
    json_str = re.sub(r'(?<!["\w])(\w+)\s*:', r'"\1":', js_obj)
    json_str = re.sub(r'""(\w+)"":', r'"\1":', json_str)
    json_str = json_str.replace(":undefined", ":null")
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        record = {}
        for kv in re.finditer(r'(\w+)\s*:\s*("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?)', js_obj):
            key, val = kv.group(1), kv.group(2)
            try:
                record[key] = json.loads(val)
            except json.JSONDecodeError:
                record[key] = val.strip('"')
        return record if record else None

def extract_market_share(script: str) -> list[dict]:
    m = re.search(r'\busage\s*:\s*\$R\[\d+\]\s*=', script)
    if not m:
        return []

    start_pos = script.index('[', m.end())
    depth, in_str, esc, end_pos = 0, False, False, start_pos
    for i, ch in enumerate(script[start_pos:], start_pos):
        if esc: esc = False; continue
        if ch == '\\' and in_str: esc = True; continue
        if ch == '"' and not esc: in_str = not in_str; continue
        if in_str: continue
        if ch == '[': depth += 1
        elif ch == ']':
            depth -= 1
            if depth == 0:  end_pos = i;  break

    block = script[start_pos : end_pos + 1]
    rows = []
    date_pattern = re.compile(r'date\s*:"([^"]+)"')
    seg_pattern  = re.compile(r'model\s*:"([^"]+)"\s*,\s*value\s*:([\d.]+)')

    for date_m in date_pattern.finditer(block):
        date_str = date_m.group(1)
        seg_open = block.find("segments", date_m.end())
        if seg_open == -1:
            continue
        eq_pos   = block.find("=", seg_open, seg_open + 30)
        arr_open = block.index("[", eq_pos) if eq_pos != -1 else block.index("[", seg_open)

        d2, es2, is2, seg_end = 0, False, False, arr_open
        for j, ch in enumerate(block[arr_open:], arr_open):
            if es2: es2 = False; continue
            if ch == '\\' and is2: es2 = True; continue
            if ch == '"' and not es2: is2 = not is2; continue
            if is2: continue
            if ch == '[':  d2 += 1
            elif ch == ']':
                d2 -= 1
                if d2 == 0:  seg_end = j;  break

        for seg_m in seg_pattern.finditer(block[arr_open : seg_end + 1]):
            rows.append({"date": date_str, "model": seg_m.group(1), "value": float(seg_m.group(2))})

    return rows


def main():
    print("Parsing HTML ...")

    html = HTML_FILE.read_text(encoding="utf-8")
    script = get_large_script(html)

    results = {}

    lb_match = re.search(r'\bleaderboard\s*:\s*\$R\[\d+\]\s*=\s*\{', script)
    results["leaderboard"] = extract_objects("daily", script[lb_match.start():]) if lb_match else []

    for js_key, out_key in [
        ("tokenCost", "token_cost"),
        ("cacheRatio", "cache_ratio"),
        ("sessionCost","session_cost"),
        ("retention", "retention"),
    ]:
        results[out_key] = extract_objects(js_key, script)

    results["market_share"] = extract_market_share(script)

    output = {
        "scraped_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "https://opencode.ai/data/",
        **results,
    }

    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    for key, val in results.items():
        print(f"  {key:<18} → {len(val)} records")
    print(f"Saved → {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
