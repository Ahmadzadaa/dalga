FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DALGA_HOSTED=1 DALGA_DATA=/data PORT=8080
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home dalga && mkdir /data && chown dalga /data
COPY dalga/ dalga/
COPY web/ web/
COPY kit/ kit/
COPY run.py audit.py .
USER dalga
EXPOSE 8080
CMD ["python","run.py"]
HEALTHCHECK --interval=15s --timeout=4s --start-period=5s --retries=3 CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/health',timeout=3).close()"
