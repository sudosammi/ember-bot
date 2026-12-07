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
        ar = cfg.get("autoroles", {})
        role_id = ar.get("bot") if member.bot else ar.get("human")

        if role_id:
            role = member.guild.get_role(role_id)
            if role:
                try:
                    await member.add_roles(role, reason="Ember Auto-Role")
                    tag = "BOT-JOIN" if member.bot else "JOIN"
                    log_event(member.guild.name, tag, f"Assigned '@{role.name}' to {member}", member.guild.id)
                except discord.Forbidden:
                    log_event(member.guild.name, "ERROR", f"Missing permission to assign '@{role.name}' to {member}", member.guild.id)

async def setup(bot: commands.Bot):
    await bot.add_cog(AutoRolesCog(bot))
