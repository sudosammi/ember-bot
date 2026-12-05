import datetime
import discord
from discord import app_commands
from discord.ext import commands
from utils import is_console_channel, log_event

class Moderation(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="role", description="Add or remove a role from a member")
    @app_commands.check(is_console_channel)
    async def role(self, interaction: discord.Interaction, member: discord.Member, role: discord.Role):
        await interaction.response.defer()
        if role in member.roles:
            await member.remove_roles(role)
            log_event(interaction.guild.name, "MOD", f"{interaction.user} removed @{role.name} from {member}")
            await interaction.followup.send(f"➖ Removed `{role.name}` from **{member.display_name}**.")
        else:
            await member.add_roles(role)
            log_event(interaction.guild.name, "MOD", f"{interaction.user} added @{role.name} to {member}")
            await interaction.followup.send(f"➕ Added `{role.name}` to **{member.display_name}**.")

    @app_commands.command(name="mute", description="Timeout a member for a specified number of minutes")
    @app_commands.check(is_console_channel)
    async def mute(self, interaction: discord.Interaction, member: discord.Member, minutes: int, reason: str = "No reason provided"):
        await interaction.response.defer()
        try:
            duration = datetime.timedelta(minutes=minutes)
            await member.timeout(duration, reason=reason)
            log_event(interaction.guild.name, "MOD", f"{interaction.user} muted {member} for {minutes}m ({reason})")
            await interaction.followup.send(f"🔇 **{member.display_name}** muted for {minutes}m. | Reason: `{reason}`")
        except discord.Forbidden:
            await interaction.followup.send(f"❌ Cannot mute **{member.display_name}** (higher/equal permissions or Administrator).")

    @app_commands.command(name="kick", description="Kick a member from the server")
    @app_commands.check(is_console_channel)
    async def kick(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        await interaction.response.defer()
        try:
            await member.kick(reason=reason)
            log_event(interaction.guild.name, "MOD", f"{interaction.user} kicked {member} ({reason})")
            await interaction.followup.send(f"👢 **{member.display_name}** has been kicked. | Reason: `{reason}`")
        except discord.Forbidden:
            await interaction.followup.send(f"❌ Cannot kick **{member.display_name}** (role hierarchy too high).")

    @app_commands.command(name="ban", description="Ban a member from the server")
    @app_commands.check(is_console_channel)
    async def ban(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        await interaction.response.defer()
        try:
            await member.ban(reason=reason)
            log_event(interaction.guild.name, "MOD", f"{interaction.user} banned {member} ({reason})")
            await interaction.followup.send(f"🔨 **{member.display_name}** has been banned. | Reason: `{reason}`")
        except discord.Forbidden:
            await interaction.followup.send(f"❌ Cannot ban **{member.display_name}** (role hierarchy too high).")

    @app_commands.command(name="purge", description="Delete a number of messages from a target channel")
    @app_commands.check(is_console_channel)
    async def purge(self, interaction: discord.Interaction, channel: discord.TextChannel, amount: int):
        await interaction.response.defer()
        deleted = await channel.purge(limit=amount)
        log_event(interaction.guild.name, "MOD", f"{interaction.user} purged {len(deleted)} msgs in #{channel.name}")
        await interaction.followup.send(f"🧹 Deleted **{len(deleted)}** messages in {channel.mention}.")

    @app_commands.command(name="lock", description="Lock or unlock a text channel")
    @app_commands.check(is_console_channel)
    async def lock(self, interaction: discord.Interaction, channel: discord.TextChannel, state: bool):
        await interaction.response.defer()
        overwrite = channel.overwrites_for(interaction.guild.default_role)
        overwrite.send_messages = not state
        await channel.set_permissions(interaction.guild.default_role, overwrite=overwrite)
        status = "🔒 Locked" if state else "🔓 Unlocked"
        log_event(interaction.guild.name, "MOD", f"{interaction.user} {status.lower()} #{channel.name}")
        await interaction.followup.send(f"{status} {channel.mention}.")

async def setup(bot: commands.Bot):
    await bot.add_cog(Moderation(bot))
