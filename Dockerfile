FROM python:3.12-slim
WORKDIR /oq
COPY sandbox/ sandbox/
RUN useradd -m oq && mkdir -p /oq/runs && chown oq /oq/runs
USER oq
# run with: docker run --network none -v $PWD/runs:/oq/runs ...
ENTRYPOINT ["python", "-m"]
