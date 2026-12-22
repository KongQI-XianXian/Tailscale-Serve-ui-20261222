FROM python:3.12-alpine
RUN apk add --no-cache docker-cli
WORKDIR /app
COPY app.py /app/app.py
EXPOSE 8099
CMD ["python3", "/app/app.py"]
