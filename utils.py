import os
import json
import discord

CONFIG_FILE = "config.json"

DEFAULT_CONFIG = {
    "prefix": ".",
    "console_channel_id": None,
    "autorole_id": None,
    "verify_channel_id": None,
    "verified_role_id": None,
    "staff_role_ids": [],
    "custom_commands": {}
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            data = json.load(f)
            for k, v in DEFAULT_CONFIG.items():
                data.setdefault(k, v)
            return data
    return DEFAULT_CONFIG.copy()

def save_config(data):
    with open(CONFIG_FILE, "w") as f:
        json.dump(data, f, indent=4)

async def is_console_channel(interaction: discord.Interaction) -> bool:
    if interaction.guild is None:
        return False

    cfg = load_config()
    console_id = cfg.get("console_channel_id")

    if console_id is None:
        await interaction.response.send_message(
            f"⚠️ Run `{cfg.get('prefix', '.')}setupember` in any channel first to initialize the CLI console.",
            ephemeral=True
        )
        return False

    if interaction.channel_id != console_id:
        await interaction.response.send_message(
            f"❌ CLI commands are restricted to <#{console_id}>.",
            ephemeral=True
        )
        return False
    return True
