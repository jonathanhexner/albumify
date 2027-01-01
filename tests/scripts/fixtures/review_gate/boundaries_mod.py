"""Fixture: routes, a Modal function and a job handler; some logged, some not."""
import logging

logger = logging.getLogger(__name__)


def create_app(app):
    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/v1/albums/{job_id}")
    def get_album(job_id: str):
        return {"id": job_id}

    @app.post("/v1/uploads")
    def create_upload(upload_id: str):
        logger.info("upload %s: start", upload_id)
        try:
            result = {"id": upload_id}
        except ValueError:
            logger.exception("upload %s failed", upload_id)
            raise
        logger.info("upload %s: done", upload_id)
        return result

    return app


@app.function(timeout=60)
def run_job(job_id):
    return job_id


def handle_retry(job_id):
    logger.info("retry start")
    logger.info("retry end")
