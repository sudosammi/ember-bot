import discord
from discord.ext import commands
from core.database import get_guild_config
from core.logger import log_event

class AutoRolesCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        cfg = get_guild_config(member.guild.id)

        if member.bot:
            bot_role_id = cfg["roles"].get("bot")
            if bot_role_id:
                role = member.guild.get_role(bot_role_id)
                if role:
                    try:
                        await member.add_roles(role, reason="Ember Auto-Role for Bots")
                        log_event(member.guild.name, "BOT-JOIN", f"Assigned '{role.name}' to bot {member}", member.guild.id)
                    except discord.Forbidden:
                        log_event(member.guild.name, "ERROR", f"Missing permission to assign '{role.name}' to bot {member}", member.guild.id)
            return

        applicant_id = cfg["roles"].get("applicant")
        if applicant_id:
            role = member.guild.get_role(applicant_id)
            if role:
                try:
                    await member.add_roles(role, reason="Ember Auto-Role on Join")
                    log_event(member.guild.name, "JOIN", f"Assigned '{role.name}' to {member}", member.guild.id)
                except discord.Forbidden:
                    log_event(member.guild.name, "ERROR", f"Missing permission to assign '{role.name}' to {member}", member.guild.id)

async def setup(bot: commands.Bot):
    await bot.add_cog(AutoRolesCog(bot))
