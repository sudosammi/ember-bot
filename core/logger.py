import asyncio
from datetime import datetime
from core.database import get_guild_config

_BOT_INSTANCE = None

def register_bot_for_logs(bot) -> None:
    global _BOT_INSTANCE
    _BOT_INSTANCE = bot

async def _push_discord_log(guild_id: int, category: str, message: str, timestamp: str):
    if _BOT_INSTANCE is None:
        return
    cfg = get_guild_config(guild_id)
    log_ch_id = cfg.get("log_channel_id")
    if not log_ch_id:
        return
    guild = _BOT_INSTANCE.get_guild(guild_id)
    if not guild:
        return
    channel = guild.get_channel(log_ch_id)
    if channel:
        try:
            await channel.send(f"`[{timestamp}]` **`[{category}]`** {message}")
        except Exception:
            pass

def log_event(guild_name: str, category: str, message: str, guild_id: int = None) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] [{guild_name}] [{category}] {message}")

    target_gid = guild_id
    if target_gid is None and _BOT_INSTANCE is not None:
        for g in _BOT_INSTANCE.guilds:
            if g.name == guild_name:
                target_gid = g.id
                break

    if target_gid is not None and _BOT_INSTANCE is not None:
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(_push_discord_log(target_gid, category, message, ts))
        except RuntimeError:
            pass
