# TLS 反向代理部署示例

> 本文档提供 Asimon 控制面启用 TLS 加密的部署方案。
> 默认部署使用 HTTP 明文传输，适用于本地开发和课程演示。
> 在需要网络隔离不足的场景（如共享 WiFi 演示、远程访问），建议启用 TLS。

---

## 方案 A: Caddy 反向代理（推荐，自动 HTTPS）

### 1. 目录结构

```
asimon-agent/
  Caddyfile
  certs/           (Caddy 自动管理)
```

### 2. Caddyfile

```caddyfile
asimon.localhost {
    reverse_proxy asimon-server:8000
    tls internal
}
```

或使用自签名证书：

```caddyfile
asimon.localhost {
    reverse_proxy asimon-server:8000
    tls {
        issuer internal
    }
}
```

### 3. docker-compose.yaml 追加

```yaml
services:
  caddy:
    image: caddy:2-alpine
    container_name: asimon-caddy
    restart: unless-stopped
    ports:
      - "8443:443"
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - ./certs:/data
    networks:
      - asimon-net
    depends_on:
      asimon-server:
        condition: service_healthy
```

### 4. 访问

```
https://localhost:8443
```

---

## 方案 B: nginx + 自签名证书

### 1. 生成自签名证书

```powershell
mkdir certs
openssl req -x509 -nodes -days 365 -newkey rsa:2048 `
  -keyout certs/asimon-key.pem `
  -out certs/asimon-cert.pem `
  -subj "/CN=localhost"
```

### 2. nginx.conf

```nginx
events { worker_connections 128; }

http {
    server {
        listen 443 ssl;
        server_name localhost;

        ssl_certificate     /etc/nginx/certs/asimon-cert.pem;
        ssl_certificate_key /etc/nginx/certs/asimon-key.pem;
        ssl_protocols       TLSv1.2 TLSv1.3;
        ssl_ciphers         HIGH:!aNULL:!MD5;

        location / {
            proxy_pass http://asimon-server:8000;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto https;
        }
    }
}
```

### 3. docker-compose.yaml 追加

```yaml
services:
  nginx:
    image: nginx:alpine
    container_name: asimon-nginx
    restart: unless-stopped
    ports:
      - "8443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./certs:/etc/nginx/certs:ro
    networks:
      - asimon-net
    depends_on:
      asimon-server:
        condition: service_healthy
```

### 4. 访问

```
https://localhost:8443
```

浏览器会提示证书不受信任（自签名），点击"高级" -> "继续访问"即可。

---

## 安全注意事项

1. 自签名证书仅适用于开发和演示，生产环境应使用 Let's Encrypt 等受信任 CA 签发的证书。
2. 启用 TLS 后，建议在 `.env` 中设置 `ASIMON_CONTROL_TOKEN` 以启用 Bearer Token 认证，形成传输加密 + 身份认证的双层防护。
3. 浏览器通过 HTTPS 访问后，WebUI 中"本地偏好"保存的 token 也会受到传输加密保护。
4. 反向代理与 Asimon Server 之间的内部通信（nginx/Caddy -> asimon-server:8000）仍为 HTTP，但该链路仅在 Docker bridge 网络内，风险可控。

---

## 与威胁建模的对应

| 威胁 | 修复前 | 修复后 |
|------|:---:|:---:|
| B1: Bearer Token 被中间人嗅探 | 明文 HTTP | TLS 加密传输 |
| B2: API 调用内容被窃听 | 明文 HTTP | TLS 加密传输 |
| B2: 响应内容被篡改 | 无完整性保护 | TLS 提供完整性校验 |

参见 `docs/05_威胁建模与安全分析.md` 第 2-3 节。
