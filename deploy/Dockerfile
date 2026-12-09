# SolarPilot image: the CRM (default command) or the website (command in docker-compose.yml), same code.
# The database and the customers' files live in a volume mounted on /data, never in the image.

# 1. the React screens, built once (Node is not in the final image)
FROM node:22.12.0-alpine AS screens
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# 2. the Python server, which also serves the built screens
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=screens /web/dist web/dist
RUN useradd --uid 1000 --create-home app && mkdir /data && chown app /data
ENV SOLARPILOT_STORAGE=/data PYTHONUNBUFFERED=1
USER app
EXPOSE 8502 8600
# behind Nginx: the scheme (https, for Secure cookies) comes from the X-Forwarded-Proto header
CMD ["uvicorn", "solarpilot.api:app", "--host", "0.0.0.0", "--port", "8502", "--proxy-headers", "--forwarded-allow-ips", "*"]
