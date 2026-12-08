import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm, is_actual_owner
from core.logger import log_event

VALID_COMMANDS = {
    "mute", "unmute", "kick", "ban", "unban", "warn", "warnings", "purge",
    "lock", "unlock", "lockdown", "unlockdown", "lockvc", "unlockvc",
    "wlchannel", "unwlchannel", "setonlylistenvc",
    "autorole", "giverole", "removerole", "mediachannel",
    "setvc", "vcmanager", "setticket", "tickethistory",
    "setupintro", "slowmode", "nick", "embed", "emberstatus", "embermanual",
    "serverinfo", "afk", "avatar", "userinfo"
}

def _normalize_immunity(cfg: dict) -> bool:
    """
    - If a user has ban + mute + kick shields, auto-promote them to 'mod' (?modwl) and clear lower lists.
    - If a user is in 'mod' (?modwl), strip any duplicate entries from ban, mute, and kick lists.
    Returns True if config was modified.
    """
    imm = cfg.setdefault("immunity", {})
    mod_list = imm.setdefault("mod", [])
    ban_list = imm.setdefault("ban", [])
    mute_list = imm.setdefault("mute", [])
    kick_list = imm.setdefault("kick", [])
    changed = False

    # 1. Auto-promote users who hold all 3 (ban + mute + kick)
    all_three = set(ban_list) & set(mute_list) & set(kick_list)
    for uid in all_three:
        if uid not in mod_list:
            mod_list.append(uid)
            changed = True

    # 2. Strip lower shields for anyone in mod_list
    mod_set = set(mod_list)
    for lst in (ban_list, mute_list, kick_list):
        before_len = len(lst)
        lst[:] = [uid for uid in lst if uid not in mod_set]
        if len(lst) != before_len:
            changed = True

    # 3. Strip all redundant lower lists for anyone in ember_bypass
    bypass_set = set(cfg.get("ember_bypass", []))
    tkt_editors = cfg.setdefault("ticket_editors", [])
    for lst in (mod_list, ban_list, mute_list, kick_list, tkt_editors):
        before_len = len(lst)
        lst[:] = [uid for uid in lst if uid not in bypass_set]
        if len(lst) != before_len:
            changed = True

    return changed


class PermissionsMgrCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # --- ROOT EMBER BYPASS (ACTUAL SERVER OWNER ONLY) ---
    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="bypassember", description="[Server Owner] Grant full Ember root & bypass access to a user")
    async def bypass_ember(self, ctx: commands.Context, member: discord.Member):
        if ctx.guild is None or not isinstance(ctx.author, discord.Member) or not is_actual_owner(ctx.author):
            return

        cfg = get_guild_config(ctx.guild.id)
        bypass_list = cfg.setdefault("ember_bypass", [])
        if member.id not in bypass_list:
            bypass_list.append(member.id)
        _normalize_immunity(cfg)
        update_guild_config(ctx.guild.id, cfg)

        # Grant immediate access in all already-locked text channels & VCs
        for cid in cfg.get("locked_channels", []):
            ch = ctx.guild.get_channel(cid)
            if isinstance(ch, discord.TextChannel):
                try:
                    await ch.set_permissions(member, view_channel=True, send_messages=True, read_message_history=True)
                except discord.Forbidden:
                    pass
        for vid in cfg.get("locked_vcs", []) + cfg.get("listen_only_vcs", []):
            vc = ctx.guild.get_channel(vid)
            if isinstance(vc, discord.VoiceChannel):
                try:
                    await vc.set_permissions(member, view_channel=True, connect=True, speak=True)
                except discord.Forbidden:
                    pass

        log_event(ctx.guild.name, "ROOT-BYPASS", f"Granted Ember Bypass to {member} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"👑 User **{member.name}** granted full Ember root & channel bypass.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="unbypassember", description="[Server Owner] Revoke Ember root & bypass access from a user")
    async def unbypass_ember(self, ctx: commands.Context, member: discord.Member):
        if ctx.guild is None or not isinstance(ctx.author, discord.Member) or not is_actual_owner(ctx.author):
            return

        cfg = get_guild_config(ctx.guild.id)
        bypass_list = cfg.get("ember_bypass", [])
        if member.id in bypass_list:
            bypass_list.remove(member.id)
            update_guild_config(ctx.guild.id, cfg)

        for cid in cfg.get("locked_channels", []):
            ch = ctx.guild.get_channel(cid)
            if isinstance(ch, discord.TextChannel):
                try:
                    await ch.set_permissions(member, overwrite=None)
                except discord.Forbidden:
                    pass
        for vid in cfg.get("locked_vcs", []) + cfg.get("listen_only_vcs", []):
            vc = ctx.guild.get_channel(vid)
            if isinstance(vc, discord.VoiceChannel):
                try:
                    await vc.set_permissions(member, overwrite=None)
                except discord.Forbidden:
                    pass

        log_event(ctx.guild.name, "ROOT-BYPASS", f"Revoked Ember Bypass from {member} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🗑️ User **{member.name}** removed from Ember root bypass.")

    # --- ROLE COMMAND ACCESS ---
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
            title="🔐 Command Role Whitelist (`?permaccess`)",
            description="\n".join(lines) if lines else "No custom role whitelists set yet.",
            color=discord.Color.orange()
        )
        await ctx.send(embed=embed)

    # --- USER WHITELISTS & SHIELDS VIEWER ---
    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="wllist", aliases=["shields"], description="[Owner] View all whitelisted & shielded users")
    @ember_perm("wllist", admin_only=True, console_only=True)
    async def wl_list(self, ctx: commands.Context):
        cfg = get_guild_config(ctx.guild.id)
        if _normalize_immunity(cfg):
            update_guild_config(ctx.guild.id, cfg)

        imm = cfg.get("immunity", {})

        def fmt_users(uid_list):
            if not uid_list:
                return "None"
            parts = []
            for uid in uid_list:
                m = ctx.guild.get_member(uid)
                parts.append(f"`{m.name}`" if m else f"`{uid}`")
            return ", ".join(parts)

        embed = discord.Embed(
            title="🛡️ Whitelisted & Shielded Users (`?wllist`)",
            color=discord.Color.orange()
        )
        embed.add_field(name="👑 Ember Root Bypass (`?bypassember`)", value=fmt_users(cfg.get("ember_bypass", [])), inline=False)
        embed.add_field(name="🛡️ Full Mod Bypass (`?modwl`)", value=fmt_users(imm.get("mod", [])), inline=False)
        embed.add_field(name="🔨 Ban Immunity (`?banwl`)", value=fmt_users(imm.get("ban", [])), inline=True)
        embed.add_field(name="🔇 Mute Immunity (`?mutewl`)", value=fmt_users(imm.get("mute", [])), inline=True)
        embed.add_field(name="👢 Kick Immunity (`?kickwl`)", value=fmt_users(imm.get("kick", [])), inline=True)
        embed.add_field(name="🎫 Ticket Editors (`?wlticket`)", value=fmt_users(cfg.get("ticket_editors", [])), inline=False)
        await ctx.send(embed=embed)

    async def _add_shield(self, ctx: commands.Context, shield_type: str, member: discord.Member, msg_text: str):
        cfg = get_guild_config(ctx.guild.id)
        imm = cfg.setdefault("immunity", {})
        mod_list = imm.setdefault("mod", [])

        # If user already has ?modwl and someone adds a lower shield, keep them cleanly in ?modwl only
        if shield_type != "mod" and member.id in mod_list:
            _normalize_immunity(cfg)
            update_guild_config(ctx.guild.id, cfg)
            await ctx.send(f"🛡️ User **{member.name}** already has Full Mod Bypass (`?modwl`).")
            return

        lst = imm.setdefault(shield_type, [])
        if member.id not in lst:
            lst.append(member.id)

        had_mod_before = member.id in mod_list
        _normalize_immunity(cfg)
        update_guild_config(ctx.guild.id, cfg)

        if shield_type != "mod" and not had_mod_before and member.id in imm.get("mod", []):
            log_event(ctx.guild.name, "SHIELD", f"Auto-promoted {member} to Full Mod Bypass (?modwl) [by {ctx.author}]", ctx.guild.id)
            await ctx.send(f"🛡️ User **{member.name}** now holds Ban, Mute & Kick immunity — auto-upgraded to **Full Mod Bypass (`?modwl`)**.")
            return

        log_event(ctx.guild.name, "SHIELD", f"{msg_text} ({member}) [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🛡️ {msg_text}")

    async def _remove_shield(self, ctx: commands.Context, shield_type: str, member: discord.Member, msg_text: str):
        cfg = get_guild_config(ctx.guild.id)
        lst = cfg.get("immunity", {}).get(shield_type, [])
        if member.id in lst:
            lst.remove(member.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "SHIELD", f"{msg_text} ({member}) [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🗑️ {msg_text}")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="banwl", description="[Owner] Protect a user from being banned by mods")
    @ember_perm("banwl", admin_only=True, console_only=True)
    async def ban_wl(self, ctx: commands.Context, member: discord.Member):
        await self._add_shield(ctx, "ban", member, "User ban whitelisted successfully.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="unbanwl", description="[Owner] Remove ban immunity from a user")
    @ember_perm("unbanwl", admin_only=True, console_only=True)
    async def unban_wl(self, ctx: commands.Context, member: discord.Member):
        await self._remove_shield(ctx, "ban", member, "User removed from ban whitelist.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="mutewl", description="[Owner] Protect a user from being muted by mods")
    @ember_perm("mutewl", admin_only=True, console_only=True)
    async def mute_wl(self, ctx: commands.Context, member: discord.Member):
        await self._add_shield(ctx, "mute", member, "User mute whitelisted successfully.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="unmutewl", description="[Owner] Remove mute immunity from a user")
    @ember_perm("unmutewl", admin_only=True, console_only=True)
    async def unmute_wl(self, ctx: commands.Context, member: discord.Member):
        await self._remove_shield(ctx, "mute", member, "User removed from mute whitelist.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="kickwl", description="[Owner] Protect a user from being kicked by mods")
    @ember_perm("kickwl", admin_only=True, console_only=True)
    async def kick_wl(self, ctx: commands.Context, member: discord.Member):
        await self._add_shield(ctx, "kick", member, "User kick whitelisted successfully.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="unkickwl", description="[Owner] Remove kick immunity from a user")
    @ember_perm("unkickwl", admin_only=True, console_only=True)
    async def unkick_wl(self, ctx: commands.Context, member: discord.Member):
        await self._remove_shield(ctx, "kick", member, "User removed from kick whitelist.")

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
