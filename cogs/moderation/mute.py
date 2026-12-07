from datetime import timedelta
import discord
from discord import app_commands
from discord.ext import commands
from core.checks import is_console_channel, can_moderate_target
from core.logger import log_event

class MuteCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="mute", description="Timeout a member for a specified number of minutes")
    @app_commands.describe(member="Target member", minutes="Duration in minutes (1 to 10080)", reason="Reason for timeout")
    @app_commands.check(is_console_channel)
    async def mute_member(self, interaction: discord.Interaction, member: discord.Member, minutes: int, reason: str = "No reason provided"):
        await interaction.response.defer()
        err = can_moderate_target(interaction, member)
        if err:
            await interaction.followup.send(err)
            return

        clamped = max(1, min(minutes, 10080))
        try:
            await member.timeout(timedelta(minutes=clamped), reason=f"By {interaction.user}: {reason}")
            log_event(interaction.guild.name, "MOD-MUTE", f"Timed out {member} for {clamped}m ({reason}) [by {interaction.user}]", interaction.guild.id)
            await interaction.followup.send(f"🔇 Timed out {member.mention} for **{clamped} minute(s)**.\n**Reason:** {reason}")
        except discord.Forbidden:
            await interaction.followup.send("❌ Missing **Moderate Members** permission.")

    @app_commands.command(name="unmute", description="Remove active timeout from a member")
    @app_commands.describe(member="Target member")
    @app_commands.check(is_console_channel)
    async def unmute_member(self, interaction: discord.Interaction, member: discord.Member):
        await interaction.response.defer()
        try:
            await member.timeout(None, reason=f"Unmuted by {interaction.user}")
            log_event(interaction.guild.name, "MOD-UNMUTE", f"Removed timeout from {member} [by {interaction.user}]", interaction.guild.id)
            await interaction.followup.send(f"🔊 Removed timeout from {member.mention}.")
        except discord.Forbidden:
            await interaction.followup.send("❌ Missing **Moderate Members** permission.")

async def setup(bot: commands.Bot):
    await bot.add_cog(MuteCog(bot))
