import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm
from core.logger import log_event

VALID_COMMANDS = {
    "mute", "unmute", "kick", "ban", "unban", "warn", "warnings", "purge",
    "lock", "unlock", "lockvc", "unlockvc",
    "wlchannel", "unwlchannel", "setonlylistenvc",
    "autorole", "giverole", "removerole", "mediachannel",
    "setvc", "vcmanager", "setticket", "tickethistory",
    "setupintro", "slowmode", "nick", "embed", "emberstatus", "embermanual", "serverinfo"
}

class PermissionsMgrCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="permaccess", description="[Owner] Grant a role access to a specific Ember command")
    @ember_perm("permaccess", admin_only=True, console_only=True)
    async def perm_access(self, ctx: commands.Context, cmd_name: str, role: discord.Role):
        cmd_key = cmd_name.lower().lstrip("?/")
        if cmd_key not in VALID_COMMANDS:
            await ctx.send(f"❌ Unknown command `{cmd_key}`.")
            return

        cfg = get_guild_config(ctx.guild.id)
        wl = cfg.setdefault("cmd_whitelist", {}).setdefault(cmd_key, [])
        if role.id not in wl:
            wl.append(role.id)
            update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "PERM-ACCESS", f"Granted {cmd_key} to @{role.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"✅ Command `{cmd_key}` access granted to **{role.name}**.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="permrevoke", description="[Owner] Revoke a role's access to an Ember command")
    @ember_perm("permrevoke", admin_only=True, console_only=True)
    async def perm_revoke(self, ctx: commands.Context, cmd_name: str, role: discord.Role):
        cmd_key = cmd_name.lower().lstrip("?/")
        cfg = get_guild_config(ctx.guild.id)
        wl = cfg.get("cmd_whitelist", {}).get(cmd_key, [])
        if role.id in wl:
            wl.remove(role.id)
            update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "PERM-REVOKE", f"Revoked {cmd_key} from @{role.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🗑️ Command `{cmd_key}` access revoked from **{role.name}**.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="permlist", description="[Owner] View all whitelisted command roles")
    @ember_perm("permlist", admin_only=True, console_only=True)
    async def perm_list(self, ctx: commands.Context):
        cfg = get_guild_config(ctx.guild.id)
        wl = cfg.get("cmd_whitelist", {})
        lines = []
        for cmd_key, rids in sorted(wl.items()):
            if rids:
                mentions = ", ".join(f"<@&{rid}>" for rid in rids)
                lines.append(f"• **`{cmd_key}`:** {mentions}")

        embed = discord.Embed(
            title="🔐 Command Whitelist",
            description="\n".join(lines) if lines else "No custom role whitelists set yet (Owner Only).",
            color=discord.Color.orange()
        )
        await ctx.send(embed=embed)

    async def _add_shield(self, ctx: commands.Context, shield_type: str, member: discord.Member, msg_text: str):
        cfg = get_guild_config(ctx.guild.id)
        lst = cfg.setdefault("immunity", {}).setdefault(shield_type, [])
        if member.id not in lst:
            lst.append(member.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "SHIELD", f"{msg_text} ({member}) [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🛡️ {msg_text}")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="banwl", description="[Owner] Protect a user from being banned by mods")
    @ember_perm("banwl", admin_only=True, console_only=True)
    async def ban_wl(self, ctx: commands.Context, member: discord.Member):
        await self._add_shield(ctx, "ban", member, "User ban whitelisted successfully.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="mutewl", description="[Owner] Protect a user from being muted by mods")
    @ember_perm("mutewl", admin_only=True, console_only=True)
    async def mute_wl(self, ctx: commands.Context, member: discord.Member):
        await self._add_shield(ctx, "mute", member, "User mute whitelisted successfully.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="kickwl", description="[Owner] Protect a user from being kicked by mods")
    @ember_perm("kickwl", admin_only=True, console_only=True)
    async def kick_wl(self, ctx: commands.Context, member: discord.Member):
        await self._add_shield(ctx, "kick", member, "User kick whitelisted successfully.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="modwl", aliases=["modbypass"], description="[Owner] Full moderation bypass shield for a user")
    @ember_perm("modwl", admin_only=True, console_only=True)
    async def mod_wl(self, ctx: commands.Context, member: discord.Member):
        await self._add_shield(ctx, "mod", member, "User mod whitelisted successfully.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="unmodwl", description="[Owner] Remove all immunity shields from a user")
    @ember_perm("unmodwl", admin_only=True, console_only=True)
    async def unmod_wl(self, ctx: commands.Context, member: discord.Member):
        cfg = get_guild_config(ctx.guild.id)
        imm = cfg.setdefault("immunity", {})
        for k in ("mod", "ban", "mute", "kick"):
            if member.id in imm.get(k, []):
                imm[k].remove(member.id)
        update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "SHIELD", f"Removed all shields from {member} [by {ctx.author}]", ctx.guild.id)
        await ctx.send("🗑️ User removed from all moderation whitelists.")

async def setup(bot: commands.Bot):
    await bot.add_cog(PermissionsMgrCog(bot))
