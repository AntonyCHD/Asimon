## CI Runner 搭建说明

### 1. Runner 是什么

`.gitlab-ci.yml` 只定义要执行的任务。真正拉取代码、启动镜像、运行测试命令的是 GitLab Runner。

Runner 可以来自三类来源：

- shared runner：GitLab 实例或学校统一提供。
- group runner：课程组或项目组提供，组内项目共享。
- project runner：当前项目专属 Runner，可以由项目维护者注册到本项目。

如果 GitLab 作业显示 blocked/pending，并提示没有可用 Runner，说明任务已经创建，但没有执行器接单。这通常不是代码测试失败。

### 2. tag 的含义

CI job 的 `tags` 是 Runner 选择器，不是课程编号或作业编号。

- job 没有 `tags`：只能被允许运行无标签作业的 Runner 接走。
- job 写了 `tags: [asimon]`：只能被同时拥有 `asimon` tag 的 Runner 接走。
- job 写错 tag：作业会一直 blocked。

本项目当前 `.gitlab-ci.yml` 不写 job tag，优先匹配允许无标签作业的 Runner。若后续项目 Runner 配置了固定 tag，例如 `asimon-docker`，再同步把该 tag 写入 `.gitlab-ci.yml`。

### 3. 是否必须老师提供

不一定。只要具备项目 Runner 注册权限，就可以自己在服务器、虚拟机、WSL2 或长期在线的主机上注册 project runner。

但如果 GitLab 页面没有新建 project runner 的入口、看不到 runner token，或者没有权限启用 shared/group runner，就需要老师或 GitLab 管理员处理。

### 4. 推荐的最小 Runner 方案

本项目的自动 validate 阶段只需要：

- Linux 环境；
- Docker executor；
- 能拉取 `python:3.12-slim`；
- 能访问清华 PyPI 镜像安装 `uv` 和 Python 依赖；
- 允许运行无标签作业。

`docker_smoke` 是手动 integration 阶段，涉及 Docker-in-Docker 或宿主机 Docker socket，权限要求更高。第一次配置 Runner 时可以先不验证 `docker_smoke`，先保证自动 validate 阶段通过。

### 5. Docker 方式注册 project runner

在一台可以长期联网的 Linux/WSL2/Docker 主机上执行：

```bash
mkdir -p /srv/gitlab-runner/config

docker run -d --name gitlab-runner --restart always \
  -v /srv/gitlab-runner/config:/etc/gitlab-runner \
  -v /var/run/docker.sock:/var/run/docker.sock \
  gitlab/gitlab-runner:latest
```

然后在 GitLab 项目页面进入：

```text
Settings -> CI/CD -> Runners
```

新建 project runner，复制 GitLab 给出的 runner token。注册时使用：

```bash
docker run --rm -it \
  -v /srv/gitlab-runner/config:/etc/gitlab-runner \
  gitlab/gitlab-runner:latest register \
  --url https://git.cuc.edu.cn \
  --token <PROJECT_RUNNER_TOKEN> \
  --executor docker \
  --docker-image python:3.12-slim \
  --description asimon-docker-runner
```

注册选项建议：

- Run untagged jobs：开启。
- Protected：先关闭，除非只允许保护分支运行。
- Locked to current project：开启。
- Tags：可留空；若填写 `asimon-docker`，则 `.gitlab-ci.yml` 也必须同步配置相同 tag。

### 6. 验证顺序

1. 推送任意小提交或在 GitLab 页面 retry pipeline。
2. 先确认 `unit_tests`、`compile_check`、`security_policy` 从 blocked 变成 running。
3. 三个 validate 作业通过后，再考虑手动运行 `docker_smoke`。
4. 如果远端 Runner 暂时不可用，本地先运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_ci_local.ps1
```

### 7. 安全注意事项

- Runner 会执行仓库里的 CI 脚本，不要把它注册在存放重要个人资料或密钥的主机上。
- 不要把 runner token 写入仓库、截图或提交记录。
- 如果开启 Docker socket 或 privileged 模式，Runner 等同拥有较高宿主机权限，只建议在专用虚拟机或一次性实验环境中使用。
- 公开或多人协作项目中，不要让不可信分支随意使用带高权限的 Runner。
