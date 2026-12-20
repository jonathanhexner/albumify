"""Set the R2 bucket's browser-access rule (CORS) for the website (spec-120 T6.3b, R11).

The browser PUTs originals to signed URLs (``uploads/``) and GETs photos from signed links (``jobs/``), so the bucket
must allow those two methods from the website's addresses, and from nowhere else. The addresses are the public
API's own list, ``site_origins`` in ``configs/public.yaml`` (or ``$ALBUMIFY_SITE_ORIGINS``), so the API and the
bucket never disagree.

    .venv/Scripts/python scripts/r2_cors.py            # dry run: prints the rule, changes nothing
    .venv/Scripts/python scripts/r2_cors.py --apply    # sets it on the bucket

Setting a bucket's CORS needs an R2 API token with Admin Read & Write, which the app's own keys do not have; its
key pair is read from ``R2_ADMIN_ACCESS_KEY_ID`` / ``R2_ADMIN_SECRET_ACCESS_KEY`` (with ``R2_ACCOUNT_ID`` and
``R2_BUCKET``), from the environment or ``.env`` (read first, without overriding the environment), and never
printed. ``site_origin_regex`` cannot be expressed in a bucket rule (R2 takes exact origins, one ``*`` at most); a
regex set there is reported and left out.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if TYPE_CHECKING:
    from sim_bench.public_api.limits import Limits

logger = logging.getLogger("r2_cors")

ADMIN_ENV = ("R2_ACCOUNT_ID", "R2_ADMIN_ACCESS_KEY_ID", "R2_ADMIN_SECRET_ACCESS_KEY", "R2_BUCKET")
METHODS = ["GET", "PUT"]                  # signed GET (photo links) and signed PUT (uploads)
HEADERS = ["Content-Type"]                # the signed PUT carries it (and its length, which is not a CORS header)


def cors_rules(limits: "Limits") -> Dict[str, List[Dict[str, Any]]]:
    """The bucket's CORS configuration for ``limits.site_origins`` (S3 API shape, which R2 accepts); browsers reuse
    it for ``limits.cors_max_age_s``, the same as the API's own CORS answer."""
    if not limits.site_origins:
        raise ValueError("configs/public.yaml has no site_origins: nothing may reach the bucket from a browser")
    if limits.site_origin_regex:
        logger.warning("site_origin_regex %r is not expressible in a bucket rule; left out", limits.site_origin_regex)
    return {"CORSRules": [{"AllowedOrigins": list(limits.site_origins), "AllowedMethods": METHODS,
                           "AllowedHeaders": HEADERS, "ExposeHeaders": ["ETag"],
                           "MaxAgeSeconds": int(limits.cors_max_age_s)}]}


def admin_client() -> Any:
    """An S3 client on R2 with the admin token's keys (the app's ``r2_client``, other keys)."""
    from sim_bench.storage.object_store import r2_client

    missing = [v for v in ADMIN_ENV if not os.environ.get(v)]
    if missing:
        raise RuntimeError(f"needs an R2 admin token: {', '.join(missing)} unset")
    return r2_client(os.environ["R2_ADMIN_ACCESS_KEY_ID"], os.environ["R2_ADMIN_SECRET_ACCESS_KEY"])


def apply_rules(client: Any, bucket: str, rules: Dict[str, List[Dict[str, Any]]]) -> Dict[str, List[Dict[str, Any]]]:
    """Set ``rules`` on ``bucket`` and return what the bucket reports back."""
    client.put_bucket_cors(Bucket=bucket, CORSConfiguration=rules)
    return {"CORSRules": client.get_bucket_cors(Bucket=bucket)["CORSRules"]}


def load_env() -> None:
    """``.env`` into the environment (``$ALBUMIFY_SITE_ORIGINS``, the admin token), without overriding what is set."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        logger.debug("python-dotenv not installed: using the environment as it is")
        return
    load_dotenv(override=False)


def main(argv: Optional[List[str]] = None) -> int:
    from sim_bench.public_api.limits import load_limits

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="set the rule on the bucket (default: dry run)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    load_env()                                    # before the limits: the origins may come from .env
    rules = cors_rules(load_limits())
    print(json.dumps(rules, indent=2))            # the rule itself is the script's output; everything else is logged
    if not a.apply:
        logger.info("dry run: nothing changed (--apply sets it)")
        return 0
    bucket = os.environ.get("R2_BUCKET", "")
    now = apply_rules(admin_client(), bucket, rules)
    logger.info("bucket %s now allows %s from %s", bucket, ", ".join(METHODS),
                ", ".join(now["CORSRules"][0]["AllowedOrigins"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
