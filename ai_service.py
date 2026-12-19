import asyncio
import base64

import os
import re
import subprocess
import tempfile
import cv2
import numpy as np
import imageio_ffmpeg



import logging
from openai import AsyncOpenAI
from config import POLZA_API_KEY, VISION_MODEL, AUDIO_MODEL, PROMPTS, MODES

logger = logging.getLogger(__name__)

# Собираем точный адрес API поддомена Polza.ai
REAL_BASE_URL = "https://api.polza" + ".ai/api/v1"
logger.info(f"Инициализация клиента Polza.ai с адресом: {REAL_BASE_URL}")

client = AsyncOpenAI(
    api_key=POLZA_API_KEY,
    base_url=REAL_BASE_URL,
    timeout=60.0,
    max_retries=0,
)


def _clean_text(text: str) -> str:
    """Убирает звездочки, решетки, таблицы и вертикальные палки из ответа нейросети."""
    text = text.replace("*", "").replace("#", "").replace("|", " ").replace("`", "")
    text = re.sub(r"-{3,}", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def _build_collages_sync(video_bytes: bytes, total_target_frames: int) -> list[str]:
    """
    Извлекает total_target_frames (12, 24 или 36) и склеивает их в сетки 4x3 (по 12 кадров на картинку).
    Это сохраняет плавность движения губ и экономит токены.
    """
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
        tmp.write(video_bytes)
        tmp_path = tmp.name

    collages_b64 = []
    try:
        cap = cv2.VideoCapture(tmp_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total_frames <= 0:
            total_frames = 300

        step = max(1, total_frames // total_target_frames)
        extracted = []
        frame_idx = 0

        while len(extracted) < total_target_frames:
            if not cap.grab():
                break
            if frame_idx % step == 0:
                ret, frame = cap.retrieve()
                if ret and frame is not None:
                    # Размер одной миниатюры в сетке: 320x240
                    thumb = cv2.resize(frame, (320, 240))
                    # Подписываем номер кадра, чтобы Astra видела хронологию
                    cv2.putText(
                        thumb, f"#{len(extracted)+1}", (8, 24),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2
                    )
                    extracted.append(thumb)
            frame_idx += 1

        cap.release()

        if not extracted:
            return []

        # Дополняем черными кадрами до кратности 12
        while len(extracted) % 12 != 0:
            extracted.append(np.zeros((240, 320, 3), dtype=np.uint8))

        # Собираем сетки 4 колонки x 3 ряда (итоговое разрешение 1280x720)
        for i in range(0, len(extracted), 12):
            batch = extracted[i:i + 12]
            rows = [np.hstack(batch[r * 4:(r + 1) * 4]) for r in range(3)]
            grid = np.vstack(rows)
            _, buffer = cv2.imencode(".jpg", grid, [cv2.IMWRITE_JPEG_QUALITY, 82])
            collages_b64.append(base64.b64encode(buffer).decode("utf-8"))

    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    return collages_b64

def _extract_audio_sync(video_bytes: bytes) -> str | None:
    """Извлекает mp3 аудиодорожку через встроенный ffmpeg."""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as v_tmp:
        v_tmp.write(video_bytes)
        v_path = v_tmp.name

    a_path = v_path + ".mp3"
    try:
        cmd = [
            ffmpeg_exe, "-y", "-i", v_path,
            "-vn", "-acodec", "libmp3lame", "-ar", "16000", "-ac", "1", "-b:a", "48k",
            a_path
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        if os.path.exists(a_path) and os.path.getsize(a_path) > 500:
            return a_path
        return None
    finally:
        if os.path.exists(v_path):
            os.remove(v_path)

async def _transcribe_audio(video_bytes: bytes) -> str:
    """Распознает голос из видео через Polza.ai."""
    a_path = await asyncio.to_thread(_extract_audio_sync, video_bytes)
    if not a_path:
        return "(Звук на видео отсутствует или неразборчив)"

    try:
        with open(a_path, "rb") as audio_file:
            transcript = await client.audio.transcriptions.create(
                model=AUDIO_MODEL,
                file=("audio.mp3", audio_file, "audio/mpeg"),
                language="ru"
            )
        text = transcript.text.strip()
        return text if text else "(Речь не обнаружена, только фоновый шум)"
    except Exception as e:
        logger.error(f"Ошибка транскрибации аудио ({AUDIO_MODEL}): {e}", exc_info=True)
        return "(Не удалось распознать аудиодорожку)"
    finally:
        if os.path.exists(a_path):
            os.remove(a_path)


async def analyze_video_with_astra(video_bytes: bytes, mode: str) -> tuple[bool, str]:
    mode_cfg = MODES[mode]
    system_prompt = PROMPTS[mode]

    # Параллельно нарезаем сетку кадров и (если нужно) распознаем аудио
    collage_task = asyncio.to_thread(_build_collages_sync, video_bytes, mode_cfg["frames"])
    if mode_cfg["use_audio"]:
        collages_b64, speech_text = await asyncio.gather(collage_task, _transcribe_audio(video_bytes))
    else:
        collages_b64 = await collage_task
        speech_text = None

    if not collages_b64:
        return False, "⚠️ Не удалось прочитать кадры из видео. Попробуйте отправить другой ролик."

    user_prompt = (
        f"Проанализируй прикрепленные раскадровки (всего {len(collages_b64)} сетки по 12 кадров, кадры пронумерованы #1, #2... по порядку времени)."
    )
    if speech_text:
        user_prompt += f"\n\nРасшифровка аудиодорожки (что человек сказал вслух): «{speech_text}»"

    user_content = [{"type": "text", "text": user_prompt}]
    for b64_img in collages_b64:
        user_content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"}
        })

    try:
        response = await client.chat.completions.create(
            model=VISION_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            max_tokens=450,
            temperature=0.25
        )

        raw_text = response.choices[0].message.content or ""
        clean_result = _clean_text(raw_text)

        if not clean_result:
            return False, "⚠️ Нейросеть вернула пустой ответ. Попробуйте отправить видео еще раз."

        if clean_result.startswith("BAD_VIDEO"):
            reason = clean_result.replace("BAD_VIDEO", "").lstrip(": -.\n")
            return False, (
                f"⚠️ Видео не подходит для анализа!\n\n"
                f"Причина: {reason}\n\n"
                f"💡 Звезды не списаны. Переснимите ролик при хорошем свете."
            )

        return True, clean_result

    except Exception as e:
        logger.error(f"Ошибка Polza.ai: {e}")
        return False, f"❌ Ошибка соединения с Astra 6.3: {e}\nЗвезды не списаны."

        return False, f"❌ Ошибка при обращении к нейросети Astra 6.3: `{str(e)}`\nПопытка не списана."
