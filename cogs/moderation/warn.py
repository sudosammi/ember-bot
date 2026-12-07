from datetime import datetime
import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm, check_target_immunity
from core.logger import log_event

class WarnCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="warn", description="Warn a member")
    @ember_perm("warn")
    async def warn_member(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided"):
        err = check_target_immunity(ctx, member, "warn")
        if err:
            await ctx.send(err)
            return

        cfg = get_guild_config(ctx.guild.id)
        user_warns = cfg.setdefault("warnings", {}).setdefault(str(member.id), [])
        user_warns.append({
            "reason": reason,
            "by": str(ctx.author),
            "time": datetime.now().strftime("%Y-%m-%d %H:%M")
        })
        update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "MOD-WARN", f"Warned {member} (#{len(user_warns)}): {reason} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"⚠️ User **{member.name}** warned (Total: {len(user_warns)}).")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="warnings", description="View warnings of a member")
    @ember_perm("warnings")
    async def view_warnings(self, ctx: commands.Context, member: discord.Member):
        cfg = get_guild_config(ctx.guild.id)
        user_warns = cfg.get("warnings", {}).get(str(member.id), [])
        if not user_warns:
            await ctx.send(f"✅ User **{member.name}** has 0 warnings.")
            return

        lines = [f"`#{i}` `[{w['time']}]` **{w['reason']}** *(by {w['by']})*" for i, w in enumerate(user_warns, 1)]
        embed = discord.Embed(title=f"⚠️ Warnings — {member.name}", description="\n".join(lines), color=discord.Color.orange())
        await ctx.send(embed=embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(WarnCog(bot))
