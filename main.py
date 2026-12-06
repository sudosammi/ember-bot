kimport os
import asyncio
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv
from utils import get_guild_config, update_guild_config, log_event, register_bot_for_logs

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
            "cogs.verification",
            "cogs.moderation"
        ]
        for cog in initial_cogs:
            await self.load_extension(cog)
            print(f"[SYSTEM] Loaded extension: {cog}")

        await self.tree.sync()
        print("[SYSTEM] Slash commands synced globally.")

bot = EmberBot()

@bot.event
async def on_ready():
    print(f"\n[SYSTEM] [ONLINE] Ember v2.1 active as {bot.user} (ID: {bot.user.id})")
    print(f"[SYSTEM] Connected to {len(bot.guilds)} server(s).\n")
    await bot.change_presence(
        activity=discord.Activity(type=discord.ActivityType.watching, name="Campfire Security 🔥")
    )

# Cleanly suppress CheckFailure tracebacks when commands are blocked outside #ember-console
@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.CheckFailure):
        return
    guild_name = interaction.guild.name if interaction.guild else "DM"
    guild_id = interaction.guild.id if interaction.guild else None
    log_event(guild_name, "CMD-ERROR", f"/{interaction.command.name if interaction.command else 'unknown'}: {error}", guild_id)

# Bootstrap command: creates BOTH #ember-console and #ember-logs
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
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
    }
    for role in guild.roles:
        if role.permissions.administrator:
            overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

    # 1. Create or fetch #ember-console
    console_ch = guild.get_channel(cfg["console_channel_id"]) if cfg.get("console_channel_id") else None
    if console_ch is None:
        console_ch = discord.utils.get(guild.text_channels, name="ember-console")
    if console_ch is None:
        console_ch = await guild.create_text_channel(
            name="ember-console",
            overwrites=overwrites,
            topic="🔥 Ember Zero-Trust Administrative CLI. Only slash commands work here."
        )

    # 2. Create or fetch #ember-logs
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
    update_guild_config(guild.id, cfg)

    log_event(guild.name, "INIT", f"Initialized #{console_ch.name} and #{log_ch.name}", guild.id)

    embed = discord.Embed(
        title="🔥 Ember v2.1 Console Initialized",
        description=(
            f"**CLI Console:** {console_ch.mention}\n"
            f"**Live Logs:** {log_ch.mention}\n\n"
            "All administrative slash commands are restricted to `#ember-console`.\n\n"
            "**Next Setup Commands (Run inside `#ember-console`):**\n"
            "1. `/setrole` — Bind `Applicant`, `Verified`, and `Bot` roles\n"
            "2. `/setchannel` — Configure `Verification`, `Verification VC`, `Music VC`, `Intro`, `Rules`, etc.\n"
            "3. `/setupverification` — Deploy the ticket verification panel"
        ),
        color=discord.Color.orange()
    )
    await console_ch.send(embed=embed)
    await ctx.message.add_reaction("✅")

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot or message.guild is None:
        return

    cfg = get_guild_config(message.guild.id)
    if cfg.get("console_channel_id") and message.channel.id == cfg["console_channel_id"]:
        if not message.content.startswith(".setupember"):
            try:
                await message.delete()
                warn = await message.channel.send(
                    f"⚠️ {message.author.mention}, `#ember-console` is a **CLI-only** channel. Use `/` slash commands."
                )
                await warn.delete(delay=4)
            except discord.Forbidden:
                pass
            return

    await bot.process_commands(message)

if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN missing in environment!")
    bot.run(TOKEN)
