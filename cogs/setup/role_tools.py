import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm, is_owner
from core.logger import log_event

class RoleToolsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="autorole", description="Set auto-role for humans or bots on join")
    @ember_perm("autorole", console_only=True)
    async def auto_role(self, ctx: commands.Context, target_type: str, role: discord.Role):
        ttype = target_type.lower()
        if ttype not in ("human", "bot"):
            await ctx.send("❌ Usage: `?autorole human @Role` or `?autorole bot @Role`")
            return

        cfg = get_guild_config(ctx.guild.id)
        cfg["autoroles"][ttype] = role.id
        update_guild_config(ctx.guild.id, cfg)

        if ttype == "bot":
            synced = 0
            for m in ctx.guild.members:
                if m.bot and role not in m.roles:
                    try:
                        await m.add_roles(role, reason="Ember Bot AutoRole Sync")
                        synced += 1
                    except discord.Forbidden:
                        pass
            log_event(ctx.guild.name, "AUTOROLE", f"Set bot autorole -> @{role.name} (synced {synced})", ctx.guild.id)
            await ctx.send(f"✅ Bot auto-role set to **{role.name}** ({synced} synced).")
        else:
            log_event(ctx.guild.name, "AUTOROLE", f"Set human autorole -> @{role.name}", ctx.guild.id)
            await ctx.send(f"✅ Human auto-role set to **{role.name}**.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="giverole", description="Give a role to a member")
    @ember_perm("giverole")
    async def give_role(self, ctx: commands.Context, member: discord.Member, role: discord.Role):
        if role >= ctx.guild.me.top_role:
            await ctx.send("❌ Role is equal or higher than Ember's top role.")
            return
        if not is_owner(ctx.author):
            if member.id == ctx.author.id:
                await ctx.send("❌ You cannot assign roles to yourself.")
                return
            if role >= ctx.author.top_role:
                await ctx.send("❌ You cannot assign a role equal or higher than your own top role.")
                return

        await member.add_roles(role, reason=f"Given by {ctx.author}")
        log_event(ctx.guild.name, "ROLE-GIVE", f"Gave @{role.name} to {member} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"✅ Role **{role.name}** given to **{member.name}**.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="removerole", description="Remove a role from a member")
    @ember_perm("removerole")
    async def remove_role(self, ctx: commands.Context, member: discord.Member, role: discord.Role):
        if role >= ctx.guild.me.top_role:
            await ctx.send("❌ Role is equal or higher than Ember's top role.")
            return
        if not is_owner(ctx.author):
            if role >= ctx.author.top_role:
                await ctx.send("❌ You cannot remove a role equal or higher than your own top role.")
                return

        await member.remove_roles(role, reason=f"Removed by {ctx.author}")
        log_event(ctx.guild.name, "ROLE-REMOVE", f"Removed @{role.name} from {member} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🗑️ Role **{role.name}** removed from **{member.name}**.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="nick", description="Change a member's nickname")
    @ember_perm("nick")
    async def change_nick(self, ctx: commands.Context, member: discord.Member, *, nickname: str | None = None):
        await member.edit(nick=nickname, reason=f"Changed by {ctx.author}")
        log_event(ctx.guild.name, "NICK", f"Changed {member}'s nick to '{nickname}' [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"✏️ Nickname updated for **{member.name}**.")

async def setup(bot: commands.Bot):
    await bot.add_cog(RoleToolsCog(bot))
