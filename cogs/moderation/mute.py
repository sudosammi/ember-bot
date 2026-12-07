from datetime import timedelta
import discord
from discord.ext import commands
from core.checks import ember_perm, check_target_immunity
from core.logger import log_event

class MuteCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="mute", description="Timeout a member for a specified number of minutes")
    @ember_perm("mute")
    async def mute_member(self, ctx: commands.Context, member: discord.Member, minutes: int, *, reason: str = "No reason provided"):
        err = check_target_immunity(ctx, member, "mute")
        if err:
            await ctx.send(err)
            return

        clamped = max(1, min(minutes, 10080))
        try:
            await member.timeout(timedelta(minutes=clamped), reason=f"By {ctx.author}: {reason}")
            log_event(ctx.guild.name, "MOD-MUTE", f"Muted {member} for {clamped}m ({reason}) [by {ctx.author}]", ctx.guild.id)
            await ctx.send(f"🔇 User **{member.name}** muted for {clamped}m.")
        except discord.Forbidden:
            await ctx.send("❌ Missing Moderate Members permission.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="unmute", description="Remove active timeout from a member")
    @ember_perm("unmute")
    async def unmute_member(self, ctx: commands.Context, member: discord.Member):
        try:
            await member.timeout(None, reason=f"Unmuted by {ctx.author}")
            log_event(ctx.guild.name, "MOD-UNMUTE", f"Unmuted {member} [by {ctx.author}]", ctx.guild.id)
            await ctx.send(f"🔊 User **{member.name}** unmuted.")
        except discord.Forbidden:
            await ctx.send("❌ Missing Moderate Members permission.")

async def setup(bot: commands.Bot):
    await bot.add_cog(MuteCog(bot))
