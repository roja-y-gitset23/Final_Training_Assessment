import sys
from pathlib import Path

import boto3

bucket, file = sys.argv[1], Path(sys.argv[2])
s3 = boto3.client("s3", region_name="ap-south-1")
key = f"docs/{file.name}"
s3.upload_file(str(file), bucket, key)
url = s3.generate_presigned_url(
    "get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=600
)
print(url)