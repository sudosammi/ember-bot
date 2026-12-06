from datetime import timedelta
import discord
from discord import app_commands
from discord.ext import commands
from utils import is_console_channel, log_event

class ModerationCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _can_moderate(self, interaction: discord.Interaction, target: discord.Member) -> str | None:
        if target.id == interaction.guild.owner_id:
            return "❌ Cannot moderate the server owner."
        if target.top_role >= interaction.guild.me.top_role:
            return "❌ Cannot moderate this member due to bot role hierarchy."
        if interaction.user.id != interaction.guild.owner_id and target.top_role >= interaction.user.top_role:
            return "❌ You cannot moderate a member with an equal or higher role than yours."
        return None

    @app_commands.command(name="mute", description="Timeout a member for a specified number of minutes")
    @app_commands.describe(member="Target member to timeout", minutes="Duration in minutes (1 to 10080)", reason="Reason for timeout")
    @app_commands.check(is_console_channel)
    async def mute_member(self, interaction: discord.Interaction, member: discord.Member, minutes: int, reason: str = "No reason provided"):
        await interaction.response.defer()
        err = self._can_moderate(interaction, member)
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
    @app_commands.describe(member="Target member to unmute")
    @app_commands.check(is_console_channel)
    async def unmute_member(self, interaction: discord.Interaction, member: discord.Member):
        await interaction.response.defer()
        try:
            await member.timeout(None, reason=f"Unmuted by {interaction.user}")
            log_event(interaction.guild.name, "MOD-UNMUTE", f"Removed timeout from {member} [by {interaction.user}]", interaction.guild.id)
            await interaction.followup.send(f"🔊 Removed timeout from {member.mention}.")
        except discord.Forbidden:
            await interaction.followup.send("❌ Missing **Moderate Members** permission.")

    @app_commands.command(name="kick", description="Kick a member from the server")
    @app_commands.describe(member="Target member to kick", reason="Reason for kick")
    @app_commands.check(is_console_channel)
    async def kick_member(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        await interaction.response.defer()
        err = self._can_moderate(interaction, member)
        if err:
            await interaction.followup.send(err)
            return

        try:
            await member.kick(reason=f"By {interaction.user}: {reason}")
            log_event(interaction.guild.name, "MOD-KICK", f"Kicked {member} ({reason}) [by {interaction.user}]", interaction.guild.id)
            await interaction.followup.send(f"👢 Kicked **{member}**.\n**Reason:** {reason}")
        except discord.Forbidden:
            await interaction.followup.send("❌ Missing **Kick Members** permission.")

    @app_commands.command(name="ban", description="Ban a member from the server")
    @app_commands.describe(member="Target member to ban", reason="Reason for ban")
    @app_commands.check(is_console_channel)
    async def ban_member(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        await interaction.response.defer()
        err = self._can_moderate(interaction, member)
        if err:
            await interaction.followup.send(err)
            return

        try:
            await member.ban(reason=f"By {interaction.user}: {reason}")
            log_event(interaction.guild.name, "MOD-BAN", f"Banned {member} ({reason}) [by {interaction.user}]", interaction.guild.id)
            await interaction.followup.send(f"🔨 Banned **{member}**.\n**Reason:** {reason}")
        except discord.Forbidden:
            await interaction.followup.send("❌ Missing **Ban Members** permission.")

    @app_commands.command(name="purge", description="Delete recent messages in a target channel")
    @app_commands.describe(channel="Channel to clean", amount="Number of messages to delete (1-100)")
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
    await bot.add_cog(ModerationCog(bot))
