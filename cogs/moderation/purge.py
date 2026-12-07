import discord
from discord.ext import commands
from core.checks import ember_perm, is_owner
from core.logger import log_event

class PurgeCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="purge")
    @ember_perm("purge")
    async def purge_messages(self, ctx: commands.Context, amount: str, channel: discord.TextChannel | None = None):
        target_ch = channel or ctx.channel

        if amount.lower() == "all":
            if not is_owner(ctx.author):
                return
            pos = target_ch.position
            cloned = await target_ch.clone(reason=f"Purge all executed by {ctx.author}")
            await cloned.edit(position=pos)
            await target_ch.delete(reason=f"Purge all executed by {ctx.author}")
            log_event(ctx.guild.name, "MOD-PURGE-ALL", f"Wiped all messages in #{cloned.name} [by {ctx.author}]", ctx.guild.id)
            if target_ch.id != ctx.channel.id:
                await ctx.send(f"💥 Purged **ALL** messages in {cloned.mention}.")
            return

        if not amount.isdigit():
            await ctx.send("❌ Usage: `?purge <1-100> [#channel]` or `?purge all [#channel]`")
            return

        clamped = max(1, min(int(amount), 100))
        deleted = await target_ch.purge(limit=clamped)
        log_event(ctx.guild.name, "MOD-PURGE", f"Purged {len(deleted)} msgs in #{target_ch.name} [by {ctx.author}]", ctx.guild.id)
        if target_ch.id != ctx.channel.id:
            await ctx.send(f"🧹 Deleted **{len(deleted)}** message(s) in {target_ch.mention}.")

async def setup(bot: commands.Bot):
    await bot.add_cog(PurgeCog(bot))
