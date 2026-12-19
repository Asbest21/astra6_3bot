import asyncio
import base64
import logging
import os
import tempfile
import cv2
from openai import AsyncOpenAI
from config import POLZA_API_KEY, POLZA_BASE_URL, MODEL_NAME, PROMPTS

logger = logging.getLogger(__name__)

client = AsyncOpenAI(
    api_key=POLZA_API_KEY,
    base_url=POLZA_BASE_URL,
    timeout=60.0,  # Жесткий лимит ожидания ответа от Polza.ai — 60 секунд
)

def _extract_frames_sync(video_bytes: bytes, max_frames: int = 14) -> list[str]:
    """Быстрое последовательное извлечение кадров без перемотки (grab)."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
        tmp.write(video_bytes)
        tmp_path = tmp.name

    frames_b64 = []
    try:
        cap = cv2.VideoCapture(tmp_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total_frames <= 0:
            total_frames = 300  # Запасное значение, если метаданные видео повреждены

        step = max(1, total_frames // max_frames)
        frame_idx = 0

        while len(frames_b64) < max_frames:
            # grab() просто перелистывает кадр без тяжелого декодирования
            grabbed = cap.grab()
            if not grabbed:
                break

            if frame_idx % step == 0:
                ret, frame = cap.retrieve()
                if ret and frame is not None:
                    h, w = frame.shape[:2]
                    if w > 512:
                        new_h = int(h * (512 / w))
                        frame = cv2.resize(frame, (512, new_h))

                    _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
                    frames_b64.append(base64.b64encode(buffer).decode("utf-8"))

            frame_idx += 1

        cap.release()
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    return frames_b64


async def analyze_video_with_astra(video_bytes: bytes, mode: str) -> tuple[bool, str]:
    """Асинхронная нарезка видео и отправка в GPT-6.3 Astra с логированием этапов."""
    system_prompt = PROMPTS.get(mode, PROMPTS["lie_detector"])

    logger.info("Начинаю нарезку видео на кадры...")
    frames_b64 = await asyncio.to_thread(_extract_frames_sync, video_bytes, 14)
    logger.info(f"Извлечено кадров: {len(frames_b64)}. Отправляю запрос в Polza.ai...")

    if not frames_b64:
        return False, "⚠️ Не удалось прочитать кадры из видеофайла. Попробуйте отправить другое видео или кружок."

    user_content = [
        {
            "type": "text",
            "text": (
                f"Ниже представлена последовательная раскадровка видео ({len(frames_b64)} кадров в хронологическом порядке). "
                "Проанализируй динамику изменений от кадра к кадру согласно системной инструкции."
            )
        }
    ]

    for b64_img in frames_b64:
        user_content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{b64_img}"
            }
        })

    try:
        response = await client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            max_tokens=800,
            temperature=0.3
        )

        logger.info("Ответ от Polza.ai успешно получен!")
        result_text = response.choices[0].message.content.strip()

        if result_text.startswith("BAD_VIDEO"):
            reason = result_text.replace("BAD_VIDEO", "").lstrip(": -.\n")
            return False, (
                f"⚠️ **Видео не подходит для точного анализа!**\n\n"
                f"Причина: {reason}\n\n"
                f"💡 *Попытка не списана. Переснимите ролик при хорошем освещении и крупным планом.*"
            )

        return True, result_text

    except Exception as e:
        logger.error(f"Ошибка при запросе к Polza.ai: {e}")
        return False, f"❌ Ошибка или превышено время ожидания ответа от Astra 6.3: `{str(e)}`\nПопытка не списана."


    except Exception as e:
        return False, f"❌ Ошибка при обращении к нейросети Astra 6.3: `{str(e)}`\nПопытка не списана."
