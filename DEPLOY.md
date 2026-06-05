# Digital Power Demo 部署方案

这个项目是 Streamlit 应用，入口是 `app.py`。它不能直接部署到 GitHub Pages，因为 GitHub Pages 只能托管静态 HTML/CSS/JS，不能运行 Python 服务。

## 推荐方案 A：Streamlit Community Cloud

适合最快公开演示。

1. 把 `digital_power_demo/` 放到 GitHub 仓库。
2. 打开 <https://share.streamlit.io/>。
3. 选择仓库、分支。
4. App file 填：

```text
digital_power_demo/app.py
```

如果你只把 `digital_power_demo` 作为仓库根目录，App file 填：

```text
app.py
```

5. 部署后会得到一个公网 URL，任何人都能访问。

注意：云端一般没有 MATLAB，所以页面会生成 MATLAB 脚本、报告和 ZIP；`.slx` 只有在部署环境安装了 MATLAB 时才能实时生成。本项目代码已经兼容 `matlab_unavailable`。

## 推荐方案 B：Render

适合比 Streamlit Cloud 更像正式服务的部署。

1. 把项目推到 GitHub。
2. 打开 <https://render.com/> 新建 Web Service。
3. Root Directory 填：

```text
digital_power_demo
```

4. Build Command：

```bash
pip install -r requirements.txt
```

5. Start Command：

```bash
streamlit run app.py --server.address=0.0.0.0 --server.port=$PORT
```

也可以直接使用本目录的 `render.yaml`。

## 推荐方案 C：自己的服务器 / 云主机 Docker 部署

适合长期运行、需要绑定域名、后续可能接 MATLAB 或企业内网资源。

```bash
cd digital_power_demo
docker build -t digital-power-demo .
docker run -d --name digital-power-demo -p 8501:8501 digital-power-demo
```

访问：

```text
http://服务器IP:8501
```

如果要绑定域名，用 Nginx 反向代理到 `127.0.0.1:8501`。

## 静态网页补充

如果只想展示固定 demo，不需要运行 Python，可以部署 `digital_power_demo/web/` 或 `/web_demo/index.html` 到 GitHub Pages。但这只是静态展示，不是 `app.py` 的完整交互能力。
