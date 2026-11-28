FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
RUN useradd -m bot && mkdir -p /srv/data && chown bot /srv/data
USER bot
CMD ["python", "-m", "app.bot"]
