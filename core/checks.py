import discord
from discord.ext import commands
from core.database import get_guild_config

def is_owner(member: discord.Member) -> bool:
    return member.id == member.guild.owner_id

def ember_perm(cmd_key: str, admin_only: bool = False, console_only: bool = False):
    """
    Strict Owner & Whitelist check:
    - Server Owner (guild.owner_id) always has full access.
    - If admin_only=True (Owner-only commands like ?permaccess, ?permlist, ?reset), ONLY the Server Owner can run it.
    - For other commands, any non-owner (even with Administrator perm) MUST have a whitelisted role via ?permaccess.
    - Unauthorized users are silently ignored.
    """
    async def predicate(ctx: commands.Context) -> bool:
        if ctx.guild is None or not isinstance(ctx.author, discord.Member):
            return False

        cfg = get_guild_config(ctx.guild.id)
        if console_only:
            console_id = cfg.get("console_channel_id")
            if not console_id or ctx.channel.id != console_id:
                return False

        if is_owner(ctx.author):
            return True

        if admin_only:
            return False

        allowed_roles = cfg.get("cmd_whitelist", {}).get(cmd_key, [])
        user_role_ids = {r.id for r in ctx.author.roles}
        return any(rid in user_role_ids for rid in allowed_roles)

    return commands.check(predicate)

def check_target_immunity(ctx: commands.Context, target: discord.Member, action: str) -> str | None:
    if target.id == ctx.guild.owner_id:
        return "❌ Cannot moderate the server owner."
    if target.top_role >= ctx.guild.me.top_role:
        return "❌ Target's top role is equal or higher than Ember's role."
    if not is_owner(ctx.author) and target.top_role >= ctx.author.top_role:
        return "❌ Target has an equal or higher role than you."

    cfg = get_guild_config(ctx.guild.id)
    imm = cfg.get("immunity", {})
    uid = target.id

    if uid in imm.get("mod", []):
        return f"🛡️ **{target}** is protected by **Mod Bypass (`?modwl`)**."
    if action in ("ban", "mute", "kick") and uid in imm.get(action, []):
        return f"🛡️ **{target}** is protected by **`?{action}wl`**."

    return None
