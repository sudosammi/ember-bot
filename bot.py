import os
import discord
from discord.ext import commands
from dotenv import load_dotenv
from utils import load_config, save_config

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

def get_prefix(bot, message):
    return load_config().get("prefix", ".")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

EXTENSIONS = [
    "cogs.moderation",
    "cogs.automation",
    "cogs.verification",
    "cogs.custom_cmds"
]

class EmberBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=get_prefix, intents=intents, help_command=None)

    async def setup_hook(self):
        for ext in EXTENSIONS:
            await self.load_extension(ext)
            print(f"📦 Loaded module: {ext}")

bot = EmberBot()

@bot.event
async def on_ready():
    for guild in bot.guilds:
        bot.tree.copy_global_to(guild=guild)
        await bot.tree.sync(guild=guild)
    bot.tree.clear_commands(guild=None)
    await bot.tree.sync()
    print(f"🔥 Ember is online and synced as {bot.user}")

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    raise error

@bot.command(name="setupember")
async def setup_ember(ctx: commands.Context):
    if ctx.guild is None or ctx.author.id != ctx.guild.owner_id:
        return

    cfg = load_config()
    existing_id = cfg.get("console_channel_id")
    if existing_id and ctx.guild.get_channel(existing_id):
        await ctx.send(f"✅ Console is already active: <#{existing_id}>")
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
    save_config(cfg)

    try:
        await ctx.message.delete()
    except discord.Forbidden:
        pass

    await console_channel.send(
        "🔥 **Ember CLI Console Initialized!**\n"
        "• `/setautorole` — Set auto-role on join (`Applicant`)\n"
        "• `/setupverify` — Deploy verification ticket panel & staff ping roles\n"
        "• `/setprefix`, `/addcmd`, `/delcmd`, `/listcmds` — Custom prefix commands\n"
        "• `/role`, `/mute`, `/kick`, `/ban`, `/purge`, `/lock` — Moderation"
    )

bot.run(TOKEN)
