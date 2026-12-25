FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m atlas && mkdir /data && chown atlas /data
COPY . .
ENV ATLAS_DB=/data/library.sqlite
USER atlas
EXPOSE 5050
CMD ["waitress-serve","--listen=0.0.0.0:5050","--call","app:create_app"]
