import os
import time
import logging
from flask import Flask, request, jsonify

# Structured logging
logging.basicConfig(
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"content-service","message":"%(message)s"}',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
APP_VERSION = os.environ.get("APP_VERSION", "1.0.0")

# Simulated content catalogue (in production — RDS or ElastiCache)
CONTENT_CATALOGUE = [
    {"id": "1", "title": "IPL 2024 Highlights", "type": "sports", "duration_mins": 45},
    {"id": "2", "title": "Bigg Boss Season 17", "type": "reality", "duration_mins": 60},
    {"id": "3", "title": "KBC Episode 12", "type": "gameshow", "duration_mins": 55},
    {"id": "4", "title": "News at 9", "type": "news", "duration_mins": 30},
    {"id": "5", "title": "Shark Tank India", "type": "business", "duration_mins": 50},
]

@app.route("/health", methods=["GET"])
def health():
    """Liveness probe endpoint"""
    return jsonify({"status": "healthy", "service": "content-service", "version": APP_VERSION}), 200

@app.route("/ready", methods=["GET"])
def ready():
    """Readiness probe endpoint"""
    # In production: check DB/cache connectivity here
    return jsonify({"status": "ready", "service": "content-service"}), 200

@app.route("/content", methods=["GET"])
def get_content():
    """Return full content catalogue"""
    start_time = time.time()

    content_type = request.args.get("type")
    if content_type:
        filtered = [c for c in CONTENT_CATALOGUE if c["type"] == content_type]
        result = filtered
    else:
        result = CONTENT_CATALOGUE

    duration = (time.time() - start_time) * 1000
    logger.info(f"Content fetch — count={len(result)} filter={content_type} duration_ms={duration:.2f}")

    return jsonify({
        "count": len(result),
        "content": result,
        "service_version": APP_VERSION
    }), 200

@app.route("/content/<content_id>", methods=["GET"])
def get_content_by_id(content_id):
    """Return single content item by ID"""
    item = next((c for c in CONTENT_CATALOGUE if c["id"] == content_id), None)
    if not item:
        logger.warning(f"Content not found: id={content_id}")
        return jsonify({"error": "content not found"}), 404

    logger.info(f"Content fetched: id={content_id} title={item['title']}")
    return jsonify(item), 200

if __name__ == "__main__":
    logger.info(f"Starting content-service version {APP_VERSION}")
    app.run(host="0.0.0.0", port=5001)
