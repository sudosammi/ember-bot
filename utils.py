import json
import os
import asyncio
from datetime import datetime

CONFIG_FILE = "config.json"

DEFAULT_GUILD_CONFIG = {
    "console_channel_id": None,
    "log_channel_id": None,
    "roles": {
        "applicant": None,
        "verified": None,
        "bot": None
    },
    "channels": {
        "verification": None,
        "verification_vc": None,
        "general": None,
        "only_media": None,
        "music_vc": None,
        "intro": None,
        "information": None,
        "rules": None
    },
    "vc_managers": [],
    "intro_sticky_msg_id": None,
    "verify_panel_msg_id": None,
    "user_intros": {},
    "active_tickets": {}
}

def load_all_configs() -> dict:
    if not os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f, indent=4)
        return {}
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return {}

def save_all_configs(data: dict) -> None:
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

def ensure_schema(cfg: dict) -> dict:
    """Safely backfills any new v2.1 keys into older server configs without overwriting existing IDs."""
    for key, default_val in DEFAULT_GUILD_CONFIG.items():
        if key not in cfg:
            cfg[key] = json.loads(json.dumps(default_val))
        elif isinstance(default_val, dict):
            for sub_k, sub_v in default_val.items():
                if sub_k not in cfg[key]:
                    cfg[key][sub_k] = sub_v
    return cfg

def get_guild_config(guild_id: int) -> dict:
    data = load_all_configs()
    gid = str(guild_id)
    if gid not in data:
        data[gid] = json.loads(json.dumps(DEFAULT_GUILD_CONFIG))
        save_all_configs(data)
    else:
        updated = ensure_schema(data[gid])
        data[gid] = updated
    return data[gid]

def update_guild_config(guild_id: int, new_config: dict) -> None:
    data = load_all_configs()
    data[str(guild_id)] = ensure_schema(new_config)
    save_all_configs(data)

# --- LIVE TERMINAL + DISCORD LOG ROUTER ---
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

# --- CONSOLE RESTRICTION CHECK ---
async def is_console_channel(interaction) -> bool:
    if interaction.guild is None:
        return False
    cfg = get_guild_config(interaction.guild.id)
    console_id = cfg.get("console_channel_id")

    if not console_id:
        await interaction.response.send_message(
            "⚠️ Ember console is not initialized yet. An administrator must run `.setupember` first.",
            ephemeral=True
        )
        return False

    if interaction.channel_id != console_id:
        await interaction.response.send_message(
            f"🔒 **Access Denied:** Ember commands can only be executed inside <#{console_id}>.",
            ephemeral=True
        )
        return False

    return True
