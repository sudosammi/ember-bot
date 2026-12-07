import discord
from discord import app_commands
from discord.ext import commands
from core.checks import is_console_channel, can_moderate_target
from core.logger import log_event

class BanCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="ban", description="Ban a member from the server")
    @app_commands.describe(member="Target member", reason="Reason for ban")
    @app_commands.check(is_console_channel)
    async def ban_member(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        await interaction.response.defer()
        err = can_moderate_target(interaction, member)
        if err:
            await interaction.followup.send(err)
            return

        try:
            await member.ban(reason=f"By {interaction.user}: {reason}")
            log_event(interaction.guild.name, "MOD-BAN", f"Banned {member} ({reason}) [by {interaction.user}]", interaction.guild.id)
            await interaction.followup.send(f"🔨 Banned **{member}**.\n**Reason:** {reason}")
        except discord.Forbidden:
            await interaction.followup.send("❌ Missing **Ban Members** permission.")

async def setup(bot: commands.Bot):
    await bot.add_cog(BanCog(bot))
