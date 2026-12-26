import html
import json
import urllib.parse
import boto3

s3 = boto3.client("s3")

BUCKET_NAME = "awgie-to-do-list"
FILE_KEY = "board.txt"


def _load_records():
    obj = s3.get_object(Bucket=BUCKET_NAME, Key=FILE_KEY)
    text = obj["Body"].read().decode("utf-8")
    records = []
    for line in text.splitlines():
        line = line.strip()
        if line:
            records.append(json.loads(line))
    return records


def _records_to_text(records):
    return "\n".join(json.dumps(r) for r in records) + "\n"


def lambda_handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    message = ""

    # Handle Form Save (POST)
    if method == "POST":
        body = event.get("body", "")
        if event.get("isBase64Encoded"):
            import base64

            body = base64.b64decode(body).decode("utf-8")

        parsed = urllib.parse.parse_qs(body)
        records = _load_records()

        # Determine the number of rows from the form fields.
        indices = set()
        for k in parsed:
            if k.startswith("item_"):
                indices.add(int(k.split("_")[1]))
            elif k.startswith("inStock_"):
                indices.add(int(k.split("_")[1]))
        n = max(indices) + 1 if indices else len(records)

        for i in range(n):
            rec = records[i] if i < len(records) else {}
            # Start with the editable fields, then preserve the rest.
            new = {"item": rec.get("item", ""), "inStock": rec.get("inStock", False)}
            item_key = f"item_{i}"
            inStock_key = f"inStock_{i}"
            if item_key in parsed:
                new["item"] = parsed[item_key][0]
            if inStock_key in parsed:
                new["inStock"] = True
            else:
                new["inStock"] = False
            for k, v in rec.items():
                if k not in ("item", "inStock"):
                    new[k] = v
            if i < len(records):
                records[i] = new
            else:
                records.append(new)

        new_text = _records_to_text(records)
        s3.put_object(
            Bucket=BUCKET_NAME,
            Key=FILE_KEY,
            Body=new_text.encode("utf-8"),
            ContentType="text/plain; charset=utf-8",
        )
        message = (
            "<p style='color: green; font-weight: bold;'>Saved to S3!</p>"
        )

    # Fetch current file content from S3 and render the editor.
    records = _load_records()

    rows = []
    for i, rec in enumerate(records):
        item = html.escape(str(rec.get("item", "")))
        in_stock = "checked" if rec.get("inStock", False) else ""
        rows.append(
            "        <div class=\"row\">\n"
            f"            <input type=\"checkbox\" name=\"inStock_{i}\" value=\"true\" {in_stock}>\n"
            f"            <label>Item {i + 1}:</label>\n"
            f"            <input type=\"text\" name=\"item_{i}\" value=\"{item}\">\n"
            "        </div>"
        )
    rows_html = "\n".join(rows)

    page = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Edit {html.escape(FILE_KEY)}</title>
    <style>
        body {{ font-family: sans-serif; max-width: 800px; margin: 2rem auto; padding: 0 1rem; }}
        .row {{ display: flex; align-items: center; margin-bottom: 4px; gap: 8px; }}
        input[type="text"] {{ flex: 1; padding: 4px; }}
        button {{ margin-top: 10px; padding: 8px 16px; cursor: pointer; }}
    </style>
</head>
<body>
    <h2>Editing: {html.escape(FILE_KEY)}</h2>
    {message}
    <form method="POST">
        {rows_html}
        <button type="submit">Save Changes</button>
    </form>
</body>
</html>"""

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "text/html; charset=utf-8"},
        "body": page,
    }
