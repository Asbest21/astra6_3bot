import base64
from openai import AsyncOpenAI
from config import POLZA_API_KEY, POLZA_BASE_URL, MODEL_NAME, PROMPTS

client = AsyncOpenAI(
    api_key=POLZA_API_KEY,
    base_url=POLZA_BASE_URL,
)


async def analyze_video_with_astra(video_bytes: bytes, mode: str) -> tuple[bool, str]:
    """
    Отправляет видео в Astra 6.3.
    Возвращает кортеж: (успех: bool, текст_ответа: str).
    Если видео плохое (BAD_VIDEO), возвращает (False, причина), чтобы не списывать попытку.
    """
    system_prompt = PROMPTS.get(mode, PROMPTS["lie_detector"])
    video_b64 = base64.b64encode(video_bytes).decode("utf-8")

    try:
        response = await client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Проанализируй это видео согласно инструкции."
                        },
                        {
                            "type": "video_url",
                            "video_url": {
                                "url": f"data:video/mp4;base64,{video_b64}"
                            }
                        }
                    ]
                }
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
