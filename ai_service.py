import base64
import tempfile
import os
import cv2
from openai import AsyncOpenAI
from config import POLZA_API_KEY, POLZA_BASE_URL, MODEL_NAME, PROMPTS

client = AsyncOpenAI(
    api_key=POLZA_API_KEY,
    base_url=POLZA_BASE_URL,
)

def extract_frames_from_video(video_bytes: bytes, max_frames: int = 24) -> list[str]:
    """Извлекает до max_frames равномерных кадров из видео и кодирует их в JPEG base64."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
        tmp.write(video_bytes)
        tmp_path = tmp.name

    frames_b64 = []
    try:
        cap = cv2.VideoCapture(tmp_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total_frames <= 0:
            return []

        step = max(1, total_frames // max_frames)
        current_frame = 0

        while len(frames_b64) < max_frames:
            cap.set(cv2.CAP_PROP_POS_FRAMES, current_frame)
            ret, frame = cap.read()
            if not ret:
                break

            # Уменьшаем разрешение для быстрой отправки и экономии токенов (ширина до 640px)
            h, w = frame.shape[:2]
            if w > 640:
                new_h = int(h * (640 / w))
                frame = cv2.resize(frame, (640, new_h))

            _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            frames_b64.append(base64.b64encode(buffer).decode("utf-8"))
            current_frame += step

        cap.release()
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    return frames_b64


async def analyze_video_with_astra(video_bytes: bytes, mode: str) -> tuple[bool, str]:
    """
    Нарезает видео на последовательность кадров и отправляет в GPT-6.3 Astra через Polza.ai.
    """
    system_prompt = PROMPTS.get(mode, PROMPTS["lie_detector"])
    frames_b64 = extract_frames_from_video(video_bytes, max_frames=24)

    if not frames_b64:
        return False, "⚠️ Не удалось прочитать кадры из видеофайла. Попробуйте отправить другое видео."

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
            max_tokens=900,
            temperature=0.3
        )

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
        return False, f"❌ Ошибка при обращении к нейросети Astra 6.3: `{str(e)}`\nПопытка не списана."


    except Exception as e:
        return False, f"❌ Ошибка при обращении к нейросети Astra 6.3: `{str(e)}`\nПопытка не списана."
