import json
import os

CONFIG_FILE = "config.json"

DEFAULT_GUILD_CONFIG = {
    "console_channel_id": None,
    "log_channel_id": None,
    "notified_version": None,
    "autoroles": {
        "human": None,
        "bot": None
    },
    "ember_bypass": [],
    "cmd_whitelist": {},
    "channel_wl": {},
    "immunity": {
        "mod": [],
        "ban": [],
        "mute": [],
        "kick": []
    },
    "warnings": {},
    "afk_users": {},
    "locked_channels": [],
    "locked_vcs": [],
    "listen_only_vcs": [],
    "media_channels": [],
    "verification_vc_id": None,
    "vc_managers": [],
    "intro_channel_id": None,
    "intro_sticky_msg_id": None,
    "user_intros": {},
    "tickets": {},
    "active_tickets": {},
    "ticket_history": {},
    "ticket_editors": []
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
    for key, default_val in DEFAULT_GUILD_CONFIG.items():
        if key not in cfg:
            cfg[key] = json.loads(json.dumps(default_val))
        elif isinstance(default_val, dict):
            for sub_k, sub_v in default_val.items():
                if sub_k not in cfg[key]:
                    cfg[key][sub_k] = json.loads(json.dumps(sub_v))
    return cfg

def get_guild_config(guild_id: int) -> dict:
    data = load_all_configs()
    gid = str(guild_id)
    if gid not in data:
        data[gid] = json.loads(json.dumps(DEFAULT_GUILD_CONFIG))
        save_all_configs(data)
    else:
        data[gid] = ensure_schema(data[gid])
    return data[gid]

def update_guild_config(guild_id: int, new_config: dict) -> None:
    data = load_all_configs()
    data[str(guild_id)] = ensure_schema(new_config)
    save_all_configs(data)

def reset_guild_config(guild_id: int) -> dict:
    data = load_all_configs()
    fresh = json.loads(json.dumps(DEFAULT_GUILD_CONFIG))
    data[str(guild_id)] = fresh
    save_all_configs(data)
    return fresh
