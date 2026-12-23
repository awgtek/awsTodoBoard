import html
import urllib.parse
import boto3

s3 = boto3.client("s3")

BUCKET_NAME = "awgie-to-do-list"
FILE_KEY = "board.txt"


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
        new_content = parsed.get("content", [""])[0]
        # Normalize Windows line endings to standard Unix \n
        new_content = new_content.replace("\r\n", "\n")

        s3.put_object(
            Bucket=BUCKET_NAME,
            Key=FILE_KEY,
            Body=new_content.encode("utf-8"),
            ContentType="text/plain; charset=utf-8",
        )
        message = (
            "<p style='color: green; font-weight: bold;'>Saved to S3!</p>"
        )

    # Fetch current file content from S3
    obj = s3.get_object(Bucket=BUCKET_NAME, Key=FILE_KEY)
    current_text = obj["Body"].read().decode("utf-8")
    safe_text = html.escape(current_text)

    # Render simple HTML editor
    page = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Edit {html.escape(FILE_KEY)}</title>
    <style>
        body {{ font-family: sans-serif; max-width: 800px; margin: 2rem auto; padding: 0 1rem; }}
        textarea {{ width: 100%; height: 65vh; font-family: monospace; font-size: 14px; padding: 10px; }}
        button {{ margin-top: 10px; padding: 10px 20px; font-size: 16px; cursor: pointer; }}
    </style>
</head>
<body>
    <h2>Editing: {html.escape(FILE_KEY)}</h2>
    {message}
    <form method="POST">
        <textarea name="content">{safe_text}</textarea><br>
        <button type="submit">Save Changes</button>
    </form>
</body>
</html>"""

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "text/html; charset=utf-8"},
        "body": page,
    }
