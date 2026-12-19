import os
import aiosqlite

os.makedirs("data", exist_ok=True)
DB_PATH = os.path.join("data", "bot_database.db")

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                balance_stars INTEGER DEFAULT 0,
                referrer_id INTEGER,
                referrals_count INTEGER DEFAULT 0,
                total_spent_stars INTEGER DEFAULT 0,
                total_requests INTEGER DEFAULT 0,
                is_banned INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()

async def add_user(user_id: int, username: str | None, referrer_id: int | None = None):
    await init_db()  # Гарантирует, что таблица users существует перед любым запросом
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
        if not await cursor.fetchone():
            if referrer_id == user_id:
                referrer_id = None
            await db.execute(
                "INSERT INTO users (user_id, username, referrer_id) VALUES (?, ?, ?)",
                (user_id, username, referrer_id)
            )
            if referrer_id:
                await db.execute(
                    "UPDATE users SET referrals_count = referrals_count + 1 WHERE user_id = ?",
                    (referrer_id,)
                )
            await db.commit()


async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        return await cursor.fetchone()

async def update_balance(user_id: int, stars_delta: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET balance_stars = MAX(0, balance_stars + ?) WHERE user_id = ?",
            (stars_delta, user_id)
        )
        await db.commit()

async def record_purchase(user_id: int, stars_paid: int, bonus_ref_stars: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT total_spent_stars, referrer_id FROM users WHERE user_id = ?", (user_id,))
        user = await cursor.fetchone()

        is_first_purchase = (user["total_spent_stars"] == 0) if user else False

        await db.execute(
            "UPDATE users SET balance_stars = balance_stars + ?, total_spent_stars = total_spent_stars + ? WHERE user_id = ?",
            (stars_paid, stars_paid, user_id)
        )

        referrer_bonus_given = None
        if is_first_purchase and user and user["referrer_id"]:
            referrer_bonus_given = user["referrer_id"]
            await db.execute(
                "UPDATE users SET balance_stars = balance_stars + ? WHERE user_id = ?",
                (bonus_ref_stars, referrer_bonus_given)
            )

        await db.commit()
        return referrer_bonus_given

async def increment_usage(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET total_requests = total_requests + 1 WHERE user_id = ?",
            (user_id,)
        )
        await db.commit()

async def get_stats():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            SELECT 
                COUNT(*) as total_users,
                COALESCE(SUM(total_spent_stars), 0) as stars,
                COALESCE(SUM(total_requests), 0) as requests
            FROM users
        """)
        return await cursor.fetchone()

async def get_all_user_ids():
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT user_id FROM users WHERE is_banned = 0")
        rows = await cursor.fetchall()
        return [r[0] for r in rows]
