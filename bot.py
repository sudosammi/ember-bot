import os
import discord
from discord.ext import commands
from dotenv import load_dotenv
from utils import get_guild_config, update_guild_config, log_event

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

EXTENSIONS = [
    "cogs.setup",
    "cogs.verification",
    "cogs.moderation"
]

class EmberBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=".", intents=intents, help_command=None)

    async def setup_hook(self):
        for ext in EXTENSIONS:
            await self.load_extension(ext)
            log_event("SYSTEM", "INIT", f"Loaded module: {ext}")

bot = EmberBot()

@bot.event
async def on_ready():
    for guild in bot.guilds:
        bot.tree.copy_global_to(guild=guild)
        await bot.tree.sync(guild=guild)
        log_event(guild.name, "SYNC", f"Slash commands synced (Guild ID: {guild.id})")
    bot.tree.clear_commands(guild=None)
    await bot.tree.sync()
    log_event("SYSTEM", "ONLINE", f"Ember v2 active as {bot.user} across {len(bot.guilds)} server(s)")

@bot.event
async def on_guild_join(guild: discord.Guild):
    bot.tree.copy_global_to(guild=guild)
    await bot.tree.sync(guild=guild)
    log_event(guild.name, "GUILD-JOIN", f"Joined new server & synced commands (ID: {guild.id})")

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    log_event(ctx.guild.name if ctx.guild else "DM", "ERROR", str(error))

@bot.command(name="setupember")
async def setup_ember(ctx: commands.Context):
    if ctx.guild is None or ctx.author.id != ctx.guild.owner_id:
        return

    cfg = get_guild_config(ctx.guild.id)
    existing_id = cfg.get("console_channel_id")
    if existing_id and ctx.guild.get_channel(existing_id):
        await ctx.send(f"✅ Console is already active for this server: <#{existing_id}>")
        return

    overwrites = {
        ctx.guild.default_role: discord.PermissionOverwrite(view_channel=False),
        ctx.guild.owner: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        ctx.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True)
    }

    console_channel = await ctx.guild.create_text_channel(
        name="ember-console",
        overwrites=overwrites,
        topic="🔥 Ember Private CLI Console — Administrative Commands Only"
    )

    cfg["console_channel_id"] = console_channel.id
    update_guild_config(ctx.guild.id, cfg)
    log_event(ctx.guild.name, "BOOTSTRAP", f"Initialized #ember-console by {ctx.author}")

    try:
        await ctx.message.delete()
    except discord.Forbidden:
        pass

    embed = discord.Embed(
        title="🔥 Ember v2 CLI Console Initialized",
        description=(
            "All slash commands are strictly locked to this channel for this server:\n\n"
            "**1️⃣ Core Setup**\n"
            "• `/setrole` — Bind `Applicant` (auto-join) & `Verified` roles\n"
            "• `/setchannel` — Auto-configure Verification, General, Only Media, Music VC, Intro, Info & Rules channels\n"
            "• `/setverification` — Deploy Say Hi ticket panel & up to 3 staff approver roles\n\n"
            "**2️⃣ Moderation**\n"
            "• `/role`, `/mute`, `/kick`, `/ban`, `/purge`, `/lock`"
        ),
        color=discord.Color.orange()
    )
    await console_channel.send(embed=embed)

bot.run(TOKEN)
