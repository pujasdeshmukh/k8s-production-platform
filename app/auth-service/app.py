import os
import time
import logging
import jwt
from datetime import datetime, timedelta
from flask import Flask, request, jsonify

# Structured logging — production standard
logging.basicConfig(
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"auth-service","message":"%(message)s"}',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Secret pulled from environment variable (injected via K8s Secret)
JWT_SECRET = os.environ.get("JWT_SECRET", "fallback-secret-not-for-prod")
APP_VERSION = os.environ.get("APP_VERSION", "1.0.0")

# Simulated user store (in production this would be RDS/ElastiCache)
USERS = {
    "admin": "password123",
    "user1": "pass456"
}

@app.route("/health", methods=["GET"])
def health():
    """Liveness probe endpoint"""
    return jsonify({"status": "healthy", "service": "auth-service", "version": APP_VERSION}), 200

@app.route("/ready", methods=["GET"])
def ready():
    """Readiness probe endpoint"""
    # In production: check DB connection here
    return jsonify({"status": "ready", "service": "auth-service"}), 200

@app.route("/login", methods=["POST"])
def login():
    """Issue JWT token"""
    start_time = time.time()
    data = request.get_json()

    if not data or "username" not in data or "password" not in data:
        logger.warning("Login attempt with missing credentials")
        return jsonify({"error": "username and password required"}), 400

    username = data["username"]
    password = data["password"]

    if USERS.get(username) != password:
        logger.warning(f"Failed login attempt for user: {username}")
        return jsonify({"error": "invalid credentials"}), 401

    token = jwt.encode({
        "sub": username,
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(hours=1)
    }, JWT_SECRET, algorithm="HS256")

    duration = (time.time() - start_time) * 1000
    logger.info(f"Successful login for user: {username} duration_ms={duration:.2f}")

    return jsonify({
        "token": token,
        "expires_in": 3600,
        "token_type": "Bearer"
    }), 200

@app.route("/verify", methods=["POST"])
def verify():
    """Verify JWT token — called by other services"""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return jsonify({"error": "missing or invalid Authorization header"}), 401

    token = auth_header.split(" ")[1]
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return jsonify({"valid": True, "username": payload["sub"]}), 200
    except jwt.ExpiredSignatureError:
        logger.warning("Expired token verification attempt")
        return jsonify({"valid": False, "error": "token expired"}), 401
    except jwt.InvalidTokenError:
        logger.warning("Invalid token verification attempt")
        return jsonify({"valid": False, "error": "invalid token"}), 401

if __name__ == "__main__":
    logger.info(f"Starting auth-service version {APP_VERSION}")
    app.run(host="0.0.0.0", port=5000)
