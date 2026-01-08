# ====== Backend on FastAPI with Uvicorn & Python 3.11 ======
FROM python:3.11-slim as base

# 1. Set environment vars
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 2. Create app dir and set workdir
WORKDIR /app

# 3. Install system dependencies

# 4. Copy requirements
COPY requirements.txt ./

# 5. Install python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# 6. Copy app files (add all except virtualenv files)
COPY . .

# 7. Expose port for FastAPI backend
EXPOSE 8000

# 8. By default run backend (can override CMD for frontend serve if need)
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

