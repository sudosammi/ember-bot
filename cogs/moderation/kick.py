import discord
from discord.ext import commands
from core.checks import ember_perm, check_target_immunity
from core.logger import log_event

class KickCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="kick", description="Kick a member from the server")
    @ember_perm("kick")
    async def kick_member(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided"):
        err = check_target_immunity(ctx, member, "kick")
        if err:
            await ctx.send(err)
            return

        try:
            await member.kick(reason=f"By {ctx.author}: {reason}")
            log_event(ctx.guild.name, "MOD-KICK", f"Kicked {member} ({reason}) [by {ctx.author}]", ctx.guild.id)
            await ctx.send(f"👢 User **{member.name}** kicked successfully.")
        except discord.Forbidden:
            await ctx.send("❌ Missing Kick Members permission.")

async def setup(bot: commands.Bot):
    await bot.add_cog(KickCog(bot))
