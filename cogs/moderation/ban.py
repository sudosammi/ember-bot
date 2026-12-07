import discord
from discord.ext import commands
from core.checks import ember_perm, check_target_immunity
from core.logger import log_event

class BanCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="ban")
    @ember_perm("ban")
    async def ban_member(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided"):
        err = check_target_immunity(ctx, member, "ban")
        if err:
            await ctx.send(err)
            return

        try:
            await member.ban(reason=f"By {ctx.author}: {reason}")
            log_event(ctx.guild.name, "MOD-BAN", f"Banned {member} ({reason}) [by {ctx.author}]", ctx.guild.id)
            await ctx.send(f"🔨 Banned **{member}**.\n**Reason:** {reason}")
        except discord.Forbidden:
            await ctx.send("❌ Missing **Ban Members** permission.")

    @commands.hybrid_command(name="unban")
    @ember_perm("unban")
    async def unban_member(self, ctx: commands.Context, user_id: int):
        try:
            user = await self.bot.fetch_user(user_id)
            await ctx.guild.unban(user, reason=f"Unbanned by {ctx.author}")
            log_event(ctx.guild.name, "MOD-UNBAN", f"Unbanned {user} ({user_id}) [by {ctx.author}]", ctx.guild.id)
            await ctx.send(f"✅ Unbanned **{user}** (`{user_id}`).")
        except discord.NotFound:
            await ctx.send("❌ User not found in ban list.")
        except discord.Forbidden:
            await ctx.send("❌ Missing **Ban Members** permission.")

async def setup(bot: commands.Bot):
    await bot.add_cog(BanCog(bot))
