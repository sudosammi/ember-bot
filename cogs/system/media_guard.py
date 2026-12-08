import asyncio
import discord
from discord.ext import commands
from core.database import get_guild_config
from core.checks import is_owner
from core.logger import log_event

class MediaGuardCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return
        if isinstance(message.author, discord.Member) and is_owner(message.author):
            return

        cfg = get_guild_config(message.guild.id)
        if message.channel.id in cfg.get("media_channels", []):
            has_attachment = len(message.attachments) > 0
            has_media_link = any(ext in message.content.lower() for ext in ["http://", "https://", ".gif", ".mp4", ".png", ".jpg", ".webp"])
            if not (has_attachment or has_media_link):
                try:
                    await message.delete()
                    warn = await message.channel.send(f"⚠️ {message.author.mention}, this channel is for **media only**!")
                    await asyncio.sleep(4)
                    await warn.delete()
                    log_event(message.guild.name, "MEDIA-GUARD", f"Deleted text-only message from {message.author} in #{message.channel.name}", message.guild.id)
                except (discord.Forbidden, discord.NotFound, discord.HTTPException):
                    pass

async def setup(bot: commands.Bot):
    await bot.add_cog(MediaGuardCog(bot))
