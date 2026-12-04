import discord
from discord import app_commands
from discord.ext import commands
from utils import load_config, save_config, is_console_channel

class Automation(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            return
        cfg = load_config()
        autorole_id = cfg.get("autorole_id")
        if autorole_id:
            role = member.guild.get_role(autorole_id)
            if role:
                try:
                    await member.add_roles(role, reason="Auto-role assigned on join")
                except discord.Forbidden:
                    print(f"⚠️ Missing permissions to assign {role.name} to {member.name}")

    @app_commands.command(name="setautorole", description="Set the role automatically given to new members on join")
    @app_commands.check(is_console_channel)
    async def set_autorole(self, interaction: discord.Interaction, role: discord.Role):
        cfg = load_config()
        cfg["autorole_id"] = role.id
        save_config(cfg)
        await interaction.response.send_message(f"✅ Auto-role on join set to `{role.name}`.")

async def setup(bot: commands.Bot):
    await bot.add_cog(Automation(bot))
