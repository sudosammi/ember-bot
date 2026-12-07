import discord
from discord.ext import commands
from core.checks import ember_perm, is_owner
from core.logger import log_event

class PurgeCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="purge", description="Delete 1-100 messages or 'all' (Owner only)")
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
            log_event(ctx.guild.name, "MOD-PURGE-ALL", f"Purged all messages in #{cloned.name} [by {ctx.author}]", ctx.guild.id)
            await cloned.send("🧹 Purged all messages.")
            return

        if not amount.isdigit():
            await ctx.send("❌ Usage: `?purge <1-100>` or `?purge all`")
            return

        clamped = max(1, min(int(amount), 100))
        # Include the user's command message if run via ? prefix in the same channel
        limit_count = clamped + 1 if (ctx.interaction is None and target_ch.id == ctx.channel.id) else clamped
        deleted = await target_ch.purge(limit=limit_count)
        actual_count = max(0, len(deleted) - (1 if ctx.interaction is None and target_ch.id == ctx.channel.id else 0))

        log_event(ctx.guild.name, "MOD-PURGE", f"Purged {actual_count} msgs in #{target_ch.name} [by {ctx.author}]", ctx.guild.id)
        await target_ch.send(f"🧹 Purged {actual_count} messages.", delete_after=4)

async def setup(bot: commands.Bot):
    await bot.add_cog(PurgeCog(bot))
