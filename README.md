# USB Camera → WebRTC

Учебный проект: трансляция изображения с USB-видеокамеры (V4L2 / UVC) в браузер
по WebRTC в локальной сети. Сервер на Python: FastAPI + aiortc + OpenCV.

## Возможности

- Захват видео с `/dev/video2` (HD USB Camera) через OpenCV.
- Передача видео в браузер по WebRTC (aiortc, кодек VP8).
- Сигналинг через WebSocket (`/ws`).
- Простая веб-страница со стримом (`/`).
- Зависимости и версии управляются через [`uv`](https://docs.astral.sh/uv/).
- Альтернативный запуск в Docker-контейнере.

## Требования

- Linux (проверено на Ubuntu 22.04), камера UVC.
- Python >= 3.10 и `uv` >= 0.7 **или** Docker + Docker Compose.
- Утилиты диагностики (опционально): `v4l-utils` (`v4l2-ctl`).

## Быстрый старт (uv)

```bash
git clone git@github.com:KonstantinLjapin/usb_camera_work.git
cd usb_camera_work

uv sync
uv run uvicorn main:app --host 0.0.0.0 --port 8000
```

Откройте в браузере (Chrome/Firefox):

```text
http://<IP-этой-машины>:8000
```

Видео начнёт транслироваться автоматически.

## Быстрый старт (Docker)

```bash
docker compose up --build
```

Или вручную:

```bash
docker build -t usb-camera-work .
docker run --rm -p 8000:8000 --device /dev/video2:/dev/video2 usb-camera-work
```

> Для доступа к Docker пользователь должен быть в группе `docker`
> (или используйте `sudo docker`). Камера прокидывается через `--device`.

## Определение камеры

```bash
v4l2-ctl --list-devices
v4l2-ctl -d /dev/video2 --all
```

В данном проекте используется камера:

```text
HD USB Camera: HD USB Camera (usb-0000:00:14.0-2):
	/dev/video2
	/dev/video3
	/dev/media1
```

Захват выполняется с `/dev/video2`. Другое устройство можно указать переменной
окружения `CAMERA_DEVICE`, например:

```bash
CAMERA_DEVICE=/dev/video0 uv run uvicorn main:app --host 0.0.0.0 --port 8000
```

## Переменные окружения

| Переменная      | По умолчанию  | Назначение                        |
| --------------- | ------------- | --------------------------------- |
| `CAMERA_DEVICE` | `/dev/video2` | Путь к устройству захвата V4L2    |

## Структура проекта

```text
camera.py            захват кадров (OpenCV VideoCapture)
webrtc.py            WebRTC-трек и WebSocket-сигналинг (aiortc)
main.py              FastAPI-приложение (страница, /health, /ws)
static/index.html    браузерный клиент (WebRTC)
scripts/e2e_test.py  end-to-end тест без браузера
pyproject.toml       зависимости проекта (uv)
uv.lock              зафиксированные версии пакетов
Agents.md            техническая спецификация для кодового агента
Dockerfile           сборка контейнера
docker-compose.yml   запуск контейнера с камерой
```

## HTTP API

| Метод | Путь      | Описание                              |
| ----- | --------- | ------------------------------------- |
| GET   | `/`       | Веб-страница с видеотрансляцией       |
| GET   | `/health` | Проверка живости: `{"status": "ok"}`  |
| WS    | `/ws`     | Сигналинг WebRTC (offer/answer/ICE)   |

## Проверка без браузера

Запустите сервер, затем во втором терминале:

```bash
uv run python scripts/e2e_test.py
```

Скрипт эмулирует браузер вторым WebRTC-пиром и печатает полученные кадры
(ожидаемо: 10 кадров 640x480, `E2E OK`).

## Устранение неполадок

- **`Failed to open camera device`** — камера занята другим процессом
  (например, уже запущенным сервером) или неверный путь устройства.
- **Нет видео в браузере** — проверьте, что сервер слушает `0.0.0.0`, порт 8000
  открыт в файрволе, и браузер открыт по IP машины, а не `localhost` с другого
  устройства.
- **DTLS-ошибки в логах** — в проекте зафиксирован `pyopenssl<26`; более новые
  версии ломают DTLS-хендшейк aiortc.
- **Docker: permission denied** — добавьте пользователя в группу `docker`:
  `sudo usermod -aG docker $USER` (нужен повторный вход).

## Статус

Учебный проект, находится в развитии. Технические детали этапов разработки —
в `Agents.md`.
