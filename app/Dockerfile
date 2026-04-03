FROM python:latest
RUN apt-get update && apt-get install -y ffmpeg
COPY src/ /MusicManager
WORKDIR /MusicManager
RUN pip install -r requirements.txt && pip install -U yt-dlp
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]

