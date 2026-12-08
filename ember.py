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
BOT_RELEASE_TAG = "v1.2.16"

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
    "cogs.community.utility_cmds",
    "cogs.tickets.ticket_system"
]

# Auto-delete all bot command replies after 30 seconds by default
_ORIG_CTX_SEND = commands.Context.send

async def _auto_delete_send(self, content=None, **kwargs):
    if "delete_after" not in kwargs or kwargs["delete_after"] is None:
        kwargs["delete_after"] = 30.0
    return await _ORIG_CTX_SEND(self, content=content, **kwargs)

commands.Context.send = _auto_delete_send

class EmberBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="?", intents=intents, help_command=None)

    async def setup_hook(self):
        register_bot_for_logs(self)
        for ext in EXTENSIONS:
            await self.load_extension(ext)
            print(f"[SYSTEM] Loaded: {ext}")
        print("[SYSTEM] All extensions loaded.")

bot = EmberBot()

@bot.event
async def on_ready():
    print(f"\n[SYSTEM] [ONLINE] Ember {BOT_RELEASE_TAG} active as {bot.user} (ID: {bot.user.id})")
    print(f"[SYSTEM] Connected to {len(bot.guilds)} server(s).\n")
    await bot.change_presence(
        activity=discord.Activity(type=discord.ActivityType.watching, name="Campfire Security 🔥")
    )

    # Ping each server owner once on new push so they know to run ?upgrade / ?embersetup
    for guild in bot.guilds:
        cfg = get_guild_config(guild.id)
        if cfg.get("notified_version") == BOT_RELEASE_TAG:
            continue

        target_ch = guild.get_channel(cfg["console_channel_id"]) if cfg.get("console_channel_id") else None
        if target_ch is None:
            target_ch = discord.utils.get(guild.text_channels, name="ember-console")
        if target_ch is None:
            for ch in guild.text_channels:
                if ch.permissions_for(guild.me).send_messages:
                    target_ch = ch
                    break

        if target_ch and guild.owner:
            try:
                embed = discord.Embed(
                    title="🔥 Ember Major Update Deployed!",
                    description=(
                        f"Hey {guild.owner.mention}! **The Ember** mein kaafi naye updates aur security upgrades push kiye gaye hain:\n\n"
                        "• **`?upgrade`** ya **`?embersetup`** chalakar console & schema sync karein\n"
                        "• **`?embermanual`** se saare naye `?` aur `/` commands dekhein\n"
                        "• **`?serverinfo`** (`?svrinfo`), **`?setticket`** (interactive editor), aur **`?modwl`** shields ab live hain!"
                    ),
                    color=discord.Color.orange()
                )
                await target_ch.send(content=guild.owner.mention, embed=embed)
                cfg["notified_version"] = BOT_RELEASE_TAG
                update_guild_config(guild.id, cfg)
                log_event(guild.name, "UPDATE-PING", f"Notified server owner {guild.owner} about {BOT_RELEASE_TAG}", guild.id)
            except Exception as e:
                print(f"[WARN] Could not notify owner in {guild.name}: {e}")

@bot.command(name="sync")
async def sync_slash(ctx: commands.Context):
    if ctx.guild is None or not isinstance(ctx.author, discord.Member) or not is_owner(ctx.author):
        return
    await bot.tree.sync()
    bot.tree.copy_global_to(guild=ctx.guild)
    await bot.tree.sync(guild=ctx.guild)
    await ctx.send("✅ Slash commands synced.")

@bot.event
async def on_command_error(ctx: commands.Context, error: commands.CommandError):
    if isinstance(error, (commands.CheckFailure, commands.CommandNotFound)):
        return
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"⚠️ Missing argument: `{error.param.name}`.")
        return
    if isinstance(error, commands.BadArgument):
        await ctx.send("⚠️ Invalid user/channel/role provided.")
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
            topic="🔥 Ember Administrative CLI (? & / commands)."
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

@bot.command(name="setupember", aliases=["embersetup"])
async def setup_ember(ctx: commands.Context):
    if ctx.guild is None or not isinstance(ctx.author, discord.Member) or not is_owner(ctx.author):
        return

    guild = ctx.guild
    cfg = get_guild_config(guild.id)
    console_ch, log_ch = await _ensure_admin_channels(guild, cfg)

    log_event(guild.name, "INIT", f"Initialized #{console_ch.name} and #{log_ch.name} ({BOT_RELEASE_TAG})", guild.id)
    embed = discord.Embed(
        title="🔥 Ember v1.2.16 Console Active",
        description=(
            f"**Console:** {console_ch.mention}\n"
            f"**Live Logs:** {log_ch.mention}\n\n"
            "• Type **`?embermanual`** inside `#ember-console` to see all commands.\n"
            "• Type **`?permaccess <cmd> <@role>`** to whitelist roles.\n"
            "• All bot replies auto-delete after **30 seconds**."
        ),
        color=discord.Color.orange()
    )
    await console_ch.send(embed=embed)
    try:
        await ctx.message.add_reaction("✅")
    except discord.HTTPException:
        pass

@bot.command(name="emberupgrade", aliases=["upgrade"])
async def ember_upgrade(ctx: commands.Context):
    if ctx.guild is None or not isinstance(ctx.author, discord.Member) or not is_owner(ctx.author):
        return

    guild = ctx.guild
    cfg = get_guild_config(guild.id)
    console_ch, log_ch = await _ensure_admin_channels(guild, cfg)

    log_event(guild.name, "UPGRADE", f"Upgraded server to {BOT_RELEASE_TAG}", guild.id)
    embed = discord.Embed(
        title="🚀 Ember v1.2.16 Upgrade Complete",
        description=(
            f"• Linked {console_ch.mention} & {log_ch.mention}\n"
            "• Added `?serverinfo` (`?svrinfo`), `?modwl`, editable `?setticket`, and 30s auto-delete replies\n"
            "• Run `?sync` once if you want `/` slash commands refreshed in this server"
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
        "⚠️ **RESET (1/3):** Really wipe ALL Ember settings, whitelists, shields, tickets, and locks? Reply **`y`** or **`n`** (20s).",
        "⚠️ **RESET (2/3):** Are you really sure? This cannot be undone. Reply **`y`** or **`n`** (20s).",
        "🚨 **FINAL (3/3):** Last check—really factory-reset everything? Reply **`y`** or **`n`** (20s)."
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
                await ctx.send("⏳ Reset timed out.")
                return

            if reply.content.strip().lower() != "y":
                await ctx.send("❌ Reset cancelled.")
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
        fresh["notified_version"] = BOT_RELEASE_TAG
        if cfg.get("log_channel_id") and guild.get_channel(cfg["log_channel_id"]):
            fresh["log_channel_id"] = cfg["log_channel_id"]
        update_guild_config(guild.id, fresh)

        log_event(guild.name, "FACTORY-RESET", f"All server settings wiped by {ctx.author}", guild.id)
        await ctx.send("💥 **Factory Reset Complete!** All Ember settings have been wiped clean.")
    finally:
        _ACTIVE_RESETS.discard(guild.id)

if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN missing in environment!")
    bot.run(TOKEN)
