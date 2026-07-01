# Dance Learning MVP

本项目是一个本地可运行的舞蹈视频分解原型：上传舞蹈视频后，后端按音乐节拍截取关键帧并识别人体姿态，前端按 `1-1, 1-2, 1-3, 1-4...` 展示分解动作。

## 技术栈

- Web：React + Vite + TypeScript
- Backend：FastAPI + OpenCV + librosa + MediaPipe
- 动作要领：默认 rules provider，可选豆包 LLM provider
- 本地存储：`data/uploads`、`data/outputs`
- 任务状态：文件版 `status.json`，不依赖 Redis / 数据库
- FFmpeg：通过 Python 依赖 `imageio-ffmpeg` 自动提供，不要求系统全局安装

## 启动后端

```bash
cd /Users/bytedance/Documents/Code/dance-learning-mvp/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

也可以直接运行：

```bash
cd /Users/bytedance/Documents/Code/dance-learning-mvp/backend
chmod +x run.sh
./run.sh
```

## 启用豆包动作要领

默认使用本地 `rules` provider，不需要外部服务。要启用豆包 LLM provider：

```bash
cd /Users/bytedance/Documents/Code/dance-learning-mvp/backend
cp .env.example .env
```

然后在 `.env` 中填写：

```text
MOTION_CUE_PROVIDER=llm
DOUBAO_MODEL=doubao-seed-1-8-251228
DOUBAO_API_KEY=你的豆包 API Key
DOUBAO_BATCH_SIZE=8
```

重新启动后端后，新分析的视频会使用豆包生成动作要领。LLM provider 会按批次生成动作要领，默认 8 拍调用一次，减少 API 调用次数与耗时。LLM 调用失败或未配置 key 时，会自动回退到 rules provider。

## 启动前端

```bash
cd /Users/bytedance/Documents/Code/dance-learning-mvp/web
npm install
npm run dev
```

打开：

```text
http://127.0.0.1:5173
```

## MVP 能力

- 上传本地舞蹈视频
- 自动检测音乐节拍并生成拍号
- 按节拍截取代表帧
- 使用 MediaPipe 生成身体骨架叠加图
- 生成头部、身体、手臂、腿部、脚步的动作要领
- 原视频播放、暂停、倍速、逐拍跳转
- 镜像播放
- 拖动节拍点并保存，后端重新生成分解动作

## 数据输出

每个任务会生成：

```text
data/outputs/{job_id}/
  status.json
  result.json
  audio.wav
  frames/
    beat_0001.jpg
    beat_0001_pose.jpg
```

`result.json` 是后续训练、跟练评分或动作语义生成可以复用的结构化入口。
