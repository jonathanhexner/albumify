"""Set the R2 bucket's browser-access rule (CORS) for the website (spec-120 T6.3b, R11).

The browser PUTs originals to signed URLs (``uploads/``) and GETs photos from signed links (``jobs/``), so the bucket
must allow those two methods from the website's addresses, and from nowhere else. The addresses are the public
API's own list, ``site_origins`` in ``configs/public.yaml``, so the API and the bucket never disagree.

    .venv/Scripts/python scripts/r2_cors.py            # dry run: prints the rule, changes nothing
    .venv/Scripts/python scripts/r2_cors.py --apply    # sets it on the bucket

Setting a bucket's CORS needs an R2 API token with Admin Read & Write, which the app's own keys do not have; its
key pair is read from ``R2_ADMIN_ACCESS_KEY_ID`` / ``R2_ADMIN_SECRET_ACCESS_KEY`` (with ``R2_ACCOUNT_ID`` and
``R2_BUCKET``), from the environment or ``.env``, and never printed. ``site_origin_regex`` cannot be expressed in a
bucket rule (R2 takes exact origins, one ``*`` at most); a regex set there is reported and left out.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Dict, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

logger = logging.getLogger("r2_cors")

ADMIN_ENV = ("R2_ACCOUNT_ID", "R2_ADMIN_ACCESS_KEY_ID", "R2_ADMIN_SECRET_ACCESS_KEY", "R2_BUCKET")
METHODS = ["GET", "PUT"]                  # signed GET (photo links) and signed PUT (uploads)
HEADERS = ["Content-Type"]                # the signed PUT carries it (and its length, which is not a CORS header)
MAX_AGE_S = 3600


def cors_rules(limits) -> Dict:
    """The bucket's CORS configuration for ``limits.site_origins`` (S3 API shape, which R2 accepts)."""
    if not limits.site_origins:
        raise ValueError("configs/public.yaml has no site_origins: nothing may reach the bucket from a browser")
    if limits.site_origin_regex:
        logger.warning("site_origin_regex %r is not expressible in a bucket rule; left out", limits.site_origin_regex)
    return {"CORSRules": [{"AllowedOrigins": list(limits.site_origins), "AllowedMethods": METHODS,
                           "AllowedHeaders": HEADERS, "ExposeHeaders": ["ETag"], "MaxAgeSeconds": MAX_AGE_S}]}


def admin_client():
    import boto3
    from botocore.config import Config

    missing = [v for v in ADMIN_ENV if not os.environ.get(v)]
    if missing:
        raise RuntimeError(f"needs an R2 admin token: {', '.join(missing)} unset")
    return boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                        aws_access_key_id=os.environ["R2_ADMIN_ACCESS_KEY_ID"],
                        aws_secret_access_key=os.environ["R2_ADMIN_SECRET_ACCESS_KEY"], region_name="auto",
                        config=Config(signature_version="s3v4"))


def apply_rules(client, bucket: str, rules: Dict) -> Dict:
    """Set ``rules`` on ``bucket`` and return what the bucket reports back."""
    client.put_bucket_cors(Bucket=bucket, CORSConfiguration=rules)
    return {"CORSRules": client.get_bucket_cors(Bucket=bucket)["CORSRules"]}


def main(argv: Optional[list] = None) -> int:
    from sim_bench.public_api.limits import load_limits

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="set the rule on the bucket (default: dry run)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    rules = cors_rules(load_limits())
    print(json.dumps(rules, indent=2))
    if not a.apply:
        logger.info("dry run: nothing changed (--apply sets it)")
        return 0
    try:                                          # only now: a dry run reads no keys at all
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    bucket = os.environ.get("R2_BUCKET", "")
    now = apply_rules(admin_client(), bucket, rules)
    logger.info("bucket %s now allows %s from %s", bucket, ", ".join(METHODS),
                ", ".join(now["CORSRules"][0]["AllowedOrigins"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
