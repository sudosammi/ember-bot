import os
import asyncio
import discord
from discord.ext import commands
from dotenv import load_dotenv
from utils import (
    BOT_VERSION,
    RELEASE_NOTES,
    get_guild_config,
    update_guild_config,
    log_event,
    register_bot_for_logs
)

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.voice_states = True

class EmberBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=".", intents=intents, help_command=None)

    async def setup_hook(self):
        register_bot_for_logs(self)
        initial_cogs = [
            "cogs.setup",
            "cogs.verification"
        ]
        for cog in initial_cogs:
            await self.load_extension(cog)
            print(f"[SYSTEM] Loaded extension: {cog}")

        # Clear legacy global slash commands so Discord slash menu stays clean
        self.tree.clear_commands(guild=None)
        await self.tree.sync()
        print("[SYSTEM] Legacy slash commands cleared; GUI Dashboard mode active.")

bot = EmberBot()

async def broadcast_version_update():
    """Automatically notifies every configured server's #ember-console when BOT_VERSION increases."""
    for guild in bot.guilds:
        cfg = get_guild_config(guild.id)
        console_id = cfg.get("console_channel_id")
        if not console_id:
            continue
        if cfg.get("last_notified_version") == BOT_VERSION:
            continue

        console_ch = guild.get_channel(console_id)
        if isinstance(console_ch, discord.TextChannel):
            embed = discord.Embed(
                title=f"🚀 Ember Updated to {BOT_VERSION}!",
                description=(
                    f"**What's New in {BOT_VERSION}:**\n{RELEASE_NOTES}\n\n"
                    "👉 Run **`.emberupgrade`** here to apply new permissions & refresh your interactive Control Dashboard!"
                ),
                color=discord.Color.green()
            )
            try:
                await console_ch.send(embed=embed)
                cfg["last_notified_version"] = BOT_VERSION
                update_guild_config(guild.id, cfg)
                log_event(guild.name, "UPDATE-NOTIFY", f"Broadcasted {BOT_VERSION} release notes to #{console_ch.name}", guild.id)
            except discord.Forbidden:
                pass

@bot.event
async def on_ready():
    print(f"\n[SYSTEM] [ONLINE] Ember {BOT_VERSION} active as {bot.user} (ID: {bot.user.id})")
    print(f"[SYSTEM] Connected to {len(bot.guilds)} server(s).\n")
    await bot.change_presence(
        activity=discord.Activity(type=discord.ActivityType.watching, name=f"Campfire Security ({BOT_VERSION})")
    )
    await broadcast_version_update()

@bot.command(name="setupember")
@commands.has_permissions(administrator=True)
async def setup_ember(ctx: commands.Context):
    guild = ctx.guild
    cfg = get_guild_config(guild.id)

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
            topic="🔥 Ember GUI Control Center. Only .setupember and .emberupgrade work here."
        )

    log_ch = guild.get_channel(cfg["log_channel_id"]) if cfg.get("log_channel_id") else None
    if log_ch is None:
        log_ch = discord.utils.get(guild.text_channels, name="ember-logs")
    if log_ch is None:
        log_ch = await guild.create_text_channel(
            name="ember-logs",
            overwrites=overwrites,
            topic="📜 Ember Live Server Terminal Logs (Joins, Security, Setup & Moderation)."
        )

    cfg["console_channel_id"] = console_ch.id
    cfg["log_channel_id"] = log_ch.id
    cfg["last_notified_version"] = BOT_VERSION
    update_guild_config(guild.id, cfg)

    setup_cog = bot.get_cog("ServerSetup")
    if setup_cog:
        await setup_cog.deploy_dashboard(guild, console_ch)

    log_event(guild.name, "INIT", f"Initialized #{console_ch.name} and #{log_ch.name} ({BOT_VERSION})", guild.id)
    try:
        await ctx.message.add_reaction("✅")
    except discord.HTTPException:
        pass

@bot.command(name="emberupgrade")
@commands.has_permissions(administrator=True)
async def ember_upgrade(ctx: commands.Context):
    guild = ctx.guild
    cfg = get_guild_config(guild.id)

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
        console_ch = discord.utils.get(guild.text_channels, name="ember-console") or ctx.channel

    log_ch = guild.get_channel(cfg["log_channel_id"]) if cfg.get("log_channel_id") else None
    if log_ch is None:
        log_ch = discord.utils.get(guild.text_channels, name="ember-logs")
    if log_ch is None:
        log_ch = await guild.create_text_channel(
            name="ember-logs",
            overwrites=overwrites,
            topic="📜 Ember Live Server Terminal Logs (Joins, Security, Setup & Moderation)."
        )

    cfg["console_channel_id"] = console_ch.id
    cfg["log_channel_id"] = log_ch.id
    cfg["last_notified_version"] = BOT_VERSION
    update_guild_config(guild.id, cfg)

    setup_cog = bot.get_cog("ServerSetup")
    if setup_cog:
        report = await setup_cog.run_full_upgrade(guild)
        await setup_cog.deploy_dashboard(guild, console_ch)
        embed = discord.Embed(
            title=f"🚀 Ember {BOT_VERSION} Upgrade Complete",
            description="\n".join(report),
            color=discord.Color.green()
        )
        await console_ch.send(embed=embed)

    log_event(guild.name, "UPGRADE", f"Upgraded server to {BOT_VERSION}", guild.id)
    try:
        await ctx.message.add_reaction("✅")
    except discord.HTTPException:
        pass

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot or message.guild is None:
        return

    cfg = get_guild_config(message.guild.id)
    if cfg.get("console_channel_id") and message.channel.id == cfg["console_channel_id"]:
        allowed_cmds = (".setupember", ".emberupgrade")
        if not message.content.strip().lower().startswith(allowed_cmds):
            try:
                await message.delete()
                warn = await message.channel.send(
                    f"⚠️ {message.author.mention}, use the **Control Dashboard** buttons/dropdowns above (only `.setupember` and `.emberupgrade` commands are allowed here)."
                )
                await asyncio.sleep(4)
                await warn.delete()
            except (discord.Forbidden, discord.NotFound, discord.HTTPException):
                pass
            return

    await bot.process_commands(message)

if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN missing in environment!")
    bot.run(TOKEN)
