FROM python:3.10-slim-bookworm

ENV PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ffmpeg git nodejs npm gcc build-essential \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app/
COPY . /app/
RUN pip3 install --no-cache-dir -U -r requirements.txt

RUN sed -i 's/MIN_CHANNEL_ID = -1002147483647/MIN_CHANNEL_ID = -1009999999999/' \
    /usr/local/lib/python3.10/site-packages/pyrogram/utils.py
CMD ["bash", "start"]
