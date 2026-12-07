import os
import asyncio
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv
from core.database import get_guild_config, update_guild_config
from core.logger import log_event, register_bot_for_logs
from core.permissions import apply_channel_rules

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.voice_states = True

EXTENSIONS = [
    "cogs.system.auto_roles",
    "cogs.system.media_guard",
    "cogs.system.voice_keeper",
    "cogs.community.intro_card",
    "cogs.setup.set_role",
    "cogs.setup.set_channel",
    "cogs.setup.upgrade_status",
    "cogs.moderation.mute",
    "cogs.moderation.kick",
    "cogs.moderation.ban",
    "cogs.moderation.purge",
    "cogs.tickets.setticket",
    "cogs.tickets.ticket_handler"
]

class EmberBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=".", intents=intents, help_command=None)

    async def setup_hook(self):
        register_bot_for_logs(self)
        for ext in EXTENSIONS:
            await self.load_extension(ext)
            print(f"[SYSTEM] Loaded: {ext}")

        await self.tree.sync()
        print("[SYSTEM] Slash commands synced globally.")

bot = EmberBot()

@bot.event
async def on_ready():
    print(f"\n[SYSTEM] [ONLINE] Ember v1.2.15 active as {bot.user} (ID: {bot.user.id})")
    print(f"[SYSTEM] Connected to {len(bot.guilds)} server(s).\n")
    await bot.change_presence(
        activity=discord.Activity(type=discord.ActivityType.watching, name="Campfire Security 🔥")
    )

@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.CheckFailure):
        return
    guild_name = interaction.guild.name if interaction.guild else "DM"
    guild_id = interaction.guild.id if interaction.guild else None
    log_event(guild_name, "CMD-ERROR", f"/{interaction.command.name if interaction.command else 'unknown'}: {error}", guild_id)

async def _ensure_admin_channels(guild: discord.Guild, cfg: dict):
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

    console_ch = guild.get_channel(cfg["console_channel_id"]) if cfg.get("console_channel_id") else None
    if console_ch is None:
        console_ch = discord.utils.get(guild.text_channels, name="ember-console")
    if console_ch is None:
        console_ch = await guild.create_text_channel(
            name="ember-console",
            overwrites=overwrites,
            topic="🔥 Ember Administrative CLI. Slash commands work only here."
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
@commands.has_permissions(administrator=True)
async def setup_ember(ctx: commands.Context):
    guild = ctx.guild
    cfg = get_guild_config(guild.id)
    console_ch, log_ch = await _ensure_admin_channels(guild, cfg)

    log_event(guild.name, "INIT", f"Initialized #{console_ch.name} and #{log_ch.name} (v1.2.15)", guild.id)
    embed = discord.Embed(
        title="🔥 Ember v1.2.15 Initialized",
        description=(
            f"**Console:** {console_ch.mention}\n"
            f"**Live Logs:** {log_ch.mention}\n\n"
            "Run `/setrole`, `/setchannel`, `/vcmanager`, and `/emberstatus` inside `#ember-console`."
        ),
        color=discord.Color.orange()
    )
    await console_ch.send(embed=embed)
    try:
        await ctx.message.add_reaction("✅")
    except discord.HTTPException:
        pass

@bot.command(name="emberupgrade")
@commands.has_permissions(administrator=True)
async def ember_upgrade(ctx: commands.Context):
    guild = ctx.guild
    cfg = get_guild_config(guild.id)
    console_ch, log_ch = await _ensure_admin_channels(guild, cfg)

    refreshed = 0
    for ctype, ch_id in cfg["channels"].items():
        if ch_id:
            ch = guild.get_channel(ch_id)
            if ch:
                await apply_channel_rules(guild, cfg, ctype, ch)
                refreshed += 1

    ver_vc_id = cfg["channels"].get("verification_vc")
    if ver_vc_id:
        ver_vc = guild.get_channel(ver_vc_id)
        voice_cog = bot.get_cog("VoiceKeeperCog")
        if isinstance(ver_vc, discord.VoiceChannel) and voice_cog:
            await voice_cog.connect_deafened(guild, ver_vc)

    log_event(guild.name, "UPGRADE", "Upgraded server to v1.2.15 modular architecture", guild.id)
    embed = discord.Embed(
        title="🚀 Ember v1.2.15 Upgrade Complete",
        description=(
            f"• Linked {console_ch.mention} & {log_ch.mention}\n"
            f"• Refreshed permissions & thread-locks on `{refreshed}` channel(s)\n"
            "• Ticket system is on hold for next step"
        ),
        color=discord.Color.green()
    )
    await console_ch.send(embed=embed)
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
        if not message.content.strip().lower().startswith((".setupember", ".emberupgrade")):
            try:
                await message.delete()
                warn = await message.channel.send(
                    f"⚠️ {message.author.mention}, `#ember-console` is for `/` slash commands (and `.setupember` / `.emberupgrade`)."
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
