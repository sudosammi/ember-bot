import discord
from discord import app_commands
from discord.ext import commands
from core.checks import is_console_channel
from core.logger import log_event

class PurgeCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="purge", description="Delete recent messages in a target channel")
    @app_commands.describe(channel="Channel to clean", amount="Number of messages (1-100)")
    @app_commands.check(is_console_channel)
    async def purge_messages(self, interaction: discord.Interaction, channel: discord.TextChannel, amount: int):
        await interaction.response.defer()
        clamped = max(1, min(amount, 100))
        try:
            deleted = await channel.purge(limit=clamped)
            log_event(interaction.guild.name, "MOD-PURGE", f"Purged {len(deleted)} msgs in #{channel.name} [by {interaction.user}]", interaction.guild.id)
            await interaction.followup.send(f"🧹 Deleted **{len(deleted)}** message(s) in {channel.mention}.")
        except discord.Forbidden:
            await interaction.followup.send("❌ Missing **Manage Messages** permission in that channel.")

async def setup(bot: commands.Bot):
    await bot.add_cog(PurgeCog(bot))
