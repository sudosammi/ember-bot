import os
import json
import datetime
import discord

CONFIG_FILE = "config.json"

DEFAULT_GUILD_CONFIG = {
    "console_channel_id": None,
    "roles": {
        "applicant": None,
        "verified": None
    },
    "channels": {
        "verification": None,
        "general": None,
        "only_media": None,
        "music_vc": None,
        "intro": None,
        "information": None,
        "rules": None
    },
    "staff_role_ids": [],
    "intro_sticky_msg_id": None,
    "user_intros": {}
}

def log_event(guild_name: str, category: str, message: str):
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{now}] [{guild_name}] [{category.upper()}] {message}", flush=True)

def load_all_configs() -> dict:
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    return {}

def save_all_configs(data: dict):
    with open(CONFIG_FILE, "w") as f:
        json.dump(data, f, indent=4)

def get_guild_config(guild_id: int) -> dict:
    all_cfg = load_all_configs()
    gid = str(guild_id)
    if gid not in all_cfg:
        all_cfg[gid] = json.loads(json.dumps(DEFAULT_GUILD_CONFIG))
        save_all_configs(all_cfg)
    else:
        for k, v in DEFAULT_GUILD_CONFIG.items():
            if k not in all_cfg[gid]:
                all_cfg[gid][k] = json.loads(json.dumps(v))
            elif isinstance(v, dict):
                for sub_k, sub_v in v.items():
                    all_cfg[gid][k].setdefault(sub_k, sub_v)
    return all_cfg[gid]

def update_guild_config(guild_id: int, guild_cfg: dict):
    all_cfg = load_all_configs()
    all_cfg[str(guild_id)] = guild_cfg
    save_all_configs(all_cfg)

async def is_console_channel(interaction: discord.Interaction) -> bool:
    if interaction.guild is None:
        return False

    cfg = get_guild_config(interaction.guild.id)
    console_id = cfg.get("console_channel_id")

    if console_id is None:
        await interaction.response.send_message(
            "⚠️ Run `.setupember` in any channel first to initialize this server's CLI console.",
            ephemeral=True
        )
        return False

    if interaction.channel_id != console_id:
        await interaction.response.send_message(
            f"❌ Ember CLI commands are restricted to <#{console_id}>.",
            ephemeral=True
        )
        log_event(interaction.guild.name, "SECURITY", f"Blocked /{interaction.command.name} by {interaction.user} in #{interaction.channel.name}")
        return False

    return True
