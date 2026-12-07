import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm
from core.logger import log_event

VALID_COMMANDS = {
    "mute", "unmute", "kick", "ban", "unban", "warn", "warnings", "purge",
    "lockchannel", "unlockchannel", "lockvc", "unlockvc",
    "wlchannel", "unwlchannel", "setonlylistenvc",
    "autorole", "giverole", "removerole", "mediachannel",
    "setvc", "vcmanager", "setticket", "tickethistory",
    "setupintro", "slowmode", "nick", "embed", "emberstatus", "embermanual"
}

class PermissionsMgrCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="permaccess")
    @ember_perm("permaccess", admin_only=True, console_only=True)
    async def perm_access(self, ctx: commands.Context, cmd_name: str, role: discord.Role):
        cmd_key = cmd_name.lower().lstrip("?")
        if cmd_key not in VALID_COMMANDS:
            await ctx.send(f"❌ Unknown command `{cmd_key}`. Check `?embermanual` for valid command names.")
            return

        cfg = get_guild_config(ctx.guild.id)
        wl = cfg.setdefault("cmd_whitelist", {}).setdefault(cmd_key, [])
        if role.id not in wl:
            wl.append(role.id)
            update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "PERM-ACCESS", f"Granted ?{cmd_key} to @{role.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"✅ Granted {role.mention} access to **`?{cmd_key}`**.")

    @commands.command(name="permrevoke")
    @ember_perm("permrevoke", admin_only=True, console_only=True)
    async def perm_revoke(self, ctx: commands.Context, cmd_name: str, role: discord.Role):
        cmd_key = cmd_name.lower().lstrip("?")
        cfg = get_guild_config(ctx.guild.id)
        wl = cfg.get("cmd_whitelist", {}).get(cmd_key, [])
        if role.id in wl:
            wl.remove(role.id)
            update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "PERM-REVOKE", f"Revoked ?{cmd_key} from @{role.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🗑️ Revoked {role.mention}'s access to **`?{cmd_key}`**.")

    @commands.command(name="permlist")
    @ember_perm("permlist", admin_only=True, console_only=True)
    async def perm_list(self, ctx: commands.Context):
        cfg = get_guild_config(ctx.guild.id)
        wl = cfg.get("cmd_whitelist", {})
        lines = []
        for cmd_key, rids in sorted(wl.items()):
            if rids:
                mentions = ", ".join(f"<@&{rid}>" for rid in rids)
                lines.append(f"• **`?{cmd_key}`:** {mentions}")

        embed = discord.Embed(
            title="🔐 Command Whitelist (`?permaccess`)",
            description="\n".join(lines) if lines else "No custom role whitelists set yet (Admins Only).",
            color=discord.Color.orange()
        )
        await ctx.send(embed=embed)

    # --- IMMUNITY SHIELDS ---
    async def _add_shield(self, ctx: commands.Context, shield_type: str, member: discord.Member, label: str):
        cfg = get_guild_config(ctx.guild.id)
        lst = cfg.setdefault("immunity", {}).setdefault(shield_type, [])
        if member.id not in lst:
            lst.append(member.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "SHIELD", f"Added {label} for {member} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🛡️ Added **{label}** to {member.mention}.")

    @commands.command(name="banwl")
    @ember_perm("banwl", admin_only=True, console_only=True)
    async def ban_wl(self, ctx: commands.Context, member: discord.Member):
        await self._add_shield(ctx, "ban", member, "Ban Immunity (?banwl)")

    @commands.command(name="mutewl")
    @ember_perm("mutewl", admin_only=True, console_only=True)
    async def mute_wl(self, ctx: commands.Context, member: discord.Member):
        await self._add_shield(ctx, "mute", member, "Mute Immunity (?mutewl)")

    @commands.command(name="kickwl")
    @ember_perm("kickwl", admin_only=True, console_only=True)
    async def kick_wl(self, ctx: commands.Context, member: discord.Member):
        await self._add_shield(ctx, "kick", member, "Kick Immunity (?kickwl)")

    @commands.command(name="modwl", aliases=["modbypass"])
    @ember_perm("modwl", admin_only=True, console_only=True)
    async def mod_wl(self, ctx: commands.Context, member: discord.Member):
        await self._add_shield(ctx, "mod", member, "Full Mod Bypass (?modwl)")

    @commands.command(name="unmodwl")
    @ember_perm("unmodwl", admin_only=True, console_only=True)
    async def unmod_wl(self, ctx: commands.Context, member: discord.Member):
        cfg = get_guild_config(ctx.guild.id)
        imm = cfg.setdefault("immunity", {})
        for k in ("mod", "ban", "mute", "kick"):
            if member.id in imm.get(k, []):
                imm[k].remove(member.id)
        update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "SHIELD", f"Removed all shields from {member} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🗑️ Removed all moderation immunity shields from {member.mention}.")

async def setup(bot: commands.Bot):
    await bot.add_cog(PermissionsMgrCog(bot))
