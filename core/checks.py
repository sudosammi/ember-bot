import discord
from discord.ext import commands
from core.database import get_guild_config

def is_admin(member: discord.Member) -> bool:
    return member.id == member.guild.owner_id or member.guild_permissions.administrator

def ember_perm(cmd_key: str, admin_only: bool = False):
    """
    Silent check:
    - Command must be run inside #ember-console
    - Admins always pass
    - Non-admins pass only if not admin_only AND one of their roles is in cmd_whitelist[cmd_key]
    - Returns False silently so bot ignores unauthorized users completely
    """
    async def predicate(ctx: commands.Context) -> bool:
        if ctx.guild is None or not isinstance(ctx.author, discord.Member):
            return False

        cfg = get_guild_config(ctx.guild.id)
        console_id = cfg.get("console_channel_id")
        if not console_id or ctx.channel.id != console_id:
            return False

        if is_admin(ctx.author):
            return True

        if admin_only:
            return False

        allowed_roles = cfg.get("cmd_whitelist", {}).get(cmd_key, [])
        user_role_ids = {r.id for r in ctx.author.roles}
        return any(rid in user_role_ids for rid in allowed_roles)

    return commands.check(predicate)

def check_target_immunity(ctx: commands.Context, target: discord.Member, action: str) -> str | None:
    """Checks hierarchy + ?modwl + ?banwl / ?mutewl / ?kickwl shields."""
    if target.id == ctx.guild.owner_id:
        return "❌ Cannot moderate the server owner."
    if target.top_role >= ctx.guild.me.top_role:
        return "❌ Target's top role is equal or higher than Ember's role."
    if not is_admin(ctx.author) and target.top_role >= ctx.author.top_role:
        return "❌ Target has an equal or higher role than you."

    cfg = get_guild_config(ctx.guild.id)
    imm = cfg.get("immunity", {})
    uid = target.id

    if uid in imm.get("mod", []):
        return f"🛡️ **{target}** is protected by **Mod Bypass (`?modwl`)**."
    if action in ("ban", "mute", "kick") and uid in imm.get(action, []):
        return f"🛡️ **{target}** is protected by **`?{action}wl`**."

    return None
