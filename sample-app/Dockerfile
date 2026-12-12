# Small Python base image; the app has no dependencies.
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

# Run as a non-root user for basic safety.
RUN useradd --create-home appuser
USER appuser

ENV PORT=8080
EXPOSE 8080
CMD ["python", "app.py"]
