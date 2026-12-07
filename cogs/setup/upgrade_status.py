import discord
from discord import app_commands
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import is_console_channel
from core.permissions import apply_channel_rules
from core.logger import log_event

class UpgradeStatusCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="emberstatus", description="Check Ember v1.2.15 health, voice libraries, roles & channels")
    @app_commands.check(is_console_channel)
    async def ember_status(self, interaction: discord.Interaction):
        await interaction.response.defer()
        guild = interaction.guild
        cfg = get_guild_config(guild.id)

        try:
            import nacl
            nacl_ok = "✅"
        except ImportError:
            nacl_ok = "❌"

        try:
            import davey
            davey_ok = "✅"
        except ImportError:
            davey_ok = "❌"

        ver_vc_id = cfg["channels"].get("verification_vc")
        if ver_vc_id:
            if guild.voice_client and guild.voice_client.is_connected() and guild.voice_client.channel.id == ver_vc_id:
                vc_status = f"🟢 Deafened in <#{ver_vc_id}>"
            else:
                vc_status = f"🟡 Disconnected (<#{ver_vc_id}>)"
        else:
            vc_status = "⚪ Not Set"

        r = cfg["roles"]
        roles_txt = (
            f"• **Applicant:** {'<@&' + str(r['applicant']) + '>' if r.get('applicant') else '❌ Unset'}\n"
            f"• **Verified:** {'<@&' + str(r['verified']) + '>' if r.get('verified') else '❌ Unset'}\n"
            f"• **Bot Role:** {'<@&' + str(r['bot']) + '>' if r.get('bot') else '❌ Unset'}"
        )

        ch_lines = [f"• **{k}:** {'<#' + str(v) + '>' if v else '—'}" for k, v in cfg["channels"].items()]

        embed = discord.Embed(title="📊 Ember v1.2.15 System Status", color=discord.Color.orange())
        embed.add_field(
            name="Core & Voice",
            value=f"• **Latency:** `{round(self.bot.latency * 1000)}ms`\n• **Voice Libs:** PyNaCl {nacl_ok} | Davey {davey_ok}\n• **Verification VC:** {vc_status}",
            inline=False
        )
        embed.add_field(name="Bound Roles", value=roles_txt, inline=True)
        embed.add_field(name="Bound Channels", value="\n".join(ch_lines), inline=True)
        await interaction.followup.send(embed=embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(UpgradeStatusCog(bot))
