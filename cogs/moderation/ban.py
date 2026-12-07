import discord
from discord.ext import commands
from core.checks import ember_perm, check_target_immunity
from core.logger import log_event

class BanCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="ban", description="Ban a member from the server")
    @ember_perm("ban")
    async def ban_member(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided"):
        err = check_target_immunity(ctx, member, "ban")
        if err:
            await ctx.send(err)
            return

        try:
            await member.ban(reason=f"By {ctx.author}: {reason}")
            log_event(ctx.guild.name, "MOD-BAN", f"Banned {member} ({reason}) [by {ctx.author}]", ctx.guild.id)
            await ctx.send(f"🔨 User **{member.name}** banned successfully.")
        except discord.Forbidden:
            await ctx.send("❌ Missing Ban Members permission.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="unban", description="Unban a user by ID, mention, or username")
    @ember_perm("unban")
    async def unban_member(self, ctx: commands.Context, target: str):
        cleaned = target.strip("<@!>")
        target_user = None
        async for entry in ctx.guild.bans():
            if str(entry.user.id) == cleaned or entry.user.name.lower() == cleaned.lower():
                target_user = entry.user
                break
        if not target_user:
            await ctx.send("❌ User not found in ban list.")
            return
        try:
            await ctx.guild.unban(target_user, reason=f"Unbanned by {ctx.author}")
            log_event(ctx.guild.name, "MOD-UNBAN", f"Unbanned {target_user} ({target_user.id}) [by {ctx.author}]", ctx.guild.id)
            await ctx.send(f"✅ User **{target_user.name}** unbanned successfully.")
        except discord.Forbidden:
            await ctx.send("❌ Missing Ban Members permission.")

async def setup(bot: commands.Bot):
    await bot.add_cog(BanCog(bot))
