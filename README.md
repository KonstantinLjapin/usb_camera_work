# USB Camera → WebRTC

Учебный проект: трансляция изображения с USB-видеокамеры (V4L2 / UVC) в браузер
по WebRTC в локальной сети. Сервер на Python: FastAPI + aiortc + OpenCV.

## Возможности

- Захват видео с HD USB Camera (стабильный by-id путь) через OpenCV.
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
sudo ./scripts/docker_up.sh up --build
```

Скрипт сам находит камеру по стабильному by-id пути и прокидывает её в
контейнер как `/dev/video2` (внутри контейнера путь всегда одинаковый). Если
камера перечислена под другим номером (`/dev/video3` и т.п.), это не важно.

Или вручную:

```bash
CAMERA_HOST_DEVICE="$(readlink -f /dev/v4l/by-id/usb-HD_USB_Camera_HD_USB_Camera-video-index0)" \
  docker compose up --build
```

```bash
docker build -t usb-camera-work .
docker run --rm -p 8000:8000 \
  --device "$(readlink -f /dev/v4l/by-id/usb-HD_USB_Camera_HD_USB_Camera-video-index0)":/dev/video2 \
  usb-camera-work
```

> Для доступа к Docker пользователь должен быть в группе `docker`
> (или используйте `sudo`). Камера прокидывается через `--device`.
> Номер узла на хосте может меняться после переподключения камеры — контейнер
> получает актуальный узел при старте, поэтому после переподключения
> перезапустите compose.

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

По умолчанию приложение использует стабильный udev-путь:

```text
/dev/v4l/by-id/usb-HD_USB_Camera_HD_USB_Camera-video-index0
```

Он сохраняется при переподключении камеры, даже если номер `/dev/videoN`
меняется (например, `/dev/video2` → `/dev/video3`). Если ссылка недоступна,
используется `/dev/video2`. Другое устройство можно указать переменной
окружения `CAMERA_DEVICE`, например:

```bash
CAMERA_DEVICE=/dev/video0 uv run uvicorn main:app --host 0.0.0.0 --port 8000
```

## Переменные окружения

| Переменная           | По умолчанию                             | Назначение                                                        |
| -------------------- | ---------------------------------------- | ----------------------------------------------------------------- |
| `CAMERA_DEVICE`      | by-id HD USB Camera, иначе `/dev/video2` | Путь к устройству захвата V4L2 (внутри контейнера — `/dev/video2`) |
| `CAMERA_HOST_DEVICE` | by-id HD USB Camera, иначе `/dev/video2` | Docker: путь к камере на хосте (прокидывается как `/dev/video2`)  |

## Структура проекта

```text
camera.py            захват кадров (OpenCV VideoCapture)
webrtc.py            WebRTC-трек и WebSocket-сигналинг (aiortc)
main.py              FastAPI-приложение (страница, /health, /ws)
static/index.html    браузерный клиент (WebRTC)
scripts/e2e_test.py  end-to-end тест без браузера
scripts/docker_up.sh запуск Docker с автоопределением камеры
tests/               pytest-тесты (камера, WebRTC-трек)
pyproject.toml       зависимости проекта (uv)
uv.lock              зафиксированные версии пакетов
Agents.md            техническая спецификация для кодового агента
Dockerfile           сборка контейнера
docker-compose.yml   запуск контейнера с камерой
```

## Отключение и переподключение камеры

При кратковременном пропадании USB-устройства (включая дребезг контактов)
приложение не зависает:

- чтение кадра ограничено таймаутом (по умолчанию 2 с);
- устройство автоматически переоткрывается (не чаще раза в ~1 с);
- в браузер вместо видео отправляется заглушка «CAMERA OFFLINE»;
- после восстановления камеры трансляция возобновляется автоматически.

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

## Тесты

```bash
uv run pytest -q
```

Тесты не требуют физической камеры: используется поддельная реализация
`cv2.VideoCapture`. Проверяются таймауты чтения, переподключение, backoff,
заглушка «CAMERA OFFLINE» и восстановление трансляции.

## Устранение неполадок

- **`Failed to open camera device`** в логах, в браузере «CAMERA OFFLINE» —
  камера отключена, занята другим процессом или перечислена под другим номером.
  Приложение переподключается само; проверьте `v4l2-ctl --list-devices`.
- **После переподключения камеры номер узла изменился** — не задавайте
  `CAMERA_DEVICE=/dev/videoN` вручную без необходимости: по умолчанию
  используется стабильный by-id путь.
- **Нет видео в браузере** — проверьте, что сервер слушает `0.0.0.0`, порт 8000
  открыт в файрволе, и браузер открыт по IP машины, а не `localhost` с другого
  устройства.
- **DTLS-ошибки в логах** — в проекте зафиксирован `pyopenssl<26`; более новые
  версии ломают DTLS-хендшейк aiortc.
- **Docker: `error gathering device information ... /dev/video2: no such file or directory`** —
  узел камеры на хосте изменился после переподключения. Запускайте через
  `sudo ./scripts/docker_up.sh up --build` — скрипт подставит актуальный узел.
- **Docker: permission denied** — добавьте пользователя в группу `docker`:
  `sudo usermod -aG docker $USER` (нужен повторный вход).

## Статус

Учебный проект, находится в развитии. Технические детали этапов разработки —
в `Agents.md`.
