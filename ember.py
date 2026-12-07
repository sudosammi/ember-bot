import os
import asyncio
import discord
from discord.ext import commands
from dotenv import load_dotenv
from core.database import get_guild_config, update_guild_config, reset_guild_config
from core.checks import is_owner
from core.logger import log_event, register_bot_for_logs

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.voice_states = True

EXTENSIONS = [
    "cogs.setup.permissions_mgr",
    "cogs.setup.channel_tools",
    "cogs.setup.role_tools",
    "cogs.setup.manual_status",
    "cogs.system.auto_roles",
    "cogs.system.media_guard",
    "cogs.system.voice_keeper",
    "cogs.moderation.mute",
    "cogs.moderation.kick",
    "cogs.moderation.ban",
    "cogs.moderation.warn",
    "cogs.moderation.purge",
    "cogs.community.intro_card",
    "cogs.tickets.ticket_system"
]

class EmberBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="?", intents=intents, help_command=None)

    async def setup_hook(self):
        register_bot_for_logs(self)
        for ext in EXTENSIONS:
            await self.load_extension(ext)
            print(f"[SYSTEM] Loaded: {ext}")

        # Sync hybrid commands so both '?' prefix and '/' slash menu work
        await self.tree.sync()
        print("[SYSTEM] Hybrid '?' and '/' slash commands synced globally.")

bot = EmberBot()

@bot.event
async def on_ready():
    print(f"\n[SYSTEM] [ONLINE] Ember v1.2.15 active as {bot.user} (ID: {bot.user.id})")
    print(f"[SYSTEM] Connected to {len(bot.guilds)} server(s).\n")
    await bot.change_presence(
        activity=discord.Activity(type=discord.ActivityType.watching, name="Campfire Security 🔥")
    )
    for g in bot.guilds:
        try:
            bot.tree.copy_global_to(guild=g)
            await bot.tree.sync(guild=g)
        except Exception:
            pass

@bot.event
async def on_command_error(ctx: commands.Context, error: commands.CommandError):
    # Silent ignore for unauthorized users / wrong channel / unknown commands
    if isinstance(error, (commands.CheckFailure, commands.CommandNotFound)):
        return
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"⚠️ Missing argument: `{error.param.name}`. Type `?embermanual` for syntax.")
        return
    if isinstance(error, commands.BadArgument):
        await ctx.send("⚠️ Invalid user/channel/role provided. Type `?embermanual` for syntax.")
        return

    guild_name = ctx.guild.name if ctx.guild else "DM"
    guild_id = ctx.guild.id if ctx.guild else None
    log_event(guild_name, "CMD-ERROR", f"?{ctx.command}: {error}", guild_id)

async def _ensure_admin_channels(guild: discord.Guild, cfg: dict):
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(
            view_channel=False,
            send_messages=False,
            create_public_threads=False,
            create_private_threads=False,
            send_messages_in_threads=False
        ),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, manage_messages=True)
    }
    for role in guild.roles:
        if role.permissions.administrator:
            overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

    console_ch = guild.get_channel(cfg["console_channel_id"]) if cfg.get("console_channel_id") else None
    if console_ch is None:
        console_ch = discord.utils.get(guild.text_channels, name="ember-console")
    if console_ch is None:
        console_ch = await guild.create_text_channel(
            name="ember-console",
            overwrites=overwrites,
            topic="🔥 Ember Administrative CLI (? prefix commands only)."
        )

    log_ch = guild.get_channel(cfg["log_channel_id"]) if cfg.get("log_channel_id") else None
    if log_ch is None:
        log_ch = discord.utils.get(guild.text_channels, name="ember-logs")
    if log_ch is None:
        log_ch = await guild.create_text_channel(
            name="ember-logs",
            overwrites=overwrites,
            topic="📜 Ember Live Server Terminal Logs."
        )

    cfg["console_channel_id"] = console_ch.id
    cfg["log_channel_id"] = log_ch.id
    update_guild_config(guild.id, cfg)
    return console_ch, log_ch

@bot.command(name="setupember")
async def setup_ember(ctx: commands.Context):
    if ctx.guild is None or not isinstance(ctx.author, discord.Member) or not is_owner(ctx.author):
        return

    guild = ctx.guild
    cfg = get_guild_config(guild.id)
    console_ch, log_ch = await _ensure_admin_channels(guild, cfg)

    log_event(guild.name, "INIT", f"Initialized #{console_ch.name} and #{log_ch.name} (v1.2.15)", guild.id)
    embed = discord.Embed(
        title="🔥 Ember v1.2.15 Console Active",
        description=(
            f"**Console:** {console_ch.mention}\n"
            f"**Live Logs:** {log_ch.mention}\n\n"
            "• Type **`?embermanual`** inside `#ember-console` to see all `?` commands.\n"
            "• Type **`?permaccess <cmd> <@role>`** to whitelist staff roles.\n"
            "• Unauthorized users are silently ignored."
        ),
        color=discord.Color.orange()
    )
    await console_ch.send(embed=embed)
    try:
        await ctx.message.add_reaction("✅")
    except discord.HTTPException:
        pass

@bot.command(name="emberupgrade")
async def ember_upgrade(ctx: commands.Context):
    if ctx.guild is None or not isinstance(ctx.author, discord.Member) or not is_owner(ctx.author):
        return

    guild = ctx.guild
    cfg = get_guild_config(guild.id)
    console_ch, log_ch = await _ensure_admin_channels(guild, cfg)

    log_event(guild.name, "UPGRADE", "Migrated server to v1.2.15 '?' prefix architecture", guild.id)
    embed = discord.Embed(
        title="🚀 Ember v1.2.15 Upgrade Complete",
        description=(
            f"• Linked {console_ch.mention} & {log_ch.mention}\n"
            "• Switched to pure **`?`** prefix mode with silent unauthorized ignore\n"
            "• Type **`?embermanual`** to view all available commands"
        ),
        color=discord.Color.green()
    )
    await console_ch.send(embed=embed)
    try:
        await ctx.message.add_reaction("✅")
    except discord.HTTPException:
        pass

_ACTIVE_RESETS = set()

@bot.command(name="reset")
async def factory_reset(ctx: commands.Context):
    if ctx.guild is None or not isinstance(ctx.author, discord.Member) or not is_owner(ctx.author):
        return

    guild = ctx.guild
    cfg = get_guild_config(guild.id)
    console_id = cfg.get("console_channel_id")

    if not console_id or ctx.channel.id != console_id:
        return

    if guild.id in _ACTIVE_RESETS:
        return

    _ACTIVE_RESETS.add(guild.id)
    prompts = [
        "⚠️ **RESET CONFIRMATION (1/3):** Really wipe ALL Ember settings, whitelists, immunity shields, tickets, and locks on this server? Reply **`y`** or **`n`** (20s).",
        "⚠️ **RESET CONFIRMATION (2/3):** Are you really sure? This cannot be undone. Reply **`y`** or **`n`** (20s).",
        "🚨 **FINAL CONFIRMATION (3/3):** Last check—really factory-reset everything Ember configured? Reply **`y`** or **`n`** (20s)."
    ]

    def check(m: discord.Message):
        return (
            m.author.id == ctx.author.id
            and m.channel.id == ctx.channel.id
            and m.content.strip().lower() in ("y", "n")
        )

    try:
        for prompt in prompts:
            await ctx.send(prompt)
            try:
                reply = await bot.wait_for("message", timeout=20.0, check=check)
            except asyncio.TimeoutError:
                await ctx.send("⏳ Reset timed out. No settings were changed.")
                return

            if reply.content.strip().lower() != "y":
                await ctx.send("❌ Reset cancelled. All settings remain intact.")
                return

        if guild.voice_client:
            try:
                await guild.voice_client.disconnect(force=True)
            except Exception:
                pass

        for cid in cfg.get("locked_channels", []):
            ch = guild.get_channel(cid)
            if isinstance(ch, discord.TextChannel):
                try:
                    await ch.set_permissions(
                        guild.default_role,
                        send_messages=None,
                        create_public_threads=None,
                        create_private_threads=None,
                        send_messages_in_threads=None
                    )
                except discord.Forbidden:
                    pass

        for vid in cfg.get("locked_vcs", []) + cfg.get("listen_only_vcs", []):
            vc = guild.get_channel(vid)
            if isinstance(vc, discord.VoiceChannel):
                try:
                    await vc.set_permissions(guild.default_role, connect=None, speak=None, use_voice_activation=None)
                except discord.Forbidden:
                    pass

        fresh = reset_guild_config(guild.id)
        fresh["console_channel_id"] = ctx.channel.id
        if cfg.get("log_channel_id") and guild.get_channel(cfg["log_channel_id"]):
            fresh["log_channel_id"] = cfg["log_channel_id"]
        update_guild_config(guild.id, fresh)

        log_event(guild.name, "FACTORY-RESET", f"All server settings wiped by {ctx.author}", guild.id)
        await ctx.send("💥 **Factory Reset Complete!** All Ember settings, roles, whitelists, shields, tickets, and locks have been reset.")
    finally:
        _ACTIVE_RESETS.discard(guild.id)

if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN missing in environment!")
    bot.run(TOKEN)
