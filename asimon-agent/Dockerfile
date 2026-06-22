FROM python:3.13-trixie

RUN python -m pip install --no-cache-dir -i https://mirrors.aliyun.com/pypi/simple/ uv

COPY ./asimon/pyproject.toml /asimon/pyproject.toml
COPY ./asimon/uv.lock /asimon/uv.lock
WORKDIR /asimon
RUN uv sync --frozen --no-install-project -i https://mirrors.aliyun.com/pypi/simple/

COPY ./asimon /asimon
RUN uv sync --frozen -i https://mirrors.aliyun.com/pypi/simple/

ENV TZ=Asia/Shanghai
