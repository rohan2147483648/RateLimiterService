# Production-Grade Rate Limiting Service

A robust, high-performance, asynchronous Rate Limiting Service built with **FastAPI**, **asyncio**, and **Redis** (with seamless local memory fallback).

## Features
- **Three Core Algorithms**: Token Bucket, Sliding Window Log, and Leaky Bucket.
- **Dynamic Swapping**: Modify and update limiter algorithms and configurations at runtime.
- **Distributed Ready**: Leverages Redis for distributed coordination and atomic limits.
- **High Resiliency**: Graceful degradation to an in-memory cache if Redis is unavailable.
- **High Concurrency**: Async-first design capable of handling thousands of requests per second.

---

## Directory Structure
```text
rate-limiter/
├── src/
│   ├── init.py
│   ├── algorithms/
│   │   ├── base.py
│   │   ├── token_bucket.py
│   │   ├── sliding_window.py
│   │   └── leaky_bucket.py
│   ├── cache/
│   │   ├── base.py
│   │   ├── manager.py
│   │   ├── redis_cache.py
│   │   └── memory_cache.py
│   ├── limiters/
│   │   ├── factory.py
│   │   └── limiter.py
│   ├── api/
│   │   ├── routes.py
│   │   └── models.py
│   ├── config.py
│   └── logger.py
├── tests/
│   ├── conftest.py
│   ├── test_algorithms.py
│   ├── test_cache.py
│   ├── test_limiter.py
│   └── test_api.py
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## How the Algorithms Work

### 1. Token Bucket
- **Mechanism**: A bucket is filled with tokens at a constant rate up to `burst` capacity. Each request consumes one or more tokens. If the bucket is empty, requests are rejected.
- **Pros**: Handles temporary bursts of traffic smoothly and is memory efficient.
- **When to Use**: Ideal for API endpoints where occasional bursts of traffic are acceptable, but you want to cap the average throughput (e.g., standard REST API endpoints).

### 2. Sliding Window Log
- **Mechanism**: Stores the exact timestamp of every request in a sorted set. When checking limits, older timestamps outside the current sliding window are removed. The remaining request count determines allowance.
- **Pros**: High precision, prevents edge bursts (e.g., double rate at window boundaries).
- **When to Use**: Essential for high-security endpoints or critical tasks where strict rate limits must be enforced (e.g., login, payment, password reset).

### 3. Leaky Bucket
- **Mechanism**: Requests enter a queue/bucket and "leak" out at a constant rate. If the inflow is higher than the leak rate, the queue fills up. Any overflow requests are immediately rejected.
- **Pros**: Smooths out traffic spikes, guaranteeing a stable output rate.
- **When to Use**: Best for background processing, queue consumers, and data synchronization tasks where downstream services require a highly predictable and steady load.

---

## Installation & Setup

### Prerequisites
- Python 3.10+
- Redis (optional, service will degrade to in-memory fallback if not running)

### Setup Virtual Environment
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Running Locally
```bash
uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## Docker Deployment
Run both FastAPI and Redis containers with Docker Compose:
```bash
docker-compose up --build
```
This spawns:
- FastAPI Application on `http://localhost:8000`
- Redis instance on port `6379`

---

## API Documentation

### 1. Create a Rate Limiter
- **Endpoint**: `POST /limiter/create`
- **Request Body**:
  ```json
  {
    "id": "user-login-limiter",
    "config": {
      "algorithm": "token-bucket",
      "rate": 10,
      "window_size": 60,
      "burst": 15
    }
  }
  ```

### 2. Check if a Request is Allowed
- **Endpoint**: `POST /limiter/{id}/check`
- **Request Body**:
  ```json
  {
    "client_key": "user_12345",
    "cost": 1
  }
  ```
- **Response Headers**:
  - `X-RateLimit-Limit`: The total allowed requests limit (`rate`)
  - `X-RateLimit-Remaining`: Remaining capacity
  - `X-RateLimit-Reset`: Unix timestamp when rate limits reset

### 3. Health Check
- **Endpoint**: `GET /health`
- **Response**:
  ```json
  {
    "status": "healthy",
    "cache_connected": true
  }
  ```

---

## Example Client Integration

Here is how you can integrate the service into your client application in Python:

```python
import httpx
import asyncio

async def check_api_rate():
    client_ip = "192.168.1.1"
    async with httpx.AsyncClient() as client:
        # Check rate limit
        resp = await client.post(
            "http://localhost:8000/limiter/user-login-limiter/check",
            json={"client_key": client_ip, "cost": 1}
        )
        data = resp.json()
        
        if data["allowed"]:
            print(f"Request allowed! Remaining: {resp.headers.get('X-RateLimit-Remaining')}")
        else:
            print(f"Rate limit exceeded! Resets at {resp.headers.get('X-RateLimit-Reset')}")

asyncio.run(check_api_rate())
```

---

## Running Tests
Run the entire test suite using `pytest`:
```bash
python -m pytest -v
```
To check coverage:
```bash
pip install pytest-cov
python -m pytest --cov=src tests/
```
