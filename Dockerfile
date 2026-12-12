FROM python:3.14-slim
ENV JOBRIGHT_DATA=/data PYTHONDONTWRITEBYTECODE=1
WORKDIR /worker
COPY scripts/collect.py scripts/muse.py ./
USER 10001
ENTRYPOINT ["python","muse.py"]
CMD ["preview"]
