"""Mode C: Poll an S3 bucket for new rotated log files every 60 seconds."""
import asyncio
import os
import gzip
import logging
from typing import Callable, Awaitable

logger = logging.getLogger(__name__)


async def poll_s3(on_line: Callable[[str], Awaitable[None]]) -> None:
    """Poll S3 bucket for new log files. Requires boto3 and redis."""
    try:
        import boto3
        import redis.asyncio as aioredis
    except ImportError as e:
        raise RuntimeError(f"S3 mode requires boto3 and redis: {e}") from e

    bucket = os.environ["S3_BUCKET"]
    prefix = os.environ.get("S3_PREFIX", "")
    interval = int(os.environ.get("S3_POLL_INTERVAL", "60"))
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    redis_key = "urjza:s3:last_processed"

    s3 = boto3.client("s3")
    redis = aioredis.from_url(redis_url, decode_responses=True)

    while True:
        try:
            last_processed = await redis.get(redis_key) or ""
            paginator = s3.get_paginator("list_objects_v2")
            pages = paginator.paginate(Bucket=bucket, Prefix=prefix)

            keys = []
            for page in pages:
                for obj in page.get("Contents", []):
                    key = obj["Key"]
                    if key > last_processed:
                        keys.append(key)

            keys.sort()
            for key in keys:
                logger.info("processing s3://%s/%s", bucket, key)
                resp = s3.get_object(Bucket=bucket, Key=key)
                body = resp["Body"].read()

                if key.endswith(".gz"):
                    body = gzip.decompress(body)

                for raw_line in body.decode(errors="replace").splitlines():
                    stripped = raw_line.strip()
                    if stripped:
                        await on_line(stripped)

                await redis.set(redis_key, key)

        except Exception as e:
            logger.error("s3 poll error: %s", e)

        await asyncio.sleep(interval)
