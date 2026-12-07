import discord
from discord import app_commands
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import is_console_channel
from core.permissions import apply_channel_rules
from core.logger import log_event

class SetRoleCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="setrole", description="Bind core server roles (Applicant / Verified / Bot)")
    @app_commands.describe(role_type="Select which role slot to bind", role="Target Discord role")
    @app_commands.choices(role_type=[
        app_commands.Choice(name="Applicant (Auto-assigned to humans on join)", value="applicant"),
        app_commands.Choice(name="Verified (Granted after verification)", value="verified"),
        app_commands.Choice(name="Bot Role (Auto-assigned to bots + Music VC speak)", value="bot")
    ])
    @app_commands.check(is_console_channel)
    async def set_role(self, interaction: discord.Interaction, role_type: app_commands.Choice[str], role: discord.Role):
        await interaction.response.defer()
        cfg = get_guild_config(interaction.guild.id)
        cfg["roles"][role_type.value] = role.id
        update_guild_config(interaction.guild.id, cfg)

        if role_type.value == "bot":
            assigned_count = 0
            for member in interaction.guild.members:
                if member.bot and role not in member.roles:
                    try:
                        await member.add_roles(role, reason="Ember Bot Role Sync")
                        assigned_count += 1
                    except discord.Forbidden:
                        pass
            music_vc_id = cfg["channels"].get("music_vc")
            if music_vc_id:
                music_vc = interaction.guild.get_channel(music_vc_id)
                if music_vc:
                    await apply_channel_rules(interaction.guild, cfg, "music_vc", music_vc)
            log_event(interaction.guild.name, "SETUP", f"Set Bot role -> @{role.name} (synced {assigned_count} bots)", interaction.guild.id)
            await interaction.followup.send(f"✅ Bound **{role_type.name}** to `{role.name}` and synced `{assigned_count}` existing bot(s).")
            return

        log_event(interaction.guild.name, "SETUP", f"Set role '{role_type.value}' -> @{role.name}", interaction.guild.id)
        await interaction.followup.send(f"✅ Bound **{role_type.name}** to `{role.name}`.")

async def setup(bot: commands.Bot):
    await bot.add_cog(SetRoleCog(bot))
